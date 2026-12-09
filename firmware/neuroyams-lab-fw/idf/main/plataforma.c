/* Plataforma ESP-IDF del núcleo Rust: enlace USB-Serial-JTAG con el driver de ESP-IDF,
 * relojes, memoria y arranque. Ver ny_plataforma.h. */
#include <stdio.h>
#include <string.h>

#include "driver/usb_serial_jtag.h"
#include "esp_chip_info.h"
#include "esp_cpu.h"
#include "esp_flash.h"
#include "esp_heap_caps.h"
#include "esp_idf_version.h"
#include "esp_psram.h"
#include "esp_system.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "hal/efuse_hal.h"
#include "mbedtls/sha256.h"
#include "ny_plataforma.h"
#include "sdkconfig.h"

/* Tamaños de los ringbuffers del driver. El host espera el ACK de cada trama antes de
 * enviar la siguiente (protocolo, sección 6), así que una trama completa (16 412 B) cabe
 * en el de recepción. */
#define NY_USB_RX_BUF 20480
#define NY_USB_TX_BUF 8192
/* usb_serial_jtag_write_bytes es todo o nada: se escribe en trozos menores que el búfer. */
#define NY_USB_TROZO 2048
/* Sin progreso durante este plazo se abandona la escritura (host ausente o que no lee). */
#define NY_PLAZO_ESCRITURA_MS 200
/* A partir de este tamaño, las reservas del núcleo van a PSRAM (tensores, búferes). */
#define NY_UMBRAL_PSRAM 4096

static TickType_t ny_ticks(uint32_t ms) {
    TickType_t t = pdMS_TO_TICKS(ms);
    return t == 0 ? 1 : t; /* al menos un tick: cede la CPU a la tarea inactiva */
}

static size_t ny_leer(uint8_t *buf, size_t n, uint32_t timeout_ms) {
    int r = usb_serial_jtag_read_bytes(buf, n, ny_ticks(timeout_ms));
    return r > 0 ? (size_t)r : 0;
}

static size_t ny_escribir(const uint8_t *buf, size_t n) {
    size_t hecho = 0;
    while (hecho < n) {
        size_t k = n - hecho < NY_USB_TROZO ? n - hecho : NY_USB_TROZO;
        if (usb_serial_jtag_write_bytes(buf + hecho, k, ny_ticks(NY_PLAZO_ESCRITURA_MS)) != (int)k) {
            break;
        }
        hecho += k;
    }
    return hecho;
}

static uint64_t ny_uptime_us(void) { return (uint64_t)esp_timer_get_time(); }
static uint32_t ny_ccount(void) { return esp_cpu_get_cycle_count(); }
static size_t ny_sram_libre(void) { return heap_caps_get_free_size(MALLOC_CAP_INTERNAL); }
static size_t ny_psram_libre(void) { return heap_caps_get_free_size(MALLOC_CAP_SPIRAM); }

static void *ny_reservar(size_t bytes, size_t alineacion) {
    uint32_t pref = bytes >= NY_UMBRAL_PSRAM ? MALLOC_CAP_SPIRAM : (MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
    uint32_t alt = bytes >= NY_UMBRAL_PSRAM ? (MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT) : MALLOC_CAP_SPIRAM;
    if (alineacion < 4) alineacion = 4;
    void *p = heap_caps_aligned_alloc(alineacion, bytes, pref);
    if (p == NULL) p = heap_caps_aligned_alloc(alineacion, bytes, alt);
    return p;
}

static uint8_t *ny_arena_compartida(size_t *n) { return ny_tflm_liberar(n); }

static void ny_sha256(const uint8_t *p, size_t n, uint8_t out[32]) {
    mbedtls_sha256(p, n, out, 0);
}

/* Margen bajo el SP que no se pinta: lo usan las llamadas de esta misma función y las
 * interrupciones que se apilan sobre la tarea. */
#define NY_PILA_MARGEN 256
#define NY_PILA_PINTURA 0xA5

/* Límite inferior de la pila de la tarea actual. La pila crece hacia abajo. */
static uint8_t *ny_pila_inicio(void) { return (uint8_t *)pxTaskGetStackStart(NULL); }

static size_t ny_pila_marcar(void) {
    uint8_t *sp = (uint8_t *)esp_cpu_get_sp();
    uint8_t *ini = ny_pila_inicio();
    if (sp > ini + NY_PILA_MARGEN) {
        memset(ini, NY_PILA_PINTURA, (size_t)(sp - NY_PILA_MARGEN - ini));
    }
    return (size_t)sp;
}

static size_t ny_pila_pico(size_t sp_ref) {
    uint8_t *ini = ny_pila_inicio();
    uint8_t *ref = (uint8_t *)sp_ref;
    if (ref <= ini + NY_PILA_MARGEN) return 0;
    uint8_t *fin = ref - NY_PILA_MARGEN;
    /* La zona pintada es contigua desde el inicio: el primer byte distinto marca el pico. */
    uint8_t *q = ini;
    while (q < fin && *q == NY_PILA_PINTURA) q++;
    return (size_t)(ref - q);
}

static void ny_liberar(void *p) { heap_caps_free(p); }

static void ny_abortar(const uint8_t *msg, size_t n) {
    static const char kPre[] = "\r\nneuroyams-lab-fw-idf: ";
    ny_escribir((const uint8_t *)kPre, sizeof(kPre) - 1);
    ny_escribir(msg, n);
    ny_escribir((const uint8_t *)"\r\n", 2);
    usb_serial_jtag_wait_tx_done(ny_ticks(200));
    esp_system_abort("panic del núcleo Rust");
}

#ifndef NY_FW_VERSION
#define NY_FW_VERSION "0.0.0"
#endif
#ifndef NY_FW_GIT
#define NY_FW_GIT ""
#endif
#ifndef NY_TFLM_COMMIT
#define NY_TFLM_COMMIT "desconocido"
#endif
#ifndef NY_ESPNN_COMMIT
#define NY_ESPNN_COMMIT "desconocido"
#endif

void app_main(void) {
    usb_serial_jtag_driver_config_t cfg = {
        .tx_buffer_size = NY_USB_TX_BUF,
        .rx_buffer_size = NY_USB_RX_BUF,
    };
    ESP_ERROR_CHECK(usb_serial_jtag_driver_install(&cfg));

    /* Calcula el SHA-256 de los modelos embebidos y redirige stderr (mensajes de TFLM). */
    ny_tflm_iniciar();

    static char revision[16];
    unsigned rev = efuse_hal_chip_revision();
    snprintf(revision, sizeof(revision), "v%u.%u", rev / 100, rev % 100);
    uint32_t flash = 0;
    esp_flash_get_size(NULL, &flash);

    static NyPlataformaC p;
    p.leer = ny_leer;
    p.escribir = ny_escribir;
    p.uptime_us = ny_uptime_us;
    p.ccount = ny_ccount;
    p.sram_libre = ny_sram_libre;
    p.psram_libre = ny_psram_libre;
    p.reservar = ny_reservar;
    p.liberar = ny_liberar;
    p.abortar = ny_abortar;
    p.cpu_mhz = CONFIG_ESP_DEFAULT_CPU_FREQ_MHZ;
    p.flash_bytes = flash;
    p.psram_bytes = (uint32_t)esp_psram_get_size();
    p.version = NY_FW_VERSION;
    p.commit = NY_FW_GIT;
    p.revision = revision;
    p.idf = esp_get_idf_version();
    p.compilador = __VERSION__;
    p.tflm_commit = NY_TFLM_COMMIT;
    p.esp_nn_commit = NY_ESPNN_COMMIT;
    p.opciones = ny_tflm_opciones();
    p.tflm_num_modelos = ny_tflm_num_modelos;
    p.tflm_modelo = ny_tflm_modelo;
    p.tflm_preparar = ny_tflm_preparar;
    p.tflm_invocar = ny_tflm_invocar;
    p.tflm_salida = ny_tflm_salida;
    p.tflm_perfil_n = ny_tflm_perfil_n;
    p.tflm_perfil_op = ny_tflm_perfil_op;
    p.tflm_mensajes = ny_tflm_mensajes;
    p.arena_compartida = ny_arena_compartida;
    p.sha256 = ny_sha256;
    p.pila_marcar = ny_pila_marcar;
    p.pila_pico = ny_pila_pico;

    /* Única línea de texto; desde aquí todo aviso va como mensaje LOG del protocolo. */
    char listo[96];
    int n = snprintf(listo, sizeof(listo), "neuroyams-lab-fw-idf %s %s listo\r\n", NY_FW_VERSION, NY_FW_GIT);
    ny_escribir((const uint8_t *)listo, (size_t)n);

    ny_nucleo_ejecutar(&p); /* no vuelve */
}
