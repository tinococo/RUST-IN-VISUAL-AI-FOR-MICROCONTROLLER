// Modo detector por USB-Serial-JTAG para NEUROYAMS LAB.
// Protocolo (una línea ASCII por orden, respuestas JSON de una línea):
//   HOLA                                   -> {"tipo":"IDENTIDAD",...,"modelos":[...]}
//   RGB <indice> <ancho> <alto> <crc32> [modelo]
//                                          -> {"tipo":"LISTO","indice":i}; luego el host envía
//                                             ancho*alto*3 bytes RGB888 por filas
//                                          -> {"tipo":"RESULTADO",...,"personas":N,"cajas":[...]}
// Sin [modelo] se usa swift-yolo-person-192 (compatibilidad con la primera versión).
#include "detector_usb.h"
#include "bicubico_te.h"
#include "post_detector.h"
#include "sha256.h"
#include "driver/usb_serial_jtag.h"
#include "esp_crc.h"
#include "esp_heap_caps.h"
#include "esp_timer.h"
#include "tensorflow/lite/micro/micro_interpreter.h"
#include <cstdio>
#include <cstring>
#include <new>

#if NY_DETECTOR_RUST
extern "C" size_t ny_det_arena(unsigned, unsigned);
extern "C" int ny_det_run(unsigned, unsigned, const void*, void*, size_t, void*, void*, void*);
extern "C" unsigned ny_rust_swift_personas(const int8_t*, ny_caja*);
extern "C" unsigned ny_rust_te_personas(const float*, const float*, const float*, ny_caja*);
#endif

namespace {
constexpr unsigned lado = 192;                     // Swift-YOLO
constexpr unsigned te_ancho = 160, te_alto = 128;  // tinyengine-detection
constexpr unsigned max_ancho = 1920;
constexpr unsigned max_alto = 1080;
const char* const kSwift = "swift-yolo-person-192";
const char* const kTe = "tinyengine-detection";

void emitir(const char* texto) {
  size_t resto = strlen(texto);
  while (resto) {
    int n = usb_serial_jtag_write_bytes(texto, resto, pdMS_TO_TICKS(3000));
    if (n <= 0) return;
    texto += n;
    resto -= n;
  }
}

unsigned g_fila = 0;     // Última fila recibida (diagnóstico).
uint32_t g_crc = 0;      // CRC calculado (diagnóstico).
size_t g_faltan = 0;     // Bytes que faltaban en la lectura fallida.
int64_t g_fila_max_us = 0;  // Máximo tiempo de proceso de una fila durante la recepción.

bool leer(uint8_t* destino, size_t n) {
  while (n) {
    int k = usb_serial_jtag_read_bytes(destino, n, pdMS_TO_TICKS(5000));
    if (k <= 0) { g_faltan = n; return false; }
    destino += k;
    n -= k;
  }
  return true;
}

// Swift-YOLO: vecino más cercano a 192x192 (como sscma_vecino) y u8-128, fila a fila.
bool recibir_swift(unsigned ancho, unsigned alto, uint32_t esperado,
                   int8_t* tensor, uint8_t* fila, int64_t& pre_us) {
  unsigned dy = 0;
  const unsigned paso_y = (alto << 16) / lado;
  const unsigned paso_x = (ancho << 16) / lado;
  uint32_t crc = 0;
  for (unsigned y = 0; y < alto; ++y) {
    g_fila = y;
    if (!leer(fila, ancho * 3)) return false;
    crc = g_crc = esp_crc32_le(crc, fila, ancho * 3);
    int64_t inicio = esp_timer_get_time();
    while (dy < lado && (dy * paso_y >> 16) == y) {
      for (unsigned dx = 0; dx < lado; ++dx) {
        const uint8_t* rgb = fila + 3 * (dx * paso_x >> 16);
        for (unsigned c = 0; c < 3; ++c) *tensor++ = static_cast<int>(rgb[c]) - 128;
      }
      ++dy;
    }
    pre_us += esp_timer_get_time() - inicio;
  }
  return dy == lado && crc == esperado;
}

// tinyengine: Image.resize((160,128)) bicúbico de Pillow en dos pasadas (horizontal por
// fila al llegar, vertical al final) y (x/255)*2-1 en float32 (eval_det.py:60-62).
bool recibir_te(unsigned ancho, unsigned alto, uint32_t esperado, float* tensor, uint8_t* fila,
                uint8_t* intermedio, FiltroCubico* fx, FiltroCubico* fy, int64_t& pre_us) {
  int64_t inicio = esp_timer_get_time();
  const bool filtros = preparar_filtros(fx, ancho, te_ancho) && preparar_filtros(fy, alto, te_alto);
  pre_us += esp_timer_get_time() - inicio;
  uint32_t crc = 0;
  for (unsigned y = 0; y < alto; ++y) {
    g_fila = y;
    if (!leer(fila, ancho * 3)) return false;  // Se consume el cuadro aunque falle el filtro.
    crc = g_crc = esp_crc32_le(crc, fila, ancho * 3);
    if (!filtros) continue;
    inicio = esp_timer_get_time();
    uint8_t* destino = intermedio + y * te_ancho * 3;
    for (unsigned x = 0; x < te_ancho; ++x)
      for (unsigned c = 0; c < 3; ++c) destino[3 * x + c] = evaluar_filtro(fx[x], fila + c, 3);
    const int64_t dt = esp_timer_get_time() - inicio;
    pre_us += dt;
    if (dt > g_fila_max_us) g_fila_max_us = dt;
  }
  if (!filtros || crc != esperado) return false;
  inicio = esp_timer_get_time();
  for (unsigned y = 0; y < te_alto; ++y)
    for (unsigned x = 0; x < te_ancho; ++x)
      for (unsigned c = 0; c < 3; ++c) {
        uint8_t v = evaluar_filtro(fy[y], intermedio + 3 * x + c, te_ancho * 3);
        *tensor++ = static_cast<float>((static_cast<double>(v) / 255) * 2 - 1);
      }
  pre_us += esp_timer_get_time() - inicio;
  return true;
}

// Índice de la salida de tinyengine con forma [1,h,w,18] en float32, o -1.
int salida_te(tflite::MicroInterpreter& it, int h, int w) {
  for (size_t i = 0; i < it.outputs_size(); ++i) {
    TfLiteTensor* t = it.output(i);
    if (t->type == kTfLiteFloat32 && t->dims->size == 4 && t->dims->data[1] == h &&
        t->dims->data[2] == w && t->dims->data[3] == 18)
      return int(i);
  }
  return -1;
}

uint8_t* alinear(uint8_t* p) {
  return reinterpret_cast<uint8_t*>((reinterpret_cast<uintptr_t>(p) + 15) & ~uintptr_t(15));
}
}  // namespace

void ny_detector_usb(const ny_modelos_detector& m, const tflite::MicroOpResolver& resolver,
                     uint8_t* arena, size_t capacidad) {
  // El ISR del driver descarta lo recibido si el búfer circular está lleno
  // (usb_serial_jtag.c:150), así que se reserva un búfer amplio para absorber el
  // tiempo del filtro bicúbico por fila de tinyengine.
  usb_serial_jtag_driver_config_t cfg = {.tx_buffer_size = 4096, .rx_buffer_size = 131072};
  if (usb_serial_jtag_driver_install(&cfg) != ESP_OK) {
    cfg.rx_buffer_size = 16384;
    ESP_ERROR_CHECK(usb_serial_jtag_driver_install(&cfg));
  }

  // Una mitad de la arena por modelo: Swift usa ~456 KB y tinyengine ~381 KB.
  const size_t mitad = (capacidad / 2) & ~size_t(15);
  alignas(tflite::MicroInterpreter) static uint8_t mem_sw[sizeof(tflite::MicroInterpreter)];
  alignas(tflite::MicroInterpreter) static uint8_t mem_te[sizeof(tflite::MicroInterpreter)];
  tflite::MicroInterpreter* sw = nullptr;
  tflite::MicroInterpreter* te = nullptr;
  int i32 = -1, i16 = -1, i8 = -1;
  if (m.swift) {
    sw = new (mem_sw) tflite::MicroInterpreter(tflite::GetModel(m.swift), resolver, arena, mitad);
    TfLiteTensor *e, *s;
    if (sw->AllocateTensors() != kTfLiteOk || sw->inputs_size() != 1 || sw->outputs_size() != 1 ||
        (e = sw->input(0))->type != kTfLiteInt8 || e->bytes != lado * lado * 3 ||
        (s = sw->output(0))->type != kTfLiteInt8 || s->bytes != NY_SWIFT_FILAS * 6)
      sw = nullptr;
  }
  if (m.te) {
    uint8_t* base = alinear(arena + mitad);
    te = new (mem_te) tflite::MicroInterpreter(tflite::GetModel(m.te), resolver, base,
                                               capacidad - size_t(base - arena));
    TfLiteTensor* e;
    if (te->AllocateTensors() != kTfLiteOk || te->inputs_size() != 1 || te->outputs_size() != 3 ||
        (e = te->input(0))->type != kTfLiteFloat32 || e->bytes != te_ancho * te_alto * 3 * 4 ||
        (i32 = salida_te(*te, 4, 5)) < 0 || (i16 = salida_te(*te, 8, 10)) < 0 ||
        (i8 = salida_te(*te, 16, 20)) < 0)
      te = nullptr;
  }

  auto* cajas = static_cast<ny_caja*>(heap_caps_malloc(sizeof(ny_caja) * NY_SWIFT_FILAS, MALLOC_CAP_SPIRAM));
  auto* fila = static_cast<uint8_t*>(heap_caps_malloc(3 * max_ancho, MALLOC_CAP_8BIT));
  auto* intermedio = static_cast<uint8_t*>(heap_caps_malloc(max_alto * te_ancho * 3, MALLOC_CAP_SPIRAM));
  auto* fx = static_cast<FiltroCubico*>(heap_caps_malloc(sizeof(FiltroCubico) * te_ancho, MALLOC_CAP_8BIT));
  auto* fy = static_cast<FiltroCubico*>(heap_caps_malloc(sizeof(FiltroCubico) * te_alto, MALLOC_CAP_8BIT));
  if (!cajas || !fila || !intermedio || !fx || !fy) { sw = nullptr; te = nullptr; }

  char huella_sw[65] = "", huella_te[65] = "";
  if (sw) ny_sha256(m.swift, m.swift_bytes, huella_sw);
  if (te) ny_sha256(m.te, m.te_bytes, huella_te);
  const char* motores = "\"tflm-esp-nn\"";
#if NY_DETECTOR_RUST
  size_t capacidad_rust = 0;
  for (unsigned modelo = 0; modelo < 2; ++modelo)
    for (unsigned variante = 0; variante < 2; ++variante) {
      size_t bytes = ny_det_arena(modelo, variante);
      if (bytes > capacidad_rust) capacidad_rust = bytes;
    }
  void* trabajo_rust = heap_caps_aligned_alloc(16, capacidad_rust, MALLOC_CAP_SPIRAM);
  if (trabajo_rust) motores = "\"tflm-esp-nn\",\"rust-equivalente\",\"rust-optimizado\"";
#endif
  static char respuesta[1024];
  for (;;) {
    char cmd[160] = {};
    unsigned pos = 0;
    bool invalido = false;
    for (;;) {
      uint8_t c;
      if (!leer(&c, 1)) { pos = 0; invalido = false; continue; }
      if (c == '\n') break;
      if (c == '\r') continue;
      if (pos + 1 < sizeof(cmd)) cmd[pos++] = char(c); else invalido = true;
    }
    if (invalido) { emitir("{\"tipo\":\"ERROR\",\"mensaje\":\"orden demasiado larga\"}\n"); continue; }
    if (!strcmp(cmd, "HOLA")) {
      snprintf(respuesta, sizeof(respuesta),
               "{\"tipo\":\"IDENTIDAD\",\"firmware\":\"neuroyams-detector\",\"origen\":\"esp32s3\","
               "\"simulado\":false,\"modelos\":[%s%s%s%s%s%s%s],\"motores\":[%s],"
               "\"modelo_sha256\":{\"%s\":\"%s\",\"%s\":\"%s\"},\"commit\":\"%s\"}\n",
               sw ? "\"" : "", sw ? kSwift : "", sw ? "\"" : "", sw && te ? "," : "",
               te ? "\"" : "", te ? kTe : "", te ? "\"" : "",
               motores, kSwift, huella_sw, kTe, huella_te, NY_FW_GIT);
               "\"simulado\":false,\"modelos\":[%s%s%s%s%s%s%s],\"motores\":[\"tflm-esp-nn\"],"
               "\"modelo_sha256\":{\"%s\":\"%s\",\"%s\":\"%s\"},\"commit\":\"%s\"}\n",
               sw ? "\"" : "", sw ? kSwift : "", sw ? "\"" : "", sw && te ? "," : "",
               te ? "\"" : "", te ? kTe : "", te ? "\"" : "",
               kSwift, huella_sw, kTe, huella_te, NY_FW_GIT);
      emitir(respuesta);
      continue;
    }
    unsigned indice, ancho, alto, crc;
    char nombre[48] = "";
    char motor[24] = "tflm-esp-nn", extra;
    int campos = sscanf(cmd, "RGB %u %u %u %u %47s %23s %c", &indice, &ancho, &alto, &crc, nombre, motor, &extra);
    if ((campos < 4 || campos > 6) || !ancho || !alto || ancho > max_ancho || alto > max_alto) {
      emitir("{\"tipo\":\"ERROR\",\"mensaje\":\"cabecera RGB invalida\"}\n");
      continue;
    }
    const bool es_te = campos >= 5 && !strcmp(nombre, kTe);
    const bool es_sw = campos == 4 || !strcmp(nombre, kSwift);
    tflite::MicroInterpreter* it = es_te ? te : es_sw ? sw : nullptr;
    const bool usa_rust = strcmp(motor, "tflm-esp-nn") != 0;
    if (usa_rust
#if NY_DETECTOR_RUST
        && (!trabajo_rust || (strcmp(motor, "rust-equivalente") && strcmp(motor, "rust-optimizado")))
#endif
    ) {
      emitir("{\"tipo\":\"ERROR\",\"mensaje\":\"motor no disponible\"}\n");
      continue;
    }
    int campos = sscanf(cmd, "RGB %u %u %u %u %47s", &indice, &ancho, &alto, &crc, nombre);
    if ((campos != 4 && campos != 5) || !ancho || !alto || ancho > max_ancho || alto > max_alto) {
      emitir("{\"tipo\":\"ERROR\",\"mensaje\":\"cabecera RGB invalida\"}\n");
      continue;
    }
    const bool es_te = campos == 5 && !strcmp(nombre, kTe);
    const bool es_sw = campos == 4 || !strcmp(nombre, kSwift);
    tflite::MicroInterpreter* it = es_te ? te : es_sw ? sw : nullptr;
    if (!it) {
      emitir("{\"tipo\":\"ERROR\",\"mensaje\":\"modelo no disponible\"}\n");
      continue;
    }
    snprintf(respuesta, sizeof(respuesta), "{\"tipo\":\"LISTO\",\"indice\":%u}\n", indice);
    emitir(respuesta);
    int64_t pre = 0;
    g_fila_max_us = 0;
    TfLiteTensor* entrada = it->input(0);
    bool ok = es_te ? recibir_te(ancho, alto, crc, entrada->data.f, fila, intermedio, fx, fy, pre)
                    : recibir_swift(ancho, alto, crc, entrada->data.int8, fila, pre);
    if (!ok) {
      snprintf(respuesta, sizeof(respuesta),
               "{\"tipo\":\"ERROR\",\"mensaje\":\"RGB incompleto o CRC distinto: fila %u, faltan %u B, crc %u, esperado %u, fila_max_us %lld, rx %u\"}\n",
               g_fila, unsigned(g_faltan), unsigned(g_crc), crc, g_fila_max_us, unsigned(cfg.rx_buffer_size));
      g_faltan = 0;
      emitir(respuesta);
      continue;
    }
    unsigned crc_tensor = esp_crc32_le(0, reinterpret_cast<uint8_t*>(entrada->data.raw), entrada->bytes);
    int64_t t = esp_timer_get_time();
    TfLiteStatus estado;
    size_t arena_motor = it->arena_used_bytes();
#if NY_DETECTOR_RUST
    if (usa_rust) {
      unsigned variante = !strcmp(motor, "rust-optimizado");
      arena_motor = ny_det_arena(es_te, variante);
      void* salida0 = it->output(0)->data.raw;
      void* salida1 = es_te ? it->output(1)->data.raw : nullptr;
      void* salida2 = es_te ? it->output(2)->data.raw : nullptr;
      t = esp_timer_get_time();
      estado = ny_det_run(es_te, variante, entrada->data.raw, trabajo_rust, arena_motor,
                          salida0, salida1, salida2) == 0 ? kTfLiteOk : kTfLiteError;
    } else
#endif
    {
      t = esp_timer_get_time();
      estado = it->Invoke();
    }
    TfLiteStatus estado = it->Invoke();
    int64_t infer = esp_timer_get_time() - t;
    if (estado != kTfLiteOk) { emitir("{\"tipo\":\"ERROR\",\"mensaje\":\"Invoke fallo\"}\n"); continue; }
    t = esp_timer_get_time();
    unsigned n;
    double ex, ey;  // Escala de las cajas a píxeles de la imagen original.
    if (es_te) {
      auto post_te = ny_te_personas;
#if NY_DETECTOR_RUST
      if (usa_rust) post_te = ny_rust_te_personas;
#endif
      n = post_te(it->output(i32)->data.f, it->output(i16)->data.f, it->output(i8)->data.f, cajas);
      ex = double(ancho) / te_ancho;
      ey = double(alto) / te_alto;
    } else {
      auto post_sw = ny_swift_personas;
#if NY_DETECTOR_RUST
      if (usa_rust) post_sw = ny_rust_swift_personas;
#endif
      n = post_sw(it->output(0)->data.int8, cajas);
      n = ny_te_personas(it->output(i32)->data.f, it->output(i16)->data.f, it->output(i8)->data.f, cajas);
      ex = double(ancho) / te_ancho;
      ey = double(alto) / te_alto;
    } else {
      n = ny_swift_personas(it->output(0)->data.int8, cajas);
      ex = ancho;
      ey = alto;
    }
    int64_t post = esp_timer_get_time() - t;
    // SHA-256 de cada salida, en el orden de los tensores de salida del modelo.
    char sha[3][65] = {};
    const size_t nsal = it->outputs_size();
    for (size_t k = 0; k < nsal && k < 3; ++k)
      ny_sha256(reinterpret_cast<const uint8_t*>(it->output(k)->data.raw), it->output(k)->bytes, sha[k]);
    char lista[3 * 68] = "";
    for (size_t k = 0; k < nsal && k < 3; ++k) {
      strcat(lista, k ? ",\"" : "\"");
      strcat(lista, sha[k]);
      strcat(lista, "\"");
    }
    snprintf(respuesta, sizeof(respuesta),
             "{\"tipo\":\"RESULTADO\",\"indice\":%u,\"modelo\":\"%s\",\"motor\":\"%s\","
             "\"personas\":%u,\"preprocesado_us\":%lld,\"inferencia_us\":%lld,\"postproceso_us\":%lld,"
             "\"arena_bytes\":%u,\"psram_libre\":%u,\"crc32_entrada_modelo\":%u,\"fila_max_us\":%lld,\"rx_bytes\":%u,"
             "\"salidas_sha256\":[%s],\"cajas\":[",
             indice, es_te ? kTe : kSwift, motor, n, pre, infer, post, unsigned(arena_motor),
             "{\"tipo\":\"RESULTADO\",\"indice\":%u,\"modelo\":\"%s\",\"motor\":\"tflm-esp-nn\","
             "\"personas\":%u,\"preprocesado_us\":%lld,\"inferencia_us\":%lld,\"postproceso_us\":%lld,"
             "\"arena_bytes\":%u,\"psram_libre\":%u,\"crc32_entrada_modelo\":%u,\"fila_max_us\":%lld,\"rx_bytes\":%u,"
             "\"salidas_sha256\":[%s],\"cajas\":[",
             indice, es_te ? kTe : kSwift, n, pre, infer, post, unsigned(it->arena_used_bytes()),
             unsigned(heap_caps_get_free_size(MALLOC_CAP_SPIRAM)), crc_tensor, g_fila_max_us,
             unsigned(cfg.rx_buffer_size), lista);
    emitir(respuesta);
    for (unsigned i = 0; i < n; ++i) {
      const ny_caja& c = cajas[i];
      if (es_te)
        snprintf(respuesta, sizeof(respuesta), "%s[%.9g,%.9g,%.9g,%.9g,%.9g]", i ? "," : "",
                 c.a * ex, c.b * ey, c.c * ex, c.d * ey, c.score);
      else
        snprintf(respuesta, sizeof(respuesta), "%s[%.9g,%.9g,%.9g,%.9g,%.9g]", i ? "," : "",
                 (c.a - c.c * 0.5) * ex, (c.b - c.d * 0.5) * ey, (c.a + c.c * 0.5) * ex,
                 (c.b + c.d * 0.5) * ey, c.score);
      emitir(respuesta);
    }
    emitir("]}\n");
  }
}
