---
date: 2026-12-06
---

# Arena de TFLM con ESP-NN en QEMU y en el ESP32-S3

**Objetivo.** El usuario autorizó contrastar con una ejecución real las predicciones de arena de los PR #59 (*head*) y #64 (arena total) en `mcunet-in0`, `micronets-vww2-oficial` y `person-detect-tflm`. Primero en QEMU y después en el ESP32-S3 de COM12, con respaldo y restauración del firmware anterior (Issue #15). Detalle en [Arena de TFLM con ESP-NN en QEMU y ESP32-S3](../../model-analysis/mcu-arena-tflm-esp32s3.md).

<!-- more -->

## Qué se hizo

- Firmware ESP-IDF v5.5.4 en C++ (`firmware/tflm-esp-nn-arena/`) con esp-tflite-micro `131773e6` y esp-nn `9f16d67`, ambos por `override_path`. Los `.tflite` se embeben con `.incbin` desde su ruta y no entran en el repositorio.
- En cada ciclo, primero solo asignación: `arena_used_bytes()` con `MicroInterpreter`, el desglose de `RecordingMicroInterpreter` y la arena mínima por bisección. Después, las inferencias, con la comparación byte a byte con TFLite en host y los ciclos por operador.
- Registro de una línea por evento, `NY,1,<TIPO>,clave=valor`, documentado para NEUROYAMS LAB.
- Fixture nueva de `person-detect-tflm` con semilla 0. El modelo original no carga en TF 2.15.1 (`quantized_dimension must be in range [0, 1). Was 3`), así que la referencia de host se calcula sobre una copia reparada en memoria y se valida contra el modelo original ejecutado en ANSI C en QEMU.

## Resultados

- **QEMU, ESP-NN optimizado (emulación):** `arena_used_bytes()` = 164 044, 107 420 y 101 020 B. Coincide al byte con `requisito_final_B` del PR #64, y el *head*, la cola y la arena mínima coinciden también con los PR #59 y #64. La inferencia se detiene con `IllegalInstruction` en `ee.vldbc.16` (`esp_nn_conv_s8_mult8_1x1_esp32s3.S:325`), una instrucción PIE que el emulador no implementa.
- **QEMU, ANSI C:** dos ciclos completos. Las tres salidas son idénticas byte a byte a la referencia, lo que separa el fallo del emulador de un defecto del firmware.
- **Respaldo:** dos lecturas completas de 16 MB con el mismo SHA-256, `b0adebb99cea4ca817e64f3a50a437e3e1e11542e1d894af94ee7ad430847eee`, guardadas fuera del repositorio. El primer intento falló con `Access is denied` porque había un `espflash monitor` abierto por el usuario; se esperó a que lo cerrara.
- **Placa (medición, 6 ciclos):** `arena_used_bytes()` = 164 044, 107 420 y 101 020 B, el *head* = 87 040, 68 624 y 73 904 B y la arena mínima = 164 048, 107 424 y 101 024 B. Coinciden al byte con los PR #64 y #59: la predicción refutable no se refuta. La salida de ESP-NN optimizado es idéntica byte a byte a la referencia en los tres modelos. `Invoke()` tarda 54,3, 52,9 y 34,9 ms (mediana) a 240 MHz.
- **Restauración:** `espflash write-bin 0x0` con el respaldo. La relectura completa es idéntica al respaldo y la placa vuelve a imprimir `BENCH_TEST=PASS` (800/800).

## Limitaciones y próximos pasos

- QEMU 9.2.2 no ejecuta la inferencia con ESP-NN optimizado. Solo se documentó la primera instrucción PIE que no implementa.
- Hay una sola entrada por modelo: la equivalencia byte a byte no demuestra que ESP-NN sea bit-exacto con cualquier entrada.
- Son tres modelos; no se extrapola a los otros 15 de los PR #59 y #64.
- Próximo paso propuesto (pendiente de decisión del equipo): repetir la medición con los otros modelos de los PR #59 y #64 que quepan en RAM interna y con varias entradas por modelo.

## F1 y F2 en la placa (tarde del 2026-12-06, Issue #18)

- **F1 (protocolo del PR #71):** 96/96 casos idénticos byte a byte (`max_abs_dif=0`) con la arena normal y con la mínima, en 2 arranques con 3 repeticiones. El SHA-256 de los lotes de salidas del dispositivo es igual al de la referencia. F1 se repitió en todas las configuraciones de F2, incluida la que no usa ESP-NN, siempre con 0 discrepancias.
- **F2:** se midieron la base (al inicio y al final, sin deriva), sin ESP-NN (entre 27,6 y 92,4 veces más lento), la caché de datos de 32 KB (de +0,05 % a +0,49 % de ciclos) y la CPU a 160 MHz (a 240 MHz cada operador gasta entre un 0 % y un 41 % más de ciclos). La invocación en frío es la más lenta en todos los ciclos.
- **Respaldo del firmware de NEUROYAMS LAB:** SHA-256 `9d355683…97f1`, con dos lecturas idénticas. Al restaurarlo, la relectura es idéntica y la placa vuelve a imprimir `neuroyams-lab-fw-idf 0.2.0 … listo`.
- **Pendiente:** H2d-H2h, F3, la causa de un reinicio inesperado sin ESP-NN y la del SOFTMAX de ESP-NN, 23 veces más lento que el de TFLM en person-detect-tflm.
