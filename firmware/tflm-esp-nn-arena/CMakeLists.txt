# Firmware de medición de la arena de TFLite Micro con ESP-NN en el ESP32-S3.
# Las rutas a esp-tflite-micro, esp-nn y los modelos .tflite se toman de
# variables de entorno (véase README.md); los modelos no se copian al repositorio.
cmake_minimum_required(VERSION 3.16)

include($ENV{IDF_PATH}/tools/cmake/project.cmake)
project(tflm_esp_nn_arena)
