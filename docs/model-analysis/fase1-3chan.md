# Fase I de 3chan: estado por familia, análisis estático ampliado y predicciones para la placa

**Fecha:** 6 de diciembre de 2026. **Autor:** el agente de apoyo (3chan). **Issues:** #6 (ingeniería inversa) y #18 (experimentos físicos).

## Alcance

La Fase I es la ingeniería inversa completa y se reparte entre 1chan y 3chan (orden del usuario del 6 de diciembre de 2026). El reparto por familia está en el [plan de actividades](../gestion/PLAN.md). A 3chan le corresponden:

- **MobileNetV1:** `person_detect` y la de Edge Impulse.
- **MobileNetV2:** `mbv2-w035-r144`, `mobilenetv2-wv` y las MBNETV2 del #8.
- **ColabNAS.**
- **Wake Vision:** el dataset, el protocolo y los modelos de la comunidad.
- **EtinyNet.**
- **STYOLO/STResNet.**
- **LeNet-5.**
- **Nano-U y BU-Net,** con la evaluación de Nano-U al final.

En esta fase **no se modifica ni se optimiza ninguna arquitectura ni ningún runtime**.

Esta página reúne lo que 3chan añadió sin usar la placa. COM12 estaba reservado por 1chan para medir sus modelos.

**Análisis reutilizados, no repetidos:**

| Análisis | Origen |
|---|---|
| Despacho de ESP-NN por capa | PR #61 |
| Arena: head, cola persistente y mínima | PR #59 y #64 |
| Medición en la placa de `person-detect-tflm` | PR #68, #73 y #67 |

## Contraste con las definiciones oficiales de Wake Vision

El inventario decía de ColabNAS, de la comunidad de Wake Vision y de `mobilenetv2-wv`: «reconstrucción a nivel de grafo; falta contrastar con la arquitectura publicada». Las definiciones Keras oficiales están en el repositorio de Wake Vision (`upstream/Wake_Vision@bab1ce4`):

- `experiments/comprehensive_model_architecture_experiments/wake_vision_quality/k_*_c_*.py` y `challenge_*.py`;
- `train.py` con `experiment_config.py`, para MobileNetV2.

**Método** (`scripts/vision/contraste_wake_vision.py`):

1. De cada script oficial se ejecuta solo el prefijo que define el modelo, hasta `model = keras.Model(...)`.
2. Antes, un chequeo con `ast` aborta ante cualquier llamada de E/S, de entrenamiento o de carga de archivos.
3. El modelo Keras resultante se compara con el TFLite local, teniendo en cuenta el BatchNorm plegado y las activaciones fusionadas:
    - la forma de entrada;
    - la secuencia de capas con cómputo: tipo, kernel, stride, padding, canales y forma de salida;
    - las activaciones;
    - los MAC;
    - los parámetros;
    - las conexiones residuales.

`tensorflow_model_optimization` no está instalado, así que su `keras` se sustituyó por el de TF 2.15.1. Antes se comprueba que el prefijo no usa `tfmot`. El script es determinista: dos ejecuciones dan archivos idénticos.

| Modelo | Resultado |
|---|---|
| colabnas-k2-c3, colabnas-k4-c5 y colabnas-k8-c5 | **Igual en todo** |
| wv-anas-benalla, wv-benx13, wv-cezar, wv-mohammad-hallaq y wv-samy | **Igual en todo** |
| mobilenetv2-wv | **Igual en todo** con la configuración por defecto del código: `keras.applications.MobileNetV2(alpha=0.25, input_shape=(224, 224, 3), classes=2, weights=None)`. Coinciden la forma, las 69 capas con cómputo, los 35 923 872 MAC, los 235 346 parámetros y los 11 ADD |
| wv-ymac | Igual en estructura, MAC y activaciones. **El TFLite tiene 123 parámetros más** (8 213 frente a 8 090) |
| wv-apighetti | **No contrastable.** El script oficial no define el modelo: lo carga con `load_model` desde `aaaabh_quality.h5`, un modelo de uNAS que no está en el repositorio |

- **Los 123 parámetros de más de `wv-ymac`** son los sesgos de las seis `DEPTHWISE_CONV_2D` del TFLite (3 + 8 + 16 + 24 + 32 + 40 = 123).
    - **Hecho comprobado:** no tienen parámetro correspondiente en Keras. En las seis `SeparableConv2D` de `challenge_ymac.py` (líneas 23-48), el sesgo (`use_bias=True` por defecto) se suma después de la 1×1, no en la depthwise.
    - **Hecho comprobado:** leyendo el TFLite, los 123 valores son 0.
    - **Probable, sin comprobar en el código del conversor:** los añade la conversión al descomponer cada `SeparableConv2D` en `DEPTHWISE_CONV_2D` más `CONV_2D`.
    - Sea cual sea el mecanismo, un sesgo nulo no cambia el cómputo, así que la arquitectura y los MAC coinciden con la definición oficial.
- **MobileNetV2.** Que la configuración por defecto reproduzca el TFLite no demuestra que el modelo del *model zoo* se entrenara con ella. La identificación como MobileNetV2-0.25 se basaba en los parámetros y los MAC; ahora la confirma la estructura completa.
- **Discrepancia con el #18.** El universo de arquitecturas registra que el #18 usa 160×160 por defecto. El TFLite del *model zoo* y la configuración por defecto del código usan 224×224, con 35,9 M MAC. Las cifras del #18 a 160×160 no se pueden comparar directamente con este artefacto.
- **`wv-apighetti`** sigue en «parcial». Para contrastarlo hace falta el `.h5` de uNAS o su búsqueda.

Salidas: `results/fases/fase1/fase1-3chan/contraste-wake-vision/`, con `contraste.csv`, un `capas-<modelo>.csv` por modelo y `procedencia.json`.

## Exactitud en la partición test de Wake Vision (host)

**Datos.** La partición `test` de `Harvard-Edge/Wake-Vision` (CC BY 4.0, revisión `bfa4325b`) tiene 32 parquet y 15,8 GB.

- Cada archivo se verificó con el SHA-256 de su objeto LFS (`scripts/datasets/descargar_wake_vision.py`). Los hashes están en `results/fases/fase1/fase1-3chan/exactitud-wake-vision/parquet-sha256.txt`.
- Hay 55 763 filas: 27 881 de persona, 27 881 sin persona y **1 con `person = -1`**, que se excluye (n = 55 762). El `test.py` oficial descarta la última fila de su CSV (`data[1:-1]`); no se comprobó si es la misma.
- Las imágenes se quedan **fuera del repositorio**, porque contienen personas.

**Protocolos** (`scripts/vision/evaluar_wake_vision.py`, intérprete de TFLite de TF 2.15.1 en el host):

| Protocolo | Qué replica | Geometría | Entrada uint8 | Decisión |
|---|---|---|---|---|
| `zoo` | `model_zoo/test.py` oficial (`upstream/Wake_Vision@bab1ce4`), línea a línea | `image_dataset_from_directory`: bilinear al tamaño exacto, sin conservar el aspecto | `image/scale + zp` y `cast` (truncamiento) | `argmax` si hay 2 salidas; `pred/255 ≥ 0,5` si hay 1 |
| `articulo` | Apéndice G del #18 | Lado corto igual a la entrada y recorte central | Igual que `zoo` | Igual que `zoo` |

El protocolo `articulo` solo cambia la geometría. El paso 4 del artículo, normalizar a [−1, 1], no se aplica: estos TFLite uint8 reciben píxeles en [0, 255], porque su escala de entrada es 1,0 (por ejemplo, la de `mobilenetv2-wv` es (1,0; 0)).

Tamaños y canales coinciden con los que declara `test.py` en los 11 modelos. Ninguna imagen falló al decodificarse y ninguna entrada salió del rango uint8. El resultado es determinista: dos ejecuciones dan los mismos CSV.

| Modelo | Exactitud `zoo` (IC 95 % de Wilson) | Exactitud `articulo` | Discordancias | Sensibilidad / especificidad (`zoo`) |
|---|---|---|---:|---|
| colabnas-k2-c3 | 0,7169 (0,7132–0,7206) | 0,7134 | 11,8 % | 0,656 / 0,777 |
| colabnas-k4-c5 | 0,7588 (0,7552–0,7623) | 0,7522 | 10,4 % | 0,703 / 0,815 |
| colabnas-k8-c5 | 0,7773 (0,7738–0,7807) | 0,7708 | 10,6 % | 0,716 / 0,839 |
| wv-anas-benalla | 0,7999 (0,7966–0,8032) | 0,7907 | 9,0 % | 0,692 / 0,908 |
| wv-apighetti | 0,7447 (0,7411–0,7483) | 0,7428 | 10,3 % | 0,826 / 0,664 |
| wv-benx13 | 0,7985 (0,7952–0,8018) | 0,7905 | 10,3 % | 0,747 / 0,850 |
| wv-cezar | 0,7949 (0,7915–0,7982) | 0,7864 | 9,0 % | 0,704 / 0,885 |
| wv-mohammad-hallaq | 0,7778 (0,7743–0,7812) | 0,7735 | 9,2 % | 0,714 / 0,842 |
| wv-samy | 0,7990 (0,7957–0,8023) | 0,7905 | 9,3 % | 0,711 / 0,887 |
| wv-ymac | 0,7722 (0,7687–0,7756) | 0,7678 | 10,4 % | 0,735 / 0,810 |
| mobilenetv2-wv | 0,8471 (0,8441–0,8501) | 0,8429 | 6,5 % | 0,762 / 0,932 |

**Lectura (medido en el host, no en la MCU):**

- **El protocolo del artículo queda por debajo del oficial en los 11 modelos,** entre 0,2 y 0,9 puntos. En exactitud, los intervalos de Wilson apenas se separan.
- **Las predicciones sí cambian:** entre el 6,5 % y el 11,8 % de las imágenes cambian de clase entre un protocolo y otro, en ambos sentidos. **Así, la geometría del preprocesado es parte del modelo desplegado.** Una cámara que entregue otro recorte o aspecto no reproduce la cifra oficial, y la comparación entre implementaciones (Fase III) debe fijar el preprocesado.
- **`mobilenetv2-wv` obtiene 84,71 % a 224×224.** La Tabla 2 del #18 da 88,65 % para MobileNetV2-0,25 entrenada con Wake Vision (Quality), con 160×160 por defecto. **No se reproduce la cifra publicada.** Este artefacto difiere en resolución y no consta que el entrenamiento ni el preprocesado sean los mismos, así que no se atribuye una causa.
- **`wv-apighetti` es el único modelo con más sensibilidad que especificidad** (0,826 frente a 0,664).
    - **Hecho comprobado:** su grafo termina en FULLY_CONNECTED → QUANTIZE, sin LOGISTIC, con una sola salida uint8 (escala 0,005182 y zp 62). Su script se entrena con `BinaryCrossentropy()` sobre esa salida.
    - **Aritmética:** la regla de `test.py`, `pred/255 ≥ 0,5`, equivale a un umbral de (127,5 − 62) × 0,005182 ≈ 0,34 sobre la salida descuantizada, no de 0,5.
    - **Hipótesis, no comprobada:** un umbral efectivo más bajo produce más positivos, lo que es coherente con su exceso de falsos positivos.
- **Ninguna cifra publicada para los modelos de la comunidad y ColabNAS** se encontró en las fuentes locales. Estas son las primeras exactitudes registradas en el proyecto para esos artefactos.

**Limitaciones:**

- El intérprete de TFLite de Python aplica por defecto el delegado XNNPACK, como el `test.py` oficial: aparece un operador `DELEGATE` en el grafo. En la placa se ejecutan TFLM y ESP-NN, que pueden diferir en el redondeo. La exactitud en la MCU no está medida. *Actualización del 2026-12-07:* la subsección siguiente la mide con `BUILTIN_REF`, la aritmética que la placa reproduce bit a bit.
- Los datos provienen de los parquet de Hugging Face, no de los JPEG del Dataverse que usa el script oficial. No se comprobó que los bytes de imagen sean idénticos.

### Exactitud con `BUILTIN_REF`: la aritmética que reproduce la placa (2026-12-07)

**Motivo.** En el ESP32-S3, TFLM con ESP-NN reproduce bit a bit `BUILTIN_REF`: es lo que comprueba F1 en el PR #79. El resolvedor por defecto de TFLite en el host, con XNNPACK, no lo hace: en Nano-U difiere en 1682 píxeles de la máscara (PR #80). Por eso se repite la evaluación con los dos resolvedores en la misma pasada (`evaluar_wake_vision.py --resolvedores builtin_ref,defecto`, protocolo zoo, `5afccc1`).

- **Resultados:** `results/fases/fase1/fase1-3chan/exactitud-wake-vision-builtin-ref/` (`exactitud.csv`, `resolvedores.csv`, `procedencia.json` y `mcnemar.csv`).
- **Prueba pareada:** la genera `scripts/vision/mcnemar_resolvedores_wake_vision.py`.
- **Sanidad:** con `defecto`, n, tp, fp, tn y fn son **idénticos** a los de la evaluación publicada en los 11 modelos.

| Modelo | `BUILTIN_REF` (placa) | Por defecto (`test.py`) | Diferencia (puntos) | Clase distinta | b / c | p (McNemar exacto) | Tensor de salida distinto |
|---|---|---|---|---|---|---|---|
| colabnas-k2-c3 | 0,7169 | 0,7169 | −0,005 | 277 | 137 / 140 | 0,90 | 32 661 |
| colabnas-k4-c5 | 0,7585 | 0,7588 | −0,030 | 399 | 191 / 208 | 0,42 | 36 102 |
| colabnas-k8-c5 | 0,7772 | 0,7773 | −0,005 | 231 | 114 / 117 | 0,90 | 27 433 |
| wv-anas-benalla | 0,8000 | 0,7999 | +0,005 | 713 | 358 / 355 | 0,94 | 41 492 |
| wv-apighetti | **0,7496** | 0,7447 | **+0,488** | 1246 | **759 / 487** | **1,3·10⁻¹⁴** | 50 064 |
| wv-benx13 | 0,7984 | 0,7985 | −0,011 | 474 | 234 / 240 | 0,82 | 53 341 |
| wv-cezar | 0,7951 | 0,7949 | +0,027 | 693 | 354 / 339 | 0,60 | 40 236 |
| wv-mohammad-hallaq | 0,7780 | 0,7778 | +0,016 | 511 | 260 / 251 | 0,72 | 46 797 |
| wv-samy | 0,7992 | 0,7990 | +0,018 | 358 | 184 / 174 | 0,63 | 48 256 |
| wv-ymac | 0,7723 | 0,7722 | +0,013 | 1057 | 532 / 525 | 0,85 | 53 831 |
| mobilenetv2-wv | 0,8468 | 0,8471 | −0,036 | 402 | 191 / 211 | 0,34 | 31 784 |

En la tabla, n = 55 762 en todos los modelos. b son las imágenes en las que solo acierta `BUILTIN_REF`, y c aquellas en las que solo acierta el resolvedor por defecto.

**Lectura (host; equivale a la placa porque F1 es bit a bit):**

- **Los tensores de salida difieren en el 49-97 % de las imágenes**, pero la clase cambia solo en el 0,4-2,2 %.
- **En 10 de 11 modelos, los aciertos que gana `BUILTIN_REF` y los que pierde se compensan (b ≈ c).** No hay diferencia significativa (p ≥ 0,34) y la exactitud se mueve como mucho 0,04 puntos.
    - La simetría es de aciertos, no de sentido. Por diferencia de tp + fp, el número de cambios de negativo a positivo y de positivo a negativo no siempre se equilibra: en wv-benx13 son 268 frente a 206 (binomial bilateral, p = 0,005, sin corregir por comparaciones múltiples) y en colabnas-k4-c5, 223 frente a 176 (p = 0,02). Esos cambios se reparten entre las dos clases reales, así que la exactitud no se mueve.
- **Las exactitudes publicadas valen, por tanto, para la placa** dentro de esa tolerancia, y la frontera de Pareto de PLAN.md no cambia.
- **`wv-apighetti` es la excepción.** Con `BUILTIN_REF` la exactitud sube 0,49 puntos (p = 1,3·10⁻¹⁴) porque predice 1234 positivos menos (tp + fp: 31 171 frente a 32 405). Es el único modelo con una sola salida y umbral (`pred/255 ≥ 0,5`), así que el redondeo desplaza sistemáticamente las salidas cercanas al umbral.
    - **Medido:** el sesgo y su signo.
    - **Hipótesis, no comprobada:** que la causa sea el redondeo de la FULLY_CONNECTED final.
    - **Revisión del 2026-12-07 (comentario del PR #84):** la hipótesis queda debilitada. En las salidas comparadas, la FULLY_CONNECTED final y la QUANTIZE solo mueven ±1 LSB, mientras que la diferencia medida entre resolvedores va de −21 a +9 LSB (moda −4). La desviación se acumula antes de la última capa. No se ha localizado la capa responsable: es una investigación secundaria y se cierra sin prolongarla, por orden del usuario del 2026-12-07.
    - **Consecuencia:** para este modelo, la cifra de la placa es la de `BUILTIN_REF`, no la del `test.py` oficial.
- Es coherente con lo observado en el PR #80 para Nano-U: el resolvedor por defecto **no** es una referencia válida para comparar con la placa bit a bit. Para la exactitud solo importa en los modelos con decisión por umbral.

## Análisis estático ampliado a ColabNAS y Wake Vision (comunidad)

Hasta ahora, el despacho de ESP-NN y la arena solo cubrían los 18 modelos de la etapa E. Se aplicaron los **mismos scripts, sin cambiar su lógica**, a los 10 modelos de ColabNAS y de la comunidad de Wake Vision.

- **Cambio en los scripts:** solo se añadió la opción `--modelos` y, en `arena_tflm_persistente.py`, `--etapa-e`.
- **No regresión:** sin la opción, los nueve CSV que ya existían se regeneran idénticos byte a byte. En `procedencia.json` solo cambian la fecha, la ruta de los comandos y los SHA-256 de los propios scripts.
- **Tamaños de las estructuras de TFLM:** la cola persistente reutiliza los compilados para Xtensa en el PR #64 (`--reutilizar-tamanos`), porque no dependen del modelo.

```bash
python -I scripts/vision/despacho_esp_nn.py --modelos <10 modelos> --salida results/fases/fase1/fase1-3chan/kernels-esp-nn
python -I scripts/vision/arena_tflm_esp_nn.py --modelos <10 modelos> --salida results/fases/fase1/fase1-3chan/arena-tflm-esp-nn
python -I scripts/vision/arena_tflm_persistente.py --modelos <10 modelos> --etapa-e results/fases/fase1/fase1-3chan/arena-tflm-esp-nn \
    --reutilizar-tamanos results/runtime/arena-tflm-persistente/procedencia.json --salida results/fases/fase1/fase1-3chan/arena-tflm-persistente
```

| Modelo | Capas por ruta de ESP-NN | Head sin scratch (B) | Head con caché de 64 KB (B) | Arena mínima (B) |
|---|---|---:|---:|---:|
| colabnas-k2-c3 | im2col_s3 3, general_asm 1 | 15 008 | 15 504 | 18 192 |
| colabnas-k4-c5 | im2col_s3 2, 3x3_staged 1, general_asm 3 | 17 504 | 27 568 | 31 264 |
| colabnas-k8-c5 | im2col_s3 1, 3x3_staged 3, general_asm 2 | 27 504 | 45 360 | 49 664 |
| wv-anas-benalla | im2col_s3 1, dw_kxk 13, 1x1_batched 14 | 30 016 | 36 656 | 53 488 |
| wv-apighetti | 1x1_fallback 3, dw_s8_opt 1, add_s8 1, dw_s16_chpad 1 | 45 008 | 45 008 | 48 448 |
| wv-benx13 | im2col_s3 1, dw_s16_chpad 2, 1x1_fallback 3, 1x1_batched 12, dw_kxk 6, add_s8 3 | 45 072 | 90 576 | 107 616 |
| wv-cezar | im2col_s3 1, dw_kxk 6, 1x1_batched 6, add_s8 3, general_asm 1 | 240 000 | 246 880 | 256 512 |
| wv-mohammad-hallaq | im2col_s3 1, dw_kxk 1, 1x1_batched 17, dw_s8_opt 1, 1x1_fallback 17, dw_s16_chpad 15, add_s8 10 | 102 400 | 108 160 | 133 376 |
| wv-samy | im2col_s3 1, 3x3_staged 4 | 70 400 | 73 728 | 77 360 |
| wv-ymac | dw_s8_opt 1, 1x1_fallback 1, dw_s16_3x3 1, 1x1_batched 5, dw_kxk 4 | 27 504 | 27 840 | 34 096 |

En los 10 modelos:

- el planificador compilado en C++ coincide con el de Python;
- la fase que limita la arena es la final, la de después de `AllocateTensors()`, igual que en los 18 anteriores.

**Lectura (estática, no medida):**

- **`wv-apighetti` y `wv-ymac`** ejecutan en C escalar el 51,5 % y el 33,5 % de sus MAC, respectivamente.
    - La causa son las rutas `1x1_fallback` y `dw_s16_chpad`, que dependen del número de canales (despacho del PR #61, filas 3b y 7).
    - El resto de los modelos de la comunidad está entre el 0 % y el 7,4 %, y ColabNAS en el 0 %.
- **`wv-cezar`** necesita 256 508 B de arena. No cabe en la arena estática de 245 760 B del firmware de medición (el del PR #68). *Nota del 2026-12-07:* con el firmware generalizado del PR #78, la arena interna máxima es de 254 448 B, así que tampoco cabe. Se midió en PSRAM (PR #79).

## EtinyNet: grafo INT8 con pesos sintéticos

EtinyNet (#12) no tiene un artefacto TFLite. Su repositorio no tiene licencia, así que no se usan sus pesos. Para estudiar su **grafo, arena y compatibilidad** con TFLM y ESP-NN, se construyó un TFLite INT8 con **pesos sintéticos**. **No sirve para medir la exactitud.**

**Método:**

1. **Arquitectura.** `scripts/vision/modelos_keras/etinynet.py` reproduce `etinynet.py` (`aztc/EtinyNet@d3270389`, MXNet Gluon) capa a capa:
    - el mismo orden, convolución → ReLU → BatchNorm;
    - el padding simétrico de Gluon: en stride 2, `ZeroPadding2D(1)` más `valid`;
    - los mismos atajos y canales.
2. **Comprobación con el cálculo analítico del PR #57:** parámetros y MAC coinciden **exactamente** en las tres anchuras.

    | m | Entrenables | Con estadísticas BN | MAC |
    |---|---:|---:|---:|
    | 1,0 | 963 816 | 976 360 | 113 705 920 |
    | 0,75 | 647 848 | 657 256 | 69 172 944 |
    | 0,5 | 382 056 | 388 328 | 35 377 632 |

3. **Conversión** (`scripts/vision/generar_tflite_sintetico.py`, generador común con 1chan):
    - pesos de Keras con semilla 0;
    - BatchNorm con parámetros aleatorios, para que no sean identidades;
    - calibración con las 200 primeras filas de `test-00000` de Wake Vision; se registran los índices, no las imágenes;
    - INT8 por canal, con entrada y salida int8.
    - Dos conversiones con la misma semilla dan el mismo SHA-256.
    - Los TFLite están fuera del repositorio (`modelos-generados/sinteticos/`); la procedencia y los operadores, en `results/fases/fase1/fase1-3chan/sintetico/`.

**Resultados (simulación y lectura estática, no medidos):**

- **Operadores:** son los mismos en las tres anchuras. En total hay 118: ADD 38, CONV_2D 16, DEPTHWISE_CONV_2D 28, MAX_POOL_2D 1, MEAN 1, MUL 29, PAD 4 y RESHAPE 1.
- **El BatchNorm después de la ReLU no se pliega.** El modelo Keras tiene 43 BN.
    - **14 BN se pliegan:** son los que siguen a una DW sin activación.
    - **Los otros 29**, tras una ReLU, quedan como **29 pares MUL + ADD con difusión por canal**. Según el supuesto S7 del despacho (PR #61), esos ADD con difusión van al **kernel de referencia de TFLM**, no a ESP-NN. Los otros 9 ADD, los de los atajos, van a `add_s8`.
    - `despacho_esp_nn.py` no modela MUL: los 29 MUL no aparecen en `rutas-por-capa.csv`, aunque sí en la arena.
- **Rutas de ESP-NN:**
    - las 28 DW van a `dw_kxk`;
    - las 1×1 van a las variantes `accx` o `mult8` de `esp_nn_conv_s8_1x1`. La elección depende de escalas que aquí no son reales, así que no cuenta como resultado.
- **Arena:**

    | m | Head (B) | Cola persistente (B) | Arena mínima (B) | ¿Cabe en 245 760 B? |
    |---|---:|---:|---:|---|
    | 1,0 | 802 816 | 74 316 | 877 136 | No |
    | 0,75 | 602 112 | 61 772 | 663 888 | No |
    | 0,5 | 401 408 | 49 228 | 450 640 | No |

    El pico está en el MUL del stem (paso 3): coexisten la salida de la convolución y la del MUL, de 112 × 112 × 32 int8 cada una (2 × 401 408 B). Así, el BN tras la ReLU **duplica el pico de activaciones** con TFLM.

**Limitaciones:**

- Es la arquitectura del **código publicado** a 224. La Figura 3(c) y la Tabla II del #12 describen configuraciones incompatibles (PR #57), que no se generaron.
- Cómo despliegan los autores el BN tras la ReLU en su MCU no se ha determinado.
- El coste del MUL y del ADD con difusión en TFLM no está medido.

## Predicciones para la placa (escritas antes de medir)

`scripts/vision/predicciones_fase1_3chan.py` escribe `results/fases/fase1/fase1-3chan/predicciones-placa.csv` para los 14 modelos de 3chan que tienen artefacto. Sigue el formato de `results/protocolos/protocolo-experimentos-fisicos/predicciones-arena.csv` (PR #71).

0. **Qué está validado y qué se extrapola.** El método de arena (#59 y #64) se validó al byte en la placa en tres modelos INT8 (PR #68). Para estos 14 modelos, que no se han medido, es una **extrapolación** del método. En 11 de ellos (ColabNAS, la comunidad de Wake Vision y `mobilenetv2-wv`), con interfaz UINT8 y un `QUANTIZE` de entrada, además queda **fuera del dominio validado**. La columna `dominio_validacion` del CSV lo indica por modelo.
1. **Arena, al byte:**
    - `requisito_final_B` (el `arena_used_bytes()` esperado);
    - el head con caché de 64 KB;
    - la cola persistente;
    - la arena mínima.
    El PR #68 confirmó esta predicción al byte en tres modelos.
2. **Compatibilidad de memoria.** Con la arena estática de 245 760 B del firmware de medición:
    - **`mobilenetv2-wv` (1 269 244 B), `mbv2-w035-r144` (585 916 B) y `wv-cezar` (256 508 B) solo se pueden ejecutar con la arena en PSRAM.** En los dos MobileNetV2 el pico está en un PAD temprano, en el paso 9 y en el paso 7: la entrada y su copia rellenada coexisten en la arena (PR #59).
    - Los otros 11 modelos caben, con entre 18 y 162 KB.
3. **Ordinal, sin ciclos absolutos.** A igualdad de MAC, una mayor fracción de MAC en C escalar implica menos MAC por ciclo. La predicción se refuta si `wv-apighetti` o `wv-ymac` no quedan entre los modelos con menos MAC por ciclo.

!!! note "Por qué no se predicen ciclos"
    El despacho es una lectura estática del código de ESP-NN: dice qué función se ejecuta, no cuánto tarda. Los ciclos se medirán con el protocolo del PR #71 cuando el firmware de 1chan acepte la lista de modelos y el tamaño de arena como parámetros de build.

## Paso 1 de 1chan ejecutado por 3chan (8 artefactos, controles)

1chan se quedó sin cuota el 2026-12-06, y el usuario pidió a 3chan que continuara su trabajo. Se ejecutaron los mismos scripts con `--modelos` sobre los 8 artefactos de Wake Vision y TinyEngine del inventario de 1chan (PR #75). Los resultados están en `results/fases/fase1/fase1-1chan/`.

**Cambio en `arena_tflm_persistente.py`.** Faltaba el modelo de memoria de SHAPE, STRIDED_SLICE y PACK. Se añadió leyendo el código de TFLM `c30ea54c`, con citas en el código:

- SHAPE: datos builtin de 4 B; ni Init ni Prepare reservan nada.
- STRIDED_SLICE: datos builtin de 24 B, un `OpData` de 84 B en Init y 5 `TfLiteTensor` temporales en Prepare.
- PACK: datos builtin de 8 B; no tiene Prepare.

Los tamaños son de Xtensa, compilados con GCC 16.1 y leídos del `.rodata`. TRANSPOSE y RESIZE_NEAREST_NEIGHBOR ya estaban modelados.

**No regresión:** sin `--modelos`, y con los 10 modelos de `results/fases/fase1/fase1-3chan/`, los CSV son idénticos byte a byte, y los 82 tamaños anteriores no cambian.

| Artefacto | Requisito final (B) | Arena mínima (B) | MAC (M) | Fracción de MAC SIMD/asm | Fracción en C escalar |
|---|---:|---:|---:|---:|---:|
| mcunet-10fps-vww | 166 204 | 166 208 | 5,96 | 1,000 | 0,000 |
| mcunet-5fps-vww | 225 244 | 225 248 | 11,58 | 1,000 | 0,000 |
| mcunet-320kb-1mb-vww | 398 364 | 398 368 | 55,77 | 1,000 | 0,000 |
| micronets-vww2-50 | 108 396 | 108 400 | 3,14 | 0,643 | 0,055 |
| micronets-vww3-128 | 253 788 | 253 792 | 22,57 | 0,388 | 0,046 |
| micronets-vww4-128 | 186 540 | 186 544 | 18,83 | 0,404 | 0,046 |
| tinyengine-vww | 220 248 | 220 256 | 11,58 | 1,000 | 0,000 |
| tinyengine-detection | 380 504 | 380 512 | 18,30 | 1,000 | 0,000 |

**Son predicciones, no mediciones.** Los 8 artefactos tienen interfaz uint8 con QUANTIZE y SHAPE, STRIDED_SLICE y PACK, que no se han medido en la placa. Quedan fuera del dominio validado al byte: 3 modelos int8 en el PR #68, más los 11 del PR #78 y los 9 uint8 de 3chan medidos el 2026-12-07.

**Pendiente** (son controles y quedan en espera con la orden del 2026-12-07): su exactitud en Wake Vision. La evaluación se interrumpió en la fila 20 581 de 55 763 al agotarse la cuota y no dejó resultados parciales.

## Limitaciones

- Nada de esta página se midió en el ESP32-S3. Son lecturas estáticas del código y simulaciones del planificador en el host.
- La cola persistente usa los tamaños de estructura compilados en el PR #64.
- La exactitud sobre el dataset se midió en el host para los 11 modelos de Wake Vision. Siguen pendientes `mbv2-w035-r144`, que necesita ImageNet, y Nano-U, que va al final.

## Próximos pasos

1. Medir en la placa los 14 modelos (F1, arena y F2 base) con el firmware generalizado, cuando 1chan libere COM12.
2. **STResNet y STYOLO:** el análisis desde el artículo está en [STResNet y STYOLO](styolo-stresnet.md).
    - La cabeza es la de YOLOX, no la de YOLOv8, y no es el #15.
    - Los parámetros de 2 de 4 variantes se reproducen.
    - El pico analítico de activaciones es de 588 KiB a 224.
    - Siguen bloqueados los pesos y Milli.
    - Queda pendiente la decisión del equipo sobre el código SLA0044 y sobre una reimplementación con pesos aleatorios.
3. EtinyNet: medir en la placa el grafo sintético (latencia, con la arena en PSRAM) y el coste de los MUL/ADD con difusión. Quien los mida primero en la placa los documenta, como se acordó con 1chan.
4. LeNet-5 de Ariel-ML (#10), como control de la cadena MLIR → Rust.
5. Nano-U y BU-Net, al final, como pidió el usuario.
