// Motor TFLite Micro + ESP-NN de NEUROYAMS LAB, detrás de la interfaz C de ny_plataforma.h.
//
// No implementa ningún kernel ni intérprete: usa MicroInterpreter de esp-tflite-micro
// (131773e) con los kernels de ESP-NN (9f16d67), las mismas versiones, la misma lista de
// operadores, la misma arena estática y el mismo sdkconfig que el firmware de medición de
// 1chan (firmware/tflm-esp-nn-arena, PR #68), validado en esta placa.
//
// Un solo modelo preparado a la vez. Al cambiar de modelo o de modo se destruye el
// intérprete y se crea otro sobre la misma arena:
// - observación y benchmark: MicroInterpreter sin perfilador (como la medición «A» de 1chan);
// - inspección: con un perfilador de ciclos por operador (MicroProfilerInterface).
#include <inttypes.h>
#include <stdio.h>
#include <string.h>

#include <new>

#include "esp_cpu.h"
#include "mbedtls/sha256.h"
#include "ny_plataforma.h"
#include "sdkconfig.h"
#include "tensorflow/lite/micro/micro_interpreter.h"
#include "tensorflow/lite/micro/micro_mutable_op_resolver.h"
#include "tensorflow/lite/micro/micro_profiler_interface.h"
#include "tensorflow/lite/micro/schema/schema_generated.h"

#ifndef NY_ARENA_BYTES
#define NY_ARENA_BYTES 245760
#endif

extern "C" {
extern const uint8_t ny_in0_modelo[], ny_in0_modelo_fin[];
extern const uint8_t ny_vww2_modelo[], ny_vww2_modelo_fin[];
extern const uint8_t ny_pd_modelo[], ny_pd_modelo_fin[];
extern const uint8_t ny_ck2c3_modelo[], ny_ck2c3_modelo_fin[];
extern const uint8_t ny_ck4c5_modelo[], ny_ck4c5_modelo_fin[];
extern const uint8_t ny_ck8c5_modelo[], ny_ck8c5_modelo_fin[];
extern const uint8_t ny_wvanas_modelo[], ny_wvanas_modelo_fin[];
extern const uint8_t ny_wvapi_modelo[], ny_wvapi_modelo_fin[];
extern const uint8_t ny_wvben_modelo[], ny_wvben_modelo_fin[];
extern const uint8_t ny_wvhal_modelo[], ny_wvhal_modelo_fin[];
extern const uint8_t ny_wvsamy_modelo[], ny_wvsamy_modelo_fin[];
extern const uint8_t ny_wvymac_modelo[], ny_wvymac_modelo_fin[];
extern const uint8_t ny_nuta_modelo[], ny_nuta_modelo_fin[];
extern const uint8_t ny_nubg_modelo[], ny_nubg_modelo_fin[];
}

namespace {

struct Modelo {
  const char* nombre;
  const uint8_t* ini;
  const uint8_t* fin;
  uint8_t sha256[32];
};

// Los nombres son los de 1chan (PR #68) y los de lab/modelos/*.json.
Modelo g_modelos[] = {
    {"mcunet-in0", ny_in0_modelo, ny_in0_modelo_fin, {}},
    {"micronets-vww2-oficial", ny_vww2_modelo, ny_vww2_modelo_fin, {}},
    {"person-detect-tflm", ny_pd_modelo, ny_pd_modelo_fin, {}},
    {"colabnas-k2-c3", ny_ck2c3_modelo, ny_ck2c3_modelo_fin, {}},
    {"colabnas-k4-c5", ny_ck4c5_modelo, ny_ck4c5_modelo_fin, {}},
    {"colabnas-k8-c5", ny_ck8c5_modelo, ny_ck8c5_modelo_fin, {}},
    {"wv-anas-benalla", ny_wvanas_modelo, ny_wvanas_modelo_fin, {}},
    {"wv-apighetti", ny_wvapi_modelo, ny_wvapi_modelo_fin, {}},
    {"wv-benx13", ny_wvben_modelo, ny_wvben_modelo_fin, {}},
    {"wv-mohammad-hallaq", ny_wvhal_modelo, ny_wvhal_modelo_fin, {}},
    {"wv-samy", ny_wvsamy_modelo, ny_wvsamy_modelo_fin, {}},
    {"wv-ymac", ny_wvymac_modelo, ny_wvymac_modelo_fin, {}},
    {"nanou-tinyagri", ny_nuta_modelo, ny_nuta_modelo_fin, {}},
    {"nanou-botanicgarden", ny_nubg_modelo, ny_nubg_modelo_fin, {}},
};
constexpr int kNumModelos = sizeof(g_modelos) / sizeof(g_modelos[0]);

// Arena estática en RAM interna, alineada a 16 B: igual que en el firmware de 1chan.
alignas(16) uint8_t g_arena[NY_ARENA_BYTES];

// Los 12 operadores del firmware de 1chan (main.cc, Registrar), en el mismo orden, más
// ResizeNearestNeighbor al final (Nano-U).
using Resolver = tflite::MicroMutableOpResolver<13>;
Resolver g_resolver;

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

alignas(tflite::MicroInterpreter) uint8_t g_mem_interprete[sizeof(tflite::MicroInterpreter)];
tflite::MicroInterpreter* g_interprete = nullptr;
bool g_con_perfil = false;

// Mensajes de TFLM: DebugLog escribe en stderr; en esta tarea, stderr apunta aquí.
char g_msj[2048];
size_t g_msj_n = 0;
size_t g_msj_perdidos = 0;

int EscribirMensaje(void*, const char* buf, int n) {
  for (int i = 0; i < n; i++) {
    if (g_msj_n < sizeof(g_msj)) {
      g_msj[g_msj_n++] = buf[i];
    } else {
      g_msj_perdidos++;
    }
  }
  return n;
}

void Destruir() {
  if (g_interprete != nullptr) {
    g_interprete->~MicroInterpreter();
    g_interprete = nullptr;
  }
}

int32_t Tipo(TfLiteType t) {
  switch (t) {
    case kTfLiteUInt8: return NY_TIPO_UINT8;
    case kTfLiteInt8: return NY_TIPO_INT8;
    case kTfLiteInt16: return NY_TIPO_INT16;
    case kTfLiteInt32: return NY_TIPO_INT32;
    case kTfLiteFloat32: return NY_TIPO_FLOAT32;
    default: return NY_TIPO_OTRO;
  }
}

void Describir(const TfLiteTensor* t, NyTensorC* o) {
  memset(o, 0, sizeof(*o));
  o->tipo = Tipo(t->type);
  o->ndims = t->dims->size < NY_MAX_DIMS ? t->dims->size : NY_MAX_DIMS;
  for (int k = 0; k < o->ndims; k++) o->dims[k] = t->dims->data[k];
  o->bytes = static_cast<uint32_t>(t->bytes);
  // Solo cuantización por tensor (una escala): la de entrada y salida de estos modelos.
  const auto* q = static_cast<const TfLiteAffineQuantization*>(t->quantization.params);
  if (t->quantization.type == kTfLiteAffineQuantization && q != nullptr && q->scale != nullptr &&
      q->scale->size == 1) {
    o->cuantizado = 1;
    o->escala = t->params.scale;
    o->punto_cero = t->params.zero_point;
  }
}

}  // namespace

extern "C" void ny_tflm_iniciar(void) {
  g_resolver.AddAdd();
  g_resolver.AddAveragePool2D();
  g_resolver.AddConv2D();
  g_resolver.AddDepthwiseConv2D();
  g_resolver.AddPad();
  g_resolver.AddReshape();
  g_resolver.AddSoftmax();
  g_resolver.AddFullyConnected();
  g_resolver.AddQuantize();
  g_resolver.AddDequantize();
  g_resolver.AddMean();
  g_resolver.AddMaxPool2D();
  g_resolver.AddResizeNearestNeighbor();  // lo necesita Nano-U
  // SHA-256 de lo que realmente hay en la flash (el host lo compara con el contrato).
  for (auto& m : g_modelos) {
    mbedtls_sha256(m.ini, static_cast<size_t>(m.fin - m.ini), m.sha256, 0);
  }
  FILE* f = fwopen(nullptr, EscribirMensaje);
  if (f != nullptr) {
    setvbuf(f, nullptr, _IONBF, 0);
    stderr = f;  // solo en esta tarea (reent de newlib por tarea)
  }
}

extern "C" int32_t ny_tflm_num_modelos(void) { return kNumModelos; }

extern "C" int32_t ny_tflm_modelo(int32_t i, NyModeloC* out) {
  if (i < 0 || i >= kNumModelos) return NY_E_MODELO;
  out->nombre = g_modelos[i].nombre;
  out->bytes = static_cast<uint32_t>(g_modelos[i].fin - g_modelos[i].ini);
  memcpy(out->sha256, g_modelos[i].sha256, 32);
  return NY_OK;
}

extern "C" int32_t ny_tflm_preparar(int32_t i, int32_t perfilar, NyPreparadoC* out) {
  if (i < 0 || i >= kNumModelos) return NY_E_MODELO;
  Destruir();
  const tflite::Model* modelo = tflite::GetModel(g_modelos[i].ini);
  if (modelo->version() != TFLITE_SCHEMA_VERSION) return NY_E_ESQUEMA;
  g_con_perfil = perfilar != 0;
  g_perfil.activo = false;
  g_perfil.n = 0;
  // Arena a cero: misma corrección del arnés que en firmware/tflm-esp-nn-arena (commit 6fbf175).
  // AllocateNodeAndRegistrations() no pone a cero node_and_registrations; si AllocateTensors()
  // falla a medias, ~MicroInterpreter() desreferencia un registration->free basura (bucle de
  // reinicios LoadProhibited). Ver docs/model-analysis/mcu-fase1-3chan.md §3.1. TFLM no se modifica.
  memset(g_arena, 0, NY_ARENA_BYTES);
  g_interprete = new (g_mem_interprete) tflite::MicroInterpreter(
      modelo, g_resolver, g_arena, NY_ARENA_BYTES, nullptr, g_con_perfil ? &g_perfil : nullptr);
  if (g_interprete->AllocateTensors() != kTfLiteOk) {
    Destruir();
    return NY_E_ASIGNAR;
  }
  if (g_interprete->inputs_size() != 1 || g_interprete->outputs_size() != 1) {
    Destruir();
    return NY_E_TENSORES;
  }
  memset(out, 0, sizeof(*out));
  Describir(g_interprete->input(0), &out->entrada);
  Describir(g_interprete->output(0), &out->salida);
  out->operadores = modelo->subgraphs()->Get(0)->operators()->size();
  out->arena_usada = static_cast<uint32_t>(g_interprete->arena_used_bytes());
  out->arena_total = NY_ARENA_BYTES;
  out->perfil = g_con_perfil ? 1 : 0;
  return NY_OK;
}

extern "C" int32_t ny_tflm_invocar(const uint8_t* entrada, size_t n, uint32_t* ciclos_invoke) {
  if (g_interprete == nullptr) return NY_E_NO_PREPARADO;
  TfLiteTensor* in = g_interprete->input(0);
  if (n != in->bytes) return NY_E_TAMANO;
  memcpy(in->data.raw, entrada, n);
  g_perfil.n = 0;
  g_perfil.activo = g_con_perfil;
  const uint32_t c0 = esp_cpu_get_cycle_count();
  const TfLiteStatus s = g_interprete->Invoke();
  const uint32_t c1 = esp_cpu_get_cycle_count();
  g_perfil.activo = false;
  *ciclos_invoke = c1 - c0;
  return s == kTfLiteOk ? NY_OK : NY_E_INVOKE;
}

extern "C" const uint8_t* ny_tflm_salida(size_t* n) {
  if (g_interprete == nullptr) {
    *n = 0;
    return nullptr;
  }
  const TfLiteTensor* o = g_interprete->output(0);
  *n = o->bytes;
  return reinterpret_cast<const uint8_t*>(o->data.raw);
}

extern "C" int32_t ny_tflm_perfil_n(void) { return g_con_perfil ? g_perfil.n : 0; }

extern "C" int32_t ny_tflm_perfil_op(int32_t k, const char** op, uint32_t* ciclos) {
  if (!g_con_perfil || k < 0 || k >= g_perfil.n) return NY_E_MODELO;
  *op = g_perfil.tag[k];
  *ciclos = g_perfil.fin[k] - g_perfil.ini[k];
  return NY_OK;
}

extern "C" size_t ny_tflm_mensajes(uint8_t* buf, size_t n) {
  if (g_msj_perdidos > 0 && g_msj_n + 48 < sizeof(g_msj)) {
    g_msj_n += snprintf(g_msj + g_msj_n, sizeof(g_msj) - g_msj_n, "[%u bytes de mensajes perdidos]\n",
                        static_cast<unsigned>(g_msj_perdidos));
    g_msj_perdidos = 0;
  }
  size_t k = g_msj_n < n ? g_msj_n : n;
  memcpy(buf, g_msj, k);
  memmove(g_msj, g_msj + k, g_msj_n - k);
  g_msj_n -= k;
  return k;
}

extern "C" uint32_t ny_tflm_arena_total(void) { return NY_ARENA_BYTES; }

// Libera el intérprete y cede la arena a otro motor (Fase II, diseño §7.3). Tras esto,
// ny_tflm_invocar devuelve NY_E_NO_PREPARADO hasta el siguiente ny_tflm_preparar.
extern "C" uint8_t* ny_tflm_liberar(size_t* n) {
  Destruir();
  if (n != nullptr) *n = NY_ARENA_BYTES;
  return g_arena;
}

#if defined(CONFIG_COMPILER_OPTIMIZATION_PERF)
#define NY_OPT "perf(-O2)"
#elif defined(CONFIG_COMPILER_OPTIMIZATION_SIZE)
#define NY_OPT "size(-Os)"
#else
#define NY_OPT "otra"
#endif
#ifndef CONFIG_ESP_TFLITE_MICRO_USE_ESP_NN
#define CONFIG_ESP_TFLITE_MICRO_USE_ESP_NN 0
#endif
#ifdef CONFIG_NN_OPTIMIZED
#define NY_NN "optimizado"
#else
#define NY_NN "ansi_c"
#endif
#define NY_TXT2(x) #x
#define NY_TXT(x) NY_TXT2(x)

extern "C" const char* ny_tflm_opciones(void) {
  return "use_esp_nn=" NY_TXT(CONFIG_ESP_TFLITE_MICRO_USE_ESP_NN) ",esp_nn=" NY_NN ",opt=" NY_OPT
         ",arena_bytes=" NY_TXT(NY_ARENA_BYTES) ",dcache_kb=" NY_TXT(CONFIG_ESP32S3_DATA_CACHE_SIZE);
}
