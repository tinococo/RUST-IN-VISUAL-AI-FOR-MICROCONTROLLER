# Despacho de kernels de ESP-NN en ESP32-S3 para los 18 modelos del inventario

**Fecha:** 2026-12-05.
**Tipo de evidencia:** lectura estática del código fuente de ESP-NN y de TFLM, más el cálculo sobre los flatbuffers TFLite. No se compiló ni se ejecutó ningún kernel. Tampoco hay mediciones en el ESP32-S3. Las fracciones de MAC son nominales: no son tiempos.

## Objetivo

Para cada `CONV_2D`, `DEPTHWISE_CONV_2D` y `ADD` de los 18 modelos, el objetivo es saber qué función de ESP-NN ejecuta el trabajo en ESP32-S3 y qué condición la selecciona. También se cuantifica qué fracción de los MAC cae en caminos genéricos en C o ANSI.

## Método

1. Se leyó el árbol de despacho de las tres funciones de entrada en ESP-NN (Apache-2.0), commit `9f16d67ff3fd238976f39904f8afcd8f6a1f43f6`, en `D:\investigacion\NEUROYAMS-LAB\upstream\esp-nn`:
    - `esp_nn_conv_s8_esp32s3`, en `src/convolution/esp_nn_conv_esp32s3.c:857`;
    - `esp_nn_depthwise_conv_s8_esp32s3`, en `src/convolution/esp_nn_depthwise_conv_s8_esp32s3.c:725`;
    - `esp_nn_add_elementwise_s8_mt_esp32s3`, en `src/basic_math/esp_nn_add_mt_esp32s3.c:41`. En ESP32-S3 la macro `esp_nn_add_elementwise_s8` apunta a ella (`include/esp_nn_esp32s3.h:276`).
2. Se reprodujo el árbol como funciones puras de Python en `scripts/vision/despacho_esp_nn.py`: `despacho_conv`, `despacho_dw` y `despacho_add`. El árbol se sigue hasta la hoja que hace los MAC, incluidas las rutas de troceado:
    - `esp_nn_conv_s8_mult8_1x1_oc_panel_ex`;
    - `esp_nn_conv_s8_mult8_1x1_batched_tail`;
    - el rechazo de `esp_nn_conv_s8_1x1_accx_esp32s3`.

    Cada condición evaluada queda anotada con su cita `archivo:línea` en la columna `condicion`.
3. Los parámetros de cada capa salen del flatbuffer:
    - formas, stride, padding `SAME`/`VALID`, dilatación y multiplicador;
    - punto cero de entrada;
    - escalas por canal y sesgos `int32`.

    El padding inicial se calcula como en TFLM (`upstream/tflite-micro` `c30ea54c`, `tensorflow/lite/micro/kernels/padding.h:51-65`). El `out_shift` por canal se calcula a partir de la escala efectiva `s_in·s_w/s_out` (`tensorflow/lite/micro/kernels/kernel_util.cc:413-418`), con `QuantizeMultiplier` (`tensorflow/lite/micro/kernels/internal/quantization_util.cc:54-95`).
4. Se aplicó el árbol a las 1063 capas (CONV_2D, DEPTHWISE_CONV_2D y ADD) de los 18 modelos. Los pasos, operadores y MAC coinciden en los 18 modelos con `results/modelos/reconstruccion-arquitecturas/<modelo>/capas.csv`.

Cuando una capa reparte su trabajo entre hojas, el reparto se hace en proporción a posiciones × canales de salida. Por ejemplo, unos paneles van a `accx` y otros a `mult8`.

## Supuestos

| Id | Supuesto | Fuente o estado |
|---|---|---|
| S1 | Compilación con `CONFIG_NN_OPTIMIZED` y `CONFIG_IDF_TARGET_ESP32S3` | `Kconfig.projbuild:5` (valor por defecto) |
| S2 | Los tensores de activación empiezan en direcciones alineadas a 16 B: `input & 15 == 0` y `out & 7 == 0` | Arena de TFLM, `micro_arena_constants.h:25`. No se verificó que el glue no use vistas desalineadas |
| S3 | El scratch existe y tiene el tamaño del getter de ESP-NN | Sin verificar. Con `scratch_buffer == NULL`, conv y depthwise no calculan nada (`esp_nn_conv_esp32s3.c:1047`, `esp_nn_depthwise_conv_s8_esp32s3.c:762`) |
| S4 | Pesos en flash, de modo que `esp_ptr_internal` es falso, y scratch en RAM interna | Supuesto. Solo cambia el troceado en paneles (`esp_nn_conv_esp32s3.c:351`), no la ruta |
| S5 | Caché de datos de 64 KB | Lo usan `bench_app/sdkconfig.defaults.esp32s3:5` y `test_app/sdkconfig.defaults.esp32s3:5`. También se calcula el caso de 32 KB |
| S6 | Un núcleo por defecto. También se calcula el doble núcleo con el worker libre y su scratch disponible | `include/esp_nn_multicore.h:17-26` |
| S7 | Glue de TFLM: `in_offset = -zp`, padding y `shift` calculados por TFLM, dilatación > 1 y `ADD` con broadcast al kernel de referencia de TFLM | **Verificado** con `espressif/esp-tflite-micro@131773e6` (`upstream/esp-tflite-micro`, solo `tensorflow/lite/micro/kernels/esp_nn`, Apache-2.0):<br>- ESP-NN solo con dilatación 1 (`conv.cc:187`, `depthwise_conv.cc:63`);<br>- `input_offset = -input_zero_point` (`conv.cc:197`, `depthwise_conv.cc:78`);<br>- padding y `per_channel_output_shift` de `CalculateOpDataConv` de TFLM (`conv.cc:125`);<br>- `ADD` con broadcast a `BroadcastAdd4DSlow` (`add.cc:122`); sin broadcast, `esp_nn_add_elementwise_s8` (`add.cc:136`) |

**Indeterminable estáticamente:**

- el valor real de los punteros en el dispositivo (S2);
- si el worker de doble núcleo está activo o libre en cada llamada (`esp_nn_dual_core_begin` no bloquea; `src/common/esp_nn_multicore.c:202-219`);
- la memoria donde residen los pesos y el scratch (S4);
- `CONFIG_ESP32S3_DATA_CACHE_SIZE` en la imagen real (S5).

## Árbol de despacho

### `esp_nn_conv_s8_esp32s3` (`src/convolution/esp_nn_conv_esp32s3.c`)

| Orden | Condición | Cita | Ruta → hoja |
|---|---|---|---|
| 1 | `input_offset < -127` | `:889` | `esp_nn_conv_s8_ansi_mt_split` (C ANSI). Con int8 es inalcanzable: `-zp ∈ [-127, 128]` |
| 2 | canales de entrada ≠ canales del filtro (conv agrupada) | `:897-921` | reempaquetado por grupos o ANSI. Ningún modelo la usa |
| 3 | 1×1, stride 1, padding 0 | `:925-926` | rama 1×1 |
| 3a | `in_ch % 8 == 0` y entrada y salida alineadas a 8 B | `:929-930` | rama mult8 |
| 3a.i | `in_ch·out_ch > 24 KB` | `:933` | `1x1_oc_panel` → `oc_panel_ex` (`:333-401`) → `batched_tail` por panel. Con doble núcleo y `out_ch >= 32`, reparto de canales (`:949`) |
| 3a.ii | `in_ch·out_ch ≤ 24 KB` | `:989-1036` | `1x1_batched` → `batched_tail`. Con doble núcleo y posiciones ≥ 2·`min_half`, reparto de posiciones (`:999-1000`) |
| 3b | en otro caso | `:1037-1043` | `1x1_fallback` → `esp_nn_conv_s8_1x1` (`esp_nn_conv_s8_1x1_esp32s3.c:156`) |
| 4 | 3×3, `in_ch >= 8`, `in_ch % 8 == 0`, `out_ch >= 8` | `:1059`; `esp_nn_conv_dispatch_esp32s3.h:212-214` | `esp_nn_conv_s8_3x3_opt` (`esp_nn_conv_s8_3x3_opt_esp32s3.c:179`) |
| 4a | `in_ch % 32 == 0`, el mapa con padding más una ventana caben en la caché y el filtro no cabe | `3x3_opt:204`; `dispatch.h:61-71` | `esp_nn_conv_s8_3x3_small_map_accx` |
| 4b | al menos 16 posiciones de salida | `3x3_opt:214`; `dispatch.h:191-194` | `3x3_staged`: ventanas por lotes → `oc_panel_ex` con `in_ch = 9·in_ch` alineado a 16 |
| 4c | en otro caso | `3x3_opt:294-355` | por píxel con `esp_nn_dot_s8_aligned_esp32s3` y recuantización en C |
| 5 | fila del filtro `k_w·in_ch < 16` y ventana ≥ 16 | `:1073` | `im2col_s3` → `batched_tail` en trozos de 64 posiciones (`:641-643`) |
| 6 | en otro caso | `:1080-1161` | `esp_nn_conv_s8_filter_aligned_input_padded_esp32s3` (asm) |

**Hoja de `batched_tail`** (`:214-286`):

- primero se intenta `esp_nn_conv_s8_1x1_accx_esp32s3` (MAC s8 en ACCX);
- si rechaza, se usa `esp_nn_conv_s8_mult8_1x1_esp32s3` (asm), más `..._1x1_1pos_esp32s3` para una posición suelta.

`accx` rechaza en estos casos (`esp_nn_conv_s8_1x1_accx_esp32s3.c`):

- `in_ch < 16`, `in_ch % 16 != 0` o entrada no alineada a 16 (`:603`);
- `in_ch > 96` con menos de 4 bloques de 16 por trozo (`:613`);
- `in_ch > 96` con un fragmento de menos de 32 posiciones (`:619`, devuelve -1);
- algún canal **del panel** con `out_shift` fuera de `[-21, -1]` (`:627`);
- `(in_ch << 15) + |bias| >= 2^29` (`:630`).

**`esp_nn_conv_s8_1x1` (ruta mixta):**

- transpone y multiplica con SIMD en grupos de 8 canales × 8 posiciones;
- los canales restantes (`in_ch % 8`, `:242`) y las posiciones sobrantes (< 8, `:262-283`) se calculan en C escalar;
- si `in_ch < 8`, **todo** el cálculo es C escalar.
- *Precisión añadida el 6 de diciembre de 2026 (PR #77).* La transposición solo es SIMD si `in_ch % 8 == 0` y la entrada está alineada a 8 B (`esp_nn_conv_s8_1x1_esp32s3.c:176-177`). En todas las capas `1x1_fallback` de este censo, `in_ch % 8 != 0`, así que la transposición es en C y solo el MAC es SIMD. El desensamblado y el coste están en [Kernels de ESP-NN, «Ruta `esp_nn_conv_s8_1x1`»](kernels-esp-nn.md#ruta-esp_nn_conv_s8_1x1-1x1_fallback).

### `esp_nn_depthwise_conv_s8_esp32s3` (`src/convolution/esp_nn_depthwise_conv_s8_esp32s3.c`)

| Orden | Condición | Cita | Ruta → hoja |
|---|---|---|---|
| 1 | `ch_mult == 1`, ancho 1, filtro (K,1) con K ≤ 32, `ch % 16 == 0` | `:782-785` | `esp_nn_depthwise_conv_s8_mult1_kx1` |
| 2 | `ch_mult == 1`, `ch % 8 == 0`, `ch >= 16`, `k_h·k_w ≤ 31`, `in_offset ∈ [-127, 128]`, activación int8, dilatación 1 | `:795`; `dispatch.h:415-430` | `dw_kxk` → `esp_nn_dw_s8_kxk_esp32s3`. Rechaza y pasa a ANSI solo si `zero_copy` y la entrada no está alineada a 16 (`kxk:1005`; `:802`) |
| 3 | `ch_mult == 1`, `ch % 8 == 0`, 3×3, `ch % 16 == 0` | `:805-807` | `esp_nn_depthwise_conv_s8_mult1_3x3_padded_esp32s3`. Si los buffers no están alineados, ANSI (`:808-810`) |
| 4 | ídem, `ch % 16 != 0`, `ch >= 12` | `:900` | el mismo kernel s8 con canales rellenados a 16 (relleno y compactación con `memcpy`, `:906-963`) |
| 5 | ídem, `ch < 12` (`ch == 8`) | `:965-974` | `esp_nn_depthwise_conv_s16_mult1_3x3_esp32s3` |
| 6 | `ch_mult == 1`, `ch % 8 == 0`, no 3×3 (y no elegible para KxK) | `:977-1052` | `esp_nn_depthwise_conv_s16_mult1_esp32s3` (conversión completa o por filas) |
| 7 | `ch_mult == 1`, `ch > 3`, `ch % 8 != 0` | `:1054` | `dw_s16_chpad`: s16 con canales rellenados a 8. Conversión s8→s16 y copia de salida en bucles C (`:1067-1126`) |
| 8 | `ch_mult % 8 == 0` | `:1128` | `esp_nn_depthwise_conv_s16_mult8(_3x3)_esp32s3` |
| 9 | `ch_mult % 4 == 0` | `:1148` | `esp_nn_depthwise_conv_s16_mult4_esp32s3` |
| 10 | en otro caso: `ch_mult == 1` con `ch <= 3`, o `ch_mult` 2, 3, 5… | `:1159-1161` | `esp_nn_depthwise_conv_s8_opt` (C genérico) |

### `esp_nn_add_elementwise_s8_mt_esp32s3`

- Con doble núcleo y al menos 8192 elementos, el trabajo se parte en dos mitades múltiplo de 16 (`esp_nn_add_mt_esp32s3.c:58-59`). Ambas usan la misma hoja `esp_nn_add_elementwise_s8_esp32s3`.
- En la hoja (`esp_nn_add_s8_esp32s3.S:101-113`):
    - el bucle vectorial de 8 elementos exige `size >= 12`, entradas alineadas a 16 y salida alineada a 8;
    - el resto va a `.process_leftover`, que es escalar pero sigue en asm.
- El `ADD` con broadcast no llega a ESP-NN (S7).

## Resultados por modelo

Datos completos: `results/runtime/kernels-esp-nn/rutas-por-capa.csv` y `results/runtime/kernels-esp-nn/resumen-rutas.csv`.

Las columnas `accx`, `mult8`, «dw KxK s8» y «dw s16» dan la fracción de los MAC de CONV_2D y DEPTHWISE_CONV_2D que ejecuta cada hoja, sea cual sea la ruta (1×1, im2col o paneles):

- **«otras asm/mixtas»** incluye la parte SIMD de `esp_nn_conv_s8_1x1` y los kernels depthwise s16 3×3, con relleno de canales y mult8, además del kernel general;
- **«C/ANSI»** suma `dw_s8_opt`, la referencia y la parte escalar de `esp_nn_conv_s8_1x1`.

Escenario base: un núcleo, caché de 64 KB.

| Modelo | MAC (conv+dw) | Ruta dominante por MAC | accx | mult8 | dw KxK s8 | dw s16 (KxK > 31 taps) | otras asm/mixtas | C/ANSI |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| mcunet-in0 | 6 364 224 | 1x1_batched → mult8 (32,5 %) | 19,8 % | 62,9 % | 14,3 % | 3,0 % | 0,0 % | 0,0 % |
| mcunet-in1 | 12 790 096 | 1x1_batched → mult8 (26,8 %) | 29,0 % | 54,3 % | 11,0 % | 5,7 % | 0,0 % | 0,0 % |
| mcunet-in2 | 67 287 200 | 1x1_batched → mult8 (31,1 %) | 25,2 % | 43,3 % | 15,5 % | 16,1 % | 0,0 % | 0,0 % |
| mcunet-in3 | 81 785 520 | 1x1_batched → accx (28,1 %) | 37,8 % | 30,9 % | 13,7 % | 17,6 % | 0,0 % | 0,0 % |
| mcunet-in4 | 125 874 400 | 1x1_batched → mult8 (21,8 %) | 35,1 % | 46,7 % | 8,6 % | 9,7 % | 0,0 % | 0,0 % |
| mcunet-vww0-oficial | 5 958 400 | 1x1_batched → accx (32,4 %) | 37,0 % | 44,4 % | 15,0 % | 3,6 % | 0,0 % | 0,0 % |
| mcunet-vww1-oficial | 11 578 816 | 1x1_batched → mult8 (30,0 %) | 33,3 % | 47,4 % | 12,1 % | 7,2 % | 0,0 % | 0,0 % |
| mcunet-vww2-oficial | 55 771 280 | 1x1_batched → accx (33,2 %) | 38,2 % | 37,3 % | 16,4 % | 8,1 % | 0,0 % | 0,0 % |
| mbv2-w035-r144 | 23 499 152 | 1x1_batched → mult8 (32,9 %) | 31,0 % | 53,6 % | 15,3 % | 0,0 % | 0,0 % | 0,0 % |
| proxyless-w03-r176 | 38 282 216 | 1x1_batched → accx (41,2 %) | 48,1 % | 24,4 % | 16,8 % | 10,7 % | 0,0 % | 0,0 % |
| micronets-vww2-oficial | 3 143 416 | 1x1_batched → mult8 (44,3 %) | 9,2 % | 44,3 % | 8,7 % | 0,0 % | 32,4 % | 5,5 % |
| micronets-vww3-oficial | 22 565 040 | 1x1_fallback → `esp_nn_conv_s8_1x1` (53,1 %) | 35,7 % | 0,0 % | 1,7 % | 0,0 % | 58,1 % | 4,6 % |
| micronets-vww4-oficial | 18 828 800 | 1x1_fallback → `esp_nn_conv_s8_1x1` (54,3 %) | 30,7 % | 3,9 % | 3,8 % | 0,0 % | 57,0 % | 4,6 % |
| nanou-botanicgarden | 2 399 200 | dw_s16_3x3 (22,5 %) | 17,1 % | 14,4 % | 13,2 % | 0,0 % | 38,7 % | 16,6 % |
| nanou-tinyagri | 2 399 200 | dw_s16_3x3 (22,5 %) | 17,1 % | 14,4 % | 13,2 % | 0,0 % | 38,7 % | 16,6 % |
| person-detect-tflm | 7 157 888 | 1x1_batched → accx (70,0 %) | 70,0 % | 16,5 % | 8,8 % | 0,0 % | 4,6 % | 0,0 % |
| mobilenetv2-wv | 35 921 312 | 1x1_batched → mult8 (34,4 %) | 48,1 % | 34,4 % | 15,0 % | 0,0 % | 2,5 % | 0,0 % |
| tinyengine-mcunetv2-large | 216 431 264 | 1x1_batched → accx (33,9 %) | 68,5 % | 19,4 % | 10,5 % | 1,6 % | 0,0 % | 0,0 % |

En el conjunto de los 18 modelos (738 037 424 MAC), las rutas principales se reparten así:

| Ruta → hoja | Fracción de MAC |
|---|---:|
| `1x1_batched` → `accx` | 29,4 % |
| `1x1_batched` → `mult8` | 21,1 % |
| `1x1_oc_panel` → `accx` | 14,6 % |
| `dw_kxk` | 11,8 % |
| `1x1_oc_panel` → `mult8` | 7,9 % |
| `dw_s16` (filtros 7×7) | 7,0 % |
| `1x1_fallback` | 3,2 % |
| `im2col_s3` → `mult8` | 2,6 % |

**Observaciones** (lectura de código y datos del modelo):

- **Rutas 3×3 sin uso.** Ningún modelo usa las rutas 3×3 de convolución (`small_map`, `staged`, por píxel). Todas sus CONV_2D 3×3 son primeras capas con 1 o 3 canales de entrada y van a `im2col_s3` o al kernel general.
- **Filtros 7×7 fuera de KxK.** Los depthwise 7×7 de MCUNet y Proxyless tienen 49 taps, por encima de `ESP_NN_DW_S8_KXK_MAX_TAPS = 31` (`dispatch.h:410`). Por eso no usan el kernel s8 KxK y van a la ruta s16 (`:977-1052`): son el 7,0 % de los MAC globales y hasta el 17,6 % en mcunet-in3.
- **Causas de `mult8` en lugar de `accx`.** Se reparten los MAC de `mult8` según el primer motivo de rechazo de cada capa:
    - en las familias MCUNet, mbv2 y proxyless:
        - `in_ch % 16 != 0` (por ejemplo, 24, 40, 56, 72 o 120 canales): 10-24 % de los MAC;
        - fragmentos de menos de 32 posiciones con `in_ch > 96`, en mapas de 2×2 a 5×5: hasta el 22 %;
        - canales con `out_shift` fuera de `[-21, -1]`: hasta el 22 %;
    - en mobilenetv2-wv y MicroNets domina `in_ch % 16 != 0`.
- **Canales con escala anulada.** Hay 2150 canales en 126 capas de MCUNet y mbv2 cuya escala efectiva cumple |d| < 2⁻³² (columna `canales_escala_anulada`). En ellos, `QuantizeMultiplier` fija el multiplicador y `shift` a 0 (`quantization_util.cc:92-95`). Basta un canal así en el panel para que `accx` lo rechace entero (`accx:627`, `:630`). La versión inicial de este análisis contaba 2224 canales en 137 capas porque usaba `d < 2⁻³²` sin valor absoluto e incluía los 74 canales de **escala negativa** de mcunet-in3, que reciben un multiplicador negativo, no nulo. La verificación de 1chan (5 de diciembre de 2026; ver [Kernels de ESP-NN, «Verificación independiente»](kernels-esp-nn.md#verificacion-independiente-1chan)) muestra que esos canales **no son necesariamente muertos**: solo 33 tienen todos los pesos a cero y 747 tienen el sesgo saturado. Pero para cualquier entrada |x|·d ≤ 9,1·10⁻³ < 0,5, así que su salida es exactamente el punto cero y anular el multiplicador no pierde información. El efecto es solo de despacho (rendimiento), no numérico.
- **Scratch reservado y no usado (PR #59).** En 62 capas 1×1 este despacho elige `1x1_fallback`, que lee la entrada en su sitio, pero el getter de scratch reserva `max(existing, batched, panel)` (`esp_nn_conv_dispatch_esp32s3.h:364-372`): el tamaño de la ruta por lotes aunque no se ejecute. Suman 256 424 B, con un máximo de 14 752 B por capa. Ninguna fija el pico de la arena en los 18 modelos ([Arena de TFLM con los scratch de ESP-NN](arena-tflm-esp-nn.md), §5.1).

## Capas en caminos genéricos y por qué

| Modelo | MAC en C/ANSI | Capas y dimensión que lo provoca |
|---|---:|---|
| nanou-botanicgarden, nanou-tinyagri | 16,6 % | depthwise 3×3 con `ch = 3`, que cae en `esp_nn_depthwise_conv_s8_opt` porque `ch_mult == 1` y `ch <= 3` (`:1159`): 5,4 %. CONV 1×1 con `in_ch = 3` o `4` (< 8): `esp_nn_conv_s8_1x1` sin grupos SIMD, todo en C escalar (`esp_nn_conv_s8_1x1_esp32s3.c:242`): 11,2 % |
| micronets-vww2-oficial | 5,5 % | 1×1 con `in_ch` 4, 12, 28 y 76 (no múltiplos de 8): la parte escalar es `(in_ch % 8)/in_ch`. Con `in_ch = 4`, 100 % |
| micronets-vww3-oficial | 4,6 % | 1×1 con `in_ch` 3, 6, 9, 14, 28, 51, 57, 76, 115, 172, 230 y 307; depthwise 3×3 con `ch = 3` (`dw_s8_opt`) |
| micronets-vww4-oficial | 4,6 % | 1×1 con `in_ch` 4, 12, 14, 28, 44, 52, 68, 172 y 268 |
| tinyengine-mcunetv2-large | 0,02 % | 1×1 sobre 1×1 píxel con `in_ch` 10 y 36 (squeeze-excitation): una sola posición, en C escalar. Además, 13 `ADD` con broadcast contra un escalar `[1]`: van a la referencia de TFLM (S7) |
| Resto (11 modelos) | 0,0 % | — |

Otras rutas no cuentan como MAC genéricos, pero hacen trabajo auxiliar en C:

- `dw_s16_chpad`, en MicroNets y Nano-U con `ch` 4, 9, 14, 28, 76, 115, 172, 230, 268 y 307, convierte y rellena canales con bucles C (`:1067-1126`). Los MAC los hace el asm.
- La recuantización de la ruta 3×3 por píxel también es C, pero esa ruta no aparece en estos modelos.

## Sensibilidad a los supuestos

- **Doble núcleo (S6).** No cambia la ruta de ninguna capa. Solo altera el reparto `accx`/`mult8` en 15 capas 1×1 de MCUNet y de tinyengine-mcunetv2-large:
    - el reparto de canales cambia los paneles;
    - con ello cambia qué canales con `shift` inválido caen en cada panel y la longitud de los fragmentos.
- **Caché de 32 KB (S5).** Altera ese mismo reparto en 9 capas, porque el tamaño del panel es la mitad de la caché (`esp_nn_conv_1x1_panel_esp32s3.h:25,58`). La condición `small_map` depende de la caché, pero ninguna capa la usa.
- **Alineación (S2).** Si un tensor no estuviera alineado a 16 B:
    - `accx` y el kernel KxK zero-copy rechazarían;
    - algunas rutas depthwise irían a ANSI (`:808`, `:967`, `:1130`, `:1149`);
    - el `ADD` iría a su bucle escalar.

    El script lo modela con `Escenario.alin_entrada`, pero no se ha calculado como variante.

## Limitaciones

- Es lectura de código fuente: no hay ejecución, perfiles ni ciclos. Que una ruta sea asm no implica que sea más rápida: los MAC no tienen el mismo coste en `accx`, `mult8` y s16. Esa comparación exige medir en el ESP32-S3.
- El glue de TFLM para ESP-NN (S7) se ha verificado leyendo su código, sin compilarlo ni ejecutarlo. Las versiones de ESP-NN y de `esp-tflite-micro` que use un proyecto concreto pueden ser otras.
- No se modelan las ramas internas de los kernels asm, como la recuantización rápida o la general en `mult8` y KxK. Tampoco el uso de `preferred_scratch_buffer`, porque no cambia la hoja.
- El troceado en paneles depende de dónde residen los pesos (S4). Con pesos en RAM interna, `oc_panel_ex` usa un solo panel si cabe (`:351`), y el reparto `accx`/`mult8` de las capas afectadas puede cambiar.
- Los MAC nominales de la ruta `3x3_staged` y de `im2col` no incluyen el relleno a 16 de la ventana. Ninguna capa usa `3x3_staged`; en `im2col`, la ventana de 27 pasa a 32.
- No es una selección de arquitectura ni de runtime: es una caracterización de la cobertura de kernels.

## Reproducción

```powershell
D:\investigacion\NEUROYAMS-LAB\.tflite-venv\Scripts\python.exe -I scripts/vision/despacho_esp_nn.py
# escribe results/runtime/kernels-esp-nn/rutas-por-capa.csv y results/runtime/kernels-esp-nn/resumen-rutas.csv
```

- Rutas de los modelos: `results/modelos/inventario-modelos/manifiesto.csv`, columna `ruta`, relativa a `D:\investigacion\NEUROYAMS-LAB`. `person-detect-tflm` se lee de `RUST-IN-VISUAL-AI-FOR-MICROCONTROLLER\.vision-data\person_detect.tflite`.
- Fuentes leídas: ESP-NN `9f16d67`; TFLM upstream `c30ea54c` (solo `QuantizeMultiplier`, padding, escala efectiva y alineación de la arena).
- Para otro escenario, se usa `Escenario(dcache=..., doble_nucleo=..., alin_entrada=...)` con las funciones `despacho_conv`, `despacho_dw` y `despacho_add`.
