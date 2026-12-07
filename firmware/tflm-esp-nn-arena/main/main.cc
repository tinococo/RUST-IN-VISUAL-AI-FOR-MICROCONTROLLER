// Medición de la arena de TFLite Micro con ESP-NN en el ESP32-S3 (NEUROYAMS, Issue #15).
//
// Cada ciclo tiene dos partes. Primero, para los tres modelos, solo asignación
// (no ejecuta kernels de ESP-NN, así que también es válida en QEMU aunque el
// emulador no implemente alguna instrucción PIE); después, las inferencias.
// Para cada modelo (mcunet-in0, micronets-vww2-oficial, person-detect-tflm):
//  A. MicroInterpreter normal: arena_used_bytes() justo después de
//     AllocateTensors() (predicción refutable del PR #64) y tiempos de Invoke().
//  P. MicroInterpreter con un perfilador de ciclos por operador.
//  R. RecordingMicroInterpreter: desglose head/cola y por tipo de asignación.
//  M. Búsqueda binaria (paso 16 B) de la arena mínima con la que
//     AllocateTensors() termina bien, e Invoke() con esa arena.
// Cada salida int8 se compara byte a byte con la referencia de TFLite en host.
//
// F1/F2 (protocolo del PR #71): si se compila con NY_F1=1, recorre además los
// 32 casos de referencia de cada modelo (lotes embebidos con .incbin) con la
// arena normal y con la mínima, NY_F1_REPS Invoke() por caso, con las mismas
// CargarEntrada() y Comparar(). NY_INVOCACIONES (tiempos y perfil por operador)
// es configurable desde CMake.
//
// Parámetros de build (Fase I de 1chan, Issue #18): la lista de modelos llega en
// ny_modelos.inc, generado por main/CMakeLists.txt (NY_MODELOS); NY_ARENA_BYTES
// fija el tamaño de la arena y NY_ARENA_PSRAM=1 la reserva en la PSRAM en lugar
// de en RAM interna. Por defecto, los tres modelos y la arena estática del PR #68.
//
// Formato de registro: una línea por evento, "NY,1,<TIPO>,clave=valor,...".
// Versión 1; está documentado en docs/model-analysis/mcu-arena-tflm-esp32s3.md.
// El bloque completo se repite en cada ciclo para que no se pierda si el USB
// se reenumera durante el arranque.

#include <inttypes.h>
#include <stdio.h>
#include <string.h>

#include <algorithm>

#include "esp_chip_info.h"
#include "esp_cpu.h"
#include "esp_flash.h"
#include "esp_heap_caps.h"
#include "esp_idf_version.h"
#include "esp_mac.h"
#include "esp_system.h"
#include "driver/temperature_sensor.h"
#include "esp_memory_utils.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "sdkconfig.h"
#if CONFIG_SPIRAM
#include "esp_psram.h"
#ifndef NY_ARENA_PSRAM
#define NY_ARENA_PSRAM 0
#endif
#ifndef NY_ESPNN_DOBLE_NUCLEO
#define NY_ESPNN_DOBLE_NUCLEO 0
#endif
// Reserva previa del scratch del worker (bytes; 0 = crece bajo demanda, como en el PR #73)
// y su ubicación (1 = PSRAM, forzada con un lastre temporal en la RAM interna apta para SIMD).
#ifndef NY_ESPNN_SCRATCH_PRE
#define NY_ESPNN_SCRATCH_PRE 0
#endif
#ifndef NY_ESPNN_SCRATCH_PSRAM
#define NY_ESPNN_SCRATCH_PSRAM 0
#endif
#if NY_ESPNN_DOBLE_NUCLEO
#include "esp_nn_multicore.h"
#endif
#endif

#include "sha256.h"
#include "tensorflow/lite/micro/arena_allocator/recording_single_arena_buffer_allocator.h"
#include "tensorflow/lite/micro/arena_allocator/single_arena_buffer_allocator.h"
#include "tensorflow/lite/micro/memory_planner/greedy_memory_planner.h"
#include "tensorflow/lite/micro/micro_allocator.h"
#include "tensorflow/lite/micro/micro_interpreter.h"
#include "tensorflow/lite/micro/micro_mutable_op_resolver.h"
#include "tensorflow/lite/micro/micro_profiler_interface.h"
#include "tensorflow/lite/micro/recording_micro_allocator.h"
#include "tensorflow/lite/micro/recording_micro_interpreter.h"
#include "tensorflow/lite/micro/schema/schema_generated.h"

#define NY_VERSION_FORMATO 1
#ifndef NY_INVOCACIONES
#define NY_INVOCACIONES 5
#endif
#define NY_PAUSA_ARRANQUE_MS 3000
#ifndef NY_PAUSA_CICLO_MS
#define NY_PAUSA_CICLO_MS 10000
#endif
#ifndef NY_F1
#define NY_F1 0
#endif
#ifndef NY_F1_REPS
#define NY_F1_REPS 3
#endif
// F1 se ejecuta en los primeros NY_F1_CICLOS ciclos de cada arranque.
#ifndef NY_F1_CICLOS
#define NY_F1_CICLOS 1
#endif
#ifndef NY_VARIANTE
#define NY_VARIANTE "desconocida"
#endif
#if defined(CONFIG_ESPTOOLPY_FLASHFREQ_120M)
#define NY_FLASH_MHZ 120
#elif defined(CONFIG_ESPTOOLPY_FLASHFREQ_80M)
#define NY_FLASH_MHZ 80
#elif defined(CONFIG_ESPTOOLPY_FLASHFREQ_40M)
#define NY_FLASH_MHZ 40
#else
#define NY_FLASH_MHZ 0
#endif

#if defined(CONFIG_COMPILER_OPTIMIZATION_PERF)
#define NY_OPT "perf(-O2)"
#elif defined(CONFIG_COMPILER_OPTIMIZATION_SIZE)
#define NY_OPT "size(-Os)"
#elif defined(CONFIG_COMPILER_OPTIMIZATION_DEBUG)
#define NY_OPT "debug(-Og)"
#elif defined(CONFIG_COMPILER_OPTIMIZATION_NONE)
#define NY_OPT "none(-O0)"
#else
#define NY_OPT "desconocida"
#endif

#ifndef CONFIG_ESP_TFLITE_MICRO_USE_ESP_NN
#define CONFIG_ESP_TFLITE_MICRO_USE_ESP_NN 0
#endif
#ifndef CONFIG_NN_OPTIMIZATIONS
#define CONFIG_NN_OPTIMIZATIONS -1
#endif
#ifndef CONFIG_ESP32S3_DATA_CACHE_SIZE
#define CONFIG_ESP32S3_DATA_CACHE_SIZE 0
#endif
#ifndef CONFIG_ESP32S3_INSTRUCTION_CACHE_SIZE
#define CONFIG_ESP32S3_INSTRUCTION_CACHE_SIZE 0
#endif
#ifndef NY_ARENA_PSRAM
#define NY_ARENA_PSRAM 0
#endif
#ifndef NY_MAX_OPS
#define NY_MAX_OPS 128
#endif

#include <stdint.h>
extern "C" {
#include "ny_modelos.inc"
}

namespace {

struct Modelo {
  const char* nombre;
  const uint8_t* modelo;
  const uint8_t* modelo_fin;
  const uint8_t* entrada;
  const uint8_t* entrada_fin;
  const uint8_t* salida;
  const uint8_t* salida_fin;
  // Lote de F1 (nullptr si el modelo no tiene lote): entradas y salidas
  // concatenadas en el orden de casos.csv y tabla "orden,caso,sha256_entrada,sha256_salida".
  const uint8_t* lote_ent = nullptr;
  const uint8_t* lote_ent_fin = nullptr;
  const uint8_t* lote_sal = nullptr;
  const uint8_t* lote_sal_fin = nullptr;
  const uint8_t* casos = nullptr;
  const uint8_t* casos_fin = nullptr;
};

// Tabla generada a partir de la lista de modelos (main/CMakeLists.txt).
const Modelo kModelos[] = {NY_TABLA_MODELOS};

// Sensor de temperatura interno (control de F2, no variable).
temperature_sensor_handle_t g_tsens = nullptr;
float Temperatura() {
  float t = -273.0f;
  if (g_tsens == nullptr) {
    temperature_sensor_config_t cfg = TEMPERATURE_SENSOR_CONFIG_DEFAULT(10, 50);
    if (temperature_sensor_install(&cfg, &g_tsens) != ESP_OK ||
        temperature_sensor_enable(g_tsens) != ESP_OK) {
      g_tsens = nullptr;
      return t;
    }
  }
  if (temperature_sensor_get_celsius(g_tsens, &t) != ESP_OK) t = -273.0f;
  return t;
}

// Arena alineada a 16 B (MicroArenaBufferAlignment()). Por defecto es estática, en RAM
// interna. Con NY_ARENA_PSRAM=1 se reserva en PSRAM en app_main() con
// heap_caps_aligned_alloc(16, NY_ARENA_BYTES, MALLOC_CAP_SPIRAM). Mismo diseño que el
// PR #73 de 3chan (commit 54db4d7), para que la integración sea trivial.
// interna. Con NY_ARENA_PSRAM=1 (F2, H2e) se reserva en PSRAM en app_main() con
// heap_caps_aligned_alloc(16, NY_ARENA_BYTES, MALLOC_CAP_SPIRAM).
constexpr size_t kArenaBytes = NY_ARENA_BYTES;
#if NY_ARENA_PSRAM
uint8_t* g_arena = nullptr;
#else
alignas(16) uint8_t g_arena_estatica[NY_ARENA_BYTES];
uint8_t* g_arena = g_arena_estatica;
#endif

// Salida copiada de la última inferencia (la mayor es la de mcunet-in0: 1000 B).
// Salida máxima comparable (NY_SALIDA_MAX_B; 4096 por defecto, 8192 para Nano-U, de 4800 B).
#ifndef NY_SALIDA_MAX_B
#define NY_SALIDA_MAX_B 4096
#endif
uint8_t g_salida[NY_SALIDA_MAX_B];

using Resolver = tflite::MicroMutableOpResolver<15>;
using Resolver = tflite::MicroMutableOpResolver<14>;

// Perfilador de ciclos por operador (MicroProfilerInterface). Solo registra si
// `activo`; los eventos llegan desde micro_interpreter_graph.cc (ScopedMicroProfiler).
class PerfilCiclos : public tflite::MicroProfilerInterface {
 public:
  static constexpr int kMax = 256;
  bool activo = false;
  int n = 0;
  const char* tag[kMax];
  uint32_t ini[kMax];
  uint32_t fin[kMax];

  uint32_t BeginEvent(const char* t) override {
    if (!activo || n >= kMax) return kMax;
    tag[n] = t;
    ini[n] = esp_cpu_get_cycle_count();
    return static_cast<uint32_t>(n++);
  }
  void EndEvent(uint32_t h) override {
    if (h < static_cast<uint32_t>(kMax)) fin[h] = esp_cpu_get_cycle_count();
  }
};

PerfilCiclos g_perfil;

// Ciclos por operador de cada invocación de la fase P: [invocación][operador].
// Se reserva una vez en el heap interno: como estático desborda dram0_0_seg
// con NY_INVOCACIONES=11 (2488 B).
constexpr int kMaxOps = NY_MAX_OPS;
uint32_t (*g_op_ciclos)[kMaxOps] = nullptr;

void Registrar(Resolver& r) {
  r.AddAdd();
  r.AddAveragePool2D();
  r.AddConv2D();
  r.AddDepthwiseConv2D();
  r.AddPad();
  r.AddReshape();
  r.AddSoftmax();
  r.AddFullyConnected();
  r.AddQuantize();
  r.AddDequantize();
  r.AddMean();
  r.AddMaxPool2D();
  // Fase I de 1chan: tinyengine-mcunetv2-large usa MUL y TRANSPOSE.
  r.AddMul();
  r.AddTranspose();
  r.AddResizeNearestNeighbor();  // Nano-U (3chan); no cambia nada en los demás modelos
}

const char* NombreAsignacion(int i) {
  switch (static_cast<tflite::RecordedAllocationType>(i)) {
    case tflite::RecordedAllocationType::kTfLiteEvalTensorData: return "TfLiteEvalTensorData";
    case tflite::RecordedAllocationType::kPersistentTfLiteTensorData: return "PersistentTfLiteTensorData";
    case tflite::RecordedAllocationType::kPersistentTfLiteTensorQuantizationData:
      return "PersistentTfLiteTensorQuantizationData";
    case tflite::RecordedAllocationType::kPersistentBufferData: return "PersistentBufferData";
    case tflite::RecordedAllocationType::kTfLiteTensorVariableBufferData:
      return "TfLiteTensorVariableBufferData";
    case tflite::RecordedAllocationType::kNodeAndRegistrationArray: return "NodeAndRegistrationArray";
    case tflite::RecordedAllocationType::kOpData: return "OpData";
    default: return "?";
  }
}

void Error(int ciclo, const char* modelo, const char* etapa, const char* detalle) {
  printf("NY,%d,ERROR,ciclo=%d,modelo=%s,etapa=%s,detalle=%s\n", NY_VERSION_FORMATO, ciclo, modelo,
         etapa, detalle);
}

// 1 si el worker de doble núcleo de ESP-NN existe (F2, H2h).
int DobleNucleoActivo() {
#if NY_ESPNN_DOBLE_NUCLEO
  return (int)esp_nn_dual_core_active();
#else
  return 0;
#endif
}

// Ubicación del scratch del worker de ESP-NN: «interna», «psram», «ninguno» (aún no
// reservado) o «-» (sin worker). esp_nn_dual_core_scratch(0) nunca reserva memoria:
// devuelve el búfer actual o NULL (esp_nn_multicore.c:251-253). Se llama con el worker
// reclamado, como exige esp_nn_multicore.h:75, y fuera de cualquier kernel.
const char* ScratchWorker() {
#if NY_ESPNN_DOBLE_NUCLEO
  if (!esp_nn_dual_core_begin()) return "-";
  void* p = esp_nn_dual_core_scratch(0);
  esp_nn_dual_core_end();
  if (p == nullptr) return "ninguno";
  return esp_ptr_external_ram(p) ? "psram" : "interna";
#else
  return "-";
#endif
}

// F3: memoria fuera de la arena. Heap libre interno y en PSRAM, mínimo histórico del
// interno y marca de agua de la pila de esta tarea (en ESP-IDF, StackType_t es de 1 B).
// Al final: mayor bloque libre interno y en PSRAM, y libre y mayor bloque de la RAM
// interna apta para SIMD (las capabilities del scratch del worker, esp_nn_multicore.c:257).
void Heap(int ciclo, const char* modelo, const char* etapa) {
  const uint32_t simd = MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT | MALLOC_CAP_SIMD;
  printf("NY,%d,HEAP,ciclo=%d,modelo=%s,etapa=%s,libre_interna_B=%u,libre_psram_B=%u,"
         "minima_interna_B=%u,pila_libre_min_B=%u,mayor_bloque_interna_B=%u,"
         "mayor_bloque_psram_B=%u,libre_simd_interna_B=%u,mayor_bloque_simd_interna_B=%u,"
         "scratch_worker=%s\n",
         NY_VERSION_FORMATO, ciclo, modelo, etapa,
         (unsigned)heap_caps_get_free_size(MALLOC_CAP_INTERNAL),
         (unsigned)heap_caps_get_free_size(MALLOC_CAP_SPIRAM),
         (unsigned)heap_caps_get_minimum_free_size(MALLOC_CAP_INTERNAL),
         (unsigned)uxTaskGetStackHighWaterMark(nullptr),
         (unsigned)heap_caps_get_largest_free_block(MALLOC_CAP_INTERNAL),
         (unsigned)heap_caps_get_largest_free_block(MALLOC_CAP_SPIRAM),
         (unsigned)heap_caps_get_free_size(simd),
         (unsigned)heap_caps_get_largest_free_block(simd),
         ScratchWorker());
}

void Cabecera(int ciclo) {
  esp_chip_info_t chip;
  esp_chip_info(&chip);
  uint8_t mac[6] = {0};
  esp_efuse_mac_get_default(mac);
  uint32_t flash_b = 0;
  esp_flash_get_size(nullptr, &flash_b);
  size_t psram_b = 0;
#if CONFIG_SPIRAM
  if (esp_psram_is_initialized()) psram_b = esp_psram_get_size();
#endif
  const int v = NY_VERSION_FORMATO;
  printf("NY,%d,CABECERA,ciclo=%d,seccion=firmware,fw_git=%s,fw_commit=%s,idf=%s,compilador=%s\n", v,
         ciclo, NY_FW_GIT, NY_FW_COMMIT, esp_get_idf_version(), __VERSION__);
  printf("NY,%d,CABECERA,ciclo=%d,seccion=dependencias,esp_tflite_micro=%s,esp_nn=%s,"
         "use_esp_nn=%d,nn_optimizations=%d,nn_skip_nudge=%d\n",
         v, ciclo, NY_TFLM_COMMIT, NY_ESPNN_COMMIT, (int)CONFIG_ESP_TFLITE_MICRO_USE_ESP_NN,
         (int)CONFIG_NN_OPTIMIZATIONS,
#ifdef CONFIG_NN_SKIP_NUDGE
         1
#else
         0
#endif
  );
  printf("NY,%d,CABECERA,ciclo=%d,seccion=chip,modelo_chip=%d,revision=%d,nucleos=%d,"
         "mac=%02x:%02x:%02x:%02x:%02x:%02x,flash_B=%" PRIu32 ",psram_B=%u\n",
         v, ciclo, (int)chip.model, (int)chip.revision, (int)chip.cores, mac[0], mac[1], mac[2],
         mac[3], mac[4], mac[5], flash_b, (unsigned)psram_b);
  printf("NY,%d,CABECERA,ciclo=%d,seccion=sdkconfig,cpu_mhz=%d,cache_datos_B=%d,"
         "cache_instr_B=%d,spiram=%d,optimizacion=%s,freertos_hz=%d\n",
         v, ciclo, (int)CONFIG_ESP_DEFAULT_CPU_FREQ_MHZ, (int)CONFIG_ESP32S3_DATA_CACHE_SIZE,
         (int)CONFIG_ESP32S3_INSTRUCTION_CACHE_SIZE,
#if CONFIG_SPIRAM
         1,
#else
         0,
#endif
         NY_OPT, (int)CONFIG_FREERTOS_HZ);
  printf("NY,%d,CABECERA,ciclo=%d,seccion=arena,arena_B=%u,arena_dir=0x%08" PRIxPTR
         ",arena_interna=%d,arena_alineada16=%d,libre_interna_B=%u,libre_psram_B=%u\n",
         v, ciclo, (unsigned)kArenaBytes, (uintptr_t)g_arena,
         (int)esp_ptr_internal(g_arena), (int)(((uintptr_t)g_arena & 15u) == 0),
         (unsigned)heap_caps_get_free_size(MALLOC_CAP_INTERNAL),
         (unsigned)heap_caps_get_free_size(MALLOC_CAP_SPIRAM));
  printf("NY,%d,CABECERA,ciclo=%d,seccion=sizeof,MicroAllocator=%u,RecordingMicroAllocator=%u,"
         "SingleArenaBufferAllocator=%u,RecordingSingleArenaBufferAllocator=%u,"
         "GreedyMemoryPlanner=%u,TfLiteEvalTensor=%u,TfLiteTensor=%u,MicroInterpreter=%u,"
         "cola_defecto_B=%u,cola_defecto_recording_B=%u\n",
         v, ciclo, (unsigned)sizeof(tflite::MicroAllocator),
         (unsigned)sizeof(tflite::RecordingMicroAllocator),
         (unsigned)sizeof(tflite::SingleArenaBufferAllocator),
         (unsigned)sizeof(tflite::RecordingSingleArenaBufferAllocator),
         (unsigned)sizeof(tflite::GreedyMemoryPlanner), (unsigned)sizeof(TfLiteEvalTensor),
         (unsigned)sizeof(TfLiteTensor), (unsigned)sizeof(tflite::MicroInterpreter),
         (unsigned)tflite::MicroAllocator::GetDefaultTailUsage(false),
         (unsigned)tflite::RecordingMicroAllocator::GetDefaultTailUsage());
  printf("NY,%d,CABECERA,ciclo=%d,seccion=condiciones,variante=%s,nucleo=%d,"
         "arena_ubicacion=%s,esp_nn_doble_nucleo=0,flash_mhz=%d,temp_c_inicio=%.1f,"
         "uptime_us=%" PRId64 ",reset_reason=%d,invocaciones=%d,f1=%d,f1_reps=%d,f1_ciclos=%d\n",
         v, ciclo, NY_VARIANTE, (int)xPortGetCoreID(),
         esp_ptr_external_ram(g_arena) ? "psram" : "interna", NY_FLASH_MHZ, (double)Temperatura(),
         "arena_ubicacion=%s,esp_nn_doble_nucleo=%d,flash_mhz=%d,temp_c_inicio=%.1f,"
         "uptime_us=%" PRId64 ",reset_reason=%d,invocaciones=%d,f1=%d,f1_reps=%d,f1_ciclos=%d\n",
         v, ciclo, NY_VARIANTE, (int)xPortGetCoreID(),
         esp_ptr_external_ram(g_arena) ? "psram" : "interna", DobleNucleoActivo(),
         NY_FLASH_MHZ, (double)Temperatura(),
         esp_timer_get_time(), (int)esp_reset_reason(), NY_INVOCACIONES, NY_F1, NY_F1_REPS,
         NY_F1_CICLOS);
}

// Copia la entrada, ejecuta Invoke() y compara la salida con la referencia.
// Devuelve el estado de Invoke(); deja la salida en g_salida.
struct Comparacion {
  size_t bytes = 0;
  size_t coincidencias = 0;
  int max_dif = 0;
  char sha_disp[65] = {0};
  char sha_ref[65] = {0};
};

bool Comparar(const Modelo& m, const TfLiteTensor* salida, Comparacion* c) {
  const size_t n_ref = m.salida_fin - m.salida;
  if (salida->bytes != n_ref || n_ref > sizeof(g_salida)) return false;
  memcpy(g_salida, salida->data.raw, n_ref);
  c->bytes = n_ref;
  c->coincidencias = 0;
  c->max_dif = 0;
  // La coincidencia es byte a byte en todos los tipos. max_dif se interpreta con el
  // signo del tipo de salida: uint8 (modelos de Wake Vision y ColabNAS) o int8.
  const bool sin_signo = salida->type == kTfLiteUInt8;
  for (size_t i = 0; i < n_ref; i++) {
    int d = sin_signo ? static_cast<int>(g_salida[i]) - static_cast<int>(m.salida[i])
                      : static_cast<int>(static_cast<int8_t>(g_salida[i])) -
                            static_cast<int>(static_cast<int8_t>(m.salida[i]));
    if (d == 0) c->coincidencias++;
    c->max_dif = std::max(c->max_dif, d < 0 ? -d : d);
  }
  ny_sha256(g_salida, n_ref, c->sha_disp);
  ny_sha256(m.salida, n_ref, c->sha_ref);
  return true;
}

void ImprimirSalida(int ciclo, const Modelo& m, const char* interprete, const Comparacion& c) {
  printf("NY,%d,SALIDA,ciclo=%d,modelo=%s,interprete=%s,bytes=%u,coincidencias=%u,max_abs_dif=%d,"
         "identica=%d,sha256_disp=%s,sha256_ref=%s\n",
         NY_VERSION_FORMATO, ciclo, m.nombre, interprete, (unsigned)c.bytes,
         (unsigned)c.coincidencias, c.max_dif, (int)(c.coincidencias == c.bytes), c.sha_disp,
         c.sha_ref);
}

void ImprimirDatos(int ciclo, const Modelo& m, size_t n, const char* caso = nullptr) {
  static const char dig[] = "0123456789abcdef";
  char hex[2 * 128 + 1];
  for (size_t off = 0; off < n; off += 128) {
    size_t k = std::min<size_t>(128, n - off);
    for (size_t i = 0; i < k; i++) {
      hex[2 * i] = dig[g_salida[off + i] >> 4];
      hex[2 * i + 1] = dig[g_salida[off + i] & 15];
    }
    hex[2 * k] = '\0';
    if (caso != nullptr) {
      printf("NY,%d,DATOS,ciclo=%d,modelo=%s,caso=%s,offset=%u,bytes=%u,hex=%s\n",
             NY_VERSION_FORMATO, ciclo, m.nombre, caso, (unsigned)off, (unsigned)k, hex);
    } else {
      printf("NY,%d,DATOS,ciclo=%d,modelo=%s,offset=%u,bytes=%u,hex=%s\n", NY_VERSION_FORMATO,
             ciclo, m.nombre, (unsigned)off, (unsigned)k, hex);
    }
  }
}

bool CargarEntrada(const Modelo& m, TfLiteTensor* entrada) {
  const size_t n = m.entrada_fin - m.entrada;
  // int8, uint8 (modelos de 3chan) o float32 (tinyengine-mcunetv2-large): se copian los bytes tal cual.
  if (entrada == nullptr || entrada->bytes != n ||
      (entrada->type != kTfLiteInt8 && entrada->type != kTfLiteUInt8 &&
       entrada->type != kTfLiteFloat32)) {
  // int8 o float32 (tinyengine-mcunetv2-large): se copian los bytes tal cual.
  if (entrada == nullptr || entrada->bytes != n ||
      (entrada->type != kTfLiteInt8 && entrada->type != kTfLiteFloat32)) {
    return false;
  }
  memcpy(entrada->data.raw, m.entrada, n);
  return true;
}

// A: MicroInterpreter normal. Con solo_asignacion, arena_used_bytes(); sin él, tiempos y salida.
bool FaseA(int ciclo, const Modelo& m, const tflite::Model* modelo, const Resolver& r,
           bool solo_asignacion) {
  tflite::MicroInterpreter it(modelo, r, g_arena, kArenaBytes);
  if (!solo_asignacion) Heap(ciclo, m.nombre, "antes");
  tflite::MicroInterpreter it(modelo, r, g_arena, kArenaBytes);
  if (!solo_asignacion) Heap(ciclo, m.nombre, "tras_constructor");
  if (it.AllocateTensors() != kTfLiteOk) {
    Error(ciclo, m.nombre, "A_AllocateTensors", "kTfLiteError");
    return false;
  }
  if (!solo_asignacion) Heap(ciclo, m.nombre, "tras_allocate");
  if (solo_asignacion) {
    printf("NY,%d,ARENA,ciclo=%d,modelo=%s,interprete=MicroInterpreter,arena_B=%u,"
           "arena_used_bytes=%u\n",
           NY_VERSION_FORMATO, ciclo, m.nombre, (unsigned)kArenaBytes,
           (unsigned)it.arena_used_bytes());
    return true;
  }
  uint32_t us[NY_INVOCACIONES];
  uint32_t ciclos[NY_INVOCACIONES];
  bool iguales_entre_si = true;
  Comparacion primera;
  // No se imprime nada dentro del bucle de medición: la primera salida se copia
  // y se imprime al terminar (cambio de F2; en el PR #68 se imprimía tras k=0).
  static uint8_t primera_salida[sizeof(g_salida)];
  for (int k = 0; k < NY_INVOCACIONES; k++) {
    if (!CargarEntrada(m, it.input(0))) {
      Error(ciclo, m.nombre, "A_entrada", "forma_o_tipo_distinto");
      return false;
    }
    const int64_t t0 = esp_timer_get_time();
    const uint32_t c0 = esp_cpu_get_cycle_count();
    const TfLiteStatus st = it.Invoke();
    const uint32_t c1 = esp_cpu_get_cycle_count();
    const int64_t t1 = esp_timer_get_time();
    if (st != kTfLiteOk) {
      Error(ciclo, m.nombre, "A_Invoke", "kTfLiteError");
      return false;
    }
    us[k] = static_cast<uint32_t>(t1 - t0);
    ciclos[k] = c1 - c0;
    Comparacion c;
    if (!Comparar(m, it.output(0), &c)) {
      Error(ciclo, m.nombre, "A_salida", "tamano_distinto");
      return false;
    }
    if (k == 0) {
      primera = c;
      memcpy(primera_salida, g_salida, c.bytes);
    } else if (strcmp(c.sha_disp, primera.sha_disp) != 0) {
      iguales_entre_si = false;
    }
    vTaskDelay(1);
  }
  Heap(ciclo, m.nombre, "tras_invoke");
  memcpy(g_salida, primera_salida, primera.bytes);
  ImprimirSalida(ciclo, m, "MicroInterpreter", primera);
  ImprimirDatos(ciclo, m, primera.bytes);
  int mas_lenta = 0;
  char lista[NY_INVOCACIONES * 11 + 1];
  size_t pos = 0;
  for (int k = 0; k < NY_INVOCACIONES; k++) {
    if (ciclos[k] > ciclos[mas_lenta]) mas_lenta = k;
    pos += snprintf(lista + pos, sizeof(lista) - pos, "%s%" PRIu32, k ? "/" : "", ciclos[k]);
  }
  uint32_t ord[NY_INVOCACIONES];
  memcpy(ord, us, sizeof(us));
  std::sort(ord, ord + NY_INVOCACIONES);
  uint32_t ordc[NY_INVOCACIONES];
  memcpy(ordc, ciclos, sizeof(ciclos));
  std::sort(ordc, ordc + NY_INVOCACIONES);
  printf("NY,%d,TIEMPO,ciclo=%d,modelo=%s,invocaciones=%d,us_min=%" PRIu32 ",us_mediana=%" PRIu32
         ",us_max=%" PRIu32 ",ciclos_min=%" PRIu32 ",ciclos_mediana=%" PRIu32 ",ciclos_max=%" PRIu32
         ",salidas_identicas_entre_invocaciones=%d,invocacion_fria_ciclos=%" PRIu32
         ",invocacion_mas_lenta=%d,ciclos_por_invocacion=%s\n",
         NY_VERSION_FORMATO, ciclo, m.nombre, NY_INVOCACIONES, ord[0], ord[NY_INVOCACIONES / 2],
         ord[NY_INVOCACIONES - 1], ordc[0], ordc[NY_INVOCACIONES / 2], ordc[NY_INVOCACIONES - 1],
         (int)iguales_entre_si, ciclos[0], mas_lenta, lista);
  return true;
}

// P: ciclos por operador en NY_INVOCACIONES invocaciones del mismo intérprete.
// OP da la mediana, el mínimo y el máximo de las invocaciones en caliente
// (1..N-1) y aparte la invocación en frío (0). Con N=1, ciclos = la invocación 0.
bool FaseP(int ciclo, const Modelo& m, const tflite::Model* modelo, const Resolver& r) {
  tflite::MicroInterpreter it(modelo, r, g_arena, kArenaBytes, nullptr, &g_perfil);
  if (it.AllocateTensors() != kTfLiteOk) {
    Error(ciclo, m.nombre, "P_AllocateTensors", "kTfLiteError");
    return false;
  }
  if (g_op_ciclos == nullptr) {
    g_op_ciclos = static_cast<uint32_t (*)[kMaxOps]>(heap_caps_malloc(
        sizeof(uint32_t) * kMaxOps * NY_INVOCACIONES, MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT));
    if (g_op_ciclos == nullptr) {
      Error(ciclo, m.nombre, "P_memoria", "sin_heap_para_perfil");
      return false;
    }
  }
  int n_ops = -1;
  for (int k = 0; k < NY_INVOCACIONES; k++) {
    if (!CargarEntrada(m, it.input(0))) {
      Error(ciclo, m.nombre, "P_entrada", "forma_o_tipo_distinto");
      return false;
    }
    g_perfil.n = 0;
    g_perfil.activo = true;
    const TfLiteStatus st = it.Invoke();
    g_perfil.activo = false;
    if (st != kTfLiteOk) {
      Error(ciclo, m.nombre, "P_Invoke", "kTfLiteError");
      return false;
    }
    if (n_ops >= 0 && n_ops != g_perfil.n) {
      Error(ciclo, m.nombre, "P_perfil", "operadores_distintos_entre_invocaciones");
      return false;
    }
    n_ops = g_perfil.n;
    if (n_ops > kMaxOps) {
      Error(ciclo, m.nombre, "P_perfil", "demasiados_operadores");
      return false;
    }
    for (int i = 0; i < n_ops; i++) g_op_ciclos[k][i] = g_perfil.fin[i] - g_perfil.ini[i];
    vTaskDelay(1);
  }
  uint64_t total_med = 0;
  uint64_t total_fria = 0;
  const int calientes = NY_INVOCACIONES > 1 ? NY_INVOCACIONES - 1 : 1;
  const int desde = NY_INVOCACIONES > 1 ? 1 : 0;
  for (int i = 0; i < n_ops; i++) {
    uint32_t v[NY_INVOCACIONES];
    for (int k = 0; k < calientes; k++) v[k] = g_op_ciclos[desde + k][i];
    std::sort(v, v + calientes);
    const uint32_t med = v[calientes / 2];
    total_med += med;
    total_fria += g_op_ciclos[0][i];
    printf("NY,%d,OP,ciclo=%d,modelo=%s,indice=%d,op=%s,ciclos=%" PRIu32 ",ciclos_min=%" PRIu32
           ",ciclos_max=%" PRIu32 ",invocaciones=%d,ciclos_fria=%" PRIu32 "\n",
           NY_VERSION_FORMATO, ciclo, m.nombre, i, g_perfil.tag[i], med, v[0], v[calientes - 1],
           NY_INVOCACIONES, g_op_ciclos[0][i]);
  }
  printf("NY,%d,OP_TOTAL,ciclo=%d,modelo=%s,operadores=%d,ciclos=%" PRIu64
         ",ciclos_fria=%" PRIu64 ",invocaciones=%d\n",
         NY_VERSION_FORMATO, ciclo, m.nombre, n_ops, total_med, total_fria, NY_INVOCACIONES);
  return true;
}

// R: RecordingMicroInterpreter. Desglose de la arena.
bool FaseR(int ciclo, const Modelo& m, const tflite::Model* modelo, const Resolver& r,
           bool solo_asignacion) {
  tflite::RecordingMicroInterpreter it(modelo, r, g_arena, kArenaBytes);
  if (it.AllocateTensors() != kTfLiteOk) {
    Error(ciclo, m.nombre, "R_AllocateTensors", "kTfLiteError");
    return false;
  }
  if (!solo_asignacion) {
    Comparacion c;
    if (!CargarEntrada(m, it.input(0)) || it.Invoke() != kTfLiteOk) {
      Error(ciclo, m.nombre, "R_Invoke", "kTfLiteError");
      return false;
    }
    if (!Comparar(m, it.output(0), &c)) {
      Error(ciclo, m.nombre, "R_salida", "tamano_distinto");
      return false;
    }
    ImprimirSalida(ciclo, m, "RecordingMicroInterpreter", c);
    return true;
  }
  const tflite::RecordingMicroAllocator& a = it.GetMicroAllocator();
  const tflite::RecordingSingleArenaBufferAllocator* s = a.GetSimpleMemoryAllocator();
  printf("NY,%d,ARENA,ciclo=%d,modelo=%s,interprete=RecordingMicroInterpreter,arena_B=%u,"
         "arena_used_bytes=%u,head_B=%u,cola_B=%u,registro_solicitados_B=%u,registro_usados_B=%u,"
         "registro_asignaciones=%u\n",
         NY_VERSION_FORMATO, ciclo, m.nombre, (unsigned)kArenaBytes,
         (unsigned)it.arena_used_bytes(), (unsigned)s->GetNonPersistentUsedBytes(),
         (unsigned)s->GetPersistentUsedBytes(), (unsigned)s->GetRequestedBytes(),
         (unsigned)s->GetUsedBytes(), (unsigned)s->GetAllocatedCount());
  for (int i = 0; i < static_cast<int>(tflite::RecordedAllocationType::kNumAllocationTypes); i++) {
    const tflite::RecordedAllocation ra =
        a.GetRecordedAllocation(static_cast<tflite::RecordedAllocationType>(i));
    printf("NY,%d,ASIGNACION,ciclo=%d,modelo=%s,tipo=%s,solicitados_B=%u,usados_B=%u,cuenta=%u\n",
           NY_VERSION_FORMATO, ciclo, m.nombre, NombreAsignacion(i), (unsigned)ra.requested_bytes,
           (unsigned)ra.used_bytes, (unsigned)ra.count);
  }
  return true;
}

bool Asigna(const tflite::Model* modelo, const Resolver& r, size_t bytes) {
  // La arena se pone a cero antes de cada prueba. Si AllocateTensors() falla a mitad de
  // PrepareNodeAndRegistrationDataFromFlatbuffer(), las entradas restantes de
  // node_and_registrations, que AllocateNodeAndRegistrations() no inicializa
  // (micro_allocator.cc:780-790), conservan bytes de usos anteriores de la arena.
  // ~MicroInterpreter() llama entonces a FreeSubgraphs() (micro_interpreter.cc:83-85),
  // que desreferencia registration->free sobre esa basura (micro_interpreter_graph.cc:228):
  // LoadProhibited con colabnas-k2-c3 y 1024 B. Con ceros, registration == nullptr y
  // FreeSubgraphs() salta el nodo. El resultado de AllocateTensors() no depende del
  // contenido previo de la arena, solo de su tamaño.
  memset(g_arena, 0, bytes);
  tflite::MicroInterpreter it(modelo, r, g_arena, bytes);
  return it.AllocateTensors() == kTfLiteOk;
}

// M: arena mínima (múltiplo de 16 B) con la que AllocateTensors() termina bien.
// El límite inferior (1024 B) basta para que MicroAllocator::Create() no falle
// (necesita unos 116 B) y es muy inferior a la arena de cualquiera de los modelos.
size_t FaseM(int ciclo, const Modelo& m, const tflite::Model* modelo, const Resolver& r) {
  // Silencia los mensajes de TFLM (DebugLog -> stderr) durante la búsqueda.
  FILE* nulo = fopen("/dev/null", "w");
  FILE* previo = stderr;
  if (nulo) stderr = nulo;
  size_t bajo = 1024 / 16;              // en unidades de 16 B; se supone que falla
  size_t alto = kArenaBytes / 16;   // la fase A demostró que funciona
  const bool bajo_falla = !Asigna(modelo, r, bajo * 16);
  int pruebas = 1;
  while (alto - bajo > 1) {
    const size_t medio = (bajo + alto) / 2;
    if (Asigna(modelo, r, medio * 16)) {
      alto = medio;
    } else {
      bajo = medio;
    }
    pruebas++;
  }
  if (nulo) {
    stderr = previo;
    fclose(nulo);
  }
  const size_t minima = alto * 16;
  // Repite la prueba justo por debajo con los mensajes de TFLM visibles.
  printf("NY,%d,MINIMA_MOTIVO,ciclo=%d,modelo=%s,arena_B=%u,siguen_mensajes_de_TFLM=1\n",
         NY_VERSION_FORMATO, ciclo, m.nombre, (unsigned)(minima - 16));
  fflush(stdout);
  const bool falla_debajo = !Asigna(modelo, r, minima - 16);
  fflush(stderr);
  size_t usados = 0;
  {
    tflite::MicroInterpreter it(modelo, r, g_arena, minima);
    if (it.AllocateTensors() == kTfLiteOk) usados = it.arena_used_bytes();
  }
  printf("NY,%d,MINIMA,ciclo=%d,modelo=%s,arena_minima_B=%u,paso_B=16,pruebas=%d,"
         "limite_inferior_falla=%d,falla_con_16_B_menos=%d,arena_used_bytes=%u\n",
         NY_VERSION_FORMATO, ciclo, m.nombre, (unsigned)minima, pruebas, (int)bajo_falla,
         (int)falla_debajo, (unsigned)usados);
  return minima;
}

// Invoke() con exactamente la arena mínima encontrada.
bool FaseMInvoke(int ciclo, const Modelo& m, const tflite::Model* modelo, const Resolver& r,
                 size_t minima) {
  tflite::MicroInterpreter it(modelo, r, g_arena, minima);
  int invoke_ok = 0;
  Comparacion c;
  if (it.AllocateTensors() == kTfLiteOk && CargarEntrada(m, it.input(0)) &&
      it.Invoke() == kTfLiteOk && Comparar(m, it.output(0), &c)) {
    invoke_ok = 1;
  }
  printf("NY,%d,MINIMA_INVOKE,ciclo=%d,modelo=%s,arena_B=%u,invoke_ok=%d,identica=%d,"
         "sha256_disp=%s\n",
         NY_VERSION_FORMATO, ciclo, m.nombre, (unsigned)minima, invoke_ok,
         (int)(invoke_ok && c.coincidencias == c.bytes), invoke_ok ? c.sha_disp : "-");
  return invoke_ok == 1;
}

#if NY_F1
// Lee la línea i ("orden,caso,sha256_entrada,sha256_salida") de la tabla de casos.
bool LeerCaso(const Modelo& m, int i, char* caso, size_t n_caso, char* sha_ent) {
  const char* p = reinterpret_cast<const char*>(m.casos);
  const char* fin = reinterpret_cast<const char*>(m.casos_fin);
  for (int l = 0; l < i && p < fin; l++) {
    while (p < fin && *p != '\n') p++;
    p++;
  }
  const char* e = p;
  while (e < fin && *e != '\n') e++;
  char linea[200];
  const size_t len = std::min<size_t>(e - p, sizeof(linea) - 1);
  memcpy(linea, p, len);
  linea[len] = '\0';
  char* c1 = strchr(linea, ',');
  char* c2 = c1 ? strchr(c1 + 1, ',') : nullptr;
  char* c3 = c2 ? strchr(c2 + 1, ',') : nullptr;
  if (!c1 || !c2 || !c3 || c3 - c2 - 1 != 64) return false;
  *c2 = '\0';
  snprintf(caso, n_caso, "%s", c1 + 1);
  memcpy(sha_ent, c2 + 1, 64);
  sha_ent[64] = '\0';
  return true;
}

// Salidas del dispositivo de un lote (primera repetición), para su SHA-256.
uint8_t* g_lote_disp = nullptr;

// F1: los casos del lote con la arena dada, NY_F1_REPS Invoke() por caso.
bool FaseF1(int ciclo, const Modelo& m, const tflite::Model* modelo, const Resolver& r,
            size_t arena_b, const char* arena_id) {
  tflite::MicroInterpreter it(modelo, r, g_arena, arena_b);
  if (it.AllocateTensors() != kTfLiteOk) {
    Error(ciclo, m.nombre, "F1_AllocateTensors", arena_id);
    return false;
  }
  const size_t n_in = it.input(0)->bytes;
  const size_t n_out = it.output(0)->bytes;
  const int n_casos = static_cast<int>((m.lote_ent_fin - m.lote_ent) / n_in);
  if (n_casos * n_in != static_cast<size_t>(m.lote_ent_fin - m.lote_ent) ||
      n_casos * n_out != static_cast<size_t>(m.lote_sal_fin - m.lote_sal)) {
    Error(ciclo, m.nombre, "F1_lote", "tamano_no_multiplo");
    return false;
  }
  const size_t lote_sal_b = n_casos * n_out;
  if (g_lote_disp == nullptr) {
    g_lote_disp = static_cast<uint8_t*>(heap_caps_malloc(32768, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT));
  }
  int validos = 0, identicos = 0, max_dif = 0;
  for (int i = 0; i < n_casos; i++) {
    char caso[48] = "?";
    char sha_esperado[65] = {0};
    const bool tabla_ok = LeerCaso(m, i, caso, sizeof(caso), sha_esperado);
    Modelo mc = m;  // misma estructura apuntando a la porción del caso i
    mc.entrada = m.lote_ent + i * n_in;
    mc.entrada_fin = mc.entrada + n_in;
    mc.salida = m.lote_sal + i * n_out;
    mc.salida_fin = mc.salida + n_out;
    bool caso_identico = true;
    bool caso_valido = true;
    for (int rep = 0; rep < NY_F1_REPS; rep++) {
      if (!CargarEntrada(mc, it.input(0))) {
        Error(ciclo, m.nombre, "F1_entrada", caso);
        return false;
      }
      char sha_cargada[65];
      ny_sha256(it.input(0)->data.raw, n_in, sha_cargada);
      const int entrada_ok = tabla_ok && strcmp(sha_cargada, sha_esperado) == 0;
      Comparacion c;
      const bool inv = it.Invoke() == kTfLiteOk;
      if (!inv || !Comparar(mc, it.output(0), &c)) {
        Error(ciclo, m.nombre, "F1_Invoke", caso);
        return false;
      }
      const int identica = c.coincidencias == c.bytes;
      if (!entrada_ok) caso_valido = false;
      if (!identica) caso_identico = false;
      max_dif = std::max(max_dif, c.max_dif);
      if (rep == 0 && g_lote_disp != nullptr && lote_sal_b <= 32768) {
        memcpy(g_lote_disp + i * n_out, g_salida, n_out);
      }
      printf("NY,%d,CASO,ciclo=%d,modelo=%s,caso=%s,orden=%d,arena=%s,rep=%d,entrada_ok=%d,"
             "bytes=%u,coincidencias=%u,max_abs_dif=%d,identica=%d,sha256_disp=%s,sha256_ref=%s\n",
             NY_VERSION_FORMATO, ciclo, m.nombre, caso, i, arena_id, rep, entrada_ok,
             (unsigned)c.bytes, (unsigned)c.coincidencias, c.max_dif, identica, c.sha_disp,
             c.sha_ref);
      if (!identica) ImprimirDatos(ciclo, m, c.bytes, caso);
    }
    if (caso_valido) validos++;
    if (caso_valido && caso_identico) identicos++;
    if ((i & 7) == 7) vTaskDelay(1);
  }
  char sha_lote[65] = "-";
  if (g_lote_disp != nullptr && lote_sal_b <= 32768) ny_sha256(g_lote_disp, lote_sal_b, sha_lote);
  printf("NY,%d,LOTE,ciclo=%d,modelo=%s,arena=%s,arena_B=%u,casos=%d,reps=%d,validos=%d,"
         "identicos=%d,max_abs_dif_max=%d,sha256_lote_salidas_disp=%s\n",
         NY_VERSION_FORMATO, ciclo, m.nombre, arena_id, (unsigned)arena_b, n_casos, NY_F1_REPS,
         validos, identicos, max_dif, sha_lote);
  fflush(stdout);
  return validos == n_casos && identicos == n_casos;
}
#endif

void Ciclo(int ciclo, const Resolver& r) {
  const int64_t t0 = esp_timer_get_time();
  constexpr int kN = sizeof(kModelos) / sizeof(kModelos[0]);
  const tflite::Model* modelos[kN] = {nullptr};
  size_t minima[kN] = {0};
  bool bien[kN] = {false};
  int errores = 0;
  Cabecera(ciclo);
  // Parte 1: solo asignación (sin Invoke).
  for (int i = 0; i < kN; i++) {
    const Modelo& m = kModelos[i];
    const size_t n = m.modelo_fin - m.modelo;
    char sha[65];
    ny_sha256(m.modelo, n, sha);
    const tflite::Model* modelo = tflite::GetModel(m.modelo);
    printf("NY,%d,MODELO,ciclo=%d,modelo=%s,bytes=%u,sha256=%s,dir=0x%08" PRIxPTR
           ",alineado16=%d,version_esquema=%" PRIu32 ",entrada_B=%u,salida_ref_B=%u\n",
           NY_VERSION_FORMATO, ciclo, m.nombre, (unsigned)n, sha, (uintptr_t)m.modelo,
           (int)(((uintptr_t)m.modelo & 15u) == 0), modelo->version(),
           (unsigned)(m.entrada_fin - m.entrada), (unsigned)(m.salida_fin - m.salida));
    if (modelo->version() != TFLITE_SCHEMA_VERSION) {
      Error(ciclo, m.nombre, "GetModel", "version_de_esquema");
      continue;
    }
    bien[i] = FaseA(ciclo, m, modelo, r, true);
    bien[i] = FaseR(ciclo, m, modelo, r, true) && bien[i];
    minima[i] = FaseM(ciclo, m, modelo, r);
    modelos[i] = modelo;
    vTaskDelay(1);
    fflush(stdout);
  }
  printf("NY,%d,FIN_ASIGNACION,ciclo=%d\n", NY_VERSION_FORMATO, ciclo);
  fflush(stdout);
  // Parte 2: inferencias.
  int ok = 0;
  for (int i = 0; i < kN; i++) {
    const Modelo& m = kModelos[i];
    if (modelos[i] == nullptr || !bien[i]) {
      errores++;
      continue;
    }
    bool b = FaseA(ciclo, m, modelos[i], r, false);
    vTaskDelay(1);
    b = FaseP(ciclo, m, modelos[i], r) && b;
    vTaskDelay(1);
    b = FaseR(ciclo, m, modelos[i], r, false) && b;
    vTaskDelay(1);
    b = FaseMInvoke(ciclo, m, modelos[i], r, minima[i]) && b;
    vTaskDelay(1);
    if (b) {
      ok++;
    } else {
      errores++;
    }
    fflush(stdout);
  }
  int f1_ok = -1;
#if NY_F1
  // Parte 3: F1 (bit-exactitud con los 32 casos), arena normal y mínima.
  if (ciclo <= NY_F1_CICLOS) {
    f1_ok = 1;
    for (int i = 0; i < kN; i++) {
      if (kModelos[i].lote_ent == nullptr) continue;  // modelo sin lote de F1
      if (modelos[i] == nullptr || !bien[i]) {
        f1_ok = 0;
        continue;
      }
      if (!FaseF1(ciclo, kModelos[i], modelos[i], r, kArenaBytes, "normal")) f1_ok = 0;
      if (!FaseF1(ciclo, kModelos[i], modelos[i], r, minima[i], "minima")) f1_ok = 0;
    }
  }
#endif
  printf("NY,%d,FIN,ciclo=%d,modelos_ok=%d,errores=%d,duracion_us=%" PRId64
         ",libre_interna_min_B=%u,f1_ok=%d,temp_c_fin=%.1f\n",
         NY_VERSION_FORMATO, ciclo, ok, errores, esp_timer_get_time() - t0,
         (unsigned)heap_caps_get_minimum_free_size(MALLOC_CAP_INTERNAL), f1_ok,
         (double)Temperatura());
  fflush(stdout);
}

}  // namespace

extern "C" void app_main(void) {
  vTaskDelay(pdMS_TO_TICKS(NY_PAUSA_ARRANQUE_MS));
#if NY_ARENA_PSRAM
  g_arena = static_cast<uint8_t*>(
      heap_caps_aligned_alloc(16, NY_ARENA_BYTES, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT));
  if (g_arena == nullptr) {
    for (;;) {
      Error(0, "-", "arena_psram", "heap_caps_aligned_alloc");
      vTaskDelay(pdMS_TO_TICKS(5000));
    }
  }
#endif
#if NY_ESPNN_DOBLE_NUCLEO
  Heap(0, "-", "antes_doble_nucleo");
  esp_nn_dual_core_enable();
  Heap(0, "-", "tras_doble_nucleo");
#if NY_ESPNN_SCRATCH_PRE > 0
  {
    const uint32_t simd = MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT | MALLOC_CAP_SIMD;
    void* lastre[8] = {};
    int n = 0;
#if NY_ESPNN_SCRATCH_PSRAM
    // Ocupa los bloques internos aptos para SIMD que admitirían el scratch, para que
    // esp_nn_dual_core_scratch() caiga en PSRAM (esp_nn_multicore.c:259-262).
    while (n < 8 && heap_caps_get_largest_free_block(simd) >= NY_ESPNN_SCRATCH_PRE) {
      lastre[n] = heap_caps_malloc(heap_caps_get_largest_free_block(simd), simd);
      if (lastre[n] == nullptr) break;
      n++;
    }
#endif
    Heap(0, "-", "antes_scratch");
    if (!esp_nn_dual_core_begin()) {
      Error(0, "-", "scratch_worker", "sin_worker");
    } else {
      if (esp_nn_dual_core_scratch(NY_ESPNN_SCRATCH_PRE) == nullptr) {
        Error(0, "-", "scratch_worker", "sin_memoria");
      }
      esp_nn_dual_core_end();
    }
    for (int i = 0; i < n; i++) heap_caps_free(lastre[i]);
    Heap(0, "-", "tras_scratch");
  }
#endif
#endif
  static Resolver resolver;
  Registrar(resolver);
  for (int ciclo = 1;; ciclo++) {
    Ciclo(ciclo, resolver);
    vTaskDelay(pdMS_TO_TICKS(NY_PAUSA_CICLO_MS));
  }
}
