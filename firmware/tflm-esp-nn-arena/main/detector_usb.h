#pragma once
#include "tensorflow/lite/micro/micro_op_resolver.h"
#include <stdint.h>
#include <stddef.h>

// Modelos que atiende el modo detector por USB. Un puntero nulo indica que el
// modelo no está embebido en esta compilación.
struct ny_modelos_detector {
  const uint8_t* swift;  // swift-yolo-person-192 (entrada int8 192x192)
  size_t swift_bytes;
  const uint8_t* te;     // tinyengine-detection (entrada float32 160x128)
  size_t te_bytes;
};

void ny_detector_usb(const ny_modelos_detector& modelos, const tflite::MicroOpResolver& resolver,
                     uint8_t* arena, size_t capacidad);
