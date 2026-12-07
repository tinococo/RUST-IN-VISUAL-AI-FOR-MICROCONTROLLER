// Sonda de tamaños y alineaciones de las estructuras que TFLM coloca en el arena.
//
// Se compila (solo -c, sin enlazar) con el toolchain de Xtensa del ESP32-S3 desde
// scripts/vision/arena_tflm_persistente.py. Cada constante `nyp_<nombre>` queda en
// .rodata del objeto y el script la lee con `xtensa-esp32s3-elf-nm` y
// `xtensa-esp32s3-elf-objdump -s -j .rodata`. Así los tamaños son los del destino
// (Xtensa LX7, 32 bits) y no una suposición del host.
//
// Fuentes de solo lectura: tflite-micro c30ea54c (cabeceras con el mismo blob de Git
// que la copia de esp-tflite-micro 131773e6) y el glue de esp-tflite-micro 131773e6.
// Las estructuras locales a un espacio de nombres anónimo de un .cc no se pueden
// incluir; se replican aquí campo a campo con la cita de su definición original.

#include <cstddef>
#include <cstdint>
#include <new>
#include <memory>

#include "tensorflow/lite/micro/c/builtin_op_data.h"
#include "tensorflow/lite/micro/c/common.h"
#include "tensorflow/lite/micro/micro_common.h"
#include "tensorflow/lite/micro/micro_arena_constants.h"
#include "tensorflow/lite/micro/micro_allocator.h"
#include "tensorflow/lite/micro/micro_allocation_info.h"
#include "tensorflow/lite/micro/arena_allocator/single_arena_buffer_allocator.h"
#include "tensorflow/lite/micro/flatbuffer_conversions.h"
#include "tensorflow/lite/micro/kernels/conv.h"
#include "tensorflow/lite/micro/kernels/depthwise_conv.h"
#include "tensorflow/lite/micro/kernels/fully_connected.h"
#include "tensorflow/lite/micro/kernels/add.h"
#include "tensorflow/lite/micro/kernels/mul.h"
#include "tensorflow/lite/micro/kernels/pad.h"
#include "tensorflow/lite/micro/kernels/pooling.h"
#include "tensorflow/lite/micro/kernels/quantize.h"
#include "tensorflow/lite/micro/kernels/reduce.h"
#include "tensorflow/lite/micro/kernels/softmax.h"
#include "tensorflow/lite/micro/kernels/dequantize.h"
#include "tensorflow/lite/micro/kernels/strided_slice.h"
#include "tensorflow/lite/micro/kernels/internal/types.h"

// GreedyMemoryPlanner::per_buffer_size() suma tamaños de tipos anidados privados
// (greedy_memory_planner.h:101-109). Para evaluarla como constante se abre el
// acceso solo para esta cabecera; no cambia la disposición en memoria.
#define private public
#include "tensorflow/lite/micro/memory_planner/greedy_memory_planner.h"
#undef private

namespace nyp {
using namespace tflite;
using namespace tflite::micro;

// Réplica de micro_allocator.cc:60-79 (clase en espacio de nombres anónimo).
class MicroBuiltinDataAllocator : public TfLiteBridgeBuiltinDataAllocator {
 public:
  explicit MicroBuiltinDataAllocator(IPersistentBufferAllocator* p)
      : persistent_allocator_(p) {}
  void* Allocate(size_t size, size_t alignment_hint) override {
    return persistent_allocator_->AllocatePersistentBuffer(size, alignment_hint);
  }
  void Deallocate(void*) override {}

 private:
  IPersistentBufferAllocator* persistent_allocator_;
  TF_LITE_REMOVE_VIRTUAL_DELETE
};

// Réplica de esp_nn/conv.cc:40-45 y esp_nn/depthwise_conv.cc:39-44 (con -DESP_NN).
struct ConvNodeData {
  OpDataConv op_data;
  int buffer_idx;
};
// Réplica de esp_nn/softmax.cc:43-48 (con -DESP_NN).
struct SoftmaxNodeData {
  SoftmaxParams op_data;
  int buffer_idx;
};
// Réplica de esp_nn/quantize.cc:37-41 (con -DESP_NN).
struct QuantizeLutData {
  OpDataQuantizeReference base;
  int8_t lut[256];
  bool lut_valid;
};

constexpr unsigned PerBufferSize() {
  return sizeof(GreedyMemoryPlanner::BufferRequirements) + sizeof(int) + sizeof(int) +
         sizeof(GreedyMemoryPlanner::ListEntry) + sizeof(int);
}
}  // namespace nyp

#define NYP(nombre, tipo)                                                     \
  extern "C" const unsigned nyp_sizeof_##nombre = sizeof(tipo);             \
  extern "C" const unsigned nyp_alignof_##nombre = alignof(tipo);

// Estructuras del intérprete y del allocator.
NYP(TfLiteEvalTensor, TfLiteEvalTensor)
NYP(TfLiteTensor, TfLiteTensor)
NYP(TfLiteNode, TfLiteNode)
NYP(TFLMRegistration, TFLMRegistration)
NYP(NodeAndRegistration, tflite::NodeAndRegistration)
NYP(ScratchBufferHandle, tflite::ScratchBufferHandle)
NYP(ScratchBufferRequest, tflite::internal::ScratchBufferRequest)
NYP(SubgraphAllocations, tflite::SubgraphAllocations)
NYP(AllocationInfo, tflite::AllocationInfo)
NYP(MicroAllocator, tflite::MicroAllocator)
NYP(SingleArenaBufferAllocator, tflite::SingleArenaBufferAllocator)
NYP(GreedyMemoryPlanner, tflite::GreedyMemoryPlanner)
NYP(MicroBuiltinDataAllocator, nyp::MicroBuiltinDataAllocator)
NYP(TfLiteAffineQuantization, TfLiteAffineQuantization)
NYP(TfLiteIntArray, TfLiteIntArray)
NYP(int, int)
NYP(size_t, size_t)
NYP(puntero, void*)
// Datos de builtin (flatbuffer_conversions.cc, Allocate<T>()).
NYP(TfLiteConvParams, TfLiteConvParams)
NYP(TfLiteDepthwiseConvParams, TfLiteDepthwiseConvParams)
NYP(TfLitePoolParams, TfLitePoolParams)
NYP(TfLiteAddParams, TfLiteAddParams)
NYP(TfLiteMulParams, TfLiteMulParams)
NYP(TfLiteReshapeParams, TfLiteReshapeParams)
NYP(TfLiteResizeNearestNeighborParams, TfLiteResizeNearestNeighborParams)
NYP(TfLiteSoftmaxParams, TfLiteSoftmaxParams)
NYP(TfLiteReducerParams, TfLiteReducerParams)
NYP(TfLiteFullyConnectedParams, TfLiteFullyConnectedParams)
NYP(TfLiteShapeParams, TfLiteShapeParams)
NYP(TfLiteStridedSliceParams, TfLiteStridedSliceParams)
NYP(TfLitePackParams, TfLitePackParams)
// Datos de operador (user_data) que piden los Init.
NYP(EspConvNodeData, nyp::ConvNodeData)
NYP(OpDataConv, tflite::micro::OpDataConv)
NYP(OpDataFullyConnected, tflite::micro::OpDataFullyConnected)
NYP(OpDataPooling, tflite::micro::OpDataPooling)
NYP(OpDataAdd, tflite::micro::OpDataAdd)
NYP(OpDataMul, tflite::micro::OpDataMul)
NYP(PadOpData, tflite::micro::OpData)
NYP(OpDataReduce, tflite::micro::OpDataReduce)
NYP(EspSoftmaxNodeData, nyp::SoftmaxNodeData)
NYP(EspQuantizeLutData, nyp::QuantizeLutData)
NYP(OpDataQuantizeReference, tflite::micro::OpDataQuantizeReference)
NYP(DequantizeOpData, tflite::micro::DequantizeOpData)
// StridedSliceInit reserva sizeof(StridedSliceParams) (strided_slice_common.cc:128-131).
NYP(StridedSliceOpData, tflite::micro::StridedSliceParams)

extern "C" const unsigned nyp_valor_per_buffer_size = nyp::PerBufferSize();
extern "C" const unsigned nyp_valor_MicroArenaBufferAlignment =
    tflite::MicroArenaBufferAlignment();
