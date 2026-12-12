# Análisis de modelos

Para cada candidato, documenta su grafo computacional, operadores, resolución de entrada, número de parámetros, quantization, requisitos de memoria, datos de entrenamiento, licencia y disponibilidad de implementación.

Se aprobaron tres clasificadores de persona para la Fase II (colabnas-k2-c3, wv-anas-benalla y wv-benx13; Issue #87) y el conteo de personas está en selección (Issue #90). Las cifras son de la placa salvo que se indique otra cosa. Evalúa la compatibilidad de operadores y la memoria máxima de activaciones por separado de los pesos del modelo.

## Prioridad actual

Las arquitecturas recientes ya se estudiaron (Fase I). Nano-U se analizó en la Fase I y es un modelo de segmentación de referencia. Separar las modificaciones de la red de las optimizaciones del motor Rust. El control lineal BloodMNIST y MobileNet V1 son controles de infraestructura y fidelidad, no objetivos centrales. Consulta la [selección preliminar](selection.md) y la [matriz comparativa](fase1-matriz-comparativa.md).

## Análisis disponibles

- [TinyissimoYOLO V8: arquitectura y validación ONNX FP32](tinyissimoyolo-v8.md).

### Fase I (ingeniería inversa, cerrada)

- [Matriz comparativa de cierre y propuesta de tres modelos](fase1-matriz-comparativa.md).
- [Inventario por dimensión de las familias de 1chan](fase1-inventario-1chan.md).
- [Fase I de 3chan: análisis estático, exactitud y predicciones](fase1-3chan.md).
- [Nano-U por dimensiones](fase1-nanou.md) y [el motor Rust de sus autores frente a TFLM + ESP-NN](fase1-nanou-motor-autores.md).
- [Kernel 1×1 de ESP-NN](kernels-esp-nn.md) y [despacho por capa](despacho-esp-nn.md).
- [Rutas depthwise lentas de ESP-NN](rutas-dw-esp-nn.md).
- [Arena de TFLM con scratch de ESP-NN](arena-tflm-esp-nn.md) y [cola persistente](arena-tflm-persistente.md).
- [Arena de TFLM con ESP-NN medida en el ESP32-S3](mcu-arena-tflm-esp32s3.md).
- [Fase I en el ESP32-S3 de 11 modelos (1chan)](mcu-fase1-1chan.md) y [de ColabNAS, Wake Vision y Nano-U (3chan)](mcu-fase1-3chan.md).
- [Reconstrucción de las arquitecturas de los papers](reconstruccion-arquitecturas-directas.md) y [universo de arquitecturas](universo-arquitecturas.md).
- [Inferencia por parches de MCUNetV2](inferencia-por-parches.md).
- [Validación en Rust de los TFLite](validacion-rust-tflite.md).
- [Estado de los modelos](estado-modelos.md) y [inventario físico](inventario-modelos.md).
- [STResNet y STYOLO (desde el artículo)](styolo-stresnet.md).

### Modelos de TinyissimoYOLO (en espera)

- [TinyissimoYOLO V8](tinyissimoyolo-v8.md), [reconstrucción](tinyissimo-v8-reconstruccion.md), [diagnóstico](tinyissimo-v8-diagnostico.md), [runtime medido](tinyissimo-v8-runtime.md), [simulación de arena](simulacion-arena-intervalos.md) y [perfil sin instrumentar](tinyissimo-perfil-sin-instrumentar.md).
- [Variantes V1, V1-small y V5](tinyissimo-variantes.md).

### Detectores para contar personas (Fase I de selección)

- [Selección rápida de un detector](detector-personas.md).

### Controles

- [MobileNet V1](mobilenet-v1.md) y [sus capas](mobilenet-v1-layers.csv).

### Fases II y III

- El diseño y el estado de los motores Rust están en [`docs/fase2/`](../fase2/estado-fase2-fase3.md).
- Las gráficas de resultados, con su script, están en [`results/graficas-matlab/`](../../results/graficas-matlab/).

