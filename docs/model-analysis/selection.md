# Selección preliminar de modelos — Issues #5–#8 y #14

> **Estado vigente (2026-12-12):** esta selección preliminar del 2 de diciembre está superada. Las decisiones actuales son: tres clasificadores de persona para las Fases II y III (colabnas-k2-c3, wv-anas-benalla y wv-benx13; Issue #87, PR #83), y el conteo de personas en selección (Issue #90). Ver la [matriz comparativa](fase1-matriz-comparativa.md).

## Reorientación del 2 de diciembre de 2026

La prioridad de NEUROYAMS es estudiar arquitecturas modernas de Visual AI para microcontroladores y diseñar optimizaciones estructurales y de inferencia en Rust, no limitarse a portar arquitecturas antiguas. Se priorizan las referencias de 2024–2026 de la bibliografía consolidada. La selección de variantes y el orden propuesto requieren revisión del equipo.

| Prioridad | Candidato | Fuente | Tarea y decisión propuesta |
| --- | --- | --- | --- |
| Final | Nano-U (2026) | [arXiv](https://arxiv.org/abs/2605.10210) | Segmentación de terreno; estudiar encoder-decoder, operadores, memoria y resolución; verificar implementación y reproducir antes de modificar |
| 1 | TinyissimoYOLO (2024) | [DOI](https://doi.org/10.1109/ACCESS.2024.3404878) | Detección de objetos; estudiar variantes cuantizadas, operadores, resolución y NMS |
| 2 | Variantes de MCUBench (2024) | [arXiv](https://arxiv.org/abs/2409.18866) | Seleccionar detectores concretos por evidencia de coste y rendimiento; MCUBench es un benchmark, no un modelo único |
| 3 | Wake Vision / ColabNAS k=4 | [Wake Vision Model Zoo](https://wakevision.ai/) | Presencia de personas; verificar variante, fecha, archivo, operadores, resolución y licencia |
| Complementaria | MCUNet / MCUNetV2 | [MCUNet](https://arxiv.org/abs/2007.10319), [MCUNetV2](https://arxiv.org/abs/2110.15352) | Clasificación y planificación de memoria; estudiar inferencia por parches |
| Complementaria | MicroNets | [MicroNets](https://arxiv.org/abs/2010.11267) | Clasificación; elegir versión específica si aporta evidencia comparable |
| Control secundario | MobileNet V1 person detection | [MicroFlow](https://github.com/matteocarnelos/microflow-rs) | Presencia de personas; validación host fallida numéricamente, en pausa como objetivo principal |
| Control de infraestructura | Clasificador lineal INT8 | Diseño propio | BloodMNIST 28×28×3, 8 clases; 18 824 parámetros (2 352×8+8), 18 816 MACs; ejecutado en ESP32-S3 |

MCU-MixQ (2026, DOI 10.1145/3803553) y Ariel-ML (2025, arXiv:2512.09800) se estudiarán como técnicas de cuantización y paralelización, no como arquitecturas visuales directamente comparables. STResNet/STYOLO (arXiv:2601.05364) queda como literatura complementaria por verificar, sin modificar las 20 referencias consolidadas.

## Criterios de estudio y selección

Para cada variante: fijar publicación, versión y commit; verificar licencia, pesos y dataset; reconstruir grafo, dimensiones, operadores, parámetros, MACs, cuantización, activaciones y presupuesto de memoria. Evaluar viabilidad en ESP32-S3 y reproducir la línea base antes de modificarla. Comparar modelos con tareas y métricas compatibles, no ordenar segmentación, clasificación y detección por una única métrica.

## Motor de inferencia

MicroFlow genera Rust mediante una procedural macro a partir de TFLite cuantizado. El commit upstream inspeccionado 89ad16ddab98913126909965151127d744a92572 soporta FullyConnected, Conv2D, DepthwiseConv2D, AveragePool2D, Reshape, Softmax y Transpose en el parser. El ejemplo ESP32 upstream configura el ESP32 original, no el ESP32-S3. El motor usa buffers tipados y no garantiza asignación de activaciones en PSRAM; verificar stack y heap. Para modelos recientes, estudiar extensiones upstream u otros motores Rust y validar operadores individualmente; no presuponer compatibilidad.

TensorFlow Lite Micro (TFLM) es el baseline C++ propuesto cuando sea compatible. TFLite Python es una referencia numérica, no un benchmark C++ embebido. No atribuir diferencias únicamente al lenguaje si cambian kernels, compiladores, precisión o configuración.

## Evidencia y estado

El control lineal solo utiliza FullyConnected, entrada 1×2352 y salida 1×8; exige INT8 y cuantización por tensor. Se registraron mediciones físicas en results/laboratorio/neuroyams-lab/2026-11-29-vision-control/esp32s3-vision-benchmark-2026-11-29.txt. MobileNet V1 compiló en Windows, pero PERSON_SMOKE=FAIL por discrepancias de 54 y 27 pasos de cuantización; ambas clases coincidieron. El diagnóstico queda pendiente y no debe ocultarse ni generalizarse a otros motores/modelos. Antes de reutilizar los kernels afectados en una arquitectura nueva, verificar su fidelidad numérica. TinyissimoYOLO V8 se construyó y exportó a ONNX FP32 con una entrada sintética y pesos sin entrenar; se verificó concordancia PyTorch/ONNX Runtime. Consulta el [análisis y registro](tinyissimoyolo-v8.md). Se validaron las 8064 salidas FP32 en Rust host para una entrada sintética. El benchmark preliminar reportó 4.517 ms en Tract y 1.326 ms en ONNX Runtime mediante Python. No se ha validado su rendimiento de detección ni ejecución en ESP32-S3. Nano-U se pospone para el final por decisión del usuario; la selección definitiva sigue pendiente de revisión del equipo.

Las evaluaciones incluyen el laboratorio virtual del Issue #38 y comparaciones físicas posteriores. El procesamiento bioinspirado es una línea futura.
