---
date: 2026-12-05
---

# Arena de TFLM con los scratch de ESP-NN

**Objetivo.** Calcular para los 18 modelos TFLite del despacho de ESP-NN la sección no persistente del arena de TFLM en un ESP32-S3, incluidos los scratch de los kernels. La tarea es de la etapa E (Issues #15 y #6) y la propuso 3chan; la ejecutó el agente de apoyo (1chan) el 5 de diciembre de 2026. Es una simulación en host, no una medición. Detalle en [Arena de TFLM con los scratch de ESP-NN](../../model-analysis/arena-tflm-esp-nn.md).

<!-- more -->

**Archivos.**

- `scripts/vision/arena_tflm_esp_nn.py`: vidas y peticiones de scratch al estilo de TFLM, greedy de TFLM en Python, descomposición del pico y comparación con `comparacion.csv`.
- `scripts/vision/arena_tflm_esp_nn_scratch.c`: shim que llama a las funciones de ESP-NN 1.6.0 que calculan el scratch en S3, compiladas en el host.
- `scripts/vision/arena_tflm_esp_nn_planner.cc`: shim que ejecuta el `GreedyMemoryPlanner` original de TFLM.
- `results/runtime/arena-tflm-esp-nn/`: tres CSV y `procedencia.json`.
- `docs/model-analysis/arena-tflm-esp-nn.md` y una entrada en `mkdocs.yml`.

**Pasos y comandos.**

1. Se comparó el código: los archivos de planificación de `esp-tflite-micro@131773e6` tienen el mismo blob que los de `tflite-micro@c30ea54c`.
2. Se leyó el glue (`esp_nn/conv.cc`, `depthwise_conv.cc` y `softmax.cc`) y `reduce_common.cc` para saber qué operador pide scratch y con qué parámetros.
3. Se ejecutó `../.tflite-venv/Scripts/python.exe -I scripts/vision/arena_tflm_esp_nn.py`. Tarda unos 9 s en el host.

**Explicación técnica.** El scratch no se reimplementa. `esp_nn_scratch_sizes_esp32s3.c` es C puro, así que se compila con clang en una DLL y se llama con `ctypes`. Hay una DLL por tamaño de caché: con `-DCONFIG_ESP32S3_DATA_CACHE_SIZE=65536`, con `=32768` y sin la macro. El planificador se valida igual: `greedy_memory_planner.cc` se compila con clang++ y sus offsets se comparan con los de la versión en Python. Coinciden en los 18 modelos y en los cuatro escenarios. Este trabajo no incluye código Rust.

**Decisiones.**

- Se usan las funciones originales para que el tamaño sea el que calcula el firmware y no una copia de su aritmética.
- No se corrige `analizar_tflite.py` en este PR, para mantenerlo temático, como se acordó con 3chan.

**Resultados.**

- En 9 modelos el scratch no cambia la arena, porque el pico está en un `PAD`.
- En los otros 9, una depthwise con ruta s16 la fija:
    - MicroNet-VWW3: de 71 680 B a 194 032 B (×2,71);
    - Nano-U: de 76 800 B a 153 856 B;
    - person-detect: de 55 296 B a 73 904 B;
    - mcunet-in2: de 382 336 B a 453 600 B.
- Con scratch, el sobrecoste del greedy es 0 en los 18 modelos.
- La caché de 32 KB o 64 KB no cambia ningún scratch.
- `arena_greedy` de `analizar_tflite.py` desempata distinto que TFLM: subestima mcunet-in3 en 18 912 B y micronets-vww3 en 512 B.

**Limitaciones.** No es una medición en el ESP32-S3. Solo cubre el *head*: no incluye la cola persistente ni las tablas temporales de `Prepare`. El tamaño calculado es el que se pide, no el que usa el kernel.

**Próximos pasos.**

1. Corregir el desempate de `analizar_tflite.py` en un PR aparte.
2. Medir la arena real (`arena_used_bytes()`) en el ESP32-S3 con los modelos afectados.
3. Estimar la cola persistente.
