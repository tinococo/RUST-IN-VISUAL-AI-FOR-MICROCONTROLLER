# Selección preliminar de modelos — Issues #5–#8 y #14

Se propone una ruta de dificultad creciente. La selección definitiva requiere revisión del equipo; no hay resultados medidos de inferencia en el ESP32-S3 todavía.

| Candidato | Fuente | Tarea | Decisión propuesta |
| --- | --- | --- | --- |
| Clasificador lineal INT8 | Diseño de control propio | BloodMNIST 28×28×3, 8 clases | Smoke test inicial, 18 824 parámetros (2 352×8+8), 18 816 MACs por imagen; no representa una arquitectura competitiva |
| MobileNet v1 person detection | [MicroFlow](https://github.com/matteocarnelos/microflow-rs), #16 | Presencia de personas | Probar ejemplo oficial y luego D1/D2 con preprocesamiento exacto |
| ColabNAS k=4 | [Wake Vision Model Zoo](https://wakevision.ai/) | Presencia de personas | Candidato compacto; verificar archivo, operadores y licencia |
| MCUNet / MCUNetV2 | [MCUNet](https://arxiv.org/abs/2007.10319), [MCUNetV2](https://arxiv.org/abs/2110.15352) | Clasificación | Candidato de comparación; patch-based inference no equivale a soporte automático en MicroFlow |
| MicroNets | [MicroNets](https://arxiv.org/abs/2010.11267) | Clasificación | Candidato; elegir versión específica |
| TinyissimoYOLO | [DOI](https://doi.org/10.1109/ACCESS.2024.3404878) | Detección de objetos | Etapa posterior D4/D5; verificar operadores y NMS |
| Nano-U | [arXiv](https://arxiv.org/abs/2605.10210) | Segmentación | Candidato de literatura pendiente de verificar en profundidad |

## Motor de inferencia

MicroFlow genera Rust mediante una procedural macro a partir de TFLite cuantizado. Se inspeccionó el commit upstream 89ad16ddab98913126909965151127d744a92572: soporta FullyConnected, Conv2D, DepthwiseConv2D, AveragePool2D, Reshape, Softmax y Transpose en el parser. El ejemplo ESP32 upstream configura el ESP32 original, no el ESP32-S3. El motor usa buffers tipados y no garantiza que las activaciones se asignen en PSRAM. Verificar stack y heap independientemente.

TensorFlow Lite Micro (TFLM) será el baseline C++ propuesto; el intérprete TFLite en Python solo es referencia numérica inicial, no un benchmark embebido C++. No atribuir diferencias de rendimiento al lenguaje si cambian kernels, compiladores, precisión o configuración.

El modelo de control solo utiliza FullyConnected, entrada 1×2352 y salida 1×8; el script exige INT8 y cuantización por tensor. Esta decisión es provisional para comprobar el pipeline, no cierra el análisis de arquitecturas.
