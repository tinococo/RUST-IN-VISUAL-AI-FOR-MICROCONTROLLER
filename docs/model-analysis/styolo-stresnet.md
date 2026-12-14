# STResNet y STYOLO: análisis estático desde el artículo (Fase I, 3chan)

**Fecha:** 6 de diciembre de 2026. **Autor:** el agente de apoyo (analista de 3chan). **Fase:** I (ingeniería inversa; no se optimiza nada).

**Tipo de evidencia.** Lectura del artículo, de los README públicos del model zoo y de código público con licencia permisiva, más cálculo analítico propio. **No se descargó ni se abrió ningún peso ni archivo de modelo** del `stm32ai-modelzoo`. No se compiló, ejecutó ni midió nada. Todas las cifras recalculadas son estimaciones analíticas.

## Fuentes y notación

| Clave | Fuente | Uso |
|---|---|---|
| **[A]** | Sah y Kumar, *STResNet & STYOLO: A New Family of Compact Classification and Object Detection Models for MCUs*, arXiv:2601.05364v1 (8 de enero de 2026), 12 páginas | Fuente principal. Tablas y secciones con la numeración de arXiv |
| **[P]** | Misma obra en PMLR v318 (`proceedings.mlr.press/v318/sah26a.html`), CC BY 4.0 | Comprobación cruzada. Las tablas de arquitectura y de resultados tienen los mismos valores que [A]; solo cambia la numeración (Tabla 2 [A] = Tabla 2 [P]; Tablas 5-9 [A] = Tablas 3-7 [P]; Tablas 10-12 [A] = Tablas 8-10 [P]). Las Tablas 3 y 4 de [A] pasan al texto |
| **[Z]** | README del `stm32ai-modelzoo` v4.1.0: `image_classification/st_resnet_pt/README.md`, `object_detection/st_yolodv2milli_pt/README.md` y `object_detection/st_yolodv2tiny_pt/README.md` | Cifras de despliegue publicadas por ST. Solo texto; sin pesos |
| **[Y]** | Código de YOLOX (Megvii-BaseDetection/YOLOX, Apache-2.0, commit `6ddff482`): `yolo_pafpn.py`, `yolo_head.py`, `network_blocks.py`, `darknet.py`, `exps/default/yolox_nano.py`, `utils/model_utils.py` y `README.md` | Estructura del neck y de la cabeza que [A] declara como base sin detallarla |
| **[C]** | `results/fases/fase1/fase1-3chan/styolo-stresnet/recalculo.py` (`python -I recalculo.py`) | Cálculo propio: configuración, parámetros, MAC, memoria y rutas ESP-NN previstas |

Las afirmaciones marcadas como **inferencia** no están escritas en ninguna fuente: se deducen de ellas y se indica de qué.

## 0. Discrepancia sobre la cabeza y el paper #15

**Conclusión: la cabeza de STYOLO es la de YOLOX, no la de YOLOv8, y STYOLO no es el paper #15 ni pertenece a los 20 papers seleccionados.**

- **Cabeza YOLOX.** [A] lo dice en cuatro lugares:
    - §1: «integrating the decomposed ResNet architecture into a YOLOX-style framework [16]»;
    - §5: «a modified neck and detection head derived from the YOLOX architecture»;
    - Tabla 3: «Neck alignment between STYOLONano backbone and YOLOX-Nano neck»;
    - §6.2: entrenamiento con el «YOLOX [16] training pipeline».

    [Z] lo confirma: «YOLOX‑style architecture». La salida que describe [Z], `(NC+1+4)` con *objectness*, es la de la cabeza desacoplada de YOLOX ([Y] `yolo_head.py:187-188`). La cabeza de YOLOv8 no tiene *objectness*.
- **YOLOv8 solo es un punto de comparación** en la Tabla 7. La única cabeza Ultralytics que se combina con STResNet es la de **YOLOv11** (§6.3, Tabla 9), no la de YOLOv8.
- **El #15 es MCUBench** (arXiv:2409.18866, Deeplite; `literatura/pdf/15.pdf`), cuya familia usa la cabeza YOLOv8 (`universo-arquitecturas.md:58`). Comparte dos autores con [A]: Sudhakar Sah y Ravish Kumar. **Inferencia:** probablemente esa coincidencia originó la confusión. [A] no cita MCUBench (referencias 1-32).
- **No está entre los 20 papers.** Coincide con `universo-arquitecturas.md:100` (auxiliar) y con `selection.md:18` (literatura complementaria).
- **El manifiesto acierta en la cabeza, pero las variantes están incompletas.** `results/modelos/inventario-modelos/manifiesto.csv:42` dice «ResNet descompuesta + cabeza YOLOX», lo cual es correcto. Pero:
    - [A] define cinco variantes de cada familia: Tiny, Milli, Micro, Nano y Pico (§4 y §5);
    - el zoo v4.1.0 publica STResNet en las cinco, pero STYOLO **solo en Tiny y Milli** (`st_yolodv2tiny_pt` y `st_yolodv2milli_pt`). No publica Micro.
- **Texto que conviene corregir** (no se modificó aquí). `docs/gestion/PLAN.md` del PR #74:
    - línea 60: «Detectores con cabeza YOLOv8 | #15» debería decir «backbone STResNet (Tucker) + neck y cabeza YOLOX | auxiliar, fuera de los 20»;
    - línea 49: debería eliminar «(cabeza YOLOv8 compartida con STYOLO)».

## 1. Arquitectura

### 1.1 Qué es la «descomposición»

- **Descomposición de Tucker por capa** ([A] §3: «Tucker decomposition is applied to each layer»). Cada convolución N→M con kernel k se sustituye por tres convoluciones densas ([A] §4.2: «three smaller factorized matrices»; Tablas 2 y 10-12):
    1. 1×1 N→R;
    2. k×k R→R;
    3. 1×1 R→M.

    Es una Tucker-2 con el mismo rango a la entrada y a la salida del núcleo. Así lo indican el término R²·3×3 de la ecuación 1 y la notación «3x3/R» de las tablas.
- **No es una convolución separable.** El núcleo k×k es denso. [A] §4.4 afirma que solo usa convoluciones 3×3 y 1×1 estándar, y [A] §1 y §2.1 rechazan expresamente las *depthwise*.
- **Elección de rangos (CompressNAS).**
    - Se generan propuestas de rango desde 8 en pasos de 8 (o de 4) ([A] §3.1).
    - Cada propuesta se puntúa con un proxy de MSE entre la salida de la capa original y la de la modificada ([A] §3.2), y con la variación de Flash de la ecuación 1 ([A] §3.3).
    - Un ILP maximiza la exactitud con una cota de Flash (ecuación 2).

    La «NAS» de [A] es esa búsqueda de rangos por capa, no una búsqueda topológica ([A] §2.2).
- **Proyección del stem para ahorrar RAM** ([A] §4.3, §5.3 y Tabla 4). La tercera convolución del stem pasa a producir 32 canales en lugar de 64, y le sigue una proyección 1×1 32→64 «operating on smaller feature maps».

### 1.2 Topología, canales y strides por variante

La base es ResNet-18: un stem y cuatro capas de dos BasicBlock ([A] Tabla 1). Cada convolución de un BasicBlock se sustituye por un grupo. La tabla recoge los rangos R de cada grupo, `a,b` por bloque (conv_a, conv_b). «c» indica una 3×3 sin descomponer y «s2», el stride 2 (va en conv_a del Block1).

| Variante | Stem (1×1 → 7×7 → 1×1 → proj) | Layer1 (64) | Layer2 (128) | Layer3 (256) | Layer4 (512) | Fuente |
|---|---|---|---|---|---|---|
| Pico | 3→3, 3→8, 8→32, 32→64 | 24,16 · 24,8 | 24s2,8 · 8,8 | 8s2,8 · 8,8 | 8s2,8 · 8,8 | [A] Tabla 10 |
| Nano | 3→3, 3→8, 8→32, 32→64 | 32,16 · 40,8 | 32s2,8 · 64,16 | 48s2,16 · 48,8 | 32s2,8 · 48,8 | [A] Tabla 2 |
| Micro | 3→3, 3→8, 8→32, 32→64 | 64,64 · 64,64 | 40s2,32 · 88,32 | 88s2,72 · 80,32 | 80s2,8 · 72,64 | [A] Tabla 12 |
| Tiny | 3→3, 3→16 (s2), 16→32, 32→64 | c,c · c,c | c s2,96 · c,80 | c s2,192 · c,96 | 208s2,88 · 192,112 | [A] Tabla 11 |
| Milli | — | — | — | — | — | **Sin tabla** en [A] ni en [P] |

La configuración capa a capa está en `results/fases/fase1/fase1-3chan/styolo-stresnet/configuracion-stresnet.csv` (212 filas).

- **Resolución de entrada.**
    - Clasificación: 224×224×3. [A] no la indica; sale de [Z] («224×224×3» y nombres `*_224`).
    - Detección: entrenamiento a 640 y 416 y benchmark en el STM32N6 a 320 ([A] §6.2 y Tabla 7).
- **Stride del 7×7.** Solo la Tabla 11 (Tiny) escribe «s2». Para Pico, Nano y Micro se **infiere** s2 de la Tabla 3: dark3 tiene stride 8, y Layer2 es la única capa con s2 antes de dark3. Hace falta, por tanto, un factor 4 en el stem, que dan el 7×7 s2 y el MaxPool s2.
- **MaxPool 3×3/2.** Está en ResNet-18 ([A] Tabla 1), pero ninguna tabla de STResNet lo lista. **Inferencia:**
    - existe, porque es necesario para el stride 8 de dark3;
    - va antes de la proyección 32→64, porque la proyección opera «on smaller feature maps» ([A] §5.3).
- **No especificados:** la forma del atajo de los bloques con s2 o con cambio de canales (no aparece en ninguna tabla; ver §2), la posición de BN y ReLU dentro de cada grupo y las activaciones entre los factores.
    - [C] supone que no hay BN ni activación entre los factores.
    - Supone también BN y ReLU tras el último factor, como en la sustitución Tucker habitual.

### 1.3 STYOLO

| Componente | Contenido | Fuente |
|---|---|---|
| Backbone | STResNet sin clasificador. dark3/dark4/dark5 son las salidas de Layer2/3/4: 128/256/512 canales a stride 8/16/32 | [A] §5.1 y Tabla 3 |
| Proyección | Tres 1×1: 128→64, 256→128 y 512→256 | [A] §5.1 y Tabla 3 |
| Neck | «PANet-style», de YOLOX. Profundidad y anchura no declaradas. Los canales 64/128/256 son los de YOLOX con anchura 0,25 (`[256, 512, 1024]·0,25`), es decir, YOLOX-Nano | [A] §5.1 y Tabla 3; [Y] `yolo_pafpn.py`, `yolox_nano.py` |
| ¿*Depthwise* en el neck y la cabeza? | **No declarado.** YOLOX-Nano usa `depthwise=True` ([Y] `yolox_nano.py`). El recuento de parámetros (§2) solo es compatible en orden de magnitud con esa hipótesis. **Inferencia, no confirmada** | [C] |
| Cabeza | Desacoplada y *anchor-free* de YOLOX, por nivel: stem 1×1, dos 3×3 de clase, dos 3×3 de regresión y 1×1 de salida (80 clases, 4 de caja, 1 de *objectness*) | [Y] `yolo_head.py:44-128` |
| Postprocesado | En inferencia, YOLOX aplica sigmoide a *objectness* y clase, concatena los tres niveles y decodifica (rejilla + `exp(wh)·stride`) ([Y] `yolo_head.py:187-250`). [Z] describe la salida como `(1, Σ HW/s², NC+1+4)` con `x1, y1, x2, y2`, lo que sugiere que el ONNX exportado incluye la decodificación (**no verificable sin abrir el modelo**). La NMS es externa ([Z]: `NMS_THRESH = 0.5`, `SCORE_THRESH = 0.001`, `MAX_DETECTIONS = 100`) | [Y], [Z] |
| Activación | ReLU | [A] Tabla 7; [Z] (`actrelu`) |
| Entrenamiento | COCO, 300 épocas con el pipeline de YOLOX. Tasa de aprendizaje por bloques: backbone 0,2×, neck 0,8× y cabeza 1,0×, que eleva STYOLO-Nano de 21,32 a 26,25 mAP | [A] §5.2 y §6.2 |

## 2. Matemática: parámetros y MAC

**Qué declara [A]:** solo parámetros (Tablas 5, 6, 7 y 9). **No declara MAC ni FLOPs** de ninguna variante de STResNet ni de STYOLO. Los MAC de esta sección son, por tanto, «no declarados». Están recalculados.

**Calibración del contador [C]:**

| Modelo | Recalculado [C] | Referencia | Resultado |
|---|---:|---:|---|
| ResNet-18 | 11 689 512 parámetros | 11,68 M ([A] Tabla 5) | Coincide (valor de torchvision) |
| YOLOX-Nano | 912 159 parámetros | 0,91 M ([Y] README) | Coincide |
| YOLOX-Tiny | 5 055 855 parámetros | 5,06 M ([Y] README) | Coincide |
| YOLOX-Nano | 0,5226 G MAC a 416 | 1,08 GFLOPs = 2·MAC ([Y] `model_utils.py:30`) | 1,045 GFLOPs: −3,2 % |
| YOLOX-Tiny | 3,206 G MAC a 416 | 6,45 GFLOPs = 2·MAC ([Y]) | 6,41 GFLOPs: −0,6 % |

### 2.1 Parámetros de STResNet

[A] no especifica la forma del atajo de los bloques con s2 (§1.2), así que se calculan dos hipótesis:

- **H1:** el atajo 1×1 con BN de ResNet-18, que suma 173 824 parámetros;
- **H2:** un atajo sin parámetros.

Se compara con la cifra de la Tabla 5 redondeada a dos decimales.

| Variante | Declarado (M) | H1: atajo 1×1 + BN | H2: atajo sin parámetros | Flash de pesos en [Z] (B) |
|---|---:|---|---|---:|
| Pico | 0,62 | 789 001 (no coincide, +27,3 %) | 615 177 (**coincide**) | 621 844 |
| Nano | 0,95 | 1 035 465 (no coincide, +9,0 %) | 861 641 (no coincide, −9,3 %) | 1 015 849 |
| Micro | 1,50 | 1 689 289 (no coincide, +12,6 %) | 1 515 465 (no coincide, +1,0 %) | 1 570 939 |
| Tiny | 3,99 | 4 165 665 (no coincide, +4,4 %) | 3 991 841 (**coincide**) | 4 158 024 |
| Milli | 3,00 | no determinable | no determinable | 3 133 245 |

- Con H2, Pico y Tiny coinciden exactamente y Micro queda a +1 %.
- **Nano no coincide con ninguna hipótesis.** Las dos se desvían unos 88 000 parámetros en sentidos opuestos. La desviación se repite en STYOLO-Nano (§2.2). **Inferencia:** la Tabla 2 publicada no corresponde exactamente al modelo de la Tabla 5.
- **Veredicto: no coincide / no determinable.** La forma del atajo no se puede fijar desde el artículo.
- La Flash de [Z] es un dato de despliegue que previsiblemente incluye pesos INT8, sesgos INT32 y metadatos QDQ. No equivale al número de parámetros, así que no se usa como veredicto.

### 2.2 Parámetros de STYOLO

Se combina el backbone sin FC, la proyección, YOLOPAFPN y YOLOXHead con anchura 0,25 y profundidad 0,33 (n = 1), para 80 clases. Se calculan las dos hipótesis de atajo y las dos de neck.

| Variante | Declarado (M) ([A] Tabla 7) | Neck *depthwise*, H1 | Neck *depthwise*, H2 | Neck estándar, H1 |
|---|---:|---|---|---|
| Pico | 0,74 | 0,901 (+21,8 %) | 0,727 (−1,7 %) | 1,649 (+122,9 %) |
| Nano | 1,13 | 1,148 (+1,6 %) | 0,974 (−13,8 %) | 1,896 (+67,8 %) |
| Micro | 1,69 | 1,801 (+6,6 %) | 1,628 (−3,7 %) | 2,550 (+50,9 %) |
| Tiny | sin cifra | 4,278 | 4,104 | 5,026 |
| Milli | 3,25 | no determinable | no determinable | no determinable |

- **Veredicto: no coincide.**
- **Lo que sí se puede inferir.** Neck + cabeza + proyección suman 625 119 parámetros en la versión *depthwise* y 1 373 247 en la estándar [C]. Lo que implican las cifras declaradas es 0,633 M (Pico), 0,693 M (Nano) y 0,703 M (Micro), con un error de ±0,01 por redondeo. Se obtiene restando a STYOLO la cifra de STResNet y sumando la FC, de 0,513 M.
- **Inferencia:**
    - el neck y la cabeza son de tipo YOLOX-Nano, con *depthwise*;
    - la versión estándar duplica la cifra;
    - la diferencia de unos 0,07 M entre variantes indica que el neck no es idéntico en todas, o que hay capas no descritas.

### 2.3 MAC (no declarados; recálculo analítico)

Se supone el atajo H1. Sin atajos, STResNet tiene entre 19 y 20 M MAC menos. CSV: `recalculo-mac.csv`.

| Modelo | 224 | 320 | 416 | 640 |
|---|---:|---:|---:|---:|
| STResNet-Pico | 138,5 M | | | |
| STResNet-Nano | 262,2 M | | | |
| STResNet-Micro | 820,5 M | | | |
| STResNet-Tiny | 1207,1 M | | | |
| STYOLO-Pico (dw / estándar) | | 472,9 / 820,6 M | 799,3 / 1386,8 M | 1,89 / 3,28 G |
| STYOLO-Nano (dw / estándar) | | 725,4 / 1073,1 M | 1225,9 / 1813,5 M | 2,90 / 4,29 G |
| STYOLO-Micro (dw / estándar) | | 1864,8 / 2212,5 M | 3151,6 / 3739,1 M | 7,46 / 8,85 G |
| STYOLO-Tiny (dw / estándar) | | 2653,8 / 3001,5 M | 4484,9 / 5072,5 M | 10,62 / 12,01 G |

**Comparación con el inventario** (`despacho-esp-nn.md`, tabla de resultados): STResNet-Micro a 224 tiene unos 6,5 veces los MAC de `mcunet-in4`, que tiene 125,9 M. STResNet-Pico tiene más MAC que cualquiera de los 18 modelos del despacho, salvo `tinyengine-mcunetv2-large` (216,4 M). La compresión de Tucker reduce los parámetros, pero no los MAC del stem ni de Layer1, que trabajan a resolución alta.

## 3. Operadores INT8 para TFLite Micro y rutas de ESP-NN previstas

Es una **predicción sin grafo**:

- el zoo publica ONNX QDQ, no TFLite ([Z]);
- los operadores se deducen de la arquitectura de §1;
- las rutas se predicen con las condiciones estructurales de [`despacho-esp-nn.md`](despacho-esp-nn.md) (ESP-NN `9f16d67f`), bajo sus supuestos S1, S2, S5 y S6 (64 KB de caché, alineación y un núcleo);
- `accx` frente a `mult8` depende del `out_shift` por canal, que se desconoce sin pesos.

CSV: `operadores.csv` (agregado) y `rutas-por-modelo.csv` (fracción de MAC por modelo).

| Operador | Kernel/stride | ¿En el censo? | Dónde | Ruta ESP-NN prevista |
|---|---|---|---|---|
| CONV_2D | 3×3/1 y 3×3/2, `in_ch ≥ 8` y múltiplo de 8 | Sí | Núcleos de Tucker y 3×3 sin descomponer de Tiny; cabeza y neck en la hipótesis estándar | `3x3_opt` → `staged` → `oc_panel_ex`. En Tiny, con mapas pequeños y filtros de más de 64 KB, `small_map_accx`. **Ninguno de los 18 modelos del despacho usa estas rutas** (`despacho-esp-nn.md`, «Rutas 3×3 sin uso») |
| CONV_2D | 1×1/1, `in_ch` múltiplo de 16 | Sí | Factores U y V de Tucker, proyecciones, neck y cabeza | `1x1_batched` o `1x1_oc_panel` → candidato a `accx` (o `mult8` según `out_shift`) |
| CONV_2D | 1×1/1, `in_ch` ∈ {8, 24, 40, 72, 88} | Sí | Factores V con rango no múltiplo de 16 | `1x1_batched` → `mult8` (`accx` rechaza con `in_ch % 16 ≠ 0`) |
| CONV_2D | 1×1/1, `in_ch = 3` | Sí | Primer factor del stem (3→3) | `1x1_fallback` → `esp_nn_conv_s8_1x1`, todo en C escalar (`in_ch < 8`). Pesa el 0,3 % de los MAC de Pico |
| CONV_2D | 1×1/2 | Sí (`wv-cezar`) | Atajo, solo con H1 | Kernel general `esp_nn_conv_s8_filter_aligned_input_padded` (asm) |
| **CONV_2D** | **7×7/2, `in_ch = 3`** | **No** | Núcleo del stem | Kernel general (asm): la fila 7·3 = 21 ≥ 16 descarta `im2col_s3`. Pesa el 10,7 % de los MAC en Pico y el 5,6 % en Nano |
| DEPTHWISE_CONV_2D | 3×3/1 y 3×3/2, `ch` ∈ {64, 128, 256} | Sí | Neck y cabeza, solo con la hipótesis *depthwise* | `dw_kxk` → `esp_nn_dw_s8_kxk_esp32s3` |
| **MAX_POOL_2D** | **3×3/2** | **No** (el censo tiene 2×2/2 y 3×2/3) | Stem, con 32 canales | `esp_nn_max_pool_s8`, porque el glue exige `ch % 4 == 0` (`esp-tflite-micro@131773e6`, `pooling.cc:123`) |
| ADD | — | Sí | Atajos residuales | `esp_nn_add_elementwise_s8`, sin broadcast |
| MEAN y FULLY_CONNECTED | — | Sí | Clasificador de STResNet | `reduce.cc` y `esp_nn_fully_connected_per_ch_s8_batch` (`fully_connected.cc:208`) |
| RESIZE_NEAREST_NEIGHBOR | ×2 | Sí | Neck | Referencia de TFLM |
| **CONCATENATION** | — | **No** | Neck (CSP y PAN) y salida de la cabeza | Referencia de TFLM (no hay versión ESP-NN) |
| **LOGISTIC** | — | **No** | Sigmoides de clase y de *objectness* | LUT de 256 entradas (`logistic.cc` de esp-tflite-micro) |
| EXP, MUL, ADD con broadcast, RESHAPE | — | Parcial | Decodificación, si va dentro del grafo | **No determinable** sin el modelo |

- **Operadores nuevos para el censo TFLite:** CONV_2D 7×7/2, MAX_POOL_2D 3×3/2, CONCATENATION y LOGISTIC. Los dos últimos aparecen en el grafo ONNX de TinyissimoYOLO V8 (`tinyissimoyolo-v8.md:48,51`), pero no en el censo TFLite.
- **Consecuencia para los kernels.** La ruta `3x3_opt` concentra entre el 34 % (Pico) y el 87 % (Tiny, con `small_map`) de los MAC de STResNet. En STYOLO concentra del 21 % (Pico, dw) al 80 % (Tiny, dw). Es la ruta de ESP-NN menos validada del proyecto: tendría que validarse antes de reutilizarla (AGENTS.md, «Valida los operadores que reutilices»).
- **Observación numérica (inferencia).** Cada convolución descompuesta pasa a tres CONV_2D INT8 sin activación entre ellas. Eso añade dos recuantizaciones intermedias que ResNet-18 no tiene. [A] afirma que STResNet es «inherently quantization-friendly» (§6.1), pero solo publica exactitud FP32 (Tabla 6). Las caídas en INT8 están en [Z], no en [A] (§4).

## 4. Cuantización y despliegue declarados

- **Esquema de cuantización.**
    - [A] no lo describe. La Tabla 6 solo dice «RAM, latency, and INT8 performance are measured on STM32N6», con la exactitud en FP32.
    - [Z] dice INT8 «using ONNX Runtime», en ONNX QDQ (`*_qdq_int8.onnx`), calibrado con un subconjunto aleatorio del conjunto de entrenamiento.
    - Ninguna fuente dice si es por canal o por tensor.
- **Herramienta.**
    - [A]: «ST Edge AI Developer Cloud» (§6.1). No menciona STM32Cube.AI ni X-CUBE-AI.
    - [Z]: «STEdgeAI Core» 4.0.0 con su configuración por defecto y E/S asignadas.
- **Destino.**
    - [A]: NPU Neural-ART del STM32N6 (§1 y Tablas 5-8).
    - [Z]: placa STM32N6570-DK, motor «NPU/MCU». Solo marca el STM32N6 como soportado.

**STResNet (ImageNet-1K).** [A] Tabla 5, en FP32, sin indicar la resolución, y [Z] a 224.

| Variante | Top-1 [A] | Latencia [A] (ms) | RAM [A] (MB) | Top-1 FP32 / INT8 [Z] | Latencia [Z] (ms) | RAM interna [Z] (KiB) | Flash de pesos [Z] (KiB) |
|---|---:|---:|---:|---|---:|---:|---:|
| Tiny | 71,6 | 21,29 | 1,39 | 72,07 / 71,40 | 24,10 | 2205 | 4060,57 |
| Milli | 70,0 | 18,29 | 1,39 | 71,10 / 70,45 | 17,59 | 1421 | 3059,81 |
| Micro | 66,7 | 14,36 | 0,882 | 66,43 / 65,62 | 13,83 | 882 | 1534,12 |
| Nano | 58,8 | 10,91 | 0,833 | 59,32 / 58,25 | 9,46 | 759,5 | 992,04 |
| Pico | 48,8 | 8,24 | 0,833 | 49,42 / 46,98 | 7,54 | 784 | 607,27 |

**STYOLO (MS-COCO).**

- [A] Tabla 7 da el mAP a la resolución de entrenamiento y el benchmark a 320 px:

| Variante | Entrenamiento | mAP | Params (M) | Latencia (ms) | Flash (MB) | RAM (MB) |
|---|---|---:|---:|---:|---:|---:|
| Milli | 640 | 33,65 | 3,25 | 76,90 | 3,49 | 3,49 |
| Micro | 640 | 30,54 | 1,69 | 47,32 | 2,00 | 2,46 |
| Nano | 640 | 26,25 | 1,13 | 41,37 | 1,47 | 2,46 |
| Nano | 416 | 23,60 | 1,13 | 41,37 | 1,47 | 2,46 |
| Pico | 640 | 20,54 | 0,74 | 28,53 | 1,07 | 0,75 |
| Pico | 416 | 18,14 | 0,74 | 28,53 | 1,07 | 0,75 |

- La Tabla 8 añade STYOLO-Micro sin y con proyección: 30,54 y 30,12 mAP, 47,32 y 42,99 ms, y 4,26 y 2,46 MB de RAM.
- [Z] publica **AP50** (no mAP 50:95) en COCO y COCO-person:
    - Milli a 320: 45,64 en FP32 y 43,79 en INT8, con 67,18 ms, 2718,88 KiB de RAM interna y 800 KiB de externa;
    - Tiny a 288: 45,62 y 44,57, con 62,71 ms.

## 5. Memoria: pico de activaciones (estimación analítica)

**Método [C].**

- Tensores INT8 de 1 B por elemento, en el orden secuencial de construcción del grafo.
- Cada tensor vive desde su productor hasta su último consumidor. Se cuentan los atajos residuales y las salidas multiescala vivas.
- No hay operaciones *in situ*, ni scratch, ni alineación.

No es la política del asignador de Neural-ART ni la de TFLM. CSV: `memoria-activaciones.csv`.

| Modelo | Con proyección (§5.3) | Sin proyección (Conv3 de 64 canales) | Relación | Declarado |
|---|---:|---:|---:|---|
| STResNet, todas a 224 | 602 112 B (588 KiB), en Layer1 o en el stem | 1 003 520 B (980 KiB), en el MaxPool | 1,67× | «approximately a 2× reduction» ([A] §4.3); 0,833-1,39 MB (Tabla 5) |
| STYOLO, todas a 320 | 1 228 800 B (1200 KiB) | 2 048 000 B (2000 KiB) | 1,67× | Micro: 2,46 MB frente a 4,26 MB, 1,73× ([A] Tabla 8) |

- **El pico lo fija siempre el stem o Layer1**, a H/2-H/4 con 32-64 canales. No depende de la variante, salvo Tiny, cuyo 7×7 produce 16 canales, y el pico coincide.
- Esto concuerda con que [A] dé la misma RAM a STYOLO-Nano y STYOLO-Micro (2,46 MB) y a STResNet-Nano y STResNet-Pico (0,833 MB).
- **Pero no concuerda con STYOLO-Pico: 0,75 MB.** Su stem (Tabla 10) es idéntico al de Nano (Tabla 2), y la cota analítica es de 1,2 MB (§6, D6).
- **Implicación para el ESP32-S3 (inferencia).**
    - Ni siquiera la cota inferior de STResNet a 224 (588 KiB) cabe en los 512 KiB de SRAM interna del ESP32-S3. Ese dato es de la hoja de datos de Espressif y no se midió aquí.
    - STYOLO a 320 tampoco: requeriría PSRAM. La placa del proyecto tiene 8 MB (`mcu-arena-tflm-esp32s3.md:15`).
    - Aun así, sería una arena mayor que la de cualquier modelo medido hasta ahora en el proyecto.

## 6. Limitaciones y discrepancias

### 6.1 Lo que no se puede reproducir sin pesos

- La exactitud (top-1, mAP, AP50), la caída por INT8 y las escalas por canal. De estas dependen el reparto `accx`/`mult8` y cualquier contraste numérico con TFLite.
- La arquitectura de **Milli**: no hay tabla en [A] ni en [P]. Es justamente la variante STYOLO principal del zoo. También la configuración exacta del neck y la cabeza, y la forma del atajo.
- El grafo exportado: si incluye la decodificación, y si la cuantización es por canal o por tensor.
- Sí se puede reconstruir la arquitectura de Pico, Nano, Micro y Tiny con pesos aleatorios a partir del artículo, para estudiar la latencia y la memoria (no la exactitud). [P] está bajo CC BY 4.0.

### 6.2 Lo que impide la licencia

- **Pesos y modelos del zoo.** SLA0044, cláusula 4: uso «solely and exclusively on or in combination with» dispositivos ST (`object_detection/st_yolodv2tiny_pt/ST_pretrainedmodel_public_dataset/LICENSE.md`). No se descargaron.
- **Código fuente de los modelos.** El árbol Git de `stm32ai-modelzoo-services` v4.1.0 contiene:
    - `image_classification/pt/src/models/stresnet/stresnet_{tiny,milli,micro,nano,pico}.py`;
    - `object_detection/pt/src/models/yolod/detection/{backbones,detectors,necks,heads}/…`, incluidos `styolo_{tiny,milli,micro,nano,pico}.py` y `stresnet_pafpn.py`.

    Según los `LICENSE.md` de ese repositorio, `pt/src` está bajo **SLA0044**. **No se abrieron.** Seguramente resolverían Milli, el atajo y el neck. Pero una implementación derivada de ese código para el ESP32-S3 podría considerarse obra derivada sujeta a la cláusula 4. **Consultarlos es una decisión del equipo.** Reimplementar desde el artículo no tiene esa restricción.

### 6.3 Incoherencias internas del artículo y discrepancias con otras fuentes

| Id | Discrepancia | Fuente |
|---|---|---|
| D1 | La Tabla 2 (Nano) no reproduce los 0,95 M declarados con ninguna hipótesis de atajo (−9,3 % / +9,0 %). La desviación se repite en STYOLO-Nano | [A] Tablas 2 y 5; [C] |
| D2 | Pico tiene 0,62 M en la Tabla 5 y 0,60 M en la Tabla 6. [Z] da «~0.59–3.97 M» | [A], [Z] |
| D3 | «2.6× faster latency» que ResNet-18, pero la Tabla 5 no da latencia de ResNet-18 («-»). 21,29/8,24 = 2,58 es la relación entre Tiny y Pico | [A] §6.1 y Tabla 5 |
| D4 | En la Tabla 7, la fila de STYOLO-Micro mezcla el mAP y la latencia **sin** proyección (30,54 y 47,32 ms; Tabla 8) con la RAM **con** proyección (2,46 MB) | [A] Tablas 7 y 8 |
| D5 | YOLOX-Nano: la Tabla 7 da 1,08 M parámetros y 23,80 mAP. El README de YOLOX da 0,91 M, 1,08 **GFLOPs** y 25,8 (o 25,3) mAP. La columna de parámetros recoge los GFLOPs | [A] Tabla 7; [Y] README:50,59 |
| D6 | STYOLO-Pico declara 0,75 MB de RAM con el mismo stem que Nano (2,46 MB). La cota analítica de ese stem a 320 es de 1,2 MB | [A] Tablas 2, 7 y 10; [C] |
| D7 | La Tabla 7 rotula «Benchmark (320px)», pero la latencia, la Flash y la RAM son idénticas en las filas de 640 y de 416. El mAP y el rendimiento corresponden a resoluciones distintas | [A] Tabla 7 |
| D8 | «YOLOX-nano is 3× slower than STYOLOTiny» y «STYOLOTiny… +2.65 mAP» sobre YOLOX-Tiny, pero STYOLO-Tiny no aparece en ninguna tabla. 139,30/41,37 = 3,37 corresponde a STYOLO-Nano | [A] §6.2 |
| D9 | §5.1 remite a la «Table 9» para la alineación del neck, que es la Tabla 3 de [A]. [P] remite a la «Table 7», que es la de Ultralytics | [A], [P] |
| D10 | La ecuación 1 fija el núcleo en 3×3, pero el del stem es 7×7 | [A] §3.3 |
| D11 | STYOLO-Milli: RAM = Flash = 3,49 MB, posible duplicación | [A] Tabla 7 |
| D12 | El pie de la Tabla 5 menciona Flash, pero la tabla no tiene esa columna | [A] Tabla 5 |
| D13 | El top-1 FP32 y la latencia de [Z] difieren de [A]: por ejemplo, Milli tiene 71,10 frente a 70,0 y Tiny 24,10 ms frente a 21,29 ms (ST Edge AI Core 4.0.0 frente a Developer Cloud) | [A], [Z] |
| D14 | El manifiesto del proyecto da «Tiny, Milli, Micro», pero el zoo v4.1.0 solo publica STYOLO Tiny y Milli. `PLAN.md:49,60` (PR #74) atribuye una cabeza YOLOv8 y el #15 | §0 |

## 7. Estado por dimensión

| Dimensión | Estado | Motivo |
|---|---|---|
| Arquitectura | **Parcial** | Backbone completo para 4 de las 5 variantes desde las tablas. Falta Milli. Atajo, BN y MaxPool inferidos. Neck y cabeza inferidos de YOLOX |
| Matemática | **Parcial** | Parámetros: 2 de 4 coinciden con H2 y ninguna con H1. Nano es incoherente. MAC no declarados; recalculados de forma analítica |
| Algoritmos | **Parcial** | CompressNAS descrito (Tucker, proxy de MSE, ILP), sin los hiperparámetros del ILP ni las tablas de búsqueda |
| Operadores | **Parcial** | Lista prevista sin grafo. Cuatro nuevos para el censo |
| Kernels | **Parcial** | Rutas ESP-NN previstas por condiciones estructurales. `accx`/`mult8` sin determinar. `3x3_opt`, sin validar en el proyecto |
| Runtime | **Pendiente** | No hay grafo TFLite. Podría construirse desde el artículo con pesos aleatorios |
| Ensamblador | **Pendiente** | Depende del runtime |
| Memoria | **Parcial** | Pico analítico (588 KiB a 224; 1200 KiB a 320). No contrastado con TFLM |
| Cuantización | **Bloqueada** | INT8 QDQ con ONNX Runtime declarado ([Z]). Sin escalas: los pesos están bajo SLA0044 |
| Rendimiento físico | **Bloqueado** (exactitud) / **pendiente** (latencia) | Solo hay cifras del STM32N6. Latencia y memoria en el ESP32-S3: solo con una reimplementación de pesos aleatorios |
| Compatibilidad | **Parcial** | Todos los operadores previstos existen en TFLM. Las activaciones no caben en la SRAM interna del ESP32-S3 |
| Limitaciones y discrepancias | **Completa** | §6 (D1-D14) |

## 8. Siguientes pasos (propuestas; no ejecutadas)

1. Corregir `PLAN.md:49,60` y el campo de variantes de `manifiesto.csv:42` (§0), con la revisión del equipo.
2. Que el equipo decida si se consulta el código SLA0044 de `stm32ai-modelzoo-services` (§6.2) o si el análisis se limita al artículo.
3. Si se aprueba, generar un TFLite INT8 de STResNet-Nano y de STResNet-Micro con pesos aleatorios a partir de [A], solo para estudiar el grafo, la arena y la latencia. Ese TFLite permitiría validar en el host la ruta `3x3_opt` de ESP-NN antes de medirla en el ESP32-S3.

**Reproducción:** `python -I -X utf8 results/fases/fase1/fase1-3chan/styolo-stresnet/recalculo.py`. Los archivos de salida están en la misma carpeta; la salida de consola queda en `salida-recalculo.txt`.
