/* Interfaz C entre el núcleo Rust (nucleo-ffi, biblioteca estática) y ESP-IDF + TFLM.
 *
 * El núcleo Rust no llama a ningún símbolo C por nombre: recibe esta tabla de punteros en
 * ny_nucleo_ejecutar(). Así la interfaz queda aislada en un solo sitio y el enlace no tiene
 * dependencias circulares. La disposición de cada estructura se replica con #[repr(C)] en
 * nucleo-ffi/src/lib.rs; cualquier cambio debe hacerse en los dos archivos a la vez. */
#pragma once

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* Tipos de tensor (independientes de los enumerados de TFLite). */
enum {
    NY_TIPO_UINT8 = 0,
    NY_TIPO_INT8 = 1,
    NY_TIPO_INT16 = 2,
    NY_TIPO_INT32 = 3,
    NY_TIPO_FLOAT32 = 4,
    NY_TIPO_OTRO = -1,
};

#define NY_MAX_DIMS 6

typedef struct {
    int32_t tipo;                /* NY_TIPO_* */
    int32_t ndims;
    int32_t dims[NY_MAX_DIMS];
    float escala;                /* cuantización por tensor; 0 si no hay */
    int32_t punto_cero;
    int32_t cuantizado;          /* 1 si hay una escala por tensor */
    uint32_t bytes;
} NyTensorC;

typedef struct {
    const char *nombre;          /* cadena estática */
    uint32_t bytes;
    uint8_t sha256[32];          /* calculado en el dispositivo al arrancar */
} NyModeloC;

typedef struct {
    NyTensorC entrada;
    NyTensorC salida;
    uint32_t operadores;
    uint32_t arena_usada;        /* arena_used_bytes() tras AllocateTensors */
    uint32_t arena_total;
    int32_t perfil;              /* 1 si se miden los ciclos por operador */
} NyPreparadoC;

/* Códigos de retorno de las funciones TFLM. */
enum {
    NY_OK = 0,
    NY_E_MODELO = 1,             /* índice de modelo fuera de rango */
    NY_E_ESQUEMA = 2,            /* versión de esquema del flatbuffer no admitida */
    NY_E_ASIGNAR = 3,            /* AllocateTensors falló */
    NY_E_TENSORES = 4,           /* el modelo no tiene exactamente una entrada y una salida */
    NY_E_NO_PREPARADO = 5,
    NY_E_TAMANO = 6,             /* la entrada no mide input(0)->bytes */
    NY_E_INVOKE = 7,
};

typedef struct {
    /* Enlace USB-Serial-JTAG. leer espera como mucho timeout_ms. */
    size_t (*leer)(uint8_t *buf, size_t n, uint32_t timeout_ms);
    size_t (*escribir)(const uint8_t *buf, size_t n);
    /* Relojes y memoria. */
    uint64_t (*uptime_us)(void);
    uint32_t (*ccount)(void);
    size_t (*sram_libre)(void);
    size_t (*psram_libre)(void);
    void *(*reservar)(size_t bytes, size_t alineacion);
    void (*liberar)(void *p);
    void (*abortar)(const uint8_t *msg, size_t n);
    /* Datos fijos (cadenas estáticas terminadas en NUL). */
    uint32_t cpu_mhz;
    uint32_t flash_bytes;
    uint32_t psram_bytes;
    const char *version;
    const char *commit;
    const char *revision;
    const char *idf;
    const char *compilador;
    const char *tflm_commit;
    const char *esp_nn_commit;
    const char *opciones;        /* configuración de compilación relevante (ESP-NN, -O) */
    /* TFLM + ESP-NN (ny_tflm.cc). */
    int32_t (*tflm_num_modelos)(void);
    int32_t (*tflm_modelo)(int32_t i, NyModeloC *out);
    int32_t (*tflm_preparar)(int32_t i, int32_t perfilar, NyPreparadoC *out);
    int32_t (*tflm_invocar)(const uint8_t *entrada, size_t n, uint32_t *ciclos_invoke);
    const uint8_t *(*tflm_salida)(size_t *n);
    int32_t (*tflm_perfil_n)(void);
    int32_t (*tflm_perfil_op)(int32_t k, const char **op, uint32_t *ciclos);
    size_t (*tflm_mensajes)(uint8_t *buf, size_t n);
    /* Añadidos para los motores Rust (Fase II, diseño §7.3). Cualquiera puede ser NULL
     * ("no disponible"). Van al final para conservar la disposición anterior. */
    /* Libera el intérprete de TFLM y devuelve g_arena y su tamaño NY_ARENA_BYTES. */
    uint8_t *(*arena_compartida)(size_t *n);
    void (*sha256)(const uint8_t *p, size_t n, uint8_t out[32]);
    /* Pinta con 0xA5 la pila libre de la tarea por debajo del SP; devuelve el SP. */
    size_t (*pila_marcar)(void);
    /* Bytes de pila usados por debajo de sp_ref desde el marcado. */
    size_t (*pila_pico)(size_t sp_ref);
} NyPlataformaC;

/* Exportada por el núcleo Rust: bucle principal, no vuelve. */
void ny_nucleo_ejecutar(const NyPlataformaC *p);

/* ny_tflm.cc */
void ny_tflm_iniciar(void);
int32_t ny_tflm_num_modelos(void);
int32_t ny_tflm_modelo(int32_t i, NyModeloC *out);
int32_t ny_tflm_preparar(int32_t i, int32_t perfilar, NyPreparadoC *out);
int32_t ny_tflm_invocar(const uint8_t *entrada, size_t n, uint32_t *ciclos_invoke);
const uint8_t *ny_tflm_salida(size_t *n);
int32_t ny_tflm_perfil_n(void);
int32_t ny_tflm_perfil_op(int32_t k, const char **op, uint32_t *ciclos);
size_t ny_tflm_mensajes(uint8_t *buf, size_t n);
uint8_t *ny_tflm_liberar(size_t *n);
uint32_t ny_tflm_arena_total(void);
const char *ny_tflm_opciones(void);

#ifdef __cplusplus
}
#endif
