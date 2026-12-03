# TinyissimoYOLO V8: análisis inicial y validación FP32

**Sesión:** 2 de diciembre de 2026 (Perú). **Evidencia:** salidas de PowerShell y listado de arquitectura aportados por el operador. **Estado:** construcción, exportación e inferencia Rust FP32 validadas para una entrada sintética; benchmark host preliminar realizado. Entrenamiento, cuantización e implementación física pendientes. Refs #5, #6, #7, #8, #14, #17 y #18.

## Procedencia y alcance

- Referencia de partida [14]: *Flexible and Fully Quantized Lightweight TinyissimoYOLO for Ultra-Low-Power Edge Systems*, IEEE Access, 2024, [DOI](https://doi.org/10.1109/ACCESS.2024.3404878).
- Código upstream: [ETH-PBL/TinyissimoYOLO](https://github.com/ETH-PBL/TinyissimoYOLO/tree/19bea4bd1ea1e2c29a6ee6b14bd7494ce8c6ba25).
- Commit informado: 19bea4bd1ea1e2c29a6ee6b14bd7494ce8c6ba25. YAML: ultralytics/cfg/models/tinyissimo/tinyissimo-v8.yaml; escala b seleccionada por defecto.
- Se encontraron cuatro YAML (V1-small, V1, V5, V8), pero la búsqueda local de archivos .pt, .pth, .onnx y .tflite no devolvió pesos. Esto no prueba que no existan en otras publicaciones. Se construyó V8 con pesos inicializados aleatoriamente, no se entrenó ni se evaluó mAP. No está demostrada la equivalencia de esta variante posterior con una arquitectura exacta del artículo de 2024.
- Por decisión del usuario, Nano-U se deja para el final; la prioridad operativa pasa a TinyissimoYOLO, seguida provisionalmente de MCUBench y Wake Vision.

## Arquitectura

Entrada NCHW FP32 de 1×3×128×128. Veintitrés bloques principales numerados 0–22; Ultralytics reporta 225 capas según su propio criterio de conteo. Los bloques de backbone contienen Conv, BatchNorm, SiLU, C2f (bottlenecks) y SPPF. El neck combina upsampling por vecino más cercano, concatenaciones y C2f; la cabeza Detect tiene tres escalas, ramas de clasificación y regresión y DFL.

| Bloques backbone | Salida espacial y canales calculados a partir del listado |
| --- | --- |
| 0 | 16×64×64 |
| 1–2 | 24×32×32 |
| 3–4 | 48×16×16 |
| 5–6 | 96×8×8 |
| 7–9 | 192×4×4 |

La salida observada es [1,24,336]: 4 componentes de caja y 20 puntuaciones de clase por posición, antes del postprocesamiento de detecciones. Las posiciones corresponden a 16² + 8² + 4² = 336. El listado muestra DFL con 4 bins por componente, 16 canales de regresión antes de decodificar y 4 parámetros congelados. Los detalles de las coordenadas y las conexiones del neck deben verificarse contra el código y el grafo exportado.

## Complejidad

| Magnitud | Valor |
| --- | ---: |
| Parámetros totales PyTorch | 839392 |
| Parámetros entrenables | 839388 |
| Parámetros congelados | 4 |
| MACs nominales de Conv2d para 128×128 | 44901120 |
| Archivo ONNX FP32 | 3394104 bytes |
| Nodos ONNX | 313 |

Para cada Conv2d, MACs = número de elementos de salida × (canales de entrada / grupos) × altura del kernel × ancho del kernel. El hook suma los MACs de las convoluciones efectivamente llamadas. No contabiliza activaciones, pooling, movimientos de memoria ni todas las operaciones del grafo. Bajo la convención de dos FLOPs por MAC, las convoluciones representan 89.80224 MFLOPs nominales. El resumen de Ultralytics reportó 2.3 GFLOPs; no se ha confirmado su resolución de referencia, por lo que no se equiparan ambas cifras.

El almacenamiento teórico de 839392 parámetros a 4 bytes es 3357568 bytes; a 1 byte sería 839392 bytes. La segunda cifra no es el tamaño de un modelo INT8 real: pueden existir bias INT32, escalas, metadatos y parámetros con distinta precisión. No se ha medido el pico de activaciones ni el consumo de memoria en ESP32-S3.

## Grafo ONNX

| Operador | Nodos |
| --- | ---: |
| Conv | 64 |
| Mul | 60 |
| Sigmoid | 58 |
| Identity | 51 |
| Constant | 23 |
| Concat | 19 |
| Split | 9 |
| Add | 9 |
| Reshape | 5 |
| MaxPool | 3 |
| Resize | 2 |
| Div | 2 |
| Slice | 2 |
| Sub | 2 |
| Transpose | 1 |
| Softmax | 1 |
| Shape | 1 |
| Gather | 1 |
| Total | 313 |

Los nodos no equivalen a capas entrenables. SiLU puede descomponerse como x·sigmoid(x); la fusión Conv-BatchNorm, constantes y operaciones de forma requieren inspección del grafo para confirmar cada caso. El commit de MicroFlow estudiado anteriormente no garantiza soporte de este grafo. Se ejecutó tract-onnx en Windows para la validación host FP32 descrita más abajo; no se presupone que funcione en ESP32-S3.

## Validación numérica

Se exportó ONNX con opset 13, entrada fija de 128×128, sin simplificación solicitada y CPU, según el procedimiento suministrado al operador. Se generó una entrada aleatoria con torch.manual_seed(42), se evaluó el mismo tensor en PyTorch y ONNX Runtime CPU y se aplicó numpy.allclose con atol=1e-4 y rtol=1e-3.

- Error absoluto máximo: 7.6293945e-06.
- Error absoluto medio: 3.9749942e-08.
- PYTORCH_INFERENCE=PASS; ONNX_VALIDATION=PASS.
- SHA256 del ONNX informado: a88d3385d5e586d44664db1119e30bf776b8fae41067dd67ee7d448c65c7311e.
- Archivos generados por el procedimiento: input.f32 (1×3×128×128), reference_pytorch.f32 y reference_onnx.f32 (1×24×336), float32 little-endian. No se verificaron sus bytes ni hashes independientemente.

El primer resumen falló porque Model.info() no admite imgsz en esta versión. Se corrigió usando model.info(). La primera exportación falló por ausencia del módulo cpuinfo; se recomendó instalar py-cpuinfo y repetir, y la salida siguiente reportó éxito. No se confirmó la versión efectiva de las dependencias ni la ejecución exacta de la instalación. El tiempo de exportación de 0.5 s y el total de 1.9 s NO son latencias de inferencia.

## Validación host Rust FP32

El operador ejecutó el programa Rust con tract-onnx (versión solicitada 0.21.18, pendiente cotejar Cargo.lock). La entrada es la misma matriz NCHW de 49152 valores y la salida tiene forma [1,24,336], 8064 valores. La carga y optimización del grafo tomó 109.1819 ms; la primera inferencia tomó 5.2950 ms. Estas mediciones aisladas no son rendimiento sostenido.

| Métrica | Rust frente a ONNX Runtime | Rust frente a PyTorch |
| --- | ---: | ---: |
| Error absoluto máximo | 7.6293945312e-6 | 3.9715814637e-8 |
| Error absoluto medio | 2.8567950404e-8 | 1.4183029862e-8 |
| Valores fuera de tolerancia | 0 de 8064 | 0 de 8064 |

RUST_VALIDATION=PASS, según el criterio previamente definido: error absoluto ≤ 1e-4 + 1e-3 × valor absoluto de referencia. Es concordancia numérica para una entrada sintética, no exactitud de detección.

## Primer benchmark comparativo host

El procedimiento entregado realiza 30 warm-up y 300 inferencias por motor, de manera secuencial, con el mismo modelo y tensor FP32. Tract se ejecuta en Rust release; ONNX Runtime CPU se invoca mediante Python, con intra_op_num_threads=1, inter_op_num_threads=1 y ORT_SEQUENTIAL. La región cronometrada abarca model.run o session.run, respectivamente, y excluye carga del modelo, preprocesamiento, NMS y visualización. La clonación del tensor Rust ocurre antes de cronometrar. La interfaz Python y las diferencias entre motores impiden aislar el efecto del lenguaje. No se verificaron afinidad, clocks, temperatura, número efectivo de hilos de Tract, versiones efectivas ni RAM pico.

| Métrica | Tract (Rust) | ONNX Runtime (vía Python) |
| --- | ---: | ---: |
| Media (ms) | 4.517012333333334 | 1.326358 |
| Mínimo (ms) | 3.8796 | 1.2044 |
| Máximo (ms) | 6.4669 | 1.6562 |
| Desviación estándar poblacional (ms) | 0.3837888907735895 | 0.09239706400097353 |
| P50 (ms) | 4.5044 | 1.30225 |
| P95 (ms) | 5.13036 | 1.5317500000000002 |
| P99 (ms) | 5.677526999999996 | 1.6072799999999998 |
| Inferencias/s (recíproco de la media) | 221.3852711050822 | 753.9442593930146 |

Speedup Rust = media ONNX / media Rust = 0.2936361254123946. ONNX Runtime resulta aproximadamente 3.4056 veces más rápido en esta configuración; para igualar su media, Tract tendría que reducir su latencia alrededor de 70.64 %. No se ha demostrado una optimización de Rust ni una ventaja de C++ como lenguaje. Los datos se obtuvieron en Windows, no en el MCU. Las inferencias/s calculadas no son FPS de video medidos.

Se incorporan los programas suministrados en firmware/tinyissimo-tract y el exportador en scripts/vision/prepare_tinyissimoyolo.py; son reconstrucciones a partir del código compartido, no copias verificadas del disco del operador. La evidencia textual y el CSV agregado están en results/tinyissimoyolo-v8-rust-benchmark-2026-12-02.txt y results/tinyissimoyolo-v8-rust-benchmark-summary.csv. No se han recibido las 600 mediciones individuales, Cargo.lock ni hashes de los fixtures; no se inventan.

## Experimento 2: escalabilidad espacial FP32

Serie independiente del benchmark inicial. El procedimiento crea cuatro copias de una misma inicialización aleatoria de TinyissimoYOLO V8 (semilla PyTorch 42), exporta ONNX fijo por resolución y genera entradas sintéticas con NumPy. Se solicitan 30 warm-up y 300 mediciones por configuración y motor. Rust verifica forma, finitud y tolerancia atol=1e-4, rtol=1e-3 antes de medir; Python compara ONNX y PyTorch antes de medir. El operador remitió el resumen estadístico, no los logs de validación, MACs medidos, hashes ni CSV individuales de esta serie. No se afirma equivalencia exacta con los pesos del primer benchmark.

| Resolución | MACs Conv estimados (M) | Rust media (ms) | ONNX media (ms) | Rust p95 (ms) | ONNX p95 (ms) | Speedup Rust |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 96×96 | 25.25688 | 2.471875 | 0.876040 | 2.848715 | 1.067525 | 0.354403 |
| 128×128 | 44.90112 | 4.290218 | 1.393112 | 4.691575 | 1.656820 | 0.324718 |
| 192×192 | 101.02752 | 9.019166 | 2.945932 | 9.693475 | 3.604670 | 0.326630 |
| 256×256 | 179.60448 | 15.897503 | 4.800248 | 16.567065 | 5.374790 | 0.301950 |

Los MACs son estimaciones basadas en la cifra observada a 128×128 y el área de entrada; los hooks de las cuatro resoluciones requieren sus propios logs para confirmación. Al duplicar el lado de 128 a 256, el área crece 4×, la latencia media de Tract 3.71× y la de ONNX Runtime 3.45×. El modelo descriptivo T(N)≈aN²+b es una hipótesis razonable, no una ley verificada ni una atribución causal a kernels. La ventaja de ONNX Runtime oscila entre 2.82× y 3.31×; no constituye comparación aislada de lenguajes.

Resultados originales resumidos por el operador: results/tinyissimoyolo-v8-scaling.txt. CSV agregado: results/tinyissimoyolo-v8-scaling-summary.csv. Código reconstruido del chat: firmware/tinyissimo-tract/prepare_scaling.py, src/bin/scaling.rs y compare_scaling.py; no se ha ejecutado esta copia independientemente. Los datos representan inferencia host sintética, no FPS reales, detección, cuantización o rendimiento MCU. Próximo paso: profiling y pruebas de optimización controladas con idéntico modelo y entrada, preservando el baseline.

## Siguiente etapa

1. Fijar versiones efectivas de dependencias y hashes de los tres fixtures; verificar licencias.
2. Preservar Cargo.lock y las 600 mediciones originales; ampliar la validación Rust FP32 a entradas diversas y perfilar el coste de operadores. Repetir benchmarks controlados y contrastar con un ejecutable C++ nativo.
3. Obtener pesos entrenados o entrenar una variante reproducible, reservar test y medir mAP; incorporar postprocesamiento y NMS.
4. Cuantizar y validar operadores INT8; seleccionar estrategia de runtime embebido, estudiar buffers, kernels, memoria y optimizaciones estructurales con reentrenamiento cuando corresponda.
5. Medir Rust frente a C++ con el mismo modelo; evaluar videos y resoluciones conforme a #38 y repetir mediciones en ESP32-S3.

Registro original: [salida de terminal](https://github.com/tinococo/RUST-IN-VISUAL-AI-FOR-MICROCONTROLLER/blob/e62e0044eeab173ddabf4c219822145f5ce3060e/results/tinyissimoyolo-v8-onnx-2026-12-02.txt). No se publican pesos ni fixtures.
