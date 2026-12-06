# Fase I en el ESP32-S3: arena, equivalencia y tiempos de 11 modelos (1chan)

Issue #18. Medición física, en la placa COM12 (ESP32-S3 WROOM-1, 16 MB de flash, 8 MB de PSRAM octal, MAC `ac:27:6e:aa:e9:1c`), de los 11 modelos de las familias de 1chan que faltaban: `mcunet-in1`, `mcunet-in2`, `mcunet-in3`, `mcunet-in4`, `mcunet-vww0-oficial`, `mcunet-vww1-oficial`, `mcunet-vww2-oficial`, `micronets-vww3-oficial`, `micronets-vww4-oficial`, `proxyless-w03-r176` y `tinyengine-mcunetv2-large`. Sigue el protocolo del PR #71 ([`protocolo-experimentos-fisicos.md`](protocolo-experimentos-fisicos.md)) con el firmware del PR #68 ([`mcu-arena-tflm-esp32s3.md`](mcu-arena-tflm-esp32s3.md)), generalizado para recibir la lista de modelos como parámetro de build.

## 1. Predicciones (escritas antes de medir)

Esta sección y `results/mcu-fase1-1chan/predicciones.csv` se fijaron en un commit propio antes de flashear el firmware. Ninguna cifra de esta sección se ha ajustado después.

**Arena.** Para cada modelo, con ESP-NN y la caché de datos de 64 KB:

- `arena_used_bytes()` de `MicroInterpreter` justo después de `AllocateTensors()` = `requisito_final_B` de `results/arena-tflm-persistente/arena-minima-por-modelo.csv` (PR #64).
- *head* de `RecordingMicroInterpreter` (`GetNonPersistentUsedBytes()`) = `arena_greedy_64K_B` de `results/arena-tflm-esp-nn/arena-por-modelo.csv` (PR #59).
- Cola de `MicroInterpreter` (`arena_used_bytes()` − *head*) = `cola_persistente_final_B` (PR #64).
- Arena mínima (bisección en pasos de 16 B) = `arena_minima_estimada_B` (PR #64).

| Modelo | Configuración | *head* #59 (B) | `arena_used_bytes` #64 (B) | Mínima #64 (B) |
|---|---|---:|---:|---:|
| mcunet-in1 | RAM interna | 153 728 | 223 180 | 223 184 |
| mcunet-vww0-oficial | RAM interna | 111 360 | 165 676 | 165 680 |
| mcunet-vww1-oficial | RAM interna | 161 472 | 224 748 | 224 752 |
| micronets-vww3-oficial | RAM interna | 194 032 | 252 796 | 252 800 |
| micronets-vww4-oficial | RAM interna | 131 328 | 185 564 | 185 568 |
| mcunet-in2 | PSRAM | 453 600 | 540 812 | 540 816 |
| mcunet-in3 | PSRAM | 449 728 | 536 492 | 536 496 |
| mcunet-in4 | PSRAM | 662 208 | 772 140 | 772 144 |
| mcunet-vww2-oficial | PSRAM | 304 064 | 398 124 | 398 128 |
| proxyless-w03-r176 | PSRAM | 388 992 | 462 876 | 462 880 |
| tinyengine-mcunetv2-large | PSRAM | 2 451 840 | 2 602 840 | 2 602 848 |

**Equivalencia (F1).** La salida del dispositivo es idéntica byte a byte a la de TFLite en host (`tf.lite.Interpreter`, `BUILTIN_REF`, TensorFlow 2.15.1) en todos los casos, con la arena normal y con la mínima, en las 3 invocaciones de cada caso y en los dos arranques. Para `tinyengine-mcunetv2-large`, cuya interfaz es float32, la predicción es la misma igualdad de bytes.

**Tiempos.** Sin predicción: solo medición. No se comparan con tiempos de host.

**Configuraciones.** La RAM interna disponible para una arena estática es de unos 259 KB con IDF v5.5.4 y esta configuración (`docs/model-analysis/mcu-arena-tflm-esp32s3.md`: 256 KiB desbordan `dram0_0_seg` por 3016 B). Los cinco modelos con arena prevista ≤ 252 800 B se miden con una arena estática de 256 000 B en RAM interna. Los seis restantes (incluidos `mcunet-vww2-oficial` y `proxyless-w03-r176`, que también superan la RAM interna) se miden con la arena de 3 145 728 B en PSRAM (`NY_ARENA_PSRAM=1`). **Los tiempos de las dos configuraciones no son comparables entre sí.**
