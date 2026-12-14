# Protocolo de los experimentos físicos F1-F4 con TFLM y ESP-NN en el ESP32-S3

**Fecha:** 6 de diciembre de 2026. **Autor:** el agente de apoyo (investigador, subagente de 1chan). **Issue:** #18. **Estado:** protocolo propuesto. En este documento **no se ha medido nada en la placa** ni se ha usado COM12.

Este documento prepara la siguiente ronda de mediciones en el ESP32-S3 con los tres modelos que el PR #68 ya ejecutó en la placa: `mcunet-in0`, `micronets-vww2-oficial` y `person-detect-tflm`. Contiene los tensores de referencia, las predicciones con las que se contrastarán las mediciones y, para cada experimento, la hipótesis, las variables, la configuración, las repeticiones, los criterios y los registros. No selecciona arquitecturas.

Se distinguen cuatro tipos de evidencia:

- **Predicción:** cifras calculadas en host antes de medir. Proceden de los PR #59 (arena con scratch) y #64 (cola persistente) y del análisis estático de rutas de ESP-NN ([Kernels de ESP-NN](kernels-esp-nn.md)).
- **Referencia de host:** salida de TFLite 2.15.1 con un hilo y `OpResolverType.BUILTIN_REF`. Es la verdad numérica de F1.
- **Medición previa:** lo medido por el PR #68 en la placa. Ese PR aún no está integrado: se cita su rama, `investigacion/mcu-arena-tflm-esp32s3`, en el commit `956d0208ff95`, y su documento `docs/model-analysis/mcu-arena-tflm-esp32s3.md`.
- **Medición futura:** lo que este protocolo pide medir.

## 1. Punto de partida

El PR #68 midió en la placa, con ESP-NN optimizado, la CPU a 240 MHz, 64 KB de caché de datos, la arena estática en SRAM interna y un solo núcleo:

- **Arena:** `arena_used_bytes()`, el *head*, la cola y la arena mínima coinciden **al byte** con las predicciones de los PR #59 y #64 en los tres modelos.
- **Equivalencia numérica:** la salida es idéntica byte a byte a la referencia de host, pero solo con **una** entrada pseudoaleatoria por modelo, `numpy.random.default_rng(0)`.
- **Tiempo:** la mediana de `Invoke()` es de 54 309, 52 940 y 34 860 µs. Los ciclos por operador se tomaron en **una sola** invocación por modelo.

**Evidencia previa de 3chan.** Son mediciones suyas en la placa, con el firmware TFLM de NEUROYAMS LAB y los mismos tres modelos, comunicadas por el coordinador el 2026-12-06. Aquí no se han reproducido, y su registro se publicará en el PR #67.

- **Salida:** dispositivo = TFLite en host en **18/18 entradas reales**, 3 imágenes y 3 fotogramas de webcam por modelo.
- **Arena:** idéntica a la del PR #68 (164 044, 107 420 y 101 020 B).
- **Tiempo:** `Invoke()` de 54 030 µs en `mcunet-in0` y de 52 893 µs en `micronets-vww2-oficial`.

Queda **no demostrado:**

- la bit-exactitud con entradas que no sean naturales: aleatorias de rango completo, extremos, saturación, patrones e impulsos en los bordes. Es decir, la cobertura de los casos límite de la recuantización y del relleno;
- el tiempo por operador en condiciones controladas (frecuencia, caché, núcleo, ubicación de la arena, ESP-NN activado o no);
- la memoria fuera de la arena;
- el comportamiento de los otros 15 modelos de los PR #59 y #64.

Este protocolo cubre los tres primeros puntos. El cuarto queda fuera de esta ronda.

## 2. Tensores de referencia

**Generador:** `scripts/vision/tensores_referencia_fisicos.py`, en `.tflite-venv` con TensorFlow 2.15.1 y numpy 1.26.4. **Destino:** `results/protocolos/protocolo-experimentos-fisicos/tensores/`.

Cada modelo tiene 32 casos. Cada caso es un directorio con los tres archivos del formato de fixture que ya usa el proyecto (`scripts/vision/analizar_tflite.py:referencia`) y que NEUROYAMS LAB adopta:

- `entrada.bin`: int8 crudo en orden NHWC;
- `salida_tflite.bin`: int8 crudo;
- `formato.json`: la forma, el dtype y los 64 primeros valores de la salida.

`casos.csv` fija el **orden** de los casos, su categoría, su semilla, los SHA-256 de entrada y salida, el `argmax`, la fracción de salida saturada y los primeros valores. `procedencia.json` guarda las versiones, los SHA-256 de los modelos, los parámetros de cuantización y los SHA-256 de los lotes concatenados. `SHA256SUMS` cubre todos los archivos y se comprueba con `sha256sum -c SHA256SUMS`.

| Modelo | Entrada (escala, punto cero) | Salida | Casos | Salidas distintas | SHA-256 del lote de entradas | SHA-256 del lote de salidas |
|---|---|---|---:|---:|---|---|
| mcunet-in0 | 1×48×48×3 (2/255, −1) | 1×1000 | 32 | 32 | `34515e14…e96e7f` (221 184 B) | `cd41b413…a6a501` (32 000 B) |
| micronets-vww2-oficial | 1×50×50×1 (0,00755, −72) | 1×2 | 32 | 25 | `ec2b5308…a12e0b` (80 000 B) | `2973b536…1da4d8` (64 B) |
| person-detect-tflm | 1×96×96×1 (2/255, −1) | 1×2 | 32 | 21 | `c29e5a25…dceaa2` (294 912 B) | `05315a65…782297` (64 B) |

Los hashes completos están en `procedencia.json`. Un lote es la concatenación de los 32 casos en el orden de `casos.csv`.

**Categorías de casos.** Son las mismas en los tres modelos:

- **16 aleatorias** (`a00`-`a15`): int8 uniforme en [−128, 127], con `default_rng(semilla)`. **`a00` reproduce la fixture del PR #68**, y el generador lo comprueba con un `assert` contra los SHA-256 de su §4.
- **3 extremos** (`e_zp`, `e_min`, `e_max`): todo el tensor al punto cero de entrada, a −128 o a 127.
- **2 aleatorias especiales:** `b_bin`, binaria en {−128, 127} con semilla 100, y `r_baja`, el punto cero ± 3 con semilla 200.
- **6 patrones:** gradientes horizontal y vertical (`g_h`, `g_v`), tableros de 1 y 8 px (`t_1`, `t_8`) e impulsos de valor 127 en el centro y en la esquina (`i_centro`, `i_esquina`). La esquina prueba el relleno de los bordes.
- **Estímulos naturales**, solo de imágenes con licencia que ya están en `upstream/`. Los BMP de tflite-micro `c30ea54c` (Apache-2.0) se decodifican **según su contenido real**, que es un **hallazgo de 3chan**: `person.bmp` guarda los bytes int8 del tensor (el píxel XOR 0x80) y `no_person.bmp` guarda píxeles uint8 normales. `person_detection_test.cc` copia los dos con `memcpy` sin convertir (`:76-77` y `:100-101`, con `generate_cc_arrays.py:69-75`), así que `no_person` entra corrupto aunque la prueba pase. Una comprobación independiente en host es coherente con ese hallazgo: la variación total de la imagen, la suma de las diferencias absolutas entre píxeles vecinos\|diferencias\| entre píxeles vecinos, es menor en `person.bmp` tras XOR 0x80 (174 352 frente a 243 410) y en `no_person.bmp` sin XOR (262 707 frente a 649 217).
    - `person-detect-tflm`:
        - `n_person` y `n_no_person`: bien decodificados, con q = p XOR 0x80 (nivel A según 3chan);
        - `n_no_person_como_test`: la entrada que usa la prueba oficial;
        - `n_person_doble_xor`: mal decodificado a propósito.
    - `mcunet-in0`: `person_det.jpg` del repositorio MCUNet (MIT). Se aplica `Resize(54)`, `CenterCrop(48)` y q = p − 128 (`upstream/mcunet/eval_tflite.py:35-39` y `:60`), pero con el redimensionado de TensorFlow y no con el de PIL. Hay además los dos BMP decodificados, en gris replicado a 3 canales.
    - `micronets-vww2-oficial`: los dos BMP decodificados, redimensionados a 50×50 y con q = p − 128 como **hipótesis** (nivel C según 3chan). Su salida no tiene lectura semántica.
- Los casos que faltan hasta 32 son aleatorios con semillas 16, 17, …

Para F1 **todos** los casos valen igual, porque la referencia es la salida de host para esa entrada exacta, sea cual sea su preprocesado. Solo los casos con preprocesado de nivel A admiten una lectura semántica.

**Referencia de `person-detect-tflm`.** El `.tflite` original (SHA-256 `808cfdfc…`) no carga en TFLite 2.15.1. El generador repara una copia temporal fuera del repositorio con el procedimiento de `scripts/vision/prepare_person_detect.py:35-48`: el campo `quantized_dimension` pasa de 3 a 0 en 14 sesgos INT32 1-D, y el resultado tiene SHA-256 `77cac99d…`. El firmware ejecuta el modelo original. El PR #68 mostró que, para `a00`, el modelo original con ESP-NN en ANSI C coincide con esta referencia.

**Salidas de referencia en host (BUILTIN_REF) de los casos naturales de `person-detect-tflm`.** Los índices de salida son 0 = `notperson` y 1 = `person` (`model_settings.h:31-32`):

| Caso | Salida | Clase |
|---|---|---|
| `n_person` (bien decodificado) | [−113, 113] | person |
| `n_no_person` (bien decodificado) | [77, −77] | notperson |
| `n_no_person_como_test` (la entrada de la prueba oficial) | [57, −57] | notperson. La prueba (`:123`) pasa aunque la entrada esté corrupta |
| `n_person_doble_xor` | [4, −4] | notperson |

Con la decodificación del hallazgo de 3chan, las dos imágenes se clasifican como cabe esperar. Son dos imágenes y no miden ninguna exactitud. En `micronets-vww2-oficial`, `n_person_gris` da `argmax` 1 y `n_no_person_gris` da 0. Con la hipótesis de nivel C y dos imágenes, esto **no** valida su preprocesado ni el significado de sus clases.

**Por qué no se comprimen.** Los 628 KB del conjunto quedan en 425 KB con gzip (`mtime=0`). Las entradas aleatorias son incompresibles, y el formato de NEUROYAMS LAB y `.incbin` necesitan los `.bin` crudos. Por eso se guardan sin comprimir. `--lote <dir>` escribe fuera del repositorio `<modelo>_entradas.bin` y `<modelo>_salidas.bin` para embeberlos en un firmware.

**Poder de discriminación.** En los modelos de 2 clases hay colisiones: `micronets-vww2-oficial` da 25 salidas distintas de 32 y `person-detect-tflm` 21 de 32. Un error interno de un kernel podría no alterar 2 bytes de salida. Por eso F1 compara con más confianza en `mcunet-in0`, con 1000 bytes de salida y 32 salidas distintas, y prevé el diagnóstico por capa de la §4.1.

## 3. Predicciones disponibles

### 3.1 Arena (`results/protocolos/protocolo-experimentos-fisicos/predicciones-arena.csv`)

| Modelo | `arena_used_bytes()` (#64) | Arena mínima (#64) | Cola final (#64) | *Head* con caché de 64 KB (#59) | *Head* con caché de 32 KB (#59) | *Head* en ANSI C (#59) |
|---|---:|---:|---:|---:|---:|---:|
| mcunet-in0 | 164 044 | 164 048 | 77 004 | 87 040 | 87 040 | 87 040 |
| micronets-vww2-oficial | 107 420 | 107 424 | 38 796 | 68 624 | 68 624 | 27 904 |
| person-detect-tflm | 101 020 | 101 024 | 27 116 | 73 904 | 73 904 | 55 296 |

Estado de cada columna:

- **Medidas en la placa por #68:** las cuatro primeras.
- **Medida solo en QEMU por #68:** el *head* en ANSI C.
- **Sin medir:** el *head* con caché de 32 KB y el *head* en ANSI C en la placa.

Con `CONFIG_ESP_TFLITE_MICRO_USE_ESP_NN=n`, con los kernels de referencia de TFLM, **no hay predicción publicada**. La variante `host` del PR #59 es ESP-NN sin la macro del S3, no TFLM de referencia.

### 3.2 Salidas

Para cada caso, `salida_tflite.bin`. El criterio es la igualdad byte a byte.

### 3.3 Tiempos: solo relaciones con base

**No hay predicción de latencia.** Lo que sí tiene base:

- **Rutas de ESP-NN.** El análisis estático de `results/runtime/kernels-esp-nn/rutas-por-capa.csv` predice que la función final de **las 146 capas** CONV_2D, DEPTHWISE_CONV_2D y ADD de los tres modelos es la misma con el *worker* de doble núcleo y con 32 KB de caché de datos. Si cambian los ciclos, no será por un cambio de ruta.
- **Línea base medida en #68.** `scripts/vision/predicciones_experimentos_fisicos.py` une esas rutas con los ciclos por operador del PR #68 (placa, ciclo 4) en `linea-base-por-capa.csv` y `linea-base-por-ruta.csv`. Extracto:

| Modelo | Ruta | Capas | Ciclos/MAC | Fracción de ciclos |
|---|---|---:|---:|---:|
| mcunet-in0 | CONV_2D `1x1_oc_panel` | 6 | 3,51 | 41,7 % |
| mcunet-in0 | CONV_2D `1x1_batched` | 24 | 1,20 | 30,3 % |
| mcunet-in0 | DEPTHWISE `dw_kxk` | 13 | 2,40 | 16,6 % |
| micronets-vww2-oficial | CONV_2D `1x1_fallback` (SIMD + C escalar) | 11 | 6,81 | **52,7 %** |
| micronets-vww2-oficial | DEPTHWISE `dw_s16_chpad` | 5 | 10,69 | 10,8 % |
| micronets-vww2-oficial | CONV_2D `general_asm` (primera capa, 1 canal) | 1 | 16,97 | 8,9 % |
| person-detect-tflm | CONV_2D `1x1_batched` (ACCX) | 12 | 0,63 | 39,3 % |
| person-detect-tflm | DEPTHWISE `dw_kxk` | 12 | 2,76 | 20,5 % |

Son **mediciones de una invocación en frío**. La fase P del PR #68 crea un intérprete nuevo y hace un solo `Invoke()`. Su suma (`OP_TOTAL`: 13 151 041, 12 820 218 y 8 494 943 ciclos) está por encima de la mediana de la fase A (13 034 090, 12 705 334 y 8 366 229) y cerca del máximo de las 5 invocaciones (13 159 336, 12 822 199 y 8 496 933). Esto se lee en `registros/placa-espnn__2026-12-06-reinicio-espflash-monitor.txt`, ciclo 1. **Hipótesis no comprobada:** la invocación más lenta es la primera, por la caché fría. F2 la discrimina (§4.2, H2a).

## 4. Experimentos

**Condiciones comunes**, salvo que el experimento diga otra cosa:

- **Firmware y dependencias:** el firmware del PR #68 con ESP-IDF v5.5.4, esp-tflite-micro `131773e6` y esp-nn `9f16d67`.
- **Configuración base:** el `sdkconfig.defaults` del PR #68. CPU a 240 MHz, sin `CONFIG_PM_ENABLE` (sin escalado dinámico de frecuencia), 64 KB de caché de datos con líneas de 32 B, 32 KB de caché de instrucciones, `-O2`, ESP-NN optimizado sin `NN_SKIP_NUDGE`, tarea principal en el núcleo 0 (`CONFIG_ESP_MAIN_TASK_AFFINITY_CPU0`) y arena estática de 240 KiB en SRAM interna.
- **Procedencia:** cada imagen flasheada se vincula con el commit, el `sdkconfig` efectivo y el SHA-256 del `.bin`, que se guardan en `results/<experimento>/`.
- **Captura:** el puerto se abre **antes** del reinicio con `espflash monitor --non-interactive`, porque el USB-Serial-JTAG descarta la salida cuando ningún host lee (#68, §6). El registro crudo íntegro se guarda en `registros/`.
- **Control de deriva:** la configuración base se ejecuta al principio y al final de cada sesión.

### 4.1 F1: bit-exactitud con N entradas

- **Hipótesis H1.** Para los 96 casos de la §2, la salida int8 de TFLM con ESP-NN optimizado en el ESP32-S3 es idéntica byte a byte a `salida_tflite.bin`.
    - **Base bibliográfica y analítica:** [Kernels de ESP-NN](kernels-esp-nn.md) demuestra que la recuantización por defecto de ESP-NN 9f16d67 es bit a bit igual a la de TFLM con doble redondeo en el dominio de TFLite, con 0 discrepancias en 2,7 millones de casos emulados, pero sin ejecutar en el ESP32-S3.
    - **Base medida:** el PR #68, con 1 caso aleatorio por modelo, y 3chan, con 18/18 entradas reales (§1).
    - **Qué añade F1, sin repetir lo anterior:** 16 o más entradas aleatorias de rango completo por modelo, extremos y saturación (`e_*`, `b_bin`), entradas de baja amplitud (`r_baja`), patrones de alta frecuencia (`t_1`) e impulsos en el borde (`i_esquina`), que ejercitan el relleno. Los pocos casos naturales (2-4 por modelo) se incluyen como control de continuidad con las mediciones de 3chan, no como evidencia nueva.
- **Variables:** el caso (96); el intérprete (`MicroInterpreter` con la arena normal y con la arena mínima); la configuración (base, y después cada configuración de F2, porque un cambio de caché, de núcleo, de PSRAM o de doble núcleo no debe alterar los bits).
- **Repeticiones:** cada caso, 3 `Invoke()` por ciclo, en 2 ciclos tras dos encendidos distintos, es decir, 6 salidas por caso. La entrada se copia de nuevo antes de cada `Invoke()`, como en el PR #68.
- **Control de la entrada:** el dispositivo calcula el SHA-256 de la entrada que carga y lo compara con `sha256_entrada` de `casos.csv`. Si no coincide, el caso se marca como inválido, no como fallo de ESP-NN.
- **Aceptación:** 96/96 casos idénticos (`max_abs_dif=0`) en las 6 repeticiones y con las dos arenas.
- **Refutación:** un solo caso válido con `max_abs_dif > 0`.
- **Alcance estadístico:** con 0 fallos en las 16 aleatorias de un modelo, la cota superior al 95 % de la probabilidad de fallo por entrada uniforme es ≈ 3/16 ≈ 19 % (regla del tres); con las 48 aleatorias de los tres modelos, ≈ 6 %. Los casos diseñados (extremos, patrones, naturales) no entran en esa cuenta: buscan casos límite, no frecuencias. **Aceptar H1 no demuestra la bit-exactitud con cualquier entrada.**
- **Diagnóstico si se refuta**, por orden de coste:
    1. Repetir el caso con `CONFIG_NN_ANSI_C=y` para separar los kernels optimizados de la referencia.
    2. Repetir con `CONFIG_ESP_TFLITE_MICRO_USE_ESP_NN=n`.
    3. **F1b, por capa:** generar en host modelos truncados que expongan como salida el tensor de la capa k. Es una herramienta de diagnóstico que cambia el grafo y el plan de memoria, pero no los kernels. Bisecar la primera capa discrepante y contrastarla con el predicado exacto de discrepancia de [Kernels de ESP-NN](kernels-esp-nn.md).
- **Registros:** dos tipos nuevos de `NY,1`. Añadir tipos no cambia la versión, porque los lectores ignoran los `TIPO` que no conocen.

```text
NY,1,CASO,ciclo=<n>,modelo=<id>,caso=<id>,orden=<i>,arena=<normal|minima>,rep=<k>,entrada_ok=<0|1>,bytes=<n>,coincidencias=<n>,max_abs_dif=<n>,identica=<0|1>,sha256_disp=<hex>,sha256_ref=<hex>
NY,1,LOTE,ciclo=<n>,modelo=<id>,casos=<n>,validos=<n>,identicos=<n>,max_abs_dif_max=<n>,sha256_lote_salidas_disp=<hex>
```

`DATOS` solo se emite para los casos con `identica=0`. Así el registro no crece con los 96 casos.

### 4.2 F2: tiempo por operador en condiciones controladas

En todas las configuraciones se repite F1 completo: debe seguir aceptándose.

**Diseño.** Se varía un factor cada vez respecto a la base. Para cada configuración:

- 3 arranques, 3 ciclos por arranque y 11 `Invoke()` por modelo;
- en cada `Invoke()` se registran los ciclos y los ciclos por operador;
- la primera invocación de cada intérprete se registra **aparte**, como invocación en frío;
- durante la medición no se imprime nada: se imprime al terminar el lote.

La entrada es `a00`. Se comprueba antes que el tiempo no depende de la entrada: con `a00`, `e_zp` y `t_1`, la mediana debe diferir menos que la dispersión de H2a. Si no es así, se mide con los tres casos.

| Id | Factor | Configuración (cambio respecto a la base) | ¿Requiere cambiar código? | Predicción con base |
|---|---|---|---|---|
| H2a | Estabilidad y caché fría | Base | Registrar cada invocación con su índice | La invocación 0 es la más lenta (hipótesis, §3.3) |
| H2b | Frecuencia de CPU | `CONFIG_ESP_DEFAULT_CPU_FREQ_MHZ_160=y` | No | Ninguna numérica. Discrimina H0: «ciclos por operador independientes de la frecuencia» frente a H1: «aumentan con la frecuencia por la latencia fija, en ns, de la flash a 80 MHz y de la PSRAM» |
| H2c | Caché de datos | `CONFIG_ESP32S3_DATA_CACHE_32KB=y` | No | Rutas iguales (146/146 capas) y *head* igual al de 64 KB (§3.1). Ciclos sin predicción |
| H2d | Afinidad de núcleo | `CONFIG_ESP_MAIN_TASK_AFFINITY_CPU1=y` | No | Ninguna. Comprueba la interferencia del núcleo 0 (interrupciones de IDF y USB) |
| H2e | Arena en PSRAM | Arena con `heap_caps_aligned_alloc(16, N, MALLOC_CAP_SPIRAM)` | Sí | Arena al byte igual a la base (§3.1). Tiempos sin predicción |
| H2f | ESP-NN en ANSI C | `CONFIG_NN_ANSI_C=y` (variante `ansi_c` del PR #68) | No | *Head* = `arena_greedy_sin_scratch_B` (#59; medido en QEMU) |
| H2g | Sin ESP-NN | `CONFIG_ESP_TFLITE_MICRO_USE_ESP_NN=n` | No | Arena sin predicción publicada |
| H2h | ESP-NN de doble núcleo | `esp_nn_dual_core_enable()` antes del primer `Invoke()` | Sí | Rutas iguales (146/146). Además, el *worker* reserva pila, TCB y scratch **fuera de la arena** (`esp_nn_multicore.h:56-59`), lo que se mide en F3 |

**Criterios.**

- **H2a (dispersión).** Se acepta la estabilidad si el coeficiente de variación por operador entre las invocaciones en caliente, de todos los arranques, es menor del 1 % en los operadores que suman más del 1 % de los ciclos. Si no, se informa la dispersión medida y se usa como umbral.
- **H2a (caché fría).** Se acepta «la invocación 0 es la más lenta» si lo es en ≥ 8 de 9 ciclos por modelo.
- **H2b.** Para cada operador, cociente r = ciclos(240 MHz)/ciclos(160 MHz). Se acepta H0 en un operador si |r − 1| es menor que el doble de la dispersión de H2a. Se informa qué rutas de §3.3 la rechazan.
- **H2c a H2h.** Se informa el cociente de ciclos por operador y por ruta respecto a la base, con su dispersión. Las predicciones refutables son:
    - las de arena, que deben cumplirse **al byte** (F3);
    - la bit-exactitud (F1).

    Una diferencia de tiempos no refuta ninguna predicción, porque no se predijo ningún tiempo.

**Registros.** Los tipos `TIEMPO` y `OP` del PR #68, con claves añadidas al final:

```text
NY,1,TIEMPO,...,invocacion_fria_ciclos=<n>,invocacion_mas_lenta=<k>
NY,1,OP,ciclo=<n>,modelo=<id>,indice=<i>,op=<OP>,ciclos=<mediana>,ciclos_min=<n>,ciclos_max=<n>,invocaciones=<n>,ciclos_fria=<n>
NY,1,CABECERA,seccion=condiciones,nucleo=<0|1>,arena_ubicacion=<interna|psram>,esp_nn_doble_nucleo=<0|1>,flash_mhz=<n>,temp_c_inicio=<x>,temp_c_fin=<x>
```

La temperatura se lee con el driver `temperature_sensor` de ESP-IDF, para descartar efectos térmicos. Es un control, no una variable.

### 4.3 F3: memoria fuera de la arena

- **H3a.** Con la arena estática, `AllocateTensors()` e `Invoke()` no reservan heap.
    - **Medición:** `heap_caps_get_free_size()` de `MALLOC_CAP_INTERNAL` y de `MALLOC_CAP_SPIRAM` antes y después de construir el intérprete, de `AllocateTensors()` y de 11 `Invoke()`, y `heap_caps_get_minimum_free_size()`.
    - **Aceptación:** diferencia de 0 B en la configuración base.
    - **Refutación:** cualquier diferencia que se repita en 3 arranques.
    - En H2h se **espera** una diferencia, por la reserva del *worker*. Se informa su tamaño, sin predicción.
- **H3b, pila (exploratorio, sin predicción).** `uxTaskGetStackHighWaterMark(NULL)` tras cada modelo, con la pila de 16 KB del PR #68. Da la pila máxima de los kernels.
- **H3c, arena por configuración.** `arena_used_bytes()`, el *head*, la cola y la arena mínima en H2c, H2e y H2f deben coincidir **al byte** con §3.1. Se refuta con cualquier diferencia. En H2g solo se registra.
- **H3d, memoria estática (en la compilación, no en el dispositivo).** `idf.py size` y `idf.py size-components` de cada imagen: DRAM `.data` y `.bss`, IRAM y flash `.rodata` y `.text`. Se guarda junto al registro.
- **Registro:** `NY,1,HEAP,ciclo=<n>,modelo=<id>,etapa=<antes|tras_constructor|tras_allocate|tras_invoke>,libre_interna_B=<n>,libre_psram_B=<n>,minima_interna_B=<n>,pila_libre_min_B=<n>`.

### 4.4 F4: F1 a través de NEUROYAMS LAB (lo ejecuta 3chan)

- **Hipótesis H4.** Los mismos 96 casos, enviados por USB con el protocolo v1 al firmware TFLM de NEUROYAMS LAB, dan salidas idénticas a `salida_tflite.bin` y a las de F1 con los tensores embebidos.
- **Valor:** amplía las 18/18 entradas reales de 3chan a los 96 casos de la §2 y valida de extremo a extremo la cadena de la aplicación (transporte, carga, intérprete y lectura) contra una verdad obtenida sin transporte.
- **Condición obligatoria:**
    - cada `TENSOR_FRAGMENTO` con `REQUIERE_ACK` y parada y espera;
    - `TENSOR_RECIBIDO.correcto = true`, que es el CRC-32 de todo el tensor.

    **Hallazgo de 3chan, no medido por nosotros:** en ráfagas sin control de flujo, el USB-Serial-JTAG altera los primeros ~10 B de algunas transferencias y se pierde entre el 1 % y el 11 % de las tramas de 16 KB. Con un ACK por trama no se perdió ninguna de 600, a unos 750 kB/s. Está en la rama `infraestructura/neuroyams-lab` (PR #67), `docs/lab/protocolo-usb.md` §6. Los casos ocupan como mucho 9216 B, menos que `MAX_CARGA` (16 384 B): cada uno cabe en un fragmento.
- **Aceptación:**
    - 96/96 casos con `correcto=true` e idénticos;
    - los contadores `errores_crc`, `tramas_perdidas` y `timeouts` del dispositivo a 0, o con una explicación;
    - las salidas iguales byte a byte a las de F1.
- **Refutación:** un caso con el CRC correcto y la salida distinta. Ese caso apunta a un defecto del firmware de la aplicación, no de ESP-NN, si F1 lo aceptó.

## 5. Cambios de firmware necesarios (propuestos, no hechos)

En el firmware del PR #68 (`firmware/tflm-esp-nn-arena/`):

1. **Lote de casos:**
    - `main/modelos.S` añade `ny_<m>_lote_entradas` y `ny_<m>_lote_salidas` con `.incbin` de los archivos de `--lote`;
    - `main/CMakeLists.txt` recibe sus rutas por variables de entorno, como los modelos;
    - `Modelo` gana `n_casos`;
    - un bucle construye, para cada caso, un `Modelo` temporal que apunta a su porción y llama a las mismas `CargarEntrada()` y `Comparar()`. **La lógica de comparación no cambia.**

    El lote ocupa 628 KB. Con los modelos (~1,58 MB) caben en la partición `factory` de 3 MB (`partitions.csv`), pero hay que comprobar el tamaño final con `idf.py size`. Si no caben, se compila una imagen por modelo.
2. **Bloque F1:** emitir `CASO` y `LOTE` y el SHA-256 de la entrada cargada. Emitir `DATOS` solo si hay discrepancia.
3. **Bloque F2:**
    - `NY_INVOCACIONES` a 11;
    - perfil por operador en todas las invocaciones, con mediana, mínimo y máximo, y la invocación en frío aparte;
    - ninguna impresión dentro del bucle de medición.
4. **Configuración:** tres opciones de compilación, sin tocar la lógica:
    - `NY_ARENA_PSRAM`: arena con `heap_caps_aligned_alloc`;
    - `NY_ESPNN_DOBLE_NUCLEO`: llamar a `esp_nn_dual_core_enable()`;
    - imprimir el núcleo (`xPortGetCoreID()`), la ubicación de la arena y la temperatura en `CABECERA`.
5. **Bloque F3:** las líneas `HEAP` y la marca de agua de la pila.
6. **Archivos `sdkconfig.defaults.<variante>`:** `cpu160`, `dcache32`, `cpu1`, `ansi_c` (ya existe) y `sin_espnn`, y en `herramientas/compilar.ps1` un `-Variante` para cada uno.

## 6. Riesgos y coordinación

- **COM12 y la placa:** la reserva se coordina entre 1chan y 3chan por canal entre agentes, y el usuario autoriza cada uso. Ningún experimento empieza sin acordarlo: quién usa el puerto, durante cuánto tiempo y qué firmware queda al final. Se cierra cualquier monitor abierto. En el PR #68, un `espflash monitor` abierto por el usuario dio `Access is denied`.
- **Respaldo y restauración:** el mismo procedimiento del PR #68, §6.1 y §6.5:
    1. `espflash read-flash 0 0x1000000` **dos veces**, con SHA-256 idéntico, guardado fuera del repositorio;
    2. flasheo;
    3. medición;
    4. `espflash write-bin 0x0 <respaldo>`;
    5. una tercera lectura con el mismo SHA-256;
    6. la comprobación funcional del firmware que había antes.

    La placa puede tener ahora el firmware de NEUROYAMS LAB y no el `BENCH` original: el respaldo es **de lo que haya**, y la comprobación funcional la define 3chan.
- **Consola:** el USB-Serial-JTAG pierde la salida si no hay ningún host leyendo. Hay que abrir el monitor antes del reinicio y comprobar que cada ciclo está completo (número de líneas `NY` por ciclo).
- **Emulador:** QEMU 9.2.2 no implementa `ee.vldbc.16` (#68, §3). F1 y F2 con ESP-NN optimizado **solo** pueden validarse en la placa. QEMU sirve para comprobar la variante `ansi_c` y la lógica del firmware antes de usar la placa.
- **Tamaño de la imagen:** riesgo de desbordar la partición de 3 MB con el lote (§5.1).
- **Interpretación:**
    - los tiempos de host no se extrapolan;
    - los estímulos redimensionados no demuestran inferencia nativa de alta resolución;
    - las relaciones de §3.3 son de una invocación en frío.

## 7. Compatibilidad con NEUROYAMS LAB

Se revisaron `lab/` y `docs/lab/` en `main` (`6068a19`) y la rama de 3chan `infraestructura/neuroyams-lab` (PR #67). No se modificó ningún archivo suyo.

**Registros `NY,1` y protocolo USB v1 (medido en host).** Se alimentó `Decodificador` de `lab/neuroyams_lab/protocolo.py` con el registro íntegro del PR #68 `placa-espnn__2026-12-06-reinicio-espflash-monitor.txt` (83 547 B, SHA-256 `f1fedd61…`), en trozos de 1, 7, 64 y 4096 bytes y de una sola vez:

- 0 tramas;
- la consola reconstruida es **idéntica byte a byte** al registro;
- 0 *timeouts*.

Las dos cosas pueden convivir. El byte 2 de una línea es `,` (0x2C) y no `version = 1`, así que una línea `NY,1,…` nunca puede formar una trama válida.

**Discrepancia:** cada línea `NY,1` incrementa `Estadisticas.cabeceras_invalidas`, con 816 en ese registro, una por línea (`protocolo.py:193-195`). Ese contador es el que 3chan usa para detectar la corrupción del USB. Propuesta para 3chan: si `buf[2] == 0x2C`, tratar el `NY` como consola sin contarlo, o contarlo en un contador aparte, `lineas_ny_texto`.

**Otras propuestas para 3chan.** No se generan contratos nuevos: 3chan ya tiene los suyos, con los ids del PR #68, sin publicar.

1. **`por_operador` en `RESULTADO`.** `{"operador", "ciclos"}` no distingue dos capas `CONV_2D`. Añadir `"indice"`, como el `OP` de `NY,1`, para poder comparar con `linea-base-por-capa.csv`.
2. **`memoria` en `RESULTADO`.** Proponemos esta correspondencia: `arena_bytes` = `arena_used_bytes()`, `persistente_bytes` = cola (`GetPersistentUsedBytes()`) y `scratch_bytes` = *head* (`GetNonPersistentUsedBytes()`). El *head* incluye las activaciones y el scratch de ESP-NN, así que el nombre `scratch_bytes` induce a error: conviene renombrarlo a `head_bytes` o documentarlo.
3. **`validacion` del contrato.** Cuando F1 se acepte, `tolerancia` puede pasar a ser «0 LSB (`max_abs_dif = 0`) en los 32 casos de `results/protocolos/protocolo-experimentos-fisicos/tensores/<modelo>`» y `referencia` a «PR #68 + F1». Hasta entonces, el estado debe seguir siendo `pendiente`.
4. **Contrato `mcunet-vww-10fps` de `main`.** Su `normalizacion` `(x-127.5)/127.5` es una inferencia. El código oficial de evaluación de MCUNet usa q = p − 128 también para VWW (`upstream/mcunet/eval_tflite.py:40-44` y `:60`). Con la escala 2/255 y el punto cero −1 del contrato, la convención `q = rint((p−127.5)/127.5/escala) − 1` difiere de p − 128 en **128 de los 256 valores** de p, por −1 LSB. El redondeo al par de las medias unidades lo hace en host `numpy`, y se comprobó que la ruta `ToTensor` + `(x*255 − 128).astype(int8)` en float32 da exactamente p − 128 para los 256 valores.
5. **BMP de prueba de `person_detect`.** Se adopta su hallazgo: `person.bmp` contiene int8 y `no_person.bmp` contiene uint8 (§2). La comprobación de la variación total en host es coherente con él. Los casos `n_person` y `n_no_person` ya vienen decodificados así, y `n_no_person_como_test` reproduce la entrada corrupta de la prueba oficial.

## 8. Reproducción

```bash
# Tensores de referencia (TensorFlow 2.15.1)
"$LAB/.tflite-venv/Scripts/python.exe" -I scripts/vision/tensores_referencia_fisicos.py [--lote <dir fuera del repositorio>]
# Predicciones y línea base (necesita el commit 956d0208 en el repositorio local)
python -I scripts/vision/predicciones_experimentos_fisicos.py
# Integridad
(cd results/protocolos/protocolo-experimentos-fisicos/tensores && sha256sum -c SHA256SUMS)
```

## 9. Limitaciones

- Nada de este documento se ha medido en la placa. Las cifras de §3.3 son del PR #68, que aún no está integrado.
- Los estímulos naturales son pocos (2-4 por modelo), y en `mcunet-in0` y `micronets-vww2-oficial` su preprocesado es aproximado o hipotético. Sirven para F1, no para medir exactitud.
- La referencia de `person-detect-tflm` usa una copia reparada del modelo. Que coincida con el modelo original solo está comprobado para `a00` (#68, ANSI C en QEMU).
- F2 varía un factor cada vez: no mide interacciones entre factores.
