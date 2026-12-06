# Preprocesado original de los modelos de NEUROYAMS LAB

**Fecha:** 2026-12-06. **Alcance:** `mcunet-in0`, `micronets-vww2-oficial` y `person-detect-tflm`. **Datos estructurados:** `lab/modelos/investigacion/preprocesado-investigado.json`. **Etiquetas:** `lab/modelos/etiquetas/` (procedencia en `PROCEDENCIA.md`).

## Niveles de evidencia

- **A:** código original de entrenamiento, evaluación o despliegue, o medición directa sobre el `.tflite`.
- **B:** documentación oficial (README, guías o paper).
- **C:** inferencia. Deducir la normalización de la escala y el punto cero del tensor es siempre nivel C.

En las fórmulas, `p` es el píxel uint8 (0–255) y `q` el valor int8 del tensor de entrada.

## Trabajo previo

- `docs/lab/manual.md:52-53` y `lab/modelos/*.json` marcaban como **inferida** la normalización `(x−127,5)/127,5` de MCUNet VWW y de person_detect, y como **no deducible** la de MicroNet VWW-2.
- `docs/journal/posts/2026-12-06-neuroyams-lab.md:53` pedía confirmarlas.

Este documento sustituye esas inferencias por evidencia de nivel A o B donde existe. No modifica los contratos de `lab/modelos/*.json`.

## Método

- **Lectura de fuentes locales.** Se leyeron `upstream/mcunet` (commit `9c164f84`), `upstream/ML-zoo` (commit `fec0bb5b`, leído con `git show`, porque el checkout de trabajo está vacío) y `upstream/tflite-micro` (commit `c30ea54c`).
- **Fuentes remotas** (en `upstream/` no estaban):
    - el ejemplo de `esp-tflite-micro`, porque el clon es parcial (`blob:none`);
    - `ml-embedded-evaluation-kit` de Arm;
    - el preprocesado de slim en `tensorflow/models`;
    - torchvision;
    - el paper de MicroNets.

    Todo con commit fijado, descargado en el scratchpad y sin tocar `upstream/`.
- **Lectura de los modelos.** Los parámetros se leyeron con TF 2.15.1 (`tf.lite.Interpreter`). El entorno indicado, `.tflite-venv`, no existe; se usó `RUST-IN-VISUAL-AI-FOR-MICROCONTROLLER/.vision-venv`.
    - person_detect no carga en TF 2.15 por `quantized_dimension`; se leyó con `tensorflow.lite.python.schema_py_generated` sin modificar el archivo.
    - Los metadatos de los tres modelos se leyeron con el mismo esquema.
- **Hashes verificados al leer:** `4791f13a…`, `0c295ece…` y `808cfdfc…`.

## 1. `mcunet-in0` (`mcunet-10fps_imagenet.tflite`)

**Medido:**

- entrada `[1,48,48,3]` int8, escala `0.007843137718737125` (2/255) y punto cero `−1`;
- salida `[1,1000]` int8, escala `0.14656` y punto cero `−32`;
- la última operación es `RESHAPE` y no hay `SOFTMAX`;
- metadatos: esquema 3, `description = "TOCO Converted."`, `min_runtime_version = "1.5.0"`, sin `CONVERSION_METADATA`.

**Preprocesado de la evaluación INT8 original** (`upstream/mcunet/eval_tflite.py`):

1. `ImageFolder` carga la imagen con PIL `convert("RGB")`, que da RGB en orden R, G, B. Fuentes: `eval_tflite.py:47` y torchvision `folder.py:264`.
2. `Resize(int(48·256/224))`, es decir `Resize(54)`: el lado corto pasa a 54 px conservando la proporción, con interpolación bilineal por defecto (`eval_tflite.py:36`; torchvision `transforms.py:338`).
3. `CenterCrop(48)` (`eval_tflite.py:37`).
4. `ToTensor()`, que da [0,1] con `div(255)`. El comentario de `eval_tflite.py:32` dice que en la evaluación TFLite no se normaliza.
5. Paso a NHWC (`:58`) y `q = (x·255 − 128).astype(np.int8)` (`:60`). Medido: para los 256 valores, el resultado es exactamente `q = p − 128`.

**Modelo en coma flotante:** `Normalize(mean=0.5, std=0.5)`, es decir [−1,1] (`eval_torch.py:35`). El script de conversión del repositorio calibra con esa misma normalización y declara `inference_input_type = tf.int8` (`generate_tflite.py:57-70` y `:96-104`).

**Coherencia con el tensor.** Con escala 2/255 y punto cero −1, `q = p − 128` representa el valor real `(p − 127)·2/255`, que es el valor ideal `(p − 127,5)/127,5` más 1/255: medio paso de cuantización. Es la convención del propio upstream, y la cifra de top-1 INT8 del README (40,4 %, `README.md:95`) procede de esa cadena de evaluación; esto último es nivel C, porque el README no dice qué script la produjo.

!!! warning "Diferencia con el contrato actual del laboratorio"
    El contrato de `lab/modelos/*.json`, `q = rint((p−127,5)/127,5/escala) + punto_cero`, cae en empates exactos de 0,5 y **difiere de `p − 128` en 128 de los 256 valores**, en 1 LSB. Medido con escala float32. Para reproducir el upstream, la conversión debe ser entera: `q = p − 128`.

**Etiquetas.**

- El índice de salida es el de `ImageFolder`, que ordena las carpetas con `sorted()` (torchvision `folder.py:41`), y `eval_tflite.py:67` compara `argmax` con ese índice.
- Con las carpetas de `val` nombradas por wnid (convención estándar no explicitada en el repositorio, nivel C), el índice 0 es `n01440764` (tench) y el 999 es `n15075141`.
- 1000 salidas, sin clase de fondo.
- Archivo: `lab/modelos/etiquetas/imagenet1k_etiquetas.tsv`, derivado de `tensorflow/models` bajo Apache-2.0.
- La salida son **logits**, sin softmax.

## 2. `micronets-vww2-oficial` (`vww2_50_50_INT8.tflite`)

**Medido:**

- entrada `[1,50,50,1]` int8, escala `0.0075491783` y punto cero `−72`;
- salida `[1,2]` int8, escala `0.054578` y punto cero `34`;
- la última operación es `RESHAPE` y no hay `SOFTMAX`;
- metadatos: esquema 3, `"MLIR Converted."`, `min_runtime_version = "1.5.0"`, sin `CONVERSION_METADATA`.

**ML-zoo (B):**

- La entrada es "A 50x50 input image" y la salida es "0=no person present, 1=person present" (`README.md:46-72`).
- `get_class_labels.sh:19-21` genera `Not Person` y `Person`.
- El ML-zoo no publica el código de entrenamiento.

**Paper MicroNets (arXiv:2010.11267, B):**

- Sección 4.1, página 5: las imágenes de VWW se redimensionan a 224×224 y se usa "the standard ImageNet data preprocessing pipeline".
- Sección 5.2.1, página 7: la entrada se redimensiona a 50×50×1 y se convierte de RGB a escala de grises; se entrena con *quantization-aware training*.
- No especifica la normalización de los píxeles. La frase sobre ImageNet es ambigua.

**Despliegue oficial de Arm** (`ml-embedded-evaluation-kit`, etiqueta 24.08, commit `c66ecb27`). Su caso de uso `vww` descarga **vww4_128_128_INT8** del mismo ML-zoo (`scripts/py/use_case_resources.json:83-94`), no vww2. Su preprocesado es:

1. Conversión a gris con `0.299R + 0.587G + 0.114B`, truncada a uint8 (`ImageUtils.cc:110-121`, `VisualWakeWordProcessing.cc:41-45`).
2. Comentario: "VWW model pre-processing is image conversion from uint8 to [0,1] float values, then quantize them with input quantization info". Conversión: `q = static_cast<int8_t>((p/255.0f)/escala + offset)` y saturación (`VisualWakeWordProcessing.cc:46-57`). El cast **trunca hacia cero**, no redondea.
3. Para las imágenes de prueba: PIL `convert("RGB")`, lado corto al tamaño de entrada con `BILINEAR` y recorte central (`gen_rgb_cpp.py:138-153`, `:210`).
4. Etiquetas: "Person detected: No" y "Person detected: Yes" (`resources/vww/labels/visual_wake_word_labels.txt`).

La versión 21.08 (`UseCaseHandler.cc:101-104` y `:163-171`) usaba `ConvertImgToInt8`, es decir `p − 128` sin escala. La sustituyó en abril de 2022 el commit `c20be97a` ("MLECO-3078: Add VWW use case API").

**Conversión de vww2 con esa fórmula.** Aplicada a vww2, da `q ∈ [−72, 60]`; medido: difiere de `numpy.rint` en 127 de 256 valores (1 LSB). El rango real del tensor, [−0,42, 1,50], contiene [0,1], pero no lo demuestra: con QAT los rangos son aprendidos (C).

**Vector de prueba del ML-zoo.** `testing_input/input/0.npy` se descargó por LFS y su SHA-256 se verificó. Es ruido uniforme: correlación entre vecinos −0,011 e histograma plano. Reproduce la salida esperada con ±1 LSB, pero **no informa del preprocesado**.

**Conclusión.**

- El índice de persona es el 1 (A y B). La salida son logits (A).
- La normalización [0,1] y la conversión por truncamiento son nivel A **para vww4 en el despliegue de Arm** y nivel C para vww2.

## 3. `person-detect-tflm` (`person_detect.tflite`)

**Medido:**

- entrada `[1,96,96,1]` int8, escala 2/255 y punto cero `−1`;
- salida `[1,2]` int8, escala `1/256` y punto cero `−128`;
- la última operación es **`SOFTMAX`**;
- metadatos: esquema 3, `"TOCO Converted."`, **sin** `min_runtime_version` y sin `CONVERSION_METADATA`;
- el archivo es idéntico al de `upstream/tflite-micro/tensorflow/lite/micro/models/`.

**Despliegue (A):**

- `model_settings.h:24-32` fija 96×96×1, `kPersonIndex = 1` y `kNotAPersonIndex = 0`; `model_settings.cc:18-21` da `"notperson"` y `"person"`.
- `main_functions.cc:33-38` de TFLM indica que se resta 128 al valor sin signo.
- En `esp-tflite-micro` (commit `131773e6`), la cámara se configura en `PIXFORMAT_GRAYSCALE` y `FRAMESIZE_96X96` (`app_camera_esp.h:36-39` y `:55`), con `set_vflip(1)` (`app_camera_esp.c:100`).
- La conversión es `image_data[i] = p ^ 0x80` (`image_provider.cc:179-183`). Medido: es idéntica a `p − 128` para los 256 valores.
- La salida se descuantiza con escala y punto cero antes de informar (`main_functions.cc:139-148`).

!!! note "Ruta RGB565 de esp-tflite-micro"
    La ruta RGB565, que solo se usa con pantalla o en ESP32-P4 (`image_provider.cc:84-117`), calcula `uint8(Y − 128)` y luego aplica `^ 0x80`. Medido: el resultado equivale a reinterpretar `Y` como int8, no a `Y − 128`. Es una doble conversión, probablemente un defecto (C). Además, si el buffer RGB565 es *big-endian*, los pesos de R y B quedan intercambiados (C). No debe tomarse como referencia.

**Entrenamiento (B, con código A de slim):**

- `training_a_model.md:95-97`, `:190-192` y `:234-235`: `--preprocessing_name=mobilenet_v1 --use_grayscale=True` a 96 px.
- `:117`: se escalan los píxeles de 0–255 a [−1,1].
- En slim (`tensorflow/models@bdd08ddf`), `preprocessing_factory.py:53` asigna `mobilenet_v1` a `inception_preprocessing`. Su `preprocess_for_eval` (`inception_preprocessing.py:258-305`) aplica, en orden: `convert_image_dtype` ([0,1]), `rgb_to_grayscale`, `central_crop(0.875)`, `resize_bilinear` a 96×96 sin conservar la proporción, `−0.5` y `×2`.
- La calibración documentada (`training_a_model.md:284-311`) aplica PIL `resize((96,96))` sin recorte, `convert('L')` y `p/127.5 − 1`.

**Coherencia.** `q = p − 128` con escala 2/255 y punto cero −1 tiene el mismo desfase de +1/255 que MCUNet. La normalización [−1,1] es B y A por su fuente, no inferida.

**Salida.** Ya incluye softmax: escala 1/256, de modo que `prob = (q + 128)/256`. El índice de persona es el 1.

## Tabla de evidencia

| # | Afirmación | Nivel | Fuente |
|---|---|---|---|
| 1 | mcunet-in0: entrada `[1,48,48,3]` int8, escala 2/255, punto cero −1 | A (medido) | TF 2.15.1 `get_input_details` |
| 2 | mcunet-in0: RGB en orden R, G, B y NHWC | A | `eval_tflite.py:47,58`; torchvision `folder.py:264` |
| 3 | mcunet-in0: lado corto a 54 con bilineal, recorte central 48 | A | `eval_tflite.py:36-37`; torchvision `transforms.py:338` |
| 4 | mcunet-in0: el modelo float espera [−1,1] (media y desviación 0,5) | A | `eval_torch.py:35`; `generate_tflite.py:103` |
| 5 | mcunet-in0: la evaluación INT8 usa `q = p − 128` | A (medido) | `eval_tflite.py:60` |
| 6 | mcunet-in0: el contrato `rint(...)` actual difiere de `p − 128` en 128 de 256 valores | A (medido) | cálculo numpy float32 |
| 7 | mcunet-in0: el índice sigue el orden ordenado de carpetas de `ImageFolder` | A | `eval_tflite.py:47,67`; `folder.py:41` |
| 8 | mcunet-in0: las carpetas son wnids, así que el índice 0 es `n01440764` | C | convención estándar de ImageNet |
| 9 | mcunet-in0: la salida son logits (sin SOFTMAX) | A (medido) | grafo del `.tflite` |
| 10 | vww2: entrada `[1,50,50,1]`, escala 0,00755, punto cero −72 | A (medido) | TF 2.15.1 |
| 11 | vww2: entrada en gris convertida desde RGB | B | arXiv:2010.11267 §5.2.1 |
| 12 | vww2: índice 0 = sin persona, 1 = persona | A y B | `get_class_labels.sh:19-21`; `README.md:70` |
| 13 | MicroNet VWW (vww4) en el despliegue de Arm: gris 0,299/0,587/0,114 y [0,1] | A | `VisualWakeWordProcessing.cc:41-57`; `ImageUtils.cc:110-121` |
| 14 | Lo mismo aplicado a vww2 | C | misma familia y mismo publicador |
| 15 | Despliegue de Arm: conversión por truncamiento, no por redondeo | A | `VisualWakeWordProcessing.cc:53-56` |
| 16 | Despliegue de Arm: lado corto con bilineal y recorte central | A (para sus imágenes de prueba) | `gen_rgb_cpp.py:138-153` |
| 17 | vww2: la salida son logits | A (medido) | grafo del `.tflite` |
| 18 | El vector de prueba del ML-zoo no informa del preprocesado | A (medido) | `0.npy` (LFS `24c51ae0…`) |
| 19 | person_detect: entrada `[1,96,96,1]`, escala 2/255, punto cero −1 | A (medido) | esquema flatbuffer |
| 20 | person_detect: gris; el ESP32 captura directamente 96×96 en gris | A | `app_camera_esp.h:36-39,55` |
| 21 | person_detect: `q = p ^ 0x80 = p − 128` | A (medido) | `image_provider.cc:181-183`; TFLM `main_functions.cc:33-38` |
| 22 | person_detect: normalización de entrenamiento [−1,1] | B y A | `training_a_model.md:117,301`; `inception_preprocessing.py:304-305` |
| 23 | person_detect: evaluación slim con recorte central 0,875 y bilineal a 96×96 | A (código de slim actual) y B (uso documentado) | `inception_preprocessing.py:291-303` |
| 24 | person_detect: índice 1 = persona | A | `model_settings.h:31`; `model_settings.cc:18-21` |
| 25 | person_detect: la salida incluye softmax | A (medido) | grafo del `.tflite` |
| 26 | Ningún modelo trae `CONVERSION_METADATA`; la versión de TF no consta | A (medido) | esquema flatbuffer |
| 27 | mcunet y person_detect con el convertidor TOCO (TF 1.x) y vww2 con MLIR | A para la cadena `description`; C para la versión de TF | metadato `description`; `generate_tflite.py` usa `tf.Session` y `tf.contrib` |

## Sin determinar

1. La versión exacta de TensorFlow de cada convertidor (no hay `CONVERSION_METADATA`).
2. Las versiones de torchvision y Pillow de la evaluación de MCUNet (`requirements.txt` sin fijar). Afectan al detalle del bilineal con antialias.
3. El preprocesado de **entrenamiento** de MicroNet VWW-2: normalización y método de redimensionado. Lo único con código es el despliegue de Arm para vww4.
4. Si el `person_detect.tflite` distribuido se generó exactamente con los comandos de `training_a_model.md`. El slim consultado es el commit actual de `tensorflow/models`, no el de 2019–2020.
5. Qué interpolación y recorte aplica el sensor del ESP32 al entregar 96×96.
6. La codificación de `testdata/person.bmp` y `no_person.bmp` de TFLM. El análisis de saltos fue contradictorio entre ambos archivos; no se concluye nada.

## Siguiente paso propuesto

- **Contratos.** Proponer al agente que mantiene `lab/modelos/*.json` estas conversiones de referencia; no se han aplicado:
    - `mcunet-in0` y `person-detect-tflm`: `q = p − 128`, en entero;
    - `micronets-vww2-oficial`: `q = trunc((p/255)/escala − 72)`, como hipótesis A (vww4) y C (vww2).
- **Experimento barato para VWW-2.** Con N ≥ 200 imágenes etiquetadas de VWW o Wake Vision, medir la exactitud de vww2 con tres normalizaciones: [0,1], [−1,1] y media y desviación de ImageNet. La que se acerque al 76,8 % publicado (`README.md:39`) discrimina la hipótesis.
