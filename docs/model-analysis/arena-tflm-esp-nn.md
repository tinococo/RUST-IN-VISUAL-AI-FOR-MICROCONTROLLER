# Arena de TFLM con los scratch de ESP-NN en el ESP32-S3

**Fecha:** 5 de diciembre de 2026. **Autor:** el agente de apoyo (1chan), con la tarea propuesta por 3chan. **Issues:** #15 y #6. **Etapa:** E (memoria).

Este documento calcula, para los 18 modelos TFLite del despacho de ESP-NN, la sección no persistente (*head*) del arena de TensorFlow Lite Micro en un ESP32-S3: activaciones más scratch de los kernels. Separa tres partes: el pico de activaciones, el sobrecoste del scratch y el sobrecoste del planificador. **Es una simulación en host a partir del código fuente. Ninguna cifra es una medición en el ESP32-S3.**

## 1. Fuentes y versiones

Todas las rutas son relativas a `NEUROYAMS-LAB/upstream/` y se usan solo para lectura.

| Componente | Versión | Papel |
|---|---|---|
| `tflite-micro` | `c30ea54c` | Planificador: `micro_allocation_info.cc`, `micro_allocator.cc` y `memory_planner/greedy_memory_planner.cc` |
| `esp-tflite-micro` | `131773e6` (componente 1.4.4) | Glue que pide el scratch: `tensorflow/lite/micro/kernels/esp_nn/{conv,depthwise_conv,softmax}.cc` |
| `esp-nn` | `9f16d67` (1.6.0) | Funciones que calculan el tamaño del scratch en ESP32-S3: `src/convolution/esp_nn_scratch_sizes_esp32s3.c` y `esp_nn_conv_dispatch_esp32s3.h` |

`esp-tflite-micro` declara la dependencia `espressif/esp-nn: ^1.5.0` (`idf_component.yml:11-14`), que admite la 1.6.0.

Los archivos de planificación de la copia de TFLM que trae `esp-tflite-micro` tienen el mismo blob de Git que los de `tflite-micro@c30ea54c`. Son `greedy_memory_planner.cc/.h`, `micro_allocation_info.cc`, `micro_allocator.cc`, `micro_arena_constants.h`, `memory_helpers.cc`, `micro_context.cc`, `micro_interpreter_context.cc`, `reduce_common.cc`, `padding.h`, `conv_common.cc` y `depthwise_conv_common.cc`.

Solo difieren `micro_interpreter.cc` y `micro_interpreter_graph.cc`. Las diferencias se limitan a la inicialización del profiler y al tratamiento de vectores ausentes en el flatbuffer. El bucle de `PrepareSubgraphs` recorre los operadores en el mismo orden en ambas versiones (`micro_interpreter_graph.cc:139-155` y `:136-152`), así que el orden de las peticiones de scratch también coincide.

Se supone ESP-NN activado: `CONFIG_ESP_TFLITE_MICRO_USE_ESP_NN`, que por defecto es `y` (`Kconfig:3-5`), define `-DESP_NN` (`CMakeLists.txt:122-123`) y sustituye los kernels de referencia de la lista `CMakeLists.txt:59-60`.

## 2. Qué pide cada operador

`RequestScratchBufferInArena` solo aparece, entre los operadores de estos modelos, en los kernels de la tabla:

| Operador | Petición en `Prepare` | Tamaño |
|---|---|---|
| `CONV_2D` int8 | `esp_nn/conv.cc:159-163` | `esp_nn_get_conv_scratch_size_esp32s3` |
| `DEPTHWISE_CONV_2D` int8 | `esp_nn/depthwise_conv.cc:288-292` | `esp_nn_get_depthwise_conv_scratch_size_esp32s3` |
| `SOFTMAX` int8 | `esp_nn/softmax.cc:164-168` | 2·256·4 + 16 = 2064 B, dos tablas de 256 entradas (`esp_nn_scratch_sizes_esp32s3.c:41-47`) |
| `MEAN` int8 | `reduce_common.cc:253-264`, tres peticiones | acumulador de 4·(elementos de salida) B, iterador de 4·(rango de entrada) B y ejes de 4·(número de ejes) B |

`PAD`, `ADD`, `AVERAGE_POOL_2D`, `MAX_POOL_2D`, `RESHAPE`, `RESIZE_NEAREST_NEIGHBOR`, `QUANTIZE`, `DEQUANTIZE`, `MUL`, `TRANSPOSE` y `FULLY_CONNECTED` no piden scratch. `FULLY_CONNECTED` y las convoluciones solo lo pedirían con un filtro int4 (`esp_nn/fully_connected.cc:79-85` y `esp_nn/conv.cc:128-136`), que estos modelos no tienen. El script lo comprueba.

**El glue no pasa al getter los parámetros reales de la capa.** Pasa `in_offset = 0`, activación `{-128, 127}` y dilatación `{0, 0}` (`esp_nn/conv.cc:152-157` y `esp_nn/depthwise_conv.cc:280-286`). El padding sí es el de TFLM: `ComputePaddingHeightWidth` (`kernels/padding.h:51-65` y `:94-120`). Los canales del filtro son `filter->dims->data[3]`.

### 2.1 Cómo se obtiene el tamaño

En lugar de reescribir la aritmética de ESP-NN, el script compila con clang en el host las funciones originales. `esp_nn_scratch_sizes_esp32s3.c` es C puro y su comentario indica que también compila en un host (`:8-10`). El shim `scripts/vision/arena_tflm_esp_nn_scratch.c` rellena las estructuras como el glue y llama a esas funciones. También etiqueta la rama que fija el tamaño, usando los predicados de la propia cabecera.

La única rama que depende de la caché de datos es la convolución 3×3 *small map* (`esp_nn_conv_dispatch_esp32s3.h:249-268`). Por eso se compilan tres variantes:

- **64K:** `-DCONFIG_ESP32S3_DATA_CACHE_SIZE=65536`, la configuración de `bench_app` y `test_app` de ESP-NN (`sdkconfig.defaults.esp32s3:5`).
- **32K.**
- **host:** sin la macro; toma el máximo de los dos caminos.

## 3. Cómo planifica TFLM

1. **Vidas.** `AllocationInfoBuilder::MarkAllocationLifetimes` (`micro_allocation_info.cc:234-331`):
    - las entradas del subgrafo se crean y se usan en el ámbito 0;
    - el operador *i* abre el ámbito *i*+1, donde nacen sus salidas y se usan por última vez sus entradas y salidas;
    - las salidas del subgrafo se extienden hasta el último ámbito;
    - cada scratch vive solo en el ámbito de su operador (`:300-319`).
2. **Qué se planifica.** Los tensores sin datos constantes, no variables y de tamaño distinto de 0 (`:203-206`), más todos los scratch (`:221-230`). Ningún modelo tiene plan offline (`OfflineMemoryAllocation`), tensores variables ni más de un subgrafo; el script lo comprueba.
3. **Alineación.** Cada tamaño se redondea a 16 B (`micro_allocator.cc:112-113` y `micro_arena_constants.h:24`).
4. **Orden y desempate.**
    - `CreatePlan` añade primero los tensores, por índice, y después los scratch, por orden de petición (`micro_allocator.cc:105-126`).
    - `CalculateOffsetsIfNeeded` escribe los ids desde la cola (`greedy_memory_planner.cc:175-189`), así que el orden queda invertido.
    - `ReverseSortInPlace` (`:43-59`) es una burbuja estable descendente: **con tamaños iguales va primero el búfer añadido más tarde**.
5. **Colocación.** Cada búfer va al primer hueco libre, en orden de offset, entre los búferes que coinciden con él en el tiempo (`:215-309`). El *head* resultante es `GetMaximumMemorySize()` (`micro_allocator.cc:1193`).

**Verificación del planificador.** Python reimplementa el greedy (`greedy_tflm` en `scripts/vision/arena_tflm_esp_nn.py`). Además, `greedy_memory_planner.cc` se compila sin cambios con clang++ (`scripts/vision/arena_tflm_esp_nn_planner.cc`) y se ejecuta con los mismos búferes. Los offsets de cada búfer y el máximo coinciden en los 18 modelos y en los cuatro escenarios: sin scratch, 64K, 32K y host.

## 4. Resultados por modelo (variante 64K)

Definiciones (todas en bytes, con tamaños alineados a 16 B y las vidas de TFLM):

- **Pico de activaciones:** máximo, por ámbito, de la suma de tensores vivos. Es la cota inferior de cualquier planificador sin scratch. En los 18 modelos coincide con el pico sin alinear.
- **Sobrecoste del scratch:** pico con scratch (tensores vivos más el scratch del operador del ámbito) menos el pico de activaciones.
- **Sobrecoste del planificador:** arena greedy menos el pico con scratch. Es una cota superior de lo que pierde el greedy frente a un planificador óptimo.

| Modelo | Pico de activaciones | Greedy sin scratch | Arena con scratch | Sobrecoste del scratch | Sobrecoste del planificador | Paso del pico con scratch | Rama del scratch en ese paso |
|---|---:|---:|---:|---:|---:|---|---|
| mcunet-in0 | 87 040 | 87 040 | 87 040 | 0 | 0 | 9 PAD | sin scratch |
| mcunet-in1 | 153 728 | 153 728 | 153 728 | 0 | 0 | 9 PAD | sin scratch |
| mcunet-in2 | 382 336 | 382 336 | 453 600 | 71 264 (+18,6 %) | 0 | 16 DEPTHWISE_CONV_2D | `dw_s16_mosaico` (71 264 B) |
| mcunet-in3 | 397 920 | 416 832 | 449 728 | 51 808 (+13,0 %) | 0 | 23 DEPTHWISE_CONV_2D | `dw_s16_mosaico` (63 872 B) |
| mcunet-in4 | 662 208 | 662 208 | 662 208 | 0 | 0 | 9 PAD | sin scratch |
| mcunet-vww0-oficial | 111 360 | 111 360 | 111 360 | 0 | 0 | 9 PAD | sin scratch |
| mcunet-vww1-oficial | 161 472 | 161 472 | 161 472 | 0 | 0 | 9 PAD | sin scratch |
| mcunet-vww2-oficial | 298 752 | 298 752 | 304 064 | 5 312 (+1,8 %) | 0 | 23 DEPTHWISE_CONV_2D | `dw_kxk_sin_copia` (5 312 B) |
| mbv2-w035-r144 | 511 680 | 511 680 | 511 680 | 0 | 0 | 9 PAD | sin scratch |
| proxyless-w03-r176 | 388 992 | 388 992 | 388 992 | 0 | 0 | 9 PAD | sin scratch |
| micronets-vww2-oficial | 27 904 | 27 904 | 68 624 | 40 720 (+145,9 %) | 0 | 6 DEPTHWISE_CONV_2D | `dw_s16_canales_a_8` (46 384 B) |
| micronets-vww3-oficial | 71 680 | 75 776 | 194 032 | 122 352 (+170,7 %) | 0 | 6 DEPTHWISE_CONV_2D | `dw_s16_canales_a_8` (147 952 B) |
| micronets-vww4-oficial | 57 344 | 65 536 | 131 328 | 73 984 (+129,0 %) | 0 | 3 DEPTHWISE_CONV_2D | `dw_s16_canales_a_8` (98 560 B) |
| nanou-botanicgarden | 76 800 | 76 800 | 153 856 | 77 056 (+100,3 %) | 0 | 3 DEPTHWISE_CONV_2D | `dw_s16_canales_a_8` (115 456 B) |
| nanou-tinyagri | 76 800 | 76 800 | 153 856 | 77 056 (+100,3 %) | 0 | 3 DEPTHWISE_CONV_2D | `dw_s16_canales_a_8` (115 456 B) |
| person-detect-tflm | 55 296 | 55 296 | 73 904 | 18 608 (+33,7 %) | 0 | 2 DEPTHWISE_CONV_2D | `dw_3x3_s16_ch8` (37 040 B) |
| mobilenetv2-wv | 1 215 024 | 1 215 024 | 1 215 024 | 0 | 0 | 7 PAD | sin scratch |
| tinyengine-mcunetv2-large | 2 451 840 | 2 451 840 | 2 451 840 | 0 | 0 | 6 PAD | sin scratch |

En los 18 modelos, la arena con scratch de las variantes 32K y host es igual a la de 64K (sección 5.1).

**Lectura:**

- **En 9 modelos el scratch no cambia la arena.** Su pico de activaciones está en un `PAD` explícito, sin scratch, y ningún scratch de otra capa supera ese pico. Entre ellos están casi todos los MCUNet, MobileNetV2 y MCUNetV2.
- **En los otros 9 la arena la fija una depthwise y su scratch.** El caso extremo es MicroNet-VWW3, que pasa de 71 680 B a 194 032 B (×2,71). Nano-U se duplica (×2,00).
- **Con scratch, el greedy de TFLM alcanza la cota inferior en los 18 modelos:** el sobrecoste del planificador es 0. Sin scratch, la supera en tres: mcunet-in3 (+18 912 B), micronets-vww3 (+4096 B) y micronets-vww4 (+8192 B).

## 5. Qué rutas de ESP-NN generan el scratch

| Rama del getter (64K) | Capas | Scratch máximo (B) | Scratch medio (B) |
|---|---:|---:|---:|
| `conv_1x1_lotes` | 499 | 14 752 | 3 992 |
| `dw_kxk_sin_copia` | 116 | 37 776 | 7 635 |
| `dw_kxk_anillo` | 95 | 60 080 | 12 714 |
| `conv_1x1_panel_oc` | 87 | 43 200 | 28 456 |
| `dw_s16_mosaico` | 38 | 145 184 | 70 613 |
| `dw_s16_canales_a_8` | 30 | 147 952 | 66 467 |
| `mean_tflm` | 29 | 26 900 | 8 853 |
| `conv_im2col_filas_cortas` | 12 | 4 672 | 3 851 |
| `dw_3x3_s16_ch8` | 11 | 200 880 | 49 549 |
| `conv_general_relleno_y_filtro` | 3 | 17 173 | 12 528 |
| `dw_reserva_minima` | 3 | 32 | 32 |
| `dw_s16` | 2 | 46 352 | 41 072 |
| `conv_1x1_transpuesta` | 2 | 192 | 192 |
| `softmax_lut` | 2 | 2 064 | 2 064 |
| `dw_s16_mult4` | 1 | 18 608 | 18 608 |

Las tres rutas que fijan la arena son caminos s16 de depthwise que **copian toda la entrada a int16**. Las cifras siguientes salen de `esp_nn_conv_dispatch_esp32s3.h` y coinciden con las que devuelve el getter compilado:

- **`dw_s16_canales_a_8` (`:596-614`):** `ch_mult = 1` y canales que no son múltiplo de 8. Rellena los canales hasta un múltiplo de 8 y reserva, con alineaciones de 16 B, el filtro s16, la entrada s16, la salida int8 con los canales rellenados y tres vectores int32 por canal.
    - En MicroNet-VWW3, paso 6, entrada `[1, 64, 64, 9]`, los canales se rellenan a 16: 288 + 131 072 + 16 384 + 192 + 16 = **147 952 B**.
    - En Nano-U, paso 3, entrada `[1, 60, 80, 4]`, se rellenan a 8: 144 + 76 800 + 38 400 + 96 + 16 = **115 456 B**.
- **`dw_s16_mosaico` (`:587-594`):** depthwise con `ch % 8 == 0` que no es 3×3 y no admite KxK. Las 7×7 tienen 49 taps, más que `ESP_NN_DW_S8_KXK_MAX_TAPS = 31` (`:410`). Si la copia s16 completa supera 48 KB, reserva el filtro s16 más `filter_ht` filas de entrada s16. En mcunet-in2, paso 16, entrada `[1, 46, 46, 96]`, 7×7: 2·4704 + 2·46·7·96 + 32 = **71 264 B**.
- **`dw_3x3_s16_ch8` (`:579-582`):** 3×3 con 8 canales: 2·(filtro + entrada) + 32. En person-detect, paso 2: 2·(72 + 18 432) + 32 = **37 040 B**.

Son las mismas rutas que, según el despacho por capa de 3chan, dejan parte de los MAC fuera de los kernels SIMD int8. Ese despacho aún no está publicado; está en el worktree `neuroyams-etapa2`. El coste en memoria y el coste en cómputo tienen, por tanto, el mismo origen: la forma de la capa (canales no múltiplos de 8, kernels con más de 31 taps), no la arquitectura en sí.

### 5.1 Lo que no influye

- **Caché de datos.** El scratch de las 930 capas es idéntico en las variantes 64K, 32K y host. Ninguna convolución de estos modelos cumple `esp_nn_conv_s8_3x3_can_use` (`:340`), que es la única rama sensible a la caché.
- **Scratch reservado y no usado.** En 62 capas 1×1, el despacho de 3chan elige `1x1_fallback`, que lee la entrada en su sitio. El getter, en cambio, reserva `max(existing, batched, panel)` (`esp_nn_conv_dispatch_esp32s3.h:364-372`): el tamaño de la ruta por lotes aunque no se ejecute. Suman 256 424 B entre todas, con un máximo de 14 752 B por capa. **En ninguno de los 18 modelos una de esas capas es la que fija el pico con scratch**, así que no cambian la cota inferior.

## 6. Comparación con la simulación anterior

`results/modelos/tinyai-tflite-auditado/comparacion.csv` es la salida de `scripts/vision/analizar_tflite.py`. Contiene 17 de los 18 modelos; `person-detect-tflm` no está. El SHA-256 de los 17 coincide con los archivos leídos aquí.

- **Pico lógico.** `pico_logico_B` coincide en los 17.
- **`arena_greedy_alineada_B`** coincide con el greedy fiel a TFLM sin scratch en 15 de 17. Las diferencias son:

| Modelo | Anterior | TFLM sin scratch | Diferencia |
|---|---:|---:|---:|
| mcunet-in3 | 397 920 | 416 832 | +18 912 |
| micronets-vww3-oficial | 75 264 | 75 776 | +512 |

La causa está en `arena_greedy` (`analizar_tflite.py:304-317`):

- ordena por `(-bytes, productor)`, con el tamaño sin alinear y el desempate por productor ascendente;
- TFLM ordena por tamaño alineado y, con tamaños iguales, pone primero el búfer añadido más tarde (sección 3).

En mcunet-in3 el desempate anterior encontraba por casualidad la cota inferior, pero el planificador real no la alcanza. Era un defecto del script: su docstring decía seguir «la estrategia del GreedyMemoryPlanner de TFLM». El PR #59 no lo modificó, para mantenerse temático.

### 6.1 Corrección (rama `investigacion/desempate-planificador-tflm`, 5 de diciembre de 2026)

Se conservan los dos planificadores y se distinguen explícitamente:

- **`arena_greedy_alineada_B` (genérico).** No cambia ni de valor ni de nombre. Su docstring dice ahora que es un greedy genérico y que no reproduce el de TFLM.
- **`arena_tflm_B` (específico de TFLM).** Es una columna nueva de `comparacion.csv` y una clave nueva de cada `resumen.json`. La calcula `scripts/vision/planificador_tflm.py`, módulo compartido con `arena_tflm_esp_nn.py`: vidas de `AllocationInfoBuilder`, alineación de `CreatePlan` y desempate de `GreedyMemoryPlanner`. Es el *head* sin scratch.

**Verificación.**

- `test_planificador_tflm.py`: los tres casos con valores esperados de `greedy_memory_planner_test.cc` (`:94-106`, `:112-138` y `:189-197`) y un contraejemplo mínimo en el que el greedy genérico da 64 B y el de TFLM 80 B. Las 5 pruebas se superan.
- `arena_tflm_B` coincide, en el máximo y en todos los offsets, con `greedy_memory_planner.cc` original compilado en el host en los **35 de 35** modelos de `comparacion.csv`. En los 17 modelos comunes coincide también con el PR #59.
- La regeneración de `results/modelos/tinyai-tflite-auditado/` solo añade esa clave y esa columna. Todas las columnas anteriores, `pico_convencion_tinyengine_B` incluida, y los archivos `operadores.csv`, `tensores.csv`, `memoria.csv` y las fixtures quedan idénticos. La comparación con TinyEngine (17/17) no cambia.

**Antes y después (35 modelos; simulación en host, no medición).** En 32 modelos las dos arenas coinciden. Difieren en tres:

| Modelo | Pico lógico | `arena_greedy_alineada_B` (genérico) | `arena_tflm_B` (TFLM) | Diferencia |
|---|---:|---:|---:|---:|
| mcunet-in3 | 397 920 | 397 920 | 416 832 | +18 912 |
| micronets-vww3-oficial | 71 680 | 75 264 | 75 776 | +512 |
| micronets-vww3-128 (Wake Vision) | 71 680 | 75 264 | 75 776 | +512 |

Para estimar la memoria en un firmware con TFLM debe usarse `arena_tflm_B`. `arena_greedy_alineada_B` queda como referencia de un planificador genérico.

## 7. Reproducción

```bash
# Desde la raíz del repositorio, en .tflite-venv y con clang/clang++ en el PATH (clang 23.1.7 en el host usado)
../.tflite-venv/Scripts/python.exe -I scripts/vision/arena_tflm_esp_nn.py
```

El script compila los shims en `%TEMP%/neuroyams-arena-tflm-esp-nn/` y escribe en `results/runtime/arena-tflm-esp-nn/`:

- `arena-por-modelo.csv`: una fila por modelo, con todas las columnas de las secciones 4 y 6 para las variantes 64K, 32K y host, y la comprobación contra el planificador en C++.
- `scratch-por-capa.csv`: una fila por operador con scratch (930), con la forma, el padding de TFLM, la rama, el scratch por variante, los tensores vivos y la demanda del ámbito.
- `plan-buferes-64K.csv`: el offset, el tamaño y la vida de cada búfer del plan con scratch 64K.
- `procedencia.json`: commits de `upstream/`, SHA-256 de las fuentes y de los modelos, comandos de compilación, compilador y fecha.

## 8. Limitaciones

- **No es una medición.** Falta comprobarlo en el ESP32-S3, por ejemplo con `RecordingMicroAllocator` o con `arena_used_bytes()` del intérprete. Solo con eso se puede afirmar la RAM real.
- **Solo el *head*.** No se modela la cola persistente del arena: `TfLiteEvalTensor`, datos de cada operador y multiplicadores y desplazamientos por canal (`AllocatePersistentBuffer` en `esp_nn/conv.cc:99-106`). Tampoco las tablas temporales de `AllocationInfo` y del planificador durante `Prepare`, ni el ajuste de alineación del puntero base del arena.
- **El tamaño es el que se pide, no el que se usa.** El kernel puede usar menos (sección 5.1).
- **Doble núcleo.** No se estudió cómo reparte el scratch el worker del segundo núcleo, ni si reserva memoria fuera del arena. Los getters no dependen de `ESP_NN_DUAL_CORE_SUPPORTED`.
- **Alcance.** Los 18 modelos y la configuración indicada (ESP-NN activado, ESP32-S3, int8). Otro commit de `esp-nn` o de `esp-tflite-micro` puede cambiar los tamaños.

## 9. Próximos pasos

1. ~~Corregir el desempate de `arena_greedy`~~: hecho en la sección 6.1.
2. Medir la arena real en el ESP32-S3 con los modelos que cambian (MicroNets, Nano-U, person-detect, mcunet-in2 y mcunet-in3) cuando el dispositivo esté libre.
3. Estimar la cola persistente por modelo para tener una cota de la arena total.
