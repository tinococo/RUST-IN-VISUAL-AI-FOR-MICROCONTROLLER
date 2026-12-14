# Universo de arquitecturas visuales de los 20 papers

**Fecha:** 5 de diciembre de 2026. **Autor:** el agente de apoyo. **Issues:** #4, #5 y #6.

**Pregunta:** ¿qué arquitecturas neuronales visuales proponen y evalúan experimentalmente los 20 papers seleccionados por el equipo? ¿Cuáles tenemos ya entre los 35 TFLite y los 4 ONNX, cuáles son redundantes o auxiliares y cuáles faltan?

Esta página no selecciona arquitecturas definitivas. Delimita el universo de estudio para que el equipo lo revise.

## Método

1. **Textos completos.**
    - PDF de `NEUROYAMS-LAB/literatura/pdf`, convertidos con `pdftotext -layout`.
    - XML de Europe PMC para los papers #2 y #3 (licencia CC BY).
    - Autoarchivo de la Universidad de Jyväskylä para el #4.
2. **Extracción.** Para cada paper se leyeron las tablas de resultados y las secciones experimentales, y se registró la tabla, figura o sección de la que sale cada arquitectura (columna `evidencia`).
3. **Rol de cada arquitectura.** Se distinguen cuatro:
    - **Propuesta:** contribución de los autores.
    - **Base ejecutada:** los autores la entrenaron o la midieron.
    - **Referencia citada:** cifras de terceros o perfil analítico sin ejecución.
    - **Sin redes neuronales visuales:** papers sin arquitecturas que estudiar.
4. **Cruce con el inventario.** Cada fila se cruzó con `results/modelos/inventario-modelos/manifiesto.csv` y con el estado de ingeniería inversa de `results/modelos/inventario-modelos/estado-modelos.csv`.
5. **Disponibilidad.** Se comprobó en los repositorios oficiales: GitHub, PyPI y los model zoos citados.

**Reproducción:** `python -I scripts/literature/universo_arquitecturas.py`.

El script escribe dos CSV en `results/modelos/universo-arquitecturas/` y regenera la tabla de esta página:

- `arquitecturas-por-paper.csv`: 47 filas.
- `clasificacion-modelos-locales.csv`: 42 artefactos.

### Acceso a los textos

| Paper | Acceso | Consecuencia |
|---|---|---|
| #1 | Ninguno: MDPI responde HTTP 403 a la descarga automatizada y no hay copia en Europe PMC | Solo se conoce el resumen. Afirma una implementación TinyML de visión en Raspberry Pi Pico, ESP32 y Arduino Nano 33 BLE Sense, sin nombrar la arquitectura. **Hace falta el PDF descargado a mano** |
| #13 y #19 | Solo resumen (OpenAlex) | Ninguno de los dos resúmenes menciona redes neuronales. Comparan lenguajes en ESP8266 y algoritmos clásicos (FFT, CRC, SHA, IIR, FIR) |
| Resto | Texto completo | — |

## Resultado principal

De los 20 papers:

- **13 proponen o ejecutan arquitecturas visuales**: #2, #6, #7, #8, #10, #11, #12, #14, #15, #16, #17, #18 y #20.
- **El #1 afirma tenerlas**, pero no es accesible.
- **#3 y #4 son revisiones** sin experimentos propios.
- **#5, #9, #13 y #19 no contienen redes neuronales.**

### Arquitecturas propuestas

Son la contribución de los autores:

| Arquitectura | Paper | Tarea | ¿Tenemos el artefacto? |
|---|---|---|---|
| MCUNet (TinyNAS + TinyEngine) | #6 | ImageNet, VWW y detección en VOC | Sí: las 5 variantes de ImageNet y las 3 de VWW. Faltan la int4 y el detector VOC |
| MicroNet-VWW (DNAS) | #8 | VWW | Sí: VWW-2, VWW-3 y VWW-4. VWW-1 no está publicada |
| EtinyNet | #12 | ImageNet (y un detector de demostración) | **No.** Hay pesos públicos en `aztc/EtinyNet` (MXNet, sin licencia) |
| TinyissimoYOLO (configuraciones TY originales) | #14 | Detección en VOC | **No.** Las 18 configuraciones del paper no tienen pesos publicados |
| Familia YOLO de MCUBench (v3 a v8 con cabeza YOLOv8) | #15 | Detección en VOC | **No.** El repositorio `deeplite-torch-zoo` fue eliminado y no está en PyPI |
| MCUNetV2 | #16 | ImageNet, VOC, WIDER FACE y VWW | Parcial: solo `tinyengine-mcunetv2-large`. No es MCUNetV2-M4 (no cabe en su Flash) ni reproduce los MAC de H7 a 224×224; correspondencia no determinada ([§7 de la reconstrucción](reconstruccion-arquitecturas-directas.md#mcunet-mcunetv2-y-mobilenetv1-de-los-papers-6-16-y-2)) |
| VGG-Tiny y MobileNet-Tiny con precisión mixta | #17 | CIFAR-10 y VWW | **No.** El repositorio es anónimo (`anonymous.4open.science`) |
| MobileNetV2-0.25 | #18 | Detección de personas | Sí: `mobilenetv2-wv` es compatible por parámetros y MAC |
| Nano-U | #20 | Segmentación binaria | Sí: las dos variantes INT8 |
| MobileNetV1 a 96×96 (Edge Impulse) | #2 | Persona / no persona | No: el modelo es propio de los autores y no está publicado |

### La base más compartida: MobileNetV1-0.25 de TFLM

El modelo `person_detect.tflite` de TFLM es la base ejecutada de cuatro papers: MicroFlow (#7), MicroNets (#8), TFLM (#11) y Nano-U (#20).

**Es nuestro control MobileNet V1.** La identidad se verificó en tres puntos:

- El archivo `.vision-data/person_detect.tflite` tiene el mismo SHA-256 (`808cfdfc…`) que el de `tflite-micro@c30ea54c`.
- Su `git hash-object` es `8159d01e5b5971605fbd2d8a22d16a74b4ec178b`, el valor que `mobilenet-v1.md` dejó pendiente de confirmar.
- Nano-U le atribuye 210 708 parámetros. La cifra coincide con 207 968 pesos INT8 más 2 740 valores INT32 (2 738 sesgos y un tensor de forma de dos elementos).

**Implicación para el equipo.** `AGENTS.md` trata este modelo como un control, no como un objetivo. Sin embargo, es la referencia común con la que los papers de Rust (#7 y #20) comparan sus motores. Su fallo numérico registrado sin corregir afecta, por tanto, a la comparación con la literatura. No se cambia su estatus: lo decide el equipo.

### TinyissimoYOLO: lo que el paper evalúa y lo que tenemos

El #14 evalúa configuraciones `TY:clases-kernel-entrada`:

- 3, 10 o 20 clases.
- Kernel de la primera capa de 3 o 7.
- Entrada de 88, 112 o 224.
- Como base, YOLOv1 `20-7-7×7-448`.

El #14 **no evalúa las variantes V5 ni V8** del repositorio. Nuestros cuatro ONNX son variantes del repositorio exportadas a 128×128 con pesos aleatorios, así que:

- **`tinyissimo-v1`** pertenece a la familia evaluada, pero no coincide con ninguna de las 18 configuraciones.
- **`tinyissimo-v8`, `v5` y `v1-small` son auxiliares** respecto a los papers. V8 sí comparte la cabeza anchor-free de YOLOv8, que MCUBench (#15) usa en todas sus familias. Por eso su análisis sirve de aproximación metodológica a ese espacio, no de sustituto.

Esto no invalida el trabajo hecho sobre V8: la metodología, las herramientas y los kernels de Tract se reutilizan. Pero el análisis de V8 no es una replicación del #14.

## Clasificación de los 39 modelos disponibles (y del control)

| Clase | N.º | Modelos |
|---|---|---|
| **Directa** (la variante evaluada en un paper) | 15 + 1 | `mcunet-in0` a `in4`, `mcunet-vww0/1/2-oficial`, `mbv2-w035-r144` y `proxyless-w03-r176` (#6 y #16), `micronets-vww2/3/4-oficial` (#8), `nanou-botanicgarden` y `nanou-tinyagri` (#20), más el control `person_detect` (#7, #8, #11 y #20) |
| **Familia** (misma arquitectura, configuración o correspondencia sin verificar) | 3 | `tinyissimo-v1` (#14), `mobilenetv2-wv` (#18) y `tinyengine-mcunetv2-large` (#16) |
| **Redundante** (reentrenada o reexportada) | 7 | MCUNet-VWW ×3 y MicroNets ×3 reentrenadas con Wake Vision (UINT8), y `tinyengine-vww` (MCUNet 5 FPS con interfaz FLOAT32) |
| **Auxiliar** (no aparece en los 20 papers) | 15 | ColabNAS ×3, Wake Vision (comunidad) ×7, `tinyengine-detection`, `tinyissimo-v8`, `v5` y `v1-small`, y `styolo-stresnet` |
| **Bloqueado** | 1 | `mcubench` |

Detalle por modelo: `results/modelos/universo-arquitecturas/clasificacion-modelos-locales.csv`.

**Consecuencia para la ingeniería inversa.** Las redundantes no necesitan una ingeniería inversa propia: comparten grafo y kernels con su versión directa, y solo cambian los pesos, la interfaz (UINT8 o FLOAT32) y, en `tinyengine-vww`, el esquema del archivo.

## Arquitecturas que faltan

Ordenadas por disponibilidad:

| Arquitectura | Paper | Disponibilidad comprobada | Acción posible |
|---|---|---|---|
| EtinyNet-1.0 | #12 | Pesos públicos en `github.com/aztc/EtinyNet`: `0.6662_imagenet_etinynet_477k-294-best.params`, 3,2 MB, MXNet Gluon. El repositorio no tiene licencia y el #12 no lo cita | Reconstruir la arquitectura desde `etinynet.py` y el paper sin redistribuir los pesos. Antes, verificar el permiso de uso |
| LeNet-5 | #10 | `github.com/ariel-os/Ariel-ML`, como MLIR compilado (`compiled_models/lenet5_{float,quantized}.mlir`). El repositorio también incluye `mcunet_10fps_vww.mlir`, sin mediciones en el paper | Arquitectura trivial. Es útil como control de la cadena MLIR → Rust de Ariel-ML, no como objetivo |
| BU-Net, el U-Net profesor de Nano-U | #20 | Código en `upstream/Nano-U/src/nanou/architectures.py` (`create_bu_net`); pesos no publicados | Reconstruir la arquitectura desde el código (12,85 M parámetros) |
| MCUNetV2 M4 y H7 (ImageNet), detector VOC y MCUNetV2-L | #16 | No están en el model zoo de `mit-han-lab/mcunet` | Reconstrucción a partir de las tablas del paper, sin pesos. Intentada el 2026-12-06: las tablas no publican anchuras ni resoluciones, así que parámetros y MAC quedan «no determinados» |
| MCUNet int4 y MCUNet + YOLOv2 | #6 | No publicados | Igual que la anterior. El backbone del detector no se publica y ninguno del zoo lo reproduce (2026-12-06) |
| MicroNet-VWW-1 | #8 | No publicado en `ARM-software/ML-zoo` | — |
| Configuraciones TY de TinyissimoYOLO | #14 | El repositorio define la familia, pero no publica pesos de las 18 configuraciones | Generar los grafos TY sin pesos para estudiar la arquitectura, el coste y la memoria |
| Familia YOLO de MCUBench | #15 | `deeplite-torch-zoo` eliminado de GitHub y ausente de PyPI (HTTP 404) | Bloqueado. Su espacio de diseño (profundidad, anchura, ReLU/SiLU, 128–224) se puede describir analíticamente |
| VGG-Tiny y MobileNet-Tiny | #17 | Repositorio anónimo de revisión | Bloqueado |
| MobileNetV1 96×96 RGB y YOLOv8 en la nube | #2 | No publicados; YOLOv8 no se ejecuta en el MCU | Fuera de alcance (no MCU) o cubierto por `person_detect` |

## Técnicas, motores y benchmarks

No son arquitecturas. Se separan para no confundirlas con ellas:

| Categoría | Elementos (paper) |
|---|---|
| Motores de inferencia | TinyEngine (#6, #16), TFLM (#11), MicroFlow en Rust (#7, #20), Ariel-ML en Rust/MLIR (#10), CMSIS-NN, X-Cube-AI y NNTool/GAP flow (#14) |
| Búsqueda de arquitecturas | TinyNAS (#6), DNAS (#8) y el barrido de MCUBench (#15) |
| Técnicas de memoria | Inferencia por parches y redistribución del campo receptivo (#16), y planificación de memoria en el código generado (#6) |
| Cuantización | INT8 por eje (#6, #8, #11), int4 (#6), precisión mixta de 2 a 8 bits con SIMD (#17) y destilación con cuantización simulada, QAD (#20) |
| Hardware | Co-procesador NCP (#12) y NE16 de GAP9 (#14) |
| Datasets y benchmarks | ImageNet, VWW, Wake Vision (#18), Pascal VOC, WIDER FACE, CIFAR-10, Botanic Garden y TinyAgri (#20) y MLPerf Tiny |

## Tabla completa por paper

Columnas de estado (de `estado-modelos.csv`): arq = arquitectura, mat = matemática, grafo, mem.sim = memoria simulada, Rust = validación en Rust, lat = latencia, kern = kernels y asm = ensamblador.

Valores: V = validado, P = parcial, – = pendiente, B = bloqueado. «Sin artefacto» significa que no hay modelo local con el que hacer ingeniería inversa del binario.

<!-- tabla-por-paper:inicio -->
| # | Arquitectura | Variante | Rol | Tarea | Disponibilidad | Formato | Repositorio oficial | Estado de ingeniería inversa |
|---|---|---|---|---|---|---|---|---|
| 1 | no identificada | implementación TinyML básica en Raspberry Pi Pico, ESP32 y Arduino Nano 33 BLE Sense | propuesta | visión embebida (sin precisar) | no publicado |  |  | sin artefacto |
| 2 | MobileNetV1 | 96×96 RGB, 2 clases (persona/no persona), transferencia desde ImageNet en Edge Impulse; multiplicador de anchura no indicado | propuesta | clasificación binaria de personas | no publicado | TFLite (TFLM) |  | α no determinado: candidatos de Edge Impulse a 96×96 α ∈ {0,1; 0,2; 0,25} (36 835, 136 141 y 210 850 parámetros TFLite; 1,45, 4,87 y 7,49 M MAC); el paper no publica tamaño, RAM ni α |
| 2 | YOLOv8 | variante no indicada | base ejecutada | detección de objetos en la nube | público no descargado | PyTorch (Ultralytics) |  | sin artefacto |
| 6 | MCUNet (TinyNAS + TinyEngine) | ImageNet: 10 FPS, 5 FPS, 256kB-1MB (STM32F412), 320kB-1MB (F746), 512kB-2MB (H743) | propuesta | clasificación | local (mcunet-in0, mcunet-in1, mcunet-in2, mcunet-in3, mcunet-in4) | TFLite INT8 | https://github.com/mit-han-lab/mcunet | arq:V mat:V grafo:P mem.sim:V Rust:B lat:– kern:– asm:– |
| 6 | MCUNet (TinyNAS + TinyEngine) | ImageNet con cuantización int4 o mixta (Tabla 4, >70 % top-1) | propuesta | clasificación | no publicado |  | https://github.com/mit-han-lab/mcunet | sin artefacto |
| 6 | MCUNet (TinyNAS + TinyEngine) | VWW: 10 FPS (64×64), 5 FPS (80×80), 320kB-1MB (144×144) | propuesta | detección de personas (VWW) | local (mcunet-vww0-oficial, mcunet-vww1-oficial, mcunet-vww2-oficial) | TFLite INT8 | https://github.com/mit-han-lab/mcunet | arq:V mat:V grafo:P mem.sim:V Rust:B lat:– kern:– asm:– |
| 6 | MCUNet + detector YOLOv2 | 224×224, 168 MFLOPs, 1,20 M parámetros | propuesta | detección de objetos | no publicado |  | https://github.com/mit-han-lab/mcunet | backbone no publicado; ningún backbone del zoo + 1×1→125 da 1,20 M / 168 M; «FLOPs» = MAC (#16 Tabla 3 repite 168 M como MACs) |
| 6 | MobileNetV2 escalada (S-MbV2) | ImageNet; en el zoo oficial, 0,35× a 144×144 | base ejecutada | clasificación | local (mbv2-w035-r144) | TFLite INT8 | https://github.com/mit-han-lab/mcunet | arq:V mat:V grafo:P mem.sim:V Rust:B lat:– kern:– asm:– |
| 6 | ProxylessNAS-Mobile escalada (S-Proxyless) | ImageNet; en el zoo oficial, 0,3× a 176×176 | base ejecutada | clasificación | local (proxyless-w03-r176) | TFLite INT8 | https://github.com/mit-han-lab/mcunet | arq:V mat:V grafo:P mem.sim:V Rust:B lat:– kern:– asm:– |
| 6 | MobileNetV2 y ProxylessNAS escaladas | puntos de la curva VWW con TF-Lite Micro | base ejecutada | detección de personas (VWW) | no publicado |  |  | sin artefacto |
| 6 | MobileNetV2 + YOLOv2 (CMSIS-NN) | 128×128, 34 MFLOPs, 0,87 M parámetros (sin memoria suficiente) | base ejecutada | detección de objetos | no publicado |  |  | anchura y cabeza no publicadas; MbV2 w=0,5 r=128 (última 1280) + 1×1→125: 0,848 M (0,866 M con estadísticas BN) y 33,86 M MAC; no determinado |
| 6 | SmallCifar, MobileNetV2, ProxylessNAS y MnasNet | comparación de bibliotecas (TF-Lite Micro, CMSIS-NN, X-Cube-AI, TinyEngine); configuraciones no detalladas en el texto | base ejecutada | clasificación | no publicado |  |  | sin artefacto |
| 6 | ResNet-18 y MobileNetV2-0.75 (8 bits) | comparación de memoria y exactitud | referencia citada | clasificación | no aplica |  |  |  |
| 7 | MobileNetV1-0.25 (person detection de TFLM) | 96×96×1, 2 clases, 30 capas, 301 kB | base ejecutada | detección de personas (VWW) | local (person_detect (control MobileNet V1)) | TFLite INT8 | https://github.com/tensorflow/tflite-micro | estructura y MAC por capa en mobilenet-v1.md; fallo numérico registrado sin corregir (HANDOFF) |
| 8 | MicroNet-VWW (DNAS) | VWW-2 (50×50×1), VWW-3 (128×128×1), VWW-4 (128×128×1) | propuesta | detección de personas (VWW) | local (micronets-vww2-oficial, micronets-vww3-oficial, micronets-vww4-oficial) | TFLite INT8 | https://github.com/ARM-software/ML-zoo | arq:V mat:P grafo:P mem.sim:P Rust:B lat:– kern:– asm:– |
| 8 | MicroNet-VWW (DNAS) | VWW-1 (88,03 %) | propuesta | detección de personas (VWW) | no publicado |  | https://github.com/ARM-software/ML-zoo | sin artefacto |
| 8 | MobileNetV2 (MBNETV2-M, MBNETV2-S), ProxylessNAS y MBNetV2-0.5 | trabajo previo medido en la tabla de resultados | base ejecutada | detección de personas (VWW) | no publicado |  |  | sin artefacto |
| 8 | MobileNetV1-0.25 (person detection de TFLM) | trabajo previo | base ejecutada | detección de personas (VWW) | local (person_detect (control MobileNet V1)) | TFLite INT8 | https://github.com/tensorflow/tflite-micro | estructura y MAC por capa en mobilenet-v1.md; fallo numérico registrado sin corregir (HANDOFF) |
| 10 | LeNet-5 | float y cuantizada; la única con mediciones publicadas | base ejecutada | clasificación de dígitos manuscritos | público no descargado | MLIR compilado (compiled_models/lenet5_*.mlir) | https://github.com/ariel-os/Ariel-ML | sin artefacto |
| 11 | MobileNetV1-0.25 (person detection de TFLM) | modelo VWW de Chowdhery et al. (2019) | base ejecutada | detección de personas (VWW) | local (person_detect (control MobileNet V1)) | TFLite INT8 | https://github.com/tensorflow/tflite-micro | estructura y MAC por capa en mobilenet-v1.md; fallo numérico registrado sin corregir (HANDOFF) |
| 11 | modelo convolucional de referencia | sin especificar en el texto | base ejecutada | no indicada | no publicado |  |  | sin artefacto |
| 12 | EtinyNet | EtinyNet-1.0 (66,5 % top-1, backbone de 477 K parámetros), EtinyNet-0.75 y EtinyNet-0.5 | propuesta | clasificación | público no descargado | MXNet Gluon (.params, 3,2 MB) | https://github.com/aztc/EtinyNet (no citado en el #12; sin licencia; pesos 0.6662_imagenet_etinynet_477k) | reconstrucción analítica desde etinynet.py (PR #57): 0,98 M = README; el checkpoint publicado es un detector SSD con backbone EtinyNet-1.0 (formas leídas, pesos no redistribuidos); 477 K no reproducido |
| 12 | MobileNetV2, MobileNeXt, ShuffleNetV2 y serie MCUNet | comparación de exactitud | referencia citada | clasificación | no aplica |  |  |  |
| 12 | detector basado en EtinyNet | demostración a 30 FPS; arquitectura del detector no detallada | propuesta | detección y reconocimiento de objetos | no publicado |  |  | sin artefacto |
| 14 | TinyissimoYOLO (original) | 18 configuraciones TY:clases-kernel-entrada, con clases {3, 10, 20}, kernel de la 1.ª capa {3, 7} y entrada {88, 112, 224}; la Tabla 1 reporta el mAP de 15 | propuesta | detección de objetos | no publicado | QuantLab (PyTorch) / NNTool | https://github.com/ETH-PBL/TinyissimoYOLO | reconstrucción analítica desde la Figura 1 (PR #57): parámetros 14/18 exactos (4 con +17 280 sin explicar); MAC coherentes con ciclos × MAC/ciclo publicados |
| 14 | YOLOv1 | 20-7-7×7-448 | base ejecutada | detección de objetos | no publicado |  |  | sin artefacto |
| 15 | Detectores YOLO con cabeza YOLOv8 | familias YOLOv3/v4/v5/v6s-3/v7/v8 × profundidad × anchura (0,05-0,25) × ReLU/SiLU × entrada (128-224); más de 100 modelos y frentes de Pareto en 7 MCU | propuesta | detección de objetos | bloqueado | PyTorch / TFLite | https://github.com/Deeplite/deeplite-torch-zoo (eliminado) | sin artefacto |
| 16 | MCUNetV2 | M4 (ImageNet, F412, 119 M MAC, 64,9 %) y H7 (ImageNet, H743) | propuesta | clasificación | no publicado |  | https://github.com/mit-han-lab/mcunet | sin configuración publicada; tinyengine-mcunetv2-large no es M4 (Flash) ni reproduce H7 a 224 (216,8 M frente a 256 M MAC) |
| 16 | MCUNetV2 | variante ImageNet a 224×224 con SE del repositorio TinyEngine («for testing purpose»); no es M4 (Flash) ni reproduce H7 a 224 (216,8 M frente a 256 M MAC): correspondencia no determinada | propuesta | clasificación | local (tinyengine-mcunetv2-large) | TFLite (interfaz FLOAT32) | https://github.com/mit-han-lab/tinyengine | arq:P mat:P grafo:P mem.sim:V Rust:B lat:– kern:– asm:– |
| 16 | MCUNetV2 + detector | H7 (0,67 M parámetros, 343 M MAC, 68,3 % mAP) y M4 (0,47 M, 172 M MAC, 64,6 %) | propuesta | detección de objetos | no publicado |  | https://github.com/mit-han-lab/mcunet | sin configuración publicada; tinyengine-detection (0,16 M, 18,3 M MAC, 128×160) no corresponde a M4 ni a H7 |
| 16 | MCUNetV2-L | detección de caras, 1,10 G MAC (y MCUNetV2-S, 0,11 G MAC, en la misma tabla) | propuesta | detección de caras | no publicado |  |  | sin configuración publicada (ni L ni S): no determinado |
| 16 | MCUNetV2 (VWW) | puntos de la curva exactitud-SRAM | propuesta | detección de personas (VWW) | no publicado |  |  | Figura 9: stem y 13 bloques MB a 160×160 sin anchuras; parámetros y MAC no determinados |
| 16 | MobileNetV2 redistribuida (MbV2-RD) | inferencia por parches | propuesta | clasificación | no publicado |  |  | sin artefacto |
| 16 | MobileNetV2 0,35× (r=144) y ProxylessNAS 0,3× (r=176) | bases con TinyEngine | base ejecutada | clasificación | local (mbv2-w035-r144, proxyless-w03-r176) | TFLite INT8 | https://github.com/mit-han-lab/mcunet | arq:V mat:V grafo:P mem.sim:V Rust:B lat:– kern:– asm:– |
| 16 | MobileNetV2, FBNet-A, OFA-CPU y MnasNet | perfil de memoria con y sin parches | referencia citada | clasificación | no aplica |  |  |  |
| 16 | EXTD, LFFD, RNNPool-Face-C y EagleEye | bases de detección de caras | referencia citada | detección de caras | no aplica |  |  |  |
| 17 | VGG-Tiny y MobileNet-Tiny | precisión mixta de 2 a 8 bits; comparadas con CMix-NN, WPC&DDD y TinyEngine (8 bits) | propuesta | clasificación y detección de personas | no publicado |  | https://anonymous.4open.science/r/MCU-MixQ-FCD7 (anónimo, no estable); su API redirige (302) a https://github.com/blacknickwield/MCU-MixQ@88dfff9d, sin licencia: MixQTinyVGG no coincide con la Tabla I y MobileNet-Tiny no está | sin artefacto |
| 18 | MobileNetV2-0.25 | 160×160 por defecto; barridos de entrada (64-256) y de anchura; profesor MobileNetV2-1.0 para destilación | propuesta | detección de personas | local (mobilenetv2-wv) | TFLite UINT8 | https://github.com/harvard-edge/Wake_Vision | arq:P mat:P grafo:P mem.sim:P Rust:B lat:– kern:– asm:– |
| 20 | Nano-U | 3357 parámetros, INT8, entrada 60×80 | propuesta | segmentación binaria de terreno | local (nanou-botanicgarden, nanou-tinyagri) | TFLite INT8 | https://github.com/federico-pizz/Nano-U | arq:V mat:V grafo:P mem.sim:P Rust:P lat:– kern:– asm:– |
| 20 | BU-Net (U-Net profesor) | 12,85 M parámetros, canales 64-1024 | base ejecutada | segmentación binaria de terreno | no publicado |  | https://github.com/federico-pizz/Nano-U | reconstrucción analítica desde create_bu_net (PR #57): 12 850 472 = 12,85 M (recuento de Keras con estadísticas de BN) |
| 20 | MobileNetV1-0.25 (person detection de TFLM) | 210 708 parámetros (coincide con person_detect.tflite) | base ejecutada | clasificación binaria | local (person_detect (control MobileNet V1)) | TFLite INT8 | https://github.com/tensorflow/tflite-micro | estructura y MAC por capa en mobilenet-v1.md; fallo numérico registrado sin corregir (HANDOFF) |
<!-- tabla-por-paper:fin -->

## Limitaciones

- Del #1 solo se conoce el resumen; del #13 y el #19, también.
- La extracción se hizo leyendo tablas de `pdftotext`. En el #12 la conversión desalinea las columnas de la Tabla II, así que solo se citan cifras confirmadas también en el texto.
- `mobilenetv2-wv` = MobileNetV2-0.25 es una inferencia por parámetros (235 346) y MAC, no una declaración del zoo.
- Que una arquitectura figure como «local» no implica que el artefacto sea la variante exacta del paper. La columna `clase` del CSV lo distingue.

## Próximos pasos

La ingeniería inversa continúa con las arquitecturas directas, que tienen artefacto entrenado y todavía no se han estudiado en profundidad:

- MCUNet (ImageNet y VWW).
- MicroNet-VWW.
- MobileNetV2 y ProxylessNAS escaladas.
- Nano-U.

Las variantes de TinyissimoYOLO ya estudiadas no se repiten.
