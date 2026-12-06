// Shim de host para el GreedyMemoryPlanner de TFLM.
//
// scripts/vision/arena_tflm_esp_nn.py lo compila con clang++, junto con
// upstream/tflite-micro/tensorflow/lite/micro/memory_planner/greedy_memory_planner.cc
// (tflite-micro c30ea54c, Apache-2.0). Ese archivo es idéntico por blob de Git al
// que incluye esp-tflite-micro 131773e6. Sirve para comprobar que la
// reimplementación en Python del script da los mismos offsets y el mismo
// GetMaximumMemorySize() que el código original.
//
// Los búferes se añaden en el mismo orden que CreatePlan (micro_allocator.cc:105-126):
// primero los tensores por índice y después los scratch por orden de petición.
#include "tensorflow/lite/micro/memory_planner/greedy_memory_planner.h"

#ifdef _WIN32
#define EXPORTAR __declspec(dllexport)
#else
#define EXPORTAR __attribute__((visibility("default")))
#endif

// greedy_memory_planner.cc solo usa MicroPrintf para diagnósticos; aquí no hace falta registrarlos.
void MicroPrintf(const char*, ...) {}

// Devuelve GetMaximumMemorySize() y escribe en offsets[] el offset de cada búfer.
// Códigos de error: -1 Init, -2 AddBuffer, -3 GetOffsetForBuffer, -4 solapamiento.
extern "C" EXPORTAR int planificar(int n, const int* tam, const int* primero,
                                   const int* ultimo, int* offsets,
                                   unsigned char* trabajo, int bytes_trabajo) {
  tflite::GreedyMemoryPlanner planificador;
  if (planificador.Init(trabajo, bytes_trabajo) != kTfLiteOk) return -1;
  for (int i = 0; i < n; ++i) {
    if (planificador.AddBuffer(tam[i], primero[i], ultimo[i]) != kTfLiteOk) return -2;
  }
  const int maximo = static_cast<int>(planificador.GetMaximumMemorySize());
  for (int i = 0; i < n; ++i) {
    if (planificador.GetOffsetForBuffer(i, &offsets[i]) != kTfLiteOk) return -3;
  }
  if (planificador.DoAnyBuffersOverlap()) return -4;
  return maximo;
}
