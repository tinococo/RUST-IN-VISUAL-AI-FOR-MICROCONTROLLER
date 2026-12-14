# Fase I de Nano-U: análisis por dimensiones

**Fecha:** 7 de diciembre de 2026 (ejecución en host el 6 de diciembre, hora local). **Autor:** el agente de apoyo (1chan). **Issue:** #6. **Prioridad:** A, por la orden del usuario del 2026-12-07. **Paper:** #20, F. Pizzolato, F. Pasti y N. Bellotto, «Nano-U: Efficient Terrain Segmentation for Tiny Robot Navigation», arXiv:2605.10210.

**Artefactos:** `nanou-botanicgarden` (SHA-256 `9a37bf94…`) y `nanou-tinyagri` (`49d20363…`), de `federico-pizz/Nano-U` en `db997ca`. BU-Net, el profesor U-Net, solo como referencia: no tiene TFLite publicado.

**Solo Fase I.** No se optimiza, no se implementa nada en Rust, no se modifica ninguna implementación original y no se selecciona ningún modelo. Las oportunidades de la §9 solo se **identifican**.

## 1. Qué se reutiliza y qué es nuevo

**Se reutiliza sin repetirlo:**

| PR | Qué aporta a Nano-U |
|---|---|
| #52 | Análisis estático: 35 operadores, 2 399 200 MAC, 3351 parámetros entrenables y pico lógico de 76 800 B (`results/modelos/tinyai-tflite-auditado/nanou-*`) |
| #57 | Etapas A y B: el TFLite coincide con `create_nano_u` y con el preset; el error está en la Tabla I del paper. BU-Net tiene 12 850 472 parámetros |
| #59 y #64 | Arena con el scratch de ESP-NN (head de 153 856 B) y cola persistente (7 900 B) |
| #61 | Despacho de ESP-NN de CONV_2D y DEPTHWISE_CONV_2D y dominio de la recuantización bit-exacta (0 canales fuera de dominio en Nano-U) |
| #68 y #73 | Método de medición en placa (F1 y F2) que 3chan aplicó a Nano-U |
| #77 | `1x1_fallback` con canales no múltiplos de 8, la misma ruta que usan las 1×1 de Nano-U con 3 o 4 canales |
| Validación en Rust (`validacion-rust-tflite.md`) | tract-tflite 0.23.11 carga Nano-U y difiere por el redondeo de la recuantización en la primera depthwise |
| 3chan, `e43f226` (rama `investigacion/fase1-placa-3chan`) | **Medido en placa por 3chan (integrado en el PR #79):** arena, F1, tiempos y perfil por operador de los dos Nano-U |

**Se analiza por primera vez aquí:**

- Los operadores `RESIZE_NEAREST_NEIGHBOR`, `MAX_POOL_2D` y `CONCATENATION` en TFLM y ESP-NN, incluido el desensamblado del build del firmware (§3).
- El origen de la diferencia de redondeo en nanou-tinyagri y su efecto en la máscara binaria con imágenes reales (§4).
- La exactitud en TinyAgri en host, con el preprocesado oficial (§5), y el bloqueo de Botanic Garden (§5.3).
- Los ciclos por MAC de cada operador, derivados del perfil de 3chan (§6).

## 2. Inventario por dimensión

Tipos de evidencia: **código** (lectura del fuente, con ruta y línea), **estático** (cálculo sobre el grafo), **desensamblado**, **predicción**, **host** (medido en el PC) y **placa** (medido en el ESP32-S3).

| # | Dimensión | Estado | Evidencia |
|---|---|---|---|
| 1 | Arquitectura | Hecho | Código y estático (#57). Nano-U es secuencial, sin saltos (`src/nanou/architectures.py:39-41`), así que **no tiene CONCATENATION**. BU-Net sí concatena (`architectures.py:119-122`) |
| 2 | Matemática | Hecho | Estático (#52, #57). Nuevo, medido en host: en 181 de 181 imágenes, la máscara `σ(x) > 0,5` es idéntica a `q > zp_salida` |
| 3 | Algoritmos (pre y posproceso) | Hecho | Código: Pillow BILINEAR a 80×60 al descargar, `/255`, `tf.image.resize` y `(x − 0,5)/0,5`; umbral 0,5 sobre la sigmoide (§5.1) |
| 4 | Operadores | Hecho | CONV y DW (#61); RESIZE, MAX_POOL y CONCATENATION nuevos (§3) |
| 5 | Kernels | Hecho | Despacho de ESP-NN (#61). MAX_POOL va a `esp_nn_max_pool_s8_esp32s3`. RESIZE no tiene kernel de ESP-NN: usa la referencia de TFLM (§3) |
| 6 | Runtime | Hecho | TFLM: hay que registrar RESIZE_NEAREST_NEIGHBOR y la salida ocupa 4800 B (3chan, `ebc9e18`). Fallo de `~MicroInterpreter()` tras un `AllocateTensors()` fallido, de 3chan (`6fbf175`): se cita, no se repite |
| 7 | Ensamblador | Parcial | Desensamblado de RESIZE, CONCATENATION y del despacho de MAX_POOL (§3). El de los kernels de CONV y DW es del #61. No se desensambló el `.S` de MAX_POOL |
| 8 | Memoria | Hecho | Predicción (#59, #64): 161 756 B usados y 161 760 B de arena mínima. **Placa (3chan, `e43f226`): mismos valores, diferencia de 0 B** |
| 9 | Cuantización | Hecho | Host: origen de la diferencia de tract en los dos modelos y efecto en la máscara (§4) |
| 10 | Rendimiento físico | Hecho (por 3chan) | **Placa (3chan, `e43f226`):** `Invoke()` de 106,09 ms y 25,46 M ciclos a 240 MHz en RAM interna. Ciclos por MAC derivados aquí (§6) |
| 11 | Compatibilidad | Hecho | Código y placa: F1 da 24 de 24 salidas idénticas a TFLite `BUILTIN_REF` (3chan). Rust: MicroFlow no la admite y tract usa otra aritmética (§4, §7) |
| 12 | Limitaciones y discrepancias | Hecho | Tabla I, Botanic Garden bloqueado y diferencias entre resolvedores de TFLite en host (§4, §5.3, §8) |

## 3. Operadores sin MAC: RESIZE_NEAREST_NEIGHBOR, MAX_POOL_2D y CONCATENATION

Fuentes: tflite-micro `c30ea54c` y esp-tflite-micro `131773e6`. Los cuatro archivos implicados (`resize_nearest_neighbor.cc`, `concatenation.cc` y sus `reference/*.h`) son idénticos en los dos commits salvo los finales de línea (`diff --strip-trailing-cr`). Esp-tflite-micro no tiene versión de ESP-NN de RESIZE ni de CONCATENATION: `kernels/esp_nn/` solo contiene add, batch_matmul, conv, depthwise_conv, fully_connected, hard_swish, logistic, mul, pad, pooling, quantize, reduce, softmax y transpose.

Datos estáticos por operador: `results/fases/fase1/fase1-nanou/operadores-sin-mac.csv` (`scripts/vision/analizar_operadores_nanou.py`). Los dos modelos tienen el mismo grafo.

### 3.1. RESIZE_NEAREST_NEIGHBOR

**Semántica en TFLM** (código):

- `Prepare` exige una entrada 4D y un tamaño 1D INT32 de 2 elementos y **constante** (`resize_nearest_neighbor.cc:49-57`). Copia el tipo de la entrada a la salida, pero **no comprueba la escala ni el zero point**. Si fueran distintos, el resultado sería erróneo sin ningún error.
- `Eval` pasa `align_corners` y `half_pixel_centers` (`:78-80`) a `reference_ops::ResizeNearestNeighbor`.
- Índice de origen, en float de precisión simple (`reference/resize_nearest_neighbor.h:29-48`): `min(floor((o + 0,5)·in/out), in − 1)` con `half_pixel_centers`. Copia `depth` bytes por píxel de salida con `memcpy` (`:94`).
- No hay recuantización ni aritmética sobre los datos.

**Nano-U** (estático, en los dos modelos):

| Paso | Entrada → salida | Factor | `align_corners` / `half_pixel_centers` | Misma escala y zp | Bytes de salida |
|---|---|---|---|---|---|
| 20 | 5×10×16 → 15×20×16 | 3×2 | false / true | Sí | 4800 |
| 25 | 15×20×16 → 30×40×16 | 2×2 | false / true | Sí | 19 200 |
| 30 | 30×40×8 → 60×80×8 | 2×2 | false / true | Sí | 38 400 |

- Con factores enteros, el índice en float32 coincide con la división entera `(o·in) // out` en todas las coordenadas de salida (emulación en float32; `indice_float32_igual_a_division_entera = True`).
- La entrada y la salida tienen la misma escala y el mismo zero point en los tres pasos, así que la copia es exacta.
- El origen de `half_pixel_centers = true` es `UpSampling2D(interpolation="nearest")` (`architectures.py:70-76`).

**Desensamblado** del objeto ya compilado del firmware (build `b-espnn` del #68, ESP-IDF v5.5.4, `-O2`; `resize_nearest_neighbor.cc.obj`, SHA-256 `773d878d…`), en la rama INT8 de `ResizeNearestNeighborEval`:

- El bucle de x va de `0x988` a `0x9e6`. **Por píxel de salida** hace `float.s`, `add.s` y `mul.s`, una **llamada a `floorf`** (`0xa07`), `trunc.s`, `min`/`max`, `mull` y una **llamada a `memcpy`** de 8 o 16 bytes (`0x9de`).
- La escala se calcula con `__divsf3` (división en software) **una vez por fila**, no por píxel (`0x976`, antes del bucle de x).
- Total por inferencia: 6300 llamadas a `floorf` en el bucle de píxeles, 6300 a `memcpy` y 62 400 bytes copiados. La revisión de 3chan encontró en el desensamblado una llamada más a `floorf` por fila de salida (`0xaa8`, índice y) y un segundo `__divsf3` por fila (`0xa87`): **6405 `floorf` y 210 `__divsf3`** en total (inferido del desensamblado). La columna `llamadas_floorf` de `operadores-sin-mac.csv` cuenta solo los píxeles. El coste por píxel y la conclusión no cambian.

**Coste medido** (placa, 3chan, `e43f226`, `operadores.csv`):

- 44 902, 159 617 y 610 376 ciclos en los pasos 20, 25 y 30. Son 150, 133 y 127 ciclos por píxel de salida.
- En total, el **3,2 %** de los ciclos de `Invoke()`.

**Memoria:**

- La operación no es in situ: la salida es de 2 a 4 veces mayor que la entrada y el planificador de TFLM le asigna otro búfer.
- La salida del paso 30 (38 400 B) está viva en el pico lógico del paso 31 (#52). Sin el scratch de ESP-NN (head `ansi_c` de 76 800 B) es la mitad del head.
- Con ESP-NN, la arena la fija el scratch de la depthwise del paso 3 (115 456 B, #59), no RESIZE.

### 3.2. MAX_POOL_2D (nuevo para Nano-U; no estaba en el #61)

- Hay 3 operadores, VALID, con filtro y stride de 2×2, 2×2 y 3×2. Los canales son 4, 8 y 16, y cada uno conserva la escala y el zero point de su entrada.
- Esp-tflite-micro despacha a `esp_nn_max_pool_s8` si `depth % 4 == 0` (`kernels/esp_nn/pooling.cc:123-145`). En el ESP32-S3 es `esp_nn_max_pool_s8_esp32s3`, que vuelve a `_ansi` si los búferes no están alineados a 8 B (con C múltiplo de 8) o a 4 B, o si los límites de activación no caben en int8 (`esp_nn_max_pool_s8_esp32s3.c:107-119`).
- Los búferes de la arena de TFLM están alineados a 16 B, así que se predice el camino S3 en los tres. El objeto `pooling.cc.obj` del firmware enlaza ambas funciones.
- **Placa (3chan):** 30 654, 18 854 y 4577 ciclos, el 0,21 % de `Invoke()`.

### 3.3. CONCATENATION (no está en Nano-U)

**Nano-U no tiene CONCATENATION** (inventario del #52 y `architectures.py:39-41`). Se analiza por BU-Net, que concatena cada salto del encoder con el decoder (`architectures.py:119-122`), y por si una variante de Nano-U añadiera saltos.

**TFLM** (código, `concatenation.cc`):

- En INT8, `Prepare` **exige que cada entrada tenga la misma escala y el mismo zero point que la salida** (`:178-184`). Si no, falla en `Prepare`: no hay camino de recuantización.
- Exige activación `NONE` (`:145`) y un máximo de 10 entradas (`kMaxInputNum`, `:30`, `:155-156`).
- `Eval` es una copia de `memcpy` por cada bloque externo y entrada (`reference/concatenation.h:64-72`). En el objeto compilado solo aparecen `memcpy` y `abort`, sin aritmética.
- No hay kernel de ESP-NN.

**Conversor** (host, sintético, `scripts/vision/probar_concat_cuantizada.py`, TF 2.15.1, `results/fases/fase1/fase1-nanou/concat-cuantizada-tf215.json`):

- En dos grafos con pesos fijos (ramas con rango 1:20, y un bloque de subida tipo BU-Net con UpSampling2D + Concatenate), el conversor INT8 **unifica la escala y el zero point** de todas las entradas con la salida.
- No inserta operadores de recuantización: los productores escriben directamente en la escala común.
- Por tanto, el coste no está en el runtime (copia pura y compatible con TFLM), sino en la **precisión**: la rama de rango pequeño se cuantiza con la escala de la grande.
- No se ha medido el efecto en BU-Net, porque no hay TFLite de BU-Net.

**Memoria:** la salida es un búfer nuevo del tamaño de la suma de las entradas, que siguen vivas hasta la copia. El pico del bloque es la suma de las entradas más la salida, salvo que el runtime haga que los productores escriban en el búfer de salida (TFLM no lo hace).

**BU-Net en el MCU:** sus 12 850 472 parámetros ocuparían unos 12,9 MB en INT8, por encima del flash habitual de un ESP32-S3 (inferido; no se ha convertido). Además, `PadToMatch` recorta con `tf.shape` dinámico (`architectures.py:12-30`), lo que en TFLite produciría operadores de forma dinámica. No se ha comprobado.

## 4. Cuantización: origen de la diferencia de redondeo y efecto en la máscara

La frase «2 de Nano-U difieren por el redondeo de la recuantización» (PLAN.md; `estado-modelos.md:38`) viene de la validación en Rust: tract-tflite 0.23.11 carga los dos Nano-U y su salida difiere de la de TFLite `BUILTIN_REF`. No es una diferencia entre los dos TFLite.

**Primera capa** (host; nanou-tinyagri añadido aquí con el fixture del #52; `intermedios-nanou-tinyagri.csv` y `recuantizacion-nanou-tinyagri.json`):

| Modelo | Primera DEPTHWISE: iguales | Diferencias a menos de 0,008 de un empate en ,5 | Salida: iguales | Dif. máx. |
|---|---|---|---|---|
| nanou-botanicgarden (validación en Rust) | 14 364 / 14 400 | 36 de 36 | 3481 / 4800 | 11 cuantos |
| nanou-tinyagri (nuevo) | 14 363 / 14 400 | 37 de 37 (distancia máx. 0,0077) | 2970 / 4800 | 18 cuantos |

En los dos modelos, el camino entero de referencia (multiplicador Q31, `SaturatingRoundingDoublingHighMul` y `RoundingDivideByPOT`: doble redondeo) reproduce TFLite en 14 400 de 14 400 valores. El redondeo del producto real reproduce tract en 14 400 de 14 400. En tinyagri, el error se acumula hasta 34 cuantos en la penúltima CONV_2D (`intermedios-nanou-tinyagri.csv`).

**Tract coincide con el resolvedor por defecto de TFLite** (host, 181 imágenes de TinyAgri; `mascara-tract-tinyagri.json` y `exactitud-tinyagri.json`). Los tres resolvedores de TFLite se comparan en `resolvedores-tinyagri.json`, que genera `scripts/vision/comparar_resolvedores_nanou.py` (añadido por 3chan en la revisión: versiona la fila sin delegados, que no tenía artefacto, y reproduce las demás cifras de la tabla). Es el hallazgo nuevo:

| Comparación (868 800 valores por modelo) | nanou-tinyagri | nanou-botanicgarden* |
|---|---|---|
| tract frente a TFLite con el resolvedor por defecto (con nodo `DELEGATE`) | **868 800 idénticos** | **868 800 idénticos** |
| tract frente a `BUILTIN_REF` | 505 389 idénticos; dif. máx. 24 | 438 655 idénticos; dif. máx. 38 |
| Píxeles de la máscara distintos frente a `BUILTIN_REF` | **1682 (0,19 %)**, en 180 de 181 imágenes | 8284 (0,95 %), en 171 de 181 |
| `BUILTIN_WITHOUT_DEFAULT_DELEGATES` frente a `BUILTIN_REF` | 859 763 idénticos (9037 distintos, en las 181 imágenes); dif. máx. 1; **0 píxeles de máscara** | 868 790 idénticos (10 distintos, en 10 imágenes); dif. máx. 1; 0 píxeles de máscara |

\* nanou-botanicgarden se aplica a TinyAgri, fuera de su dominio. Esta fila solo mide el efecto numérico, no la exactitud.

**Conclusiones:**

- **Origen:** tract implementa la misma aritmética que el resolvedor por defecto de TFLite en host (el que lleva el nodo `DELEGATE`; en TF 2.x el delegado por defecto es XNNPACK, pero aquí no se ha comprobado por nombre), no el contrato de referencia de TFLM. La diferencia nace en los empates a ,5 del doble redondeo.
- Los kernels optimizados sin delegado tampoco son bit-exactos con `BUILTIN_REF`: difieren en 9037 valores (tinyagri) y en 10 (botanicgarden), con una diferencia máxima de 1 cuanto y sin cambiar ningún píxel de la máscara (`resolvedores-tinyagri.json`). Su causa no se ha investigado.
- **Efecto en la máscara** de nanou-tinyagri: cambia el 0,19 % de los píxeles. La métrica casi no se mueve: mIoU de 0,8935 (`BUILTIN_REF`) frente a 0,8930 (tract o por defecto) y F1 de 0,9430 frente a 0,9427.
- **El ESP32-S3 sigue la referencia:** 3chan obtiene 24 de 24 salidas idénticas a `BUILTIN_REF` en la placa (`e43f226`).
- **Consecuencia para el código oficial:** la evaluación de Nano-U usa `tf.lite.Interpreter(model_path=...)` sin resolvedor (`src/nanou/predictor.py:111`). Sus cifras de host salen de la aritmética del resolvedor por defecto, no de la del MCU. En TinyAgri la diferencia no cambia el redondeo a tres cifras de ninguna métrica (§5.2).
- Para Rust (Fase II): un motor que quiera ser bit-exacto con la placa debe implementar el doble redondeo de referencia. La conclusión de la validación en Rust no cambia.

## 5. Exactitud en sus datasets

### 5.1. Réplica del protocolo oficial

`scripts/vision/descargar_tinyagri_nanou.py` replica `src/nanou/fetch.py` de `db997ca`:

- secuencias `Crops` y `Tomatoes` × `scene1` y `scene2` (`:68-71`);
- emparejado por número de frame (`:36-37`, `:148-180`);
- partición secuencial 70/20/10 con `round()` (`:132-145`);
- Pillow BILINEAR para la imagen y NEAREST para la máscara, a 80×60 (`:183-200`), con Pillow 12.3.0, la versión fijada en `pyproject.toml:30`.

`scripts/vision/evaluar_nanou_tinyagri.py` replica:

- el orden `sorted_by_frame` y el emparejado por nombre (`src/nanou/data.py:16-42`, `:202-228`);
- la carga y la normalización (`data.py:250-266`, `config/base.yaml:79-82`);
- la cuantización y la descuantización (`predictor.py:131-155`);
- la sigmoide (`predictor.py:27-29`);
- las métricas agregadas con umbral 0,5: mIoU = media de los IoU de frente y fondo (`src/nanou/metrics.py:147-197`).

Diferencias declaradas: se usa `BUILTIN_REF` (además del resolvedor por defecto) y TF 2.15.1 en lugar de 2.20.0.

### 5.2. TinyAgri (medido en host)

- **Disponibilidad:** `huggingface.co/datasets/federico-pizz/TinyAgri`, licencia **MIT** (`cardData` del repositorio), revisión fijada `e05697c8`.
- El plan reproduce los 1267/362/181 pares del README de Nano-U.
- Se descargó **solo el split de test**: 181 pares y 82 690 555 B originales, por debajo del límite de 2 GB. El repositorio completo declara 2,56 GB de `usedStorage`.
- Ubicación: `NEUROYAMS-LAB/datasets/nano-u/TinyAgri`, fuera de git. El SHA-256 de cada original y de cada procesado está en `results/fases/fase1/fase1-nanou/manifiesto-tinyagri-test.csv`, sin imágenes.

| nanou-tinyagri, test (181 imágenes) | mIoU | F1 | Precisión | Recall |
|---|---|---|---|---|
| Host, `BUILTIN_REF` (la aritmética de la placa) | **0,8935** | **0,9430** | 0,9339 | 0,9522 |
| Host, resolvedor por defecto (= tract) | 0,8930 | 0,9427 | 0,9338 | 0,9518 |
| README de Nano-U (`db997ca`, INT8, código oficial) | 89,3 % | 94,3 % | 93,4 % | 95,2 % |

**La exactitud publicada se reproduce** con el modelo entregado. Por secuencia, el mIoU va de 0,816 (`Crops_scene2`) a 0,933 (`Tomatoes_scene1`).

Precauciones:

- El README advierte que las cifras del preset del paper son otras: 0,700 en INT8 por un fallo de calibración (README, «What changed»). El modelo entregado corresponde al preset ajustado.
- No se ha leído la tabla de resultados del PDF del paper para esta comparación.

### 5.3. Botanic Garden: bloqueado

- **Licencia:** el repositorio `robot-pesg/BotanicGarden` no declara licencia (la API de GitHub devuelve `license: null`) y su README no contiene ninguna.
- **Tamaño:** se distribuye por secuencias en OneDrive o Baidu, de 13 a 83 GB cada una. Las anotaciones son de LabelMe.
- **Reproducibilidad:** Nano-U no publica ni la conversión a máscaras binarias de la clase *path* ni las listas de la partición: `fetch.py` solo deja una nota (`BOTANICGARDEN`, «no packaged release»). Las 1181 imágenes cuadran con las de las 5 secuencias anotadas (233 + 206 + 270 + 216 + 256), pero el test de 118 imágenes no se puede reconstruir sin ambigüedad.

Por lo tanto, **no se descarga**. La exactitud de nanou-botanicgarden queda bloqueada.

## 6. Rendimiento en placa: ciclos por MAC (derivado de la medición de 3chan)

Se cruza el perfil por operador de 3chan (`e43f226`, `results/fases/fase1/fase1-3chan-placa/operadores.csv`, mediana de 2 ciclos) con los MAC del #52, mediante `scripts/vision/derivar_ciclos_nanou.py`. Resultado en `results/fases/fase1/fase1-nanou/ciclos-por-mac-placa-3chan.csv`. Es un cálculo sobre una medición ajena.

Convenciones: las fracciones son sobre la suma de los ciclos por operador (25 429 681), el 99,88 % de los 25 460 822 de `Invoke()`. A la precisión mostrada coinciden. Los pasos de esta sección, de la §3 y de `operadores-sin-mac.csv` se numeran desde 1; `intermedios-nanou-tinyagri.csv` y `operadores.csv` de 3chan, desde 0.

| Grupo (nanou-tinyagri) | Fracción de ciclos | Fracción de MAC | Ciclos/MAC |
|---|---|---|---|
| 9 operadores con C_entrada < 8: DW de 3 y 4 canales a 60×80 y 30×40, y CONV 1×1 de 3 y 4 canales | **76,1 %** | 32,8 % | DW de 15,0 a 28,5; 1×1 de 34,5 a 42,8 |
| DW con 8 canales (4: pasos 8, 11, 28 y 31) | 12,4 % | — | 5,8 a 5,9 |
| 1×1 con 8 canales de entrada (4) | 3,4 % | — | 2,3 a 2,7 |
| DW con 16 canales (6) | 3,0 % | — | 2,3 a 3,0 |
| 1×1 con 16 canales de entrada (6) | 1,6 % | — | 0,96 a 1,29 |
| RESIZE_NEAREST_NEIGHBOR (3) | 3,2 % | 0 | 127 a 150 ciclos por píxel |
| MAX_POOL_2D (3) | 0,21 % | 0 | — |

Los dos modelos dan las mismas fracciones (mismo grafo).

**Frente a la cifra de los autores** (evidencia del README, no medida aquí):

- El README de Nano-U (`db997ca`, «Hardware Efficiency (ESP32-S3-CAM)») declara 581 ms por inferencia y 281 KB de pico de RAM interna (*stack painting*) con su motor Rust: un fork de MicroFlow que resuelve el grafo en compilación (`federico-pizz/microflow-rs`, rama `buffer-reuse`; `firmware/Cargo.toml:62`). Usa `CpuClock::max()` (`firmware/src/bin/analysis.rs:25`).
- TFLM + ESP-NN tarda 106,09 ms en la placa de 3chan, unas 5,5 veces menos.
- **No es una comparación controlada**: cambian el runtime, la placa, la medición, la ubicación de los búferes y lo que incluye cada cifra. Los 281 KB son la RAM total con la pila, no una arena.
- Esto motiva la comparación controlada Rust/C++ de la Fase II. No permite concluir nada sobre Rust.

**Interpretación** (inferida, coherente con el #61 y el #77): el coste lo dominan las capas de alta resolución con 3 o 4 canales. Ahí ESP-NN cae en rutas C escalares (`esp_nn_conv_s8_1x1`, `dw_s16_chpad` con conversión en C, y `esp_nn_depthwise_conv_s8_opt` con `ch = 3`).

## 7. Compatibilidad

- **TFLM + ESP-NN:** los 4 tipos de operador están en TFLM, y CONV, DW y MAX_POOL tienen kernel de ESP-NN. Hay que registrar `RESIZE_NEAREST_NEIGHBOR`: el resolvedor de `main` no lo tiene (`firmware/tflm-esp-nn-arena/main/main.cc:225-237`). Sí lo tiene el de 3chan (`ebc9e18`).
- **Salida:** 4800 B. No cabe en `g_salida[4096]` (`main.cc:191`); 3chan la amplió con `NY_SALIDA_MAX_B=8192`.
- **Arena:** 161 760 B en RAM interna (placa, 3chan). F1 es bit-exacto: 24 de 24 salidas idénticas, con arena normal y mínima y en 2 arranques.
- **Motores Rust:**
    - El MicroFlow del proyecto (`matteocarnelos/microflow-rs@89ad16d`) no la admite, porque le faltan RESIZE_NEAREST_NEIGHBOR y MAX_POOL_2D (validación en Rust).
    - El fork de los autores (`federico-pizz/microflow-rs`, rama `buffer-reuse`) sí la ejecuta en su firmware (README de Nano-U). No se ha compilado ni medido aquí, y su aritmética de recuantización no se ha contrastado con `BUILTIN_REF`.
    - Tract 0.23.11 la ejecuta con la aritmética del resolvedor por defecto de TFLite, no con la de TFLM (§4).

## 8. Limitaciones y discrepancias

- **Canales del decoder frente a la Tabla I:** sigue siendo una discrepancia del paper. El TFLite, `create_nano_u` y el preset coinciden entre sí (#57). No se ha consultado a los autores.
- **Resolvedores de TFLite en host:** por defecto, sin delegados y `BUILTIN_REF` dan tres salidas distintas. Toda comparación bit a bit con la placa debe usar `BUILTIN_REF`.
- La exactitud de nanou-botanicgarden está bloqueada (§5.3). Aplicado a TinyAgri obtiene un mIoU de 0,45, pero es un dato fuera de dominio y no mide su exactitud.
- Los tiempos son de 3chan en una configuración: RAM interna, 240 MHz y su firmware y `sdkconfig`. No se extrapolan a otras configuraciones. Ningún tiempo de host se usa como tiempo de MCU.
- El análisis de CONCATENATION en el conversor es sintético: no mide BU-Net.

## 9. Oportunidades identificadas (no implementadas; Fase II)

| Oportunidad | Evidencia | Techo o alcance | Tipo de cambio y condiciones de equivalencia |
|---|---|---|---|
| Más canales (≥ 8, idealmente 16) en las etapas a 60×80 y 30×40 | 76 % de los ciclos con el 33 % de los MAC (§6) | El mayor margen visible. Cambia la exactitud | De **arquitectura**: exige reentrenar y volver a medir la exactitud. Decisión del equipo |
| Kernels de ESP-NN para C = 3 y 4 (DW 3×3 y 1×1) | Rutas C escalares (#61, #77); 15 a 43 ciclos/MAC | Hasta el 76 % del tiempo afectado | De **runtime**: debe ser bit-exacto con `BUILTIN_REF` en las 6 fixtures de 3chan y en las 181 imágenes |
| RESIZE con índice entero o copia de filas completas (sin `floorf` ni `memcpy` por píxel) | Desensamblado (§3.1); índice entero = float32 en Nano-U | ≤ 3,2 % de `Invoke()` | De runtime: es una copia exacta, verificable byte a byte |
| Fusionar RESIZE con la depthwise siguiente (leer con índice `o // f`) | La salida de 38 400 B está viva en el pico lógico (#52) | Reduce el head sin scratch (76 800 B). Con ESP-NN la arena la fija el scratch del paso 3 | De runtime: exige otro planificador o kernel. Equivalencia bit a bit |
| Evitar el relleno de canales a 8 del scratch de DW (`dw_s16_canales_a_8`, 115 456 B) | #59: duplica el head de la arena (de 76 800 a 153 856 B; la arena total pasa de 84 700 a 161 760 B, ×1,91) | Cota superior de −77 056 B. Quitar solo el relleno (C = 4) daría unos −57,7 KB (inferido con la fórmula del #59) | De runtime o de arquitectura (canales ≥ 8) |
| Comparación controlada del fork MicroFlow de los autores (Rust, grafo en compilación) frente a TFLM + ESP-NN | 581 ms (README) frente a 106,09 ms (3chan), sin controlar | Por determinar | Experimento de Fase II: misma placa, frecuencia, entrada y memoria, con equivalencia de la salida frente a `BUILTIN_REF` |
| BU-Net con saltos | CONCATENATION es copia pura en TFLM, pero comparte la escala (§3.3) | Coste de precisión, no de tiempo | Solo relevante si se adoptan saltos |

## 10. Matriz de potencial: fila de Nano-U (para copiar a PLAN.md)

| Arquitectura | Latencia `Invoke()` (ESP32-S3, 240 MHz) | Arena y memoria | Exactitud | Compatibilidad TFLM/ESP-NN | Disponibilidad y licencia | Tipo de evidencia | Oportunidades identificadas | Responsable |
|---|---|---|---|---|---|---|---|---|
| Nano-U (botanicgarden, tinyagri) | 106,09 ms (25,46 M ciclos; interna) — **placa** (3chan, `e43f226`, PR #79 integrado). El README de los autores da 581 ms con su motor Rust, sin controlar | 161 756 B usados y 161 760 B mínima, al byte con la predicción — **placa + predicho** | TinyAgri: mIoU 0,8935 y F1 0,9430 (`BUILTIN_REF`), igual que el README — **host**; Botanic Garden — **bloqueado** (sin licencia ni partición) | F1 24/24 bit-exacto; RESIZE_NEAREST en el resolvedor; salida de 4800 B (búfer ≥ 8192) — **placa**; tract = resolvedor por defecto ≠ referencia — **host** | Código y pesos MIT o Apache-2.0; TinyAgri MIT; Botanic Garden sin licencia — **código** | placa + host + predicho + bloqueado | C < 8 a alta resolución: 76 % de los ciclos (arquitectura o kernels); scratch de DW con canales a 8 duplica la arena; RESIZE ≤ 3,2 % — **identificadas** | 1chan |

## 11. Lo que NO está demostrado

- La exactitud de nanou-botanicgarden en su dataset (bloqueada).
- ~~La exactitud medida **en placa** sobre TinyAgri.~~ **Demostrada después** por 3chan (PR #79, commit `e827eae`):
    - **Arranque 1, completo:** 2172 de 2172 salidas `CASO` idénticas a `BUILTIN_REF`, con 362 pares modelo-imagen (2 modelos × 181 imágenes × 2 arenas × 3 repeticiones). El resultado es mIoU 0,8935 y F1 0,9430, igual que en host.
    - **Arranque 2, interrumpido al cerrarse la sesión:** 1893 de 1893 idénticas; se conserva.
    - **Arranque 3, que repite completo el 2** (commit `29a0e61`): 2172 de 2172 idénticas, con 362 pares.
    - **Recuento de 1chan:** lo verificó desde los registros brutos `nanou181__arranque{1,2,3}.txt`.
    - Con dos arranques completos, el 1 y el 3, ya no queda nada pendiente en este punto.
- La causa de las diferencias de ≤ 1 cuanto de los kernels optimizados de TFLite sin delegado, y la identidad del delegado por defecto (XNNPACK) por nombre.
- Cualquier ganancia de las oportunidades de la §9: ninguna se ha implementado ni medido.
- La evaluación en placa que declaran los autores (README `:39`: ESP32 con su motor, 89,3 % de mIoU y 94,3 % de F1 en 180 frames de TinyAgri) es evidencia declarada, no reproducida aquí ni hecha con TFLM.
- Las cifras del README de Nano-U (581 ms, 281 KB y 470 mW) no se han reproducido. La diferencia con TFLM + ESP-NN no está atribuida a ninguna causa.
- El comportamiento de BU-Net cuantizado (no hay TFLite) y el de CONCATENATION en un modelo real.
- El ensamblador de `esp_nn_max_pool_s8_esp32s3.S` (solo se leyó su despachador en C).

## Reproducción

Los comandos exactos, las versiones y los SHA-256 están en `results/fases/fase1/fase1-nanou/procedencia.json`. Los scripts son `scripts/vision/descargar_tinyagri_nanou.py`, `evaluar_nanou_tinyagri.py`, `comparar_mascaras_tract.py`, `analizar_operadores_nanou.py`, `probar_concat_cuantizada.py`, `comparar_resolvedores_nanou.py` y `derivar_ciclos_nanou.py`. Se reutilizan `volcar_intermedios.py`, `analizar_recuantizacion.py` y el binario `comparar_intermedios_tflite` sin cambios.

Los datos, los tensores por imagen y los builds quedan fuera del repositorio.
