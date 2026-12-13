# Detector para contar personas: selección rápida (Fase I)

**Objetivo.** El usuario amplió el alcance para **contar personas**. Los modelos de las Fases II y III (colabnas-k2-c3, wv-anas-benalla y wv-benx13) son clasificadores binarios de persona o no persona, así que no pueden contar. Hace falta un **detector** (cajas o centroides) con estas condiciones:

**Actualización al 12 de diciembre de 2026.** La selección inicial se implementó como un prototipo en NEUROYAMS LAB. La sección 6 registra la validación en la ESP32-S3 y los resultados de los modos de envío. La inferencia del prototipo usa TFLM con ESP-NN en C++ y actúa como referencia para el trabajo Rust.

- pesos entrenados y una licencia utilizable;
- que se pueda ejecutar en el ESP32-S3 del laboratorio (240 MHz, 512 KB de SRAM, 8 MB de PSRAM y 16 MB de flash);
- que se pueda comparar en C/C++ y en Rust.

La selección documentada aquí se hizo el 9 de diciembre de 2026 y entonces no incluía mediciones físicas. La implementación de referencia y las mediciones posteriores se describen en la sección 6. No se modificó ningún artefacto de upstream.

Convención: **publicado** es lo que declara la fuente; **leído** es lo extraído del archivo o del código, con ruta y línea; **estimado** es una derivación nuestra. Aquí no hay nada **medido** en la placa.

Tabla completa con la columna `fuente`: `results/fases/fase1/detector-personas/candidatos.csv`.

## 1. Candidatos

| Candidato | Pesos y licencia | Formato y entrada | Parámetros / MAC (leídos) | Compatibilidad con TFLM y ESP-NN | Latencia publicada en el ESP32-S3 | Métrica publicada |
|---|---|---|---|---|---|---|
| **Swift-YOLO persona 192** (Seeed SSCMA) | Entrenados; **MIT** (model zoo) | TFLite INT8, 192×192 | 0,696 M / 89,0 M | 13 operadores *builtin*; 99,7 % del MAC en rutas SIMD | 608 ms (XIAO ESP32S3; runtime no declarado) | mAP50 91,6 % en su propio conjunto |
| Swift-YOLO Nano persona 192 | Entrenados; MIT | TFLite INT8, 192×192 | 1,76 M / 185,8 M | Mismo grafo; 100 % SIMD | 2 608 ms | mAP50 92,6 % |
| **ESP-DL `pedestrian_detect`** (pico_s8_v1) | Entrenados; **MIT**; dataset no publicado | `.espdl` (sin ONNX ni TFLite), 224×224 | 0,327 M / 67,7 M (solo Conv) | No aplica: es ESP-DL; hay que convertirlo | **113,3 ms** de modelo (+10,6 preproceso, +1,1 postproceso) | No publicada |
| `tinyengine-detection` (local) | Entrenados (la demo de personas lo usa); MIT; sin métrica | TFLite INT8, interfaz FLOAT32, 128×160 | 0,163 M / 18,3 M | 8 operadores *builtin*; 100 % SIMD | No publicada | No publicada |
| YOLO-Fastest 1.1 *body* | Entrenados; licencia YOLO de Darknet (dominio público); dataset no declarado | Darknet FP32, 320×320 | — | Hay que convertirlo y calibrarlo; LEAKY_RELU | No publicada | No publicada para *body* |
| PicoDet-S-LCNet-Pedestrian 192 | Entrenados; Apache-2.0; parte de los datos de entrenamiento es privada | Paddle, 192×192 | 1,16 M / 170 MFLOPs (publicados) | Hay que pasarlo por paddle2onnx y TFLite; HardSwish | No publicada | mAP 31,7 en COCO val2017 (persona) |
| ESP-DL yolo11n-320 / yolo26n-512 | Pesos de Ultralytics (**AGPL-3.0**) | `.espdl` | 2,6 M (YOLOv11n) | ESP-DL | 961,5 ms / 2 348,2 ms | mAP50-95 0,276 / 0,363 en COCO |
| Edge Impulse FOMO (proyectos 90689 y 121370) | BSD-3-Clause-Clear y Apache-2.0, según cada página | TFLite tras clonar el proyecto con cuenta | No publicado | No inspeccionado | 474 ms en un ESP32 (ESP-EYE), no en el S3 | Exactitud de 78-82 % con 98 y 366 imágenes |
| TinyissimoYOLO V1/V5/V8 | **Sin pesos entrenados**: `git ls-files` en `19bea4b` no contiene `.pt`, `.onnx` ni `.tflite`; sin LICENSE | ONNX con pesos aleatorios | Ver el manifiesto | — | — | — |

### 1.1 Evidencia por candidato

**Swift-YOLO persona (SSCMA).**

- **Metadatos:** `Seeed-Studio/sscma-model-zoo@67c5d10`, `detection/person/swift_yolo_192.json`. Contiene la licencia `"MIT"`, el dataset Roboflow `ssperson` v7, la salida `[2268, 6]` y la latencia en `xiao_esp32s3` de 608,0 ms. El archivo `LICENSES` del zoo extiende la MIT a los modelos preentrenados «si no se indica otra cosa».
- **Descarga:** de `files.seeedstudio.com` a `upstream/sscma-person-swift-yolo/`. Los md5 coinciden con los del JSON (`7c8836e8…` y `bee22bba…`).
- **Leído con `analizar_tflite.py`:**
    - 143 operadores: CONV_2D 60, MUL 18, CONCATENATION 17, ADD 13, PAD 6, TRANSPOSE 6, RESHAPE 6, PADV2 3, MAX_POOL_2D 3, LOGISTIC 3, SPLIT_V 3, QUANTIZE 3 y RESIZE_NEAREST_NEIGHBOR 2.
    - Sin depthwise.
    - La decodificación de las cajas con anclas (LOGISTIC, SPLIT_V y MUL/ADD sobre 3 × 756 celdas) está **dentro** del grafo. La NMS queda **fuera**.
    - Los 89,0 M de MAC concuerdan con los «Flops(M) 90,564» del JSON.

**ESP-DL `pedestrian_detect`.**

- **Fuente:** `espressif/esp-dl@28b6fa8`.
- **Licencia y latencia:** `models/pedestrian_detect/LICENSE` es MIT. La latencia está en `README.md:16`.
- **Umbrales:** `pedestrian_detect.hpp:9-10` (puntuación 0,7 y NMS 0,5).
- **Postproceso:** `pedestrian_detect.cpp:27-28` define `PicoPostprocessor` con pasos 8, 16 y 32. `dl_detect_pico_postprocessor.cpp:39-50` hace la integral DFL de 8 *bins* por lado, y la línea 84 llama a `nms()`.
- **Arquitectura:** según un empleado de Espressif en el issue espressif/esp-dl#181, es «una versión modificada» de PicoDet. En el issue #205, Espressif anunció el proyecto de entrenamiento `esp-detection`. Ese proyecto (`28de590`, **AGPL-3.0**, basado en Ultralytics) publica solo pesos de gatos, no de peatones.
- **Lectura del archivo:** con el nuevo `scripts/vision/leer_espdl.py`. El `.espdl` es un FlatBuffer «EDL2» sin cifrar con el esquema público `esp-dl/fbs_loader/espdl.fbs`.
    - Grafo: 114 nodos (Conv 84, de los que 25 son depthwise 3×3 o 5×5, con Relu o Linear fusionadas; Sigmoid 11, Mul 8, GlobalAveragePool 5, Concat 4 y Resize 2).
    - Salidas: `score{0,1,2}` y `bbox{0,1,2}` a 28×28, 14×14 y 7×7.
    - Cuantización por exponentes, no por escala y punto cero.

**`tinyengine-detection`.**

- **Uso como detector de personas:** `examples/detection_fpn.py:25` carga `assets/detection.tflite`. La demo `examples/openmv_person_detection/person_detection_demo.py:14` llama a `cexample.person_detection(img, 0.15)`. El parche de la demo usa `num_class 1` y `det_post_procesing`.
- **NMS:** en `TinyEngine/src/yoloOutput.c:80`.
- **Lo que no está:** ni la métrica ni el dataset. Ya consta que no es el detector del paper #16 ([reconstrucción](reconstruccion-arquitecturas-directas.md):423).

**Descartados como objetivo.**

- **YOLO de ESP-DL de 80 clases:** cerca de 1-2,3 s en el S3 y pesos AGPL-3.0.
- **FOMO:** los pesos solo se obtienen con cuenta, y los conjuntos tienen 98 y 366 imágenes.
- **TinyissimoYOLO:** sin pesos y en espera.
- **YOLO-Fastest *body* y PicoDet-Pedestrian:** quedan como **alternativas**. Tienen pesos y licencia permisiva, pero exigen una conversión no trivial (Darknet o Paddle a TFLite INT8, con calibración) y usan activaciones (LEAKY_RELU y HardSwish) cuyo soporte en ESP-NN no se ha verificado.

**No encontrado.** No se encontró ningún detector de personas para MCU de la literatura 2024-2026 que publique a la vez pesos y licencia. Las búsquedas devolvieron clasificadores (VWW), no detectores. Es un resultado negativo de una búsqueda acotada, no exhaustiva.

## 2. Despacho de ESP-NN y arena de TFLM (predicciones, no mediciones)

Se ejecutaron los scripts existentes con `--tflite`. La salida está en `results/fases/fase1/detector-personas/{estructura,despacho,arena}/`.

| Modelo | MAC | Rutas SIMD/asm (MAC) | C escalar | Arena *head* sin scratch | Con scratch de 64 KB |
|---|---:|---|---:|---:|---:|
| swift-yolo-person-192 | 89 015 040 | `3x3_staged` 44,8 %, `general_asm` 28,2 %, `1x1_batched` y `1x1_oc_panel` 25,8 %, `1x1_fallback` 1,1 % | 0,28 % | 301 120 B | **411 712 B** |
| swift-yolo-nano-person-192 | 185 776 128 | `3x3_staged` 40,0 %, `1x1` 31,4 %, `3x3_small_map` 20,0 %, `general_asm` 8,6 % | 0 % | 301 120 B | 411 712 B |
| tinyengine-detection | 18 296 320 | `1x1` 76,0 %, `im2col_s3` 12,1 %, `dw_kxk` 11,9 % | 0 % | 337 024 B | 337 024 B |

- **Arena interna.** La máxima del firmware de medición del PR #78 es de 254 448 B ([fase1-3chan](fase1-3chan.md):194). Con ese firmware, **los tres necesitan la arena en PSRAM**. En la placa, la PSRAM encareció los tiempos ×1,05-1,23 en tres modelos (H2e). En los tres, el pico está en un PAD temprano o en el scratch de la primera CONV_2D; reducirlo sería un cambio del runtime o de la política de memoria, que no se propone aquí.
- **Ciclos por MAC derivados de las latencias publicadas** (estimado, suponiendo 240 MHz):
    - ESP-DL `pedestrian_detect`: 113,3 ms → **0,40 c/MAC**, contando solo las Conv.
    - Swift-YOLO: 608 ms → 1,64 c/MAC.
    - Swift-YOLO Nano: 2 608 ms → 3,37 c/MAC.
    - Como referencia, en nuestra placa la ruta `3x3_staged` de ESP-NN se midió a 0,43-0,46 c/MAC y `1x1_batched` a 0,74 c/MAC ([matriz](fase1-matriz-comparativa.md):168 y 256).
    - Las cifras de Seeed y Espressif no declaran el mismo runtime, la ubicación de la memoria ni el arnés de medida que usamos nosotros: **no son comparables con nuestras mediciones**. Solo indican órdenes de magnitud. No se predice la latencia de Swift-YOLO en nuestro firmware porque la ruta `general_asm` (28 % del MAC) no tiene coste medido.

## 3. Recomendación (pendiente de aprobación)

Criterios, en orden: pesos entrenados y licencia, compatibilidad con TFLM y ESP-NN, latencia y memoria, y utilidad para contar personas en video.

1. **Principal: Swift-YOLO persona 192 (INT8).**
    - Es el único candidato con las cuatro cosas: pesos entrenados de una sola clase, licencia MIT declarada para los pesos, un TFLite INT8 listo para TFLM y una latencia publicada en un ESP32-S3.
    - El despacho estático pone el 99,7 % del MAC en rutas SIMD de ESP-NN.
    - Permite la comparación controlada que ya usamos: TFLM + ESP-NN (C/C++) frente a Rust con el mismo `.tflite`.
2. **Segundo, ligero: `tinyengine-detection`.**
    - Ya está en el inventario, es MIT y es la familia MCUNet (los controles).
    - Tiene 4,9 veces menos MAC que Swift-YOLO y solo 8 tipos de operador, de los que ya hay kernels Rust para CONV_2D, DEPTHWISE_CONV_2D, ADD, MAX_POOL_2D y PAD (`firmware/neuroyams-kernels`).
    - **Su exactitud no está publicada**; habría que medirla antes de darle valor como contador.

**Referencia externa, no objetivo: ESP-DL `pedestrian_detect`.**

- Es el más rápido publicado (113 ms, 0,40 c/MAC estimados) y nativo del S3. Sirve como «techo» del fabricante en C++: se puede medir con su propio ejemplo (`examples/pedestrian_detect`) sin convertir nada.
- Llevarlo a TFLM o a Rust exige convertir el `.espdl` y reproducir la cuantización por exponentes de ESP-DL, que es otra semántica de redondeo. Eso ya sería otro proyecto de equivalencia.

**Riesgos.**

- **Dataset de Swift-YOLO.** La licencia de Roboflow `ssperson` no se pudo verificar (HTTP 403). Su mAP50 se midió en ese conjunto propio, no en COCO, y no es comparable con otros.
- **Código de ModelAssistant.** La API de GitHub no detecta licencia en `9916d44`. La de los pesos sí está declarada (MIT).
- **Arena.** Con 411 712 B, la arena va a PSRAM.
- **Resolución.** Una entrada de 192×192 limita el conteo de personas pequeñas. Un *resize* desde una captura mayor no demuestra detección nativa en alta resolución.
- **Métrica de `tinyengine-detection`.** Hay que obtenerla nosotros.

## 4. Qué implicaría pasar por las Fases II y III

**Operadores nuevos en Rust** (los kernels actuales cubren CONV_2D, DEPTHWISE_CONV_2D, ADD, FULLY_CONNECTED, MAX_POOL_2D, PAD, MEAN y SOFTMAX).

- **Swift-YOLO:**
    - CONCATENATION, MUL, LOGISTIC (con LUT o con la semántica de TFLM), RESIZE_NEAREST_NEIGHBOR, PADV2, SPLIT_V, TRANSPOSE y QUANTIZE de s8 a s8.
    - RESHAPE, que es un alias sin cálculo.
    - Fuera del grafo, la **NMS**.
    - Además, el ADD con difusión de un escalar (pasos 99, 116 y 133) cae en el kernel de referencia de TFLM, no en ESP-NN.
- **`tinyengine-detection`:**
    - QUANTIZE de f32 a s8, DEQUANTIZE y RESIZE_NEAREST_NEIGHBOR.
    - La decodificación YOLOv3 (sigmoide y exponencial sobre 3 escalas) y la NMS, fuera del grafo.

**Equivalencia.** Salidas del grafo bit a bit frente a `BUILTIN_REF` y frente a TFLM + ESP-NN en la placa, con el mismo criterio de los PR #87 y #88. La NMS se valida aparte: con la misma lista de cajas, debe dar el mismo conjunto de cajas y el mismo conteo.

**Laboratorio (Fase III).** Conteo por fotograma en video, diferenciando la resolución de captura de la de entrada.

- **Validación del conteo:** error absoluto medio (MAE) del conteo por fotograma frente a las anotaciones, y mAP50 de la clase persona.
- **Datasets:**
    - MOT17: 21 secuencias de entrenamiento con verdad terreno pública. Su licencia es **CC BY-NC-SA 3.0** (verificada en motchallenge.net): sirve para investigación, pero no para uso comercial.
    - COCO val2017, subconjunto de personas: la licencia de sus anotaciones **no se verificó** en esta sesión.
- **Umbrales:** se fijan antes de medir. Se usarán los de cada fuente: 0,7 y 0,5 en ESP-DL; en Swift-YOLO, el JSON documenta el umbral de evaluación (0,001), no el de despliegue.

## 5. Limitaciones de la selección inicial y siguiente paso

**Limitaciones.**

- **Nada medido en la placa.** Las arenas y el despacho son predicciones estáticas, y las latencias son las publicadas por terceros.
- **Exactitudes no reproducidas.** El MAC de ESP-DL cuenta solo las Conv.
- **Búsqueda bibliográfica acotada.** Una búsqueda más amplia podría encontrar otros detectores de 2024-2026.

**Siguiente paso, si el usuario lo aprueba:**

1. Inventariar Swift-YOLO en el manifiesto.
2. Medir F1/F2 en la placa con la arena en PSRAM (coordinando COM12).
3. Medir el mAP50 y el MAE del conteo en el host con MOT17 y COCO para los dos candidatos.
4. Solo después, abrir la Fase II de los operadores nuevos.

## 6. Conteo en NEUROYAMS LAB y validación en la placa

El firmware detector ofrece Swift-YOLO persona 192 y `tinyengine-detection` sobre ESP32-S3 mediante TFLM y ESP-NN. La pestaña «Conteo de personas» de NEUROYAMS LAB recibe cuadros del video, muestra las cajas y el conteo, y registra las métricas de placa y transporte.

En el video de 1920×1080, los conteos de la placa coincidieron con la referencia del PC en los cuadros 0, 310 y 610. Swift-YOLO obtuvo 1, 1 y 3 personas. tinyengine obtuvo 5, 3 y 9. Las diferencias máximas de caja frente al PC fueron menores que 3,1×10⁻⁵ píxeles. El preprocesado completo en la placa tardó aproximadamente 8 ms para Swift-YOLO y 1 231 ms para tinyengine. La inferencia tomó alrededor de 442 ms y 155 ms, respectivamente.

El modo «reducido en PC» redimensiona localmente el cuadro con el algoritmo del firmware y envía solo la entrada reducida del detector. Para ambos modelos se midieron los mismos tres cuadros en modo reducido y completo. En los seis pares coincidieron exactamente el CRC32 de la entrada del modelo, el SHA-256 de las salidas, el RGB original y el conteo. La diferencia máxima entre las cajas reportadas fue 4,69×10⁻⁶ píxeles.

La evaluación host de referencia usó TFLite `BUILTIN_REF` sobre las 7 secuencias etiquetadas de MOT17 train (5 316 cuadros). Con los umbrales de despliegue de sus implementaciones de origen, Swift-YOLO obtuvo AP50 0,0351 y MAE del conteo 18,774 personas/cuadro (media real 21,12; predicha 2,35); tinyengine obtuvo AP50 0,1218 y MAE 16,142 (media predicha 5,01). Con los umbrales de evaluación de origen, AP50 fue 0,0503 para Swift-YOLO y 0,1909 para tinyengine. Son resultados host, con los umbrales y reglas de postproceso indicados por cada fuente; no se ajustaron para mejorar estas cifras ni se extrapolan a la placa. La evidencia completa y el barrido separado de umbrales están en `results/fases/fase1/detector-personas/conteo-host-2026-12-12/`.

| Modelo | Datos RGB enviados por cuadro reducido | Datos RGB enviados por cuadro completo | Tiempo total reducido por solicitud, mediana | Tiempo total completo por solicitud, mediana |
|---|---:|---:|---:|---:|
| Swift-YOLO persona 192 | 110 592 B | 6 220 800 B | 591,090 ms | 7 980,782 ms |
| tinyengine-detection | 61 440 B | 6 220 800 B | 526,599 ms | 8 002,480 ms |

Estas tasas por solicitud incluyen el preprocesado del modo, la transferencia USB, la inferencia y la respuesta de la placa. En una pasada consecutiva por los 620 cuadros desde la GUI, Swift-YOLO procesó 620/620 cuadros en 523,177 s (1,1851 cuadros/s) y tinyengine procesó 620/620 en 482,735 s (1,2844 cuadros/s). El tiempo de Swift es conservador: se midió desde el inicio del proceso GUI hasta escribir el archivo final, debido a un defecto del cronómetro interno que ya se corrigió; incluye inicialización y cierre. tinyengine usó el cronómetro interno de la GUI. La suma de tiempos por solicitud fue de 1,6920 y 1,9023 cuadros/s, respectivamente; esta métrica excluye la lectura y presentación del siguiente cuadro. Los JSON por cuadro y la procedencia del tiempo están en `results/laboratorio/neuroyams-lab/2026-12-12-conteo-puente/`.

Los resultados con capturas, las métricas por cuadro y los CRC están en el [informe del worktree `lab/conteo-personas`](https://github.com/tinococo/RUST-IN-VISUAL-AI-FOR-MICROCONTROLLER/tree/lab/conteo-personas/results/laboratorio/neuroyams-lab/2026-12-12-conteo-puente/README.md). El firmware se restauró a B3-v2 y la relectura de los 16 MB de flash coincidió con el respaldo de referencia, SHA-256 `E27B6BD24290B574B41281218479B3A5E9E13B5F1E80B63AB0EB0CA83532FB5C`.

El modelo Swift-YOLO usado tuvo SHA-256 `4bb86d233a2e5765e138972c2698cce46c27be0c076c94c81799ffb5f373b108`. tinyengine tuvo SHA-256 `ae2bf7c4d5a68def47db4c8181c051ad30d1d97ec7573555fd753faebe38ef53`. El firmware de conteo ejecuta el motor `tflm-esp-nn`; estas medidas validan la referencia C++ y el transporte USB. La equivalencia de un motor Rust para la salida de detección y el postprocesado de cajas sigue pendiente.
