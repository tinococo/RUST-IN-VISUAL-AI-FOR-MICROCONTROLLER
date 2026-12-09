# Rutas depthwise lentas de ESP-NN en ESP32-S3: mecanismo y modelo ciego de ciclos

**Fecha:** 2026-12-07.
**Fase:** I (ingeniería inversa; no se optimiza ni se modifica ningún motor).
**Tipo de evidencia:**

- lectura del código fuente de ESP-NN `9f16d67` y del glue de TFLM `131773e6`;
- desensamblado (`xtensa-esp32s3-elf-objdump -dr`) de la biblioteca que se midió;
- parámetros de las capas leídos de los flatbuffers TFLite.

No hay mediciones nuevas. El modelo se construyó **a ciegas**: no se abrió ningún archivo con ciclos medidos (ver «Regla ciega»). Se registró en `157d733` y después se contrastó con los ciclos medidos en la placa en el PR #79 (`56868ce`): 64 de 77 capas caen dentro del intervalo predicho.

La sección «Operadores no convolucionales: mecanismo y modelo ciego» extiende el mismo método a 106 operadores FULLY_CONNECTED, ADD, PAD, MAX_POOL_2D y SOFTMAX. Se registró en `02bdb28` y después se contrastó con la misma medición. Caen dentro del intervalo 27 de 36 operadores con la arena interna y 29 de 70 en PSRAM, donde el término de memoria resultó ser solo una cota superior.

## Objetivo

Explicar por qué cuestan lo que cuestan cuatro rutas de `DEPTHWISE_CONV_2D` en ESP32-S3 y predecir su coste por capa con un intervalo, antes de contrastarlo con la placa:

| Ruta | Función que hace los MAC | Tipo |
|---|---|---|
| `dw_s8_opt` | `esp_nn_depthwise_conv_s8_opt` → `esp_nn_depthwise_conv_s8_ch_mult_1` | C genérico |
| `dw_s16_chpad` | conversión y relleno en C + `esp_nn_depthwise_conv_s16_mult1_esp32s3` | C + asm s16 |
| `dw_s16_3x3` | `esp_nn_depthwise_conv_s16_mult1_3x3_esp32s3` | referencia SIMD s16 |
| `dw_kxk` | `esp_nn_dw_s8_kxk_esp32s3` → `kxk_row` | referencia SIMD s8 |

`1x1_fallback` queda fuera: lo trata el PR #77.

## Entradas y condiciones

- **Capas:** 77 `DEPTHWISE_CONV_2D` de 7 modelos (`tmp-rutas/rutas-dw/capas-sin-ciclos.csv`). Las 77 tienen `ch_mult = 1`. La ruta de cada capa coincide con la que devuelve `despacho_dw` de `scripts/vision/despacho_esp_nn.py`; el script lo comprueba.
- **Biblioteca:** `tmp-mcu/fase1-3chan/b-nanou/esp-idf/esp-nn/libesp-nn.a` (sha256 `2cf02673…a14c5`). Se extrajeron los 60 `.obj` de esta biblioteca y de la de `b-int`, la de los modelos wv-\*, y su `objdump -dr` es idéntico en los 60. Los dos `.a` difieren en el hash, pero no en el código.
- **Compilación:** `-O2 -mlongcalls -fno-unroll-loops` (`compile_commands.json`), `CONFIG_COMPILER_OPTIMIZATION_PERF=y`. `CONFIG_NN_SKIP_NUDGE` no está definido, así que la recuantización de C es la exacta (`common_functions.h:326-330`).
- **Ejecución (dada por el encargo y comprobada en `sdkconfig`):**
    - 240 MHz;
    - DCache de 64 KB (8 vías, línea de 32 B) e ICache de 32 KB;
    - FreeRTOS a 100 Hz.
- **Un solo núcleo:** el firmware no arranca el worker de doble núcleo, así que `esp_nn_dual_core_begin` devuelve `false` (`esp_nn_multicore.c:202-206`). Esto se comprobó buscando la llamada en `main.cc`.
- **Memoria:**
    - arena en la SRAM interna;
    - pesos y bias en flash, leídos a través de la caché;
    - excepción: mobilenetv2-wv se compiló en `b-psram` con `NY_ARENA_PSRAM=1`, así que su arena está en PSRAM.
- **Qué se mide:** el firmware toma los ciclos por operador con `BeginEvent`/`EndEvent` de `MicroProfilerInterface` (`main.cc:195-211`). Por tanto, el coste de la capa incluye el glue de TFLM.

## Por qué se eligen estas rutas

El árbol completo está en [Despacho de ESP-NN](despacho-esp-nn.md); aquí solo se recuerda la condición que lleva a cada ruta. Todas las citas son de `esp_nn_depthwise_conv_s8_esp32s3.c`.

- **`dw_s8_opt` con C ≤ 3:**
    - las ramas SIMD exigen `channels % 8 == 0` (`:801`) o `channels > 3` (`:1054`, la de relleno);
    - con `ch_mult = 1`, ni `ch_mult % 8` ni `ch_mult % 4` se cumplen (`:1128`, `:1148`);
    - la última rama es el C genérico (`:1159-1161`).

    El relleno a 8 no se aplica con C ≤ 3. El código no lo justifica, pero con C = 3 se pagarían 8 lanes por 3 canales útiles (inferencia). Con `ch_mult ≠ 1` que no sea múltiplo de 4 se llega a la misma rama. Ninguna de las 77 capas tiene ese caso.
- **`dw_s16_chpad` con C % 8 ≠ 0 y C > 3:**
    - `kxk` exige `ch % 8 == 0 && ch >= 16` (`esp_nn_conv_dispatch_esp32s3.h:414-430`);
    - el resto de las ramas de `ch_mult = 1` exige `channels % 8 == 0` (`:801`);
    - la ruta 7 (`:1054-1127`) rellena los canales hasta 8 para poder usar el kernel s16 de 8 lanes.

## Mecanismo de cada ruta

Las direcciones son offsets dentro de la función, en el `.obj` de la biblioteca medida. **N** es el número de instrucciones del bloque. Los recuentos los reproduce `scripts/vision/modelo_ciclos_dw.py contar`.

### `dw_s8_opt`: todo escalar, una recuantización por salida

`esp_nn_depthwise_conv_s8_opt` llama a `esp_nn_depthwise_conv_s8_ch_mult_1` (`esp_nn_depthwise_conv_opt.c:160-175`), que en el objeto es `esp_nn_depthwise_conv_s8_ch_mult_1$isra$0`.

- **Bucles (`opt.c:60-157`):** el orden es `out_y`, `out_x`, canal y luego `fy`, `fx`.
    - Con C < 4, el bucle de 4 canales (`:75`) no itera: `beqz` en 0x126 salta a 0x530.
    - Cada canal pasa por el bucle escalar (`:132-155`).
    - Los bordes se recortan con `filter_*_start/end` (`:69-72`): los taps de padding no se ejecutan.
- **Por MAC (0x59c-0x5b1, cuerpo de un `loop` sin coste por iteración):** 9 instrucciones.
    - `l8ui` de la entrada (arena, SRAM) y del filtro (flash a través de la caché);
    - 2 `sext`;
    - `add` del offset;
    - `mull`;
    - 3 `add`: el acumulador y dos punteros.

    No hay ningún acceso alineado ni SIMD. GCC deja las cargas a distancia ≥ 2 de su uso, y el `mull` a distancia 2 de la suma.
- **Por fila del filtro:** 12 instrucciones (0x58d-0x597, `loop` en 0x599 y 0x5b3-0x5bf). Con 3 taps por fila suponen el 31 % de las del núcleo.
- **Por salida, es decir, por píxel y canal:**
    - 12 instrucciones de control (0x6a8-0x6b2 y 0x57c-0x58a);
    - **83 de recuantización** en línea (0x5c2-0x694): bias, `esp_nn_multiply_by_quantized_mult` con producto de 64 bits (`mull` + `mulsh`), redondeo con nudge, división por potencia de 2, offset, clamp y `s8i` (`opt.c:146-154`, `common_functions.h:91-145`).
- **Por píxel:** 61 instrucciones. **Por fila de salida:** 15.
- **Resultado, en un píxel interior con C = 3:**
    - 61 + 3·(12 + 83) + 3·(3·12 + 9·9) ≈ **697 instrucciones para 27 MAC**, unas 26 por MAC;
    - el núcleo (MAC más filas) es el 50 %, la recuantización el 36 % y el control el resto.

### `dw_s16_chpad`: relleno de canales en C escalar, s16 en asm y requant por grupos de 8

La ruta 7 (`esp_nn_depthwise_conv_s8_esp32s3.c:1054-1127`) tiene seis pasos. Cp = ⌈C/8⌉·8 y K es el número de taps del filtro.

1. **Parámetros:** 3 `memset` de Cp·4 B y 3 `memcpy` de C·4 B (bias, shift y mult; `:1074-1086`).
2. **Filtro a s16 rellenado:**
    - `memset` de K·Cp·2 B (`:1089`);
    - bucle C escalar en orden c, fy, fx (`:1090-1098`; 5 instrucciones por elemento en 0x12bc-0x12c7).
3. **Entrada a s16 rellenada y con offset:**
    - `memset` de **H·W·Cp·2 B** (`:1101`);
    - triple bucle C escalar (`:1102-1110`; 6 instrucciones por elemento en 0x1340-0x134d, más 9 por píxel y 13 por fila).
    - No usa el conversor SIMD `esp_nn_aligned_s8_to_s16_with_offset_esp32s3` porque el destino tiene paso Cp ≠ C. Convierte **toda** la entrada, aunque el stride sea 2.
4. **Kernel asm `esp_nn_depthwise_conv_s16_mult1_esp32s3`** (`:1113-1116`), con G = Cp/8 grupos. Por píxel y grupo:
    - **MAC (0x231-0x237, `loopgtz` por fila):** `ee.vld.128.xp` ×2 + `ee.vmulas.s16.qacc`, es decir, 3 instrucciones por tap y 8 lanes s16. La segunda carga alimenta directamente al `vmulas` (riesgo carga-uso).
    - **Control por fila del filtro:** 27 instrucciones, con dos `mull` para las direcciones (0x208-0x22e y 0x23a-0x254). En 3×3, el control (81) supera a los MAC (27).
    - **Recuantización:** 90 instrucciones + **2 llamadas** a `esp_nn_multiply_by_quantized_mult_ver1_esp32s3`, de 102 instrucciones cada una y 4 lanes por llamada, con 8 `mull`/`mulsh` escalares y `ee.movi.32.q`.
        - Las 90 instrucciones incluyen el volcado de QACC a la pila y su desentrelazado byte a byte (33, en 0xda-0x138), el bias (13), y offset, clamp, `vunzip` y `ee.vst.l.64` (30).
        - En total son **≈ 294 instrucciones por grupo de 8 salidas**, aunque solo C de los 8 lanes sean reales.
5. **Copia de la salida (`:1119-1127`):** byte a byte en C, con 4 instrucciones por elemento (`l8ui`/`s8i`, 0x1450-0x1458) más 8 por píxel.
6. **Resultado, por píxel interior 3×3 con C = 4 (Cp = 8, 36 MAC reales):**
    - **kernel ≈ 441 instrucciones**, de las que 294 son de recuantización y 108 de MAC y filas;
    - conversión de entrada ≈ 33, copia ≈ 24 y `memset` ≈ 16 B;
    - en total ≈ 500 instrucciones, unas 14 por MAC real.

### `dw_s16_3x3` (referencia): s16 vectorizado con la misma recuantización

Es la rama de C = 8 y 3×3 (`:966-976`).

- **Conversiones:** `esp_nn_s8_to_s16_esp32s3` para el filtro y `esp_nn_aligned_s8_to_s16_with_offset_esp32s3` para toda la entrada. Son SIMD: 10 instrucciones por 32 B de entrada (`esp_nn_common_functions_esp32s3.S:49-60`).
- **Kernel, por píxel y grupo de 8:**
    - 23 instrucciones de preparación;
    - 20 por fila del filtro (cuerpo de `loopgtz` 0x146-0x176, con los 3 taps desenrollados);
    - la **misma recuantización**: 87 + 2×102.
- **Resultado:** ≈ 400 instrucciones por píxel y 72 MAC. **La recuantización es el 73 %.**

### `dw_kxk` (referencia): s8 de 16 lanes y requant por pares de píxeles

`esp_nn_dw_s8_kxk_esp32s3` (`esp_nn_depthwise_conv_s8_kxk_esp32s3.c:992-1098`) hace la preparación una vez por capa:

- suma el filtro por canal y pliega el offset de entrada en el bias (`:1035-1044`);
- construye los bloques de recuantización (`:960-980`, `kxk_req_lanes` en `:695-742`).

Después recorre las filas de salida con un anillo de K filas rellenadas (`kxk_rows`, `:763-876`) o, sin padding y con cs = C, leyendo la entrada en su sitio (`kxk_rows_in_place`, `:878-958`). Cada fila y cada tanda de grupos de 16 canales es una llamada a `kxk_row`, un único `asm` de 2 297 bytes.

- **MAC por píxel y grupo de 16 lanes:**
    - 3×3: **29 instrucciones, 9 `ee.vmulas.s8.qacc[.ld.xp]`** (0x120-0x176);
    - 5×5: **65 instrucciones, 25 `vmulas`** (0x24-0xf2).

    Las cargas van fusionadas con el MAC y tres registros rotan para no encadenar carga y uso (comentario en `:349-353`).
- **Recuantización rápida por pares de píxeles:** el primer píxel vuelca QACC, el segundo también y la pareja se recuantiza desde los dos volcados.
    - Se usa el truco 2x (`:188-213`, `:271-295`) en el que el producto alto más el bit 31 bajo sustituye al nudge de 64 bits.
    - Cuesta **485 instrucciones por par y 16 lanes**: 2 mitades × 233 (`KXK_DGROUP_2PX`, 0x47d-0x71f, con 32 `mull`/`mulsh` cada una) + volcado y cierre (19). Son unas 15 instrucciones por salida.
    - El almacén cuesta 49 instrucciones por par y el control 26.
- **Resultado:** 3×3 ≈ 309 instrucciones por píxel y 144 MAC (≈ 2,1 por MAC; recuantización ≈ 78 %); 5×5 ≈ 344 por 400 MAC (≈ 0,86 por MAC).
- **Ninguna capa de las 77 activa la recuantización general:** todos los `shift` son ≤ 0 y el bias plegado está en ±2²⁹, según `kxk_req_lanes`, calculado sobre el flatbuffer.

### Coste de la recuantización por salida, comparado

| Ruta | Instrucciones de recuantización por salida (C real) | Instrucciones de MAC por MAC |
|---|---|---|
| `dw_s8_opt` | 83 (+12 de control de canal) | 9 (+4 de fila) |
| `dw_s16_chpad`, C = 4 | 294/4 ≈ 74 | 3/8 por lane, pero la mitad de los lanes son relleno; más 27 por fila |
| `dw_s16_3x3`, C = 8 | 291/8 ≈ 36 | 3/8 + 20 por fila |
| `dw_kxk` | ≈ 15 (485 por 32 salidas) | 29/144 (3×3) |

## Modelo de ciclos

### Forma

Para cada capa se calcula `ciclos = Σ_componentes Σ_bloques (veces que se ejecuta el bloque) × (N + penalizaciones)`.

- **Veces que se ejecuta cada bloque:** salen de la forma, el stride, el padding y los taps válidos de cada posición. Se recortan como en los kernels, salvo en `kxk`, que rellena.
- **Componentes:** `conversion`, `relleno`, `nucleo`, `recuantizacion`, `copia`, `memoria` y `otros`.
    - `otros` incluye los bucles de píxel y fila, las preparaciones y el glue.
    - `memoria` es el coste de los fallos de caché: los de flash, siempre, y los de PSRAM en mobilenetv2-wv.
- **Penalizaciones:** se cuentan por riesgos de cauce en el desensamblado: saltos tomados, carga-uso adyacente, `mull`-uso a distancia 1 o 2, carga PIE-uso y llamadas con ventana. El mínimo y el máximo usan los extremos de cada supuesto.

### Supuestos

Todos son supuestos salvo donde se indica. Su origen está en `results/fases/fase1/fase1-rutas-dw/constantes-modelo.json`.

| Supuesto | Mín. | Máx. | Base |
|---|---|---|---|
| CPI base | 1 | 1 | LX7 de emisión simple en orden; cota física inferior |
| Salto tomado | +1 | +2 | Sin predicción; `LOOP`/`LOOPGTZ` no pagan por iteración (ISA Xtensa) |
| Carga-uso adyacente | +0 | +1 | Latencia de carga de 2 ciclos; GCC planifica a distancia ≥ 2 (desensamblado) |
| `mull`-uso, distancia 1 / 2 | +1 / +0 | +2 / +1 | Latencia de MUL32 de 2-3 ciclos |
| `ee.vld`→`ee.vmulas` adyacente | +0 | +1 | Comentarios de planificación del asm de ESP-NN (`[0*II+4]` → `[0*II+6]`); no se encontró tabla de latencias PIE publicada |
| Llamada con ventana | +2 | +6 | `callx8` + `entry` + `retw.n`, sin desbordamiento en régimen |
| `memset`/`memcpy` de libc | 0,25 c/B + 20 | 0,5 c/B + 60 | SRAM interna |
| Glue de TFLM y perfilador | 500 | 2500 | No contado: `depthwise_conv.cc:306-375`, `:55-145`, más el despacho y el perfilador |
| Fallo de línea de flash (pesos y bias) | 0 | 250 por línea de 32 B | Mínimo: invocación caliente. Máximo: todas las líneas fallan (QIO 80 MHz ≈ 84 ciclos SPI) |
| PSRAM (solo mobilenetv2-wv) | tráfico obligatorio / 0,667 B/c | 2× tráfico / 0,333 B/c | Octal 80 MHz DDR; caché bloqueante |

El máximo **no** cubre estas paradas no modeladas:

- conflictos del buffer de escritura o de los bancos de SRAM;
- fallos de ICache;
- desbordamiento de ventana de registros;
- alineación de `input`/`output` distinta de 16 B. En ese caso, `dw_s16_3x3` saltaría a la referencia ANSI (`:967-969`) y `kxk` cambiaría de modo de almacén.

### Resultado del modelo (ciclos por MAC, ponderados por MAC)

Salida completa en `results/fases/fase1/fase1-rutas-dw/modelo-ciclos-ciego.csv`: por capa, con los componentes, el intervalo y el componente dominante. El resumen está en `modelo-ciclos-ciego-resumen.csv`.

| Modelo | Ruta | Capas | MAC | Ciclos/MAC predichos [mín, máx] |
|---|---|---|---|---|
| nanou-tinyagri | `dw_s8_opt` | 1 | 129 600 | [26,5; 29,1] |
| wv-apighetti | `dw_s8_opt` | 1 | 15 552 | [26,7; 29,6] |
| wv-mohammad-hallaq | `dw_s8_opt` | 1 | 10 800 | [26,4; 29,2] |
| wv-ymac | `dw_s8_opt` | 1 | 67 500 | [26,4; 29,1] |
| nanou-tinyagri | `dw_s16_chpad` | 3 | 388 800 | [14,3; 15,4] |
| wv-apighetti | `dw_s16_chpad` | 1 | 41 600 | [4,2; 4,9] |
| wv-benx13 | `dw_s16_chpad` | 2 | 108 864 | [10,1; 11,0] |
| wv-mohammad-hallaq | `dw_s16_chpad` | 15 | 67 653 | [9,9; 11,6] |
| nanou-tinyagri | `dw_s16_3x3` | 4 | 540 000 | [5,7; 6,1] |
| wv-ymac | `dw_s16_3x3` | 1 | 45 000 | [5,7; 6,1] |
| mobilenetv2-wv (PSRAM) | `dw_s16_3x3` | 1 | 903 168 | [6,7; 10,1] |
| nanou-tinyagri | `dw_kxk` | 6 | 316 800 | [2,2; 2,4] |
| wv-anas-benalla (5×5) | `dw_kxk` | 13 | 1 552 200 | [1,0; 1,2] |
| wv-benx13 | `dw_kxk` | 6 | 176 256 | [1,8; 2,5] |
| wv-mohammad-hallaq | `dw_kxk` | 1 | 460 800 | [2,2; 2,3] |
| wv-ymac | `dw_kxk` | 4 | 31 464 | [2,6; 3,7] |
| mobilenetv2-wv (PSRAM) | `dw_kxk` | 16 | 5 376 672 | [2,7; 4,4] |

**Componente dominante predicho:**

- **`dw_s8_opt`:** el núcleo escalar (≈ 49 %), con la recuantización en segundo lugar (≈ 35 %).
- **`dw_s16_chpad`:** la recuantización (35-57 %).
    - Con C = 4, las conversiones y la copia en C suman ≈ 20 %.
    - Con stride 2 y C = 36 (wv-benx13, paso 9), la conversión de toda la entrada pesa casi como la recuantización.
    - El caso de C = 26 en 5×5 (wv-apighetti) baja a ≈ 4,5 c/MAC porque los 25 taps amortizan la recuantización.
- **`dw_s16_3x3`:** la recuantización (≈ 71 %).
- **`dw_kxk`:** la recuantización (≈ 50-76 %).
    - En mobilenetv2-wv con arena en PSRAM, el tráfico de memoria puede dominar.
    - En capas de 1×1 o 3×3 píxeles dominan las constantes por llamada.

## Contraste con la placa

**Orden de los commits:** el modelo se registró en `157d733` antes de abrir los ciclos medidos. El contraste se hizo después, sin cambiar ninguna constante.

**Medición:** perfil por operador del ESP32-S3, mediana en caliente, de `ciclos-por-capa.csv` en `56868ce` (PR #79, `results/fases/fase1/fase1-3chan-placa/`, configuraciones `interna`, `psram` y `nanou`). La unión es por `(modelo, paso)` y se comprueba que la ruta coincide en las 77 capas.

Resultados en `results/fases/fase1/fase1-rutas-dw/contraste-placa.csv` (por capa) y `contraste-placa-resumen.csv` (por ruta y modelo). Script: `scripts/vision/contrastar_modelo_dw.py`; la orden exacta está en su docstring.

| Ruta | Modelo | Capas dentro del intervalo | Ciclos/MAC predichos [mín; máx] | Medido (placa) |
|---|---|---|---|---|
| `dw_s8_opt` | nanou-tinyagri | 1/1 | [26,46; 29,12] | **28,53** |
| `dw_s8_opt` | wv-apighetti | 1/1 | [26,73; 29,56] | **29,10** |
| `dw_s8_opt` | wv-mohammad-hallaq | 1/1 | [26,38; 29,24] | **29,04** |
| `dw_s8_opt` | wv-ymac | 1/1 | [26,39; 29,06] | **28,52** |
| `dw_s16_chpad` | nanou-tinyagri | 3/3 | [14,26; 15,39] | **15,05** |
| `dw_s16_chpad` | wv-apighetti | 1/1 | [4,25; 4,86] | **4,81** |
| `dw_s16_chpad` | wv-benx13 | 2/2 | [10,12; 11,02] | **10,71** |
| `dw_s16_chpad` | wv-mohammad-hallaq | 13/15 | [9,94; 11,62] | **11,43** |
| `dw_s16_3x3` | nanou-tinyagri | 4/4 | [5,73; 6,08] | **5,85** |
| `dw_s16_3x3` | wv-ymac | 1/1 | [5,74; 6,14] | **6,02** |
| `dw_s16_3x3` | mobilenetv2-wv (PSRAM) | 1/1 | [6,73; 10,07] | **8,69** |
| `dw_kxk` | nanou-tinyagri | 4/6 | [2,25; 2,43] | **2,42** |
| `dw_kxk` | wv-anas-benalla | 10/13 | [1,02; 1,21] | **1,15** |
| `dw_kxk` | wv-benx13 | 5/6 | [1,84; 2,52] | **2,20** |
| `dw_kxk` | wv-mohammad-hallaq | 0/1 | [2,21; 2,29] | **2,31** |
| `dw_kxk` | wv-ymac | 3/4 | [2,59; 3,65] | **3,31** |
| `dw_kxk` | mobilenetv2-wv (PSRAM) | 13/16 | [2,73; 4,38] | **3,56** |

**Resultado:** 64 de 77 capas caen dentro del intervalo predicho.

- Las dos rutas lentas que motivan el análisis quedan explicadas:
    - `dw_s8_opt`, 4/4;
    - `dw_s16_chpad`, 19/21.
- Por ruta y modelo, 16 de los 17 agregados caen dentro. La excepción es la única capa `dw_kxk` de wv-mohammad-hallaq, un 1,0 % por encima del máximo.
- **Las 13 capas fuera del intervalo** se salen como mucho un 4,3 %:
    - 10 por encima, todas de `dw_kxk` salvo 2 de `dw_s16_chpad` (wv-mohammad-hallaq, pasos 9 y 24, +0,8 % y +0,6 %);
    - 3 por debajo, en mobilenetv2-wv con PSRAM (−1,8 %, −0,3 % y −0,3 %).
- **Sesgo:** la mediana del error frente al centro del intervalo es +2,7 %, y la medición cae casi siempre en la mitad alta.
    - Es coherente con las paradas que el modelo declara no cubrir: buffer de escritura, ICache y desbordamiento de ventana.
    - Lo que esto permite afirmar es que el modelo no las sobreestima. No prueba cuál de ellas actúa.

**Qué queda contrastado y qué no:**

- **Contrastado:** el **total** de ciclos por capa.
    - Los componentes del modelo explican el coste de cada ruta, y en particular por qué `dw_s8_opt` cuesta unas 28,5 c/MAC y `dw_s16_chpad` de 4,8 a 15 c/MAC, según los taps y los canales.
    - Lo explican sin ajustar ninguna constante a la medición.
- **No contrastado:** el **reparto** entre componentes (núcleo, recuantización, conversión y copia). El perfil por operador mide la capa entera.
    - Para separar los componentes haría falta instrumentar el kernel, lo que modifica ESP-NN y no está autorizado, o variar las formas en un experimento controlado.
    - Por tanto, «la recuantización domina» sigue siendo una inferencia del modelo, compatible con la medición pero no medida.
- **Coincidencia de 4 rutas con 77 capas de 7 modelos:** con constantes de CPI supuestas, la coincidencia sugiere que el modelo de emisión simple con las penalizaciones declaradas es adecuado para estos kernels. Es una conclusión de alcance limitado a estas rutas y a esta biblioteca.

## Operadores no convolucionales: mecanismo y modelo ciego

**Fecha:** 2026-12-07. **Tipo de evidencia:** lectura del código fuente (ESP-NN `9f16d67`, glue de TFLM `131773e6`), desensamblado de las bibliotecas medidas y de la ROM del ESP32-S3, y parámetros leídos de los flatbuffers. **No hay mediciones nuevas**: es una predicción ciega registrada antes del contraste.

### Alcance y rutas

Se modelan 106 operadores con el método de este documento: 2 FULLY_CONNECTED, 4 SOFTMAX, 24 ADD, 56 PAD y 20 MAX_POOL_2D, de 10 modelos. La lista sale de `tmp-rutas/rutas-dw/operadores-sin-ciclos.csv`. Las configuraciones son dos:

- arena interna: colabnas-k2-c3, k4-c5, k8-c5, wv-anas-benalla, wv-apighetti, wv-mohammad-hallaq y wv-samy;
- arena en PSRAM: wv-cezar, mobilenetv2-wv y mbv2-w035-r144.

Todos los tensores son int8.

El glue de TFLM sustituye los kernels add, fully_connected, pad, pooling y softmax por sus versiones `kernels/esp_nn/*.cc` (`esp-tflite-micro/CMakeLists.txt:59-69`; `-DESP_NN` en :122-123). **Ninguno de los 106 operadores cae en la referencia de TFLM.** Los objetos de b-int y b-psram dan el mismo desensamblado: 60 de ESP-NN y 183 de TFLM, comparados con `objdump -dr`.

| Operador | Ruta | Condición que la selecciona | Función final |
|---|---|---|---|
| ADD (sin broadcast) | ESP-NN asm, un núcleo | `esp_nn/add.cc:116-118,136-154`; `esp_nn_esp32s3.h:276`; n ≥ 12, entradas alineadas a 16 B y salida a 8 B (`esp_nn_add_s8_esp32s3.S:101-112`) | `esp_nn_add_elementwise_s8_esp32s3` |
| PAD | glue de TFLM, sin ESP-NN | int8, 4D, relleno solo en H y W (`esp_nn/pad.cc:33-70,113-117`); se usa también con relleno nulo | `PadSpatialFast` → `memset`/`memcpy` de la ROM |
| MAX_POOL_2D, C % 4 == 0 | ESP-NN asm | `esp_nn/pooling.cc:123-145`; `esp_nn_max_pool_s8_esp32s3.c:113-118`; `n4 = 0` si C % 8 == 0 (:127) | `_rows` → `_run`: `.Lk2c16_q` (C = 16, 32), `.Lk2c4` (C = 4, 12), `.Lgen` (C = 8, 24) |
| MAX_POOL_2D, C % 4 != 0 | ESP-NN ANSI | `esp_nn/pooling.cc:134-144` | `esp_nn_max_pool_s8_ansi` (C = 2, 3, 6, 15, 17, 26, 30, 34) |
| SOFTMAX int8 | ESP-NN (C para ESP32-S3) | `esp_nn/softmax.cc:65-84`; scratch reservado en Prepare (:164-171), así que no cae en ANSI (`esp_nn_softmax_s8_esp32s3.c:79-85`) | `esp_nn_softmax_s8_esp32s3` |
| FULLY_CONNECTED, pesos por tensor | ESP-NN, una pasada | `esp_nn/fully_connected.cc:244-292`; filter_offset 0, entrada a 16 B y row_len ≥ 16 (`esp_nn_fully_connected_esp32s3.c:130-134,215-219`); out < 192, sin reparto (`esp_nn_esp32s3.h:411`, `esp_nn_fully_connected_mt.h:33-34`) | `esp_nn_fc_fused_s8_esp32s3`, filas alineadas (op11) o no alineadas (op12) |

Las rutas de ESP-NN dependen de que los tensores estén alineados. Se hereda el supuesto de alineación del modelo depthwise. Si un tensor no estuviera alineado, ADD pasaría a la cola escalar y MAX_POOL a ANSI.

### Mecanismo por elemento

**ADD.**

- El bucle vectorial procesa 8 elementos por iteración en unas 292 instrucciones, es decir, **≈ 36 por elemento**.
- Las cargas, el desplazamiento `<<20` y la suma usan PIE.
- Las **tres recuantizaciones** son escalares: input1, input2 y salida. Cada una hace, por lane, una `SaturatingRoundingDoublingHighMul` de 64 bits con `mull` + `mulsh`, el nudge y un `src`. Son 68 instrucciones por cada 8 elementos y por recuantización (`esp_nn_add_s8_esp32s3.S:142-233, 265-358, 377-470`).
- La división por 2^−shift solo se ejecuta si shift < 0. La entrada de mayor escala tiene shift 0 y la omite.
- La recuantización es ≈ 80 % del cómputo.
- Con n ≥ 8192 el envoltorio llama a `esp_nn_dual_core_begin()` (`esp_nn_add_mt_esp32s3.c:58`). Esa función devuelve false porque no hay worker (`esp_nn_multicore.c:202-206`), así que la suma corre en un solo núcleo.

**PAD.**

- `PadSpatialFast` no calcula nada. Por cada fila hace `memset` izquierdo, `memcpy` de W·C bytes y `memset` derecho; además hace un `memset` arriba y otro abajo. Son 3·H + 2 llamadas a la ROM.
- Bucles de la ROM, contados en `esp32s3_rev0_rom.elf`:
    - `memcpy`: 10 instrucciones cada 16 B con el origen alineado y 14 con el origen desalineado.
    - `memset`: 5 instrucciones cada 16 B.
- Coste de cómputo: ≈ 0,6–0,9 ciclos/B.
- En mbv2-w035-r144 hay 52 PAD, muchos con relleno nulo (copias íntegras). Los 4 de mobilenetv2-wv rellenan solo abajo y a la derecha (`[0,1]` en H y W).

**MAX_POOL_2D 2×2/2 VALID.**

- Con ventanas sin recorte, el front en C hace **una sola** llamada a `_rows`, con rows = Ho (`esp_nn_max_pool_s8_esp32s3.c:139-206`). `_rows` llama a `_run` una vez por fila de salida.
- Coste por píxel de salida, según la ruta:
    - `.Lk2c16_q`: por cada 16 canales, 2 `ee.vld.128`, 2 `ee.vmax.s8.ld.incp`, 2 `vmax`, `vmin` y `ee.vst.128`. Son 8 instrucciones, **≈ 0,5 por canal**.
    - `.Lk2c4`: por cada 4 canales, 4 `ee.vldbc.32` y 4 `vmax`, más `vmin`, `movi.32.a` y `s32i`. Son 12 instrucciones, ≈ 3 por canal.
    - `.Lgen`: recorre la ventana con cargas de 64 bits por cada trozo de 8 y de 16 canales.
    - ANSI: unas 60 instrucciones por salida y canal (`esp_nn_max_pool_ansi.c:36-62`).

**SOFTMAX.**

- `esp_nn_softmax_s8_esp32s3` reconstruye **en cada llamada** una tabla de 256 entradas (`esp_nn_softmax_s8_esp32s3.c:98-109`).
- Cada entrada hace un `SAT_HIGH_MUL`, después `esp_nn_exp_on_negative_values` (12 `SAT_HIGH_MUL`, `softmax_common.h:66-104`) y por último un `DIV_POW2`. Son 284 instrucciones contadas en el camino d ≥ 1.
- Con las escalas de entrada de estos modelos, `diff_min = −CalculateInputRadius(5, 21) = −992`. Por eso las 256 entradas calculan la exponencial.
- La fila (ancho 2) cuesta unos cientos de instrucciones; la tabla es ≈ 98 % del operador.

**FULLY_CONNECTED.**

- Es un kernel de una pasada con `ee.vmulas.s8.accx`. El input_offset 128 se reparte entre dos difusiones, io_hi = 127 e io_lo = 1 (`esp_nn_fc_fused_s8_esp32s3.c:230-240`).
- **op11 (1664 → 165):** filas alineadas, unas 349 instrucciones por fila. Sus pesos ocupan **274 560 B**, más que la DCache de 64 KB. Al recorrerlos de forma secuencial, cada línea se expulsa antes de reutilizarse: ≈ 8600 fallos de línea de flash por invocación, que dominan el operador.
- **op12 (165 → 1):** filas no alineadas, con copia de la cola en la pila (memset + memcpy de la ROM).

### Supuestos nuevos

Los supuestos están en `results/fases/fase1/fase1-rutas-dw/constantes-modelo-otros-ops.json`.

- **Heredados del modelo depthwise** (`constantes-modelo.json`): las penalizaciones de cauce, la llamada con ventana, glue + perfilador [500, 2500] y el fallo de línea de flash [0, 250] para pesos que caben en la DCache.
- **Fallo de flash en flujo**, para pesos mayores que la DCache: [192, 300] ciclos por línea de 32 B.
    - El mínimo es la cota física de la fase de datos en QIO a 80 MHz: 64 ciclos SPI = 0,8 µs = 192 ciclos de CPU.
    - El máximo es una lectura QIO completa de 84 ciclos SPI (= 252 ciclos de CPU), más ≈ 50 de latencia del controlador. Esa latencia es un **supuesto**.
- **ROM:** las instrucciones por byte de `memcpy`/`memset` se contaron. La base por llamada, [15, 45] instrucciones más la llamada con ventana, es un **supuesto**.
- **PSRAM:** igual que en el modelo depthwise. El tráfico obligatorio es la lectura más la escritura:
    - ADD: 3n.
    - PAD: entrada + salida.
    - El mínimo es ese tráfico a 0,667 B/ciclo; el máximo, el doble de tráfico a 0,333 B/ciclo.

    No se descuenta la residencia en la DCache de tensores recién escritos. Si la hubiera, la medida podría quedar **por debajo** del mínimo; el CSV da también `ciclos_min_sin_memoria`.
- **Bloques estimados, no contados:**
    - el front en C de MAX_POOL S3: [150, 300] instrucciones;
    - la fila de SOFTMAX de ancho 2: [250, 450];
    - los envoltorios del FC: [40, 80].

    Los demás bloques, 57 en total, están contados y se comprueban con `verificar`.

### Predicción

Las cifras son ciclos a 240 MHz por operador. Las tablas agregan por modelo; el detalle por operador, con sus componentes, está en `results/fases/fase1/fase1-rutas-dw/modelo-ciclos-ciego-otros-ops.csv`.

| Modelo (arena) | Operador | n | Ciclos predichos (suma) | Componente dominante |
|---|---|---:|---:|---|
| colabnas-k2-c3 (interna) | MAX_POOL_2D | 3 | [128 664, 145 172] | núcleo; op2 (C = 2, ANSI) = [108 281, 119 060] |
| colabnas-k4-c5 (interna) | MAX_POOL_2D | 5 | [34 852, 49 494] | núcleo |
| colabnas-k8-c5 (interna) | MAX_POOL_2D | 5 | [55 468, 77 704] | núcleo; op2 (C = 8, `.Lgen`) = [26 808, 38 092] |
| wv-apighetti (interna) | MAX_POOL_2D | 3 | [317 508, 346 756] | núcleo; op4 (C = 26, ANSI) = [253 671, 274 983] |
| wv-samy (interna) | MAX_POOL_2D | 4 | [84 207, 118 593] | núcleo; op2 (C = 8, `.Lgen`) = [66 498, 91 657] |
| colabnas ×3, wv-anas-benalla (interna) | SOFTMAX [1,2] | 1 c/u | [74 511, 83 632] cada uno | tabla exp (≈ 98 %) |
| wv-apighetti (interna) | FULLY_CONNECTED | 2 | [1 710 900, 2 646 222] | memoria: op11 = [1 710 068, 2 641 692], ≈ 97 % flash |
| wv-mohammad-hallaq (interna) | ADD | 10 | [1 013 423, 1 058 528] | recuantización; ≈ 35–38 ciclos/elemento |
| wv-cezar (PSRAM) | ADD | 3 | [6 381 458, 8 690 770] | recuantización; ≈ 40–54 ciclos/elemento |
| mobilenetv2-wv (PSRAM) | ADD | 11 | [6 414 898, 8 750 714] | recuantización; op4 = [4 001 916, 5 448 533] |
| mobilenetv2-wv (PSRAM) | PAD | 4 | [3 027 474, 10 539 250] | memoria; op6 = [2 211 133, 7 700 574] |
| mbv2-w035-r144 (PSRAM) | PAD | 52 | [4 825 633, 16 711 625] | memoria; op8 (72×72×48) = [933 569, 3 249 091] |

Ciclos por elemento de salida predichos, por ruta:

| Ruta | Ciclos por elemento |
|---|---|
| ADD | 35–38 (interna) y 40–55 (PSRAM) |
| PAD en PSRAM | 3–15 por elemento de entrada |
| MAX_POOL `.Lk2c16_q` | 1,3–4,7 |
| MAX_POOL `.Lk2c4` y `.Lgen` | 3,3–11 |
| MAX_POOL ANSI | 68–95, y hasta 225 en la capa más pequeña |

La anchura de los intervalos de PAD y ADD en PSRAM viene casi entera del supuesto de PSRAM heredado, que va de 1× a 4× el tiempo del tráfico.

### Contraste con la placa

La predicción se registró sin contrastar en `02bdb28`. El criterio será el mismo que en el modelo depthwise: la medida de cada operador debe caer en [`ciclos_min`, `ciclos_max`].

Las hipótesis que discriminará el contraste:

- **H1, FC op11:** el fallo en flujo domina. Se refutaría si la medida quedara cerca del cómputo solo, ≈ 60 000 ciclos.
- **H2, SOFTMAX:** la tabla de 256 entradas se reconstruye en cada llamada. Si se reutilizara, la medida bajaría a unos pocos miles de ciclos.
- **H3, ADD y PAD en PSRAM:** se comprueba si la memoria se suma al cómputo (caché bloqueante) o queda oculta por la residencia en la DCache. Esto último daría una medida por debajo del mínimo.
- **H4, MAX_POOL:** el salto ANSI/SIMD es de ≈ 10–50× por elemento según C % 4.

#### Resultado (2026-12-07)

- **Medida:** mediana caliente `ciclos_mediana` de `results/fases/fase1/fase1-3chan-placa/operadores.csv`, la misma medición del PR #79 (`56868ce`) que usó el contraste depthwise.
- **Script:** `scripts/vision/contrastar_modelo_otros_ops.py`.
- **Salidas:** `results/fases/fase1/fase1-rutas-dw/contraste-placa-otros-ops.csv` (por operador) y `contraste-placa-otros-ops-resumen.csv` (por ruta).
- **Ajustes:** no se ajustó ninguna constante.

**56 de 106 operadores caen dentro del intervalo.** El resultado depende mucho de dónde está la arena:

| Operador | Arena | n | Dentro | Fuera | Ciclos/elemento predichos | Medidos (agregado) |
|---|---|---:|---:|---|---|---:|
| ADD | interna | 10 | 9 | 1 por encima (+2,4 %) | 35,6–37,2 | 37,2 |
| ADD | PSRAM | 14 | 8 | 6 por debajo (0,7–8,0 %) | 39,9–54,4 | 44,0 |
| PAD | PSRAM | 56 | 21 | 35 por debajo (1–75 %) | 3,6–12,4 | 8,4 |
| MAX_POOL ANSI | interna | 8 | 5 | 3 por encima (2,0–5,9 %) | 73,3–81,5 | 84,4 |
| MAX_POOL `.Lgen` | interna | 5 | 3 | 2 por encima (0,3 y 1,7 %) | 5,0–7,2 | 7,1 |
| MAX_POOL `.Lk2c4` | interna | 4 | 3 | 1 por encima (11,6 %) | 4,5–5,5 | 5,4 |
| MAX_POOL `.Lk2c16_q` | interna | 3 | 3 | — | 1,4–2,2 | 1,7 |
| SOFTMAX | interna | 4 | 3 | 1 por encima (1,1 %) | 74 511–83 632 por llamada | 82 052–84 517 |
| FULLY_CONNECTED | interna | 2 | 1 | 1 por encima (+26 %, 1 195 ciclos) | — | — |

**Arena interna: 27 de 36 dentro, mediana del error respecto al centro +2,9 %.**

- Los 9 que quedan fuera están todos por encima.
- Siete de esas excursiones son de ≤ 6 %. Las otras dos son:
    - el MAX_POOL `.Lk2c4` op2 de wv-apighetti, +11,6 %;
    - el FC op12 de wv-apighetti, +26 %, pero en un operador de solo 5 725 ciclos.
- El sesgo es el mismo que en el modelo depthwise: el modelo subestima un poco el coste fijo por llamada (envoltorios de TFLM y del glue, y bloques estimados en vez de contados).

**PSRAM: 29 de 70 dentro.**

- Todas las medidas que quedan fuera están **por debajo** del mínimo.
- Las 70 quedan **por encima** de `ciclos_min_sin_memoria`: el modelo no sobrestima el cómputo; lo que falla es el término de memoria.
- Por operador, la fracción observada del coste mínimo de memoria va:
    - en PAD, de 0,06 a 3,5 (mediana 0,66);
    - en ADD, de 0,29 a 2,2 (mediana 1,25).
- Los agregados por modelo sí caen dentro:
    - PAD de mbv2-w035-r144: 9,90 M en [4,83 M, 16,7 M];
    - PAD de mobilenetv2-wv: 8,55 M en [3,03 M, 10,5 M];
    - ADD de mobilenetv2-wv y de wv-cezar.
- Eso no es una validación: los intervalos de PSRAM son de 2,7–3,5× y las desviaciones por operador se compensan.

Hipótesis:

- **H1 (FC op11, fallo en flujo desde flash): se mantiene.** Mide 2 483 350 ciclos, dentro de [1 710 068, 2 641 692], unas 40 veces el cómputo solo (≈ 60 000). La lectura de los 274 560 B de pesos domina.
- **H2 (SOFTMAX reconstruye la tabla exp en cada llamada): se mantiene.** Las cuatro llamadas miden 82 051–84 517 ciclos calientes. Si la tabla se reutilizara serían unos pocos miles.
- **H3 (memoria sumada al cómputo en PSRAM): refutada por operador.**
    - El tráfico de PSRAM no se suma entero al cómputo: en PAD, la mediana de lo observado es el 66 % del mínimo supuesto.
    - Varía mucho de un operador a otro: capas de la misma forma en mbv2-w035-r144 miden 18 303–32 217 ciclos.
    - Es compatible con que la DCache retenga parte del tensor, que la escritura en PSRAM se solape con el cómputo, o con ambas cosas. Con esta medición no se pueden separar; hace falta un microbenchmark de PSRAM.
    - Para estos operadores, el modelo de PSRAM heredado del PR #82 solo vale como cota superior.
- **H4 (salto ANSI/SIMD en MAX_POOL): se mantiene.** El agregado medido es de 84,4 ciclos por elemento en ANSI, frente a 1,7–7,1 en las rutas S3: entre 12 y 50 veces.

En el total de los 106 operadores, la placa mide 37,2 M ciclos, dentro de [24,3 M, 49,5 M].

### Oportunidades para la Fase II en estos operadores (identificadas, no implementadas)

**Arquitectura (formas; exigen reentrenar o reexportar):**

- **Canales de MAX_POOL múltiplos de 4, mejor de 16.** Hoy C = 2, 3, 6, 15, 17, 26, 30 y 34 caen en ANSI, con 68–95 ciclos por elemento frente a 1,3–11. wv-apighetti op4 (C = 26) es el MAX_POOL más caro de todos.
- **Eliminar los PAD.**
    - Los PAD con relleno nulo de mbv2-w035-r144 son copias íntegras.
    - Los PAD asimétricos de mobilenetv2-wv corresponden al padding SAME de las convoluciones con stride 2. Exportar ese padding dentro de la convolución los eliminaría.
- **FC con pesos menores que la DCache.** Los 274 560 B de wv-apighetti op11 se leen de flash en cada inferencia. Se podría reducir el ancho de la capa o el tamaño de la entrada aplanada.

**Runtime (kernels; sin tocar la arquitectura):**

- **SOFTMAX:** la tabla solo depende de mult, shift y diff_min, que son invariantes por operador. Calcularla en Prepare ahorraría ≈ 74 000 ciclos por llamada.
- **ADD:** las tres recuantizaciones escalares son ≈ 80 % del cómputo. Una recuantización vectorial bit-exacta requiere demostrar su equivalencia con `SaturatingRoundingDoublingHighMul` + `RoundingDivideByPOT`. El reparto en dos núcleos ya existe, pero está inactivo porque no hay worker.
- **PAD:** el relleno nulo podría tratarse como alias o no-op. También se podría fusionar el relleno en el consumidor, de modo que el kernel lea con bordes virtuales.
- **MAX_POOL con C % 4 != 0:** una ruta SIMD con cola escalar.
- **FC:** copiar los pesos a la RAM interna o precargar la caché. Hay que valorarlo frente al presupuesto de SRAM.

Ninguna de estas oportunidades se ha implementado ni medido. El contraste respalda los mecanismos de FC, SOFTMAX y MAX_POOL ANSI (H1, H2 y H4). En PAD y ADD en PSRAM, el término de memoria es solo una cota superior (H3), así que el ahorro de esas dos oportunidades no se puede estimar con este modelo.

### Limitaciones y regla ciega

- El modelo es estático: no simula la caché ni la contención. Los saltos que dependen de los datos se cuentan en su camino más frecuente.
- Supone que la ROM del chip coincide con `esp32s3_rev0_rom.elf`.
- Solo se modelan las formas presentes: ADD sin broadcast con n % 8 == 0, MAX_POOL 2×2/2 VALID, PAD espacial y FC por tensor. Cualquier otra forma aborta el script.
- **Regla ciega:** para esta extensión no se abrió ningún archivo con ciclos medidos, ni la sección «Contraste con la placa» de este documento, ni los PR #76 a #81.
- La introducción y el historial de commits muestran el resultado agregado del contraste depthwise («64 de 77 capas»). Esa cifra no contiene ciclos de estos operadores.

Reproducción (con `D:/investigacion/NEUROYAMS-LAB/.tflite-venv`):

```text
python -I scripts/vision/modelo_ciclos_otros_ops.py verificar --dis <directorio con b-int_<obj>.txt>
python -I scripts/vision/modelo_ciclos_otros_ops.py modelo --operadores <operadores-sin-ciclos.csv>
python -I scripts/vision/contrastar_modelo_otros_ops.py --medido results/fases/fase1/fase1-3chan-placa/operadores.csv \n    --modelo results/fases/fase1/fase1-rutas-dw/modelo-ciclos-ciego-otros-ops.csv --salida results/fases/fase1/fase1-rutas-dw
```

## Oportunidades para la Fase II (no implementadas)

Son hipótesis derivadas del modelo; ninguna se ha probado. El modelo reproduce el total de ciclos medido (ver el contraste), pero no el reparto entre componentes: el ahorro de cada oportunidad es una estimación, no una medición.

### Cambios de arquitectura (formas de canal; exigen reentrenar)

- **Evitar C ≤ 3 en depthwise:** cuatro modelos tienen un depthwise sobre la imagen RGB, de 3 canales: Nano-U paso 1, wv-apighetti, wv-mohammad-hallaq y wv-ymac. Es la ruta más cara por MAC (≈ 27 c/MAC predichos).
- **Canales múltiplos de 16 (o de 8 con C ≥ 16):** C = 4, 5, 7, 9, 12, 15, 23, 26, 28 y 36 caen en `dw_s16_chpad`. Con C múltiplo de 16 y C ≥ 16 caerían en `kxk` (≈ 2 c/MAC predichos en 3×3). C = 8 lleva a `dw_s16_3x3` (≈ 6 c/MAC).

### Cambios del runtime (kernels; sin tocar la arquitectura)

Ordenados por el componente que atacan:

1. **Recuantización de las rutas s16 (componente dominante en `dw_s16_chpad` y `dw_s16_3x3`):**
    - **Qué cambiar:** sustituir las 2 llamadas a `esp_nn_multiply_by_quantized_mult_ver1_esp32s3` y el desentrelazado de QACC por pila por la recuantización en pares de `kxk` (unas 15 instrucciones por salida frente a 36-74).
    - **Equivalencia:** `kxk` documenta que su recuantización sigue a `ver1` paso a paso (`:145-146`); el atajo 2x exige |x| < 2³⁰ y `shift ≤ 0`, así que hay que conservar la vía general.
    - **Prueba:** comparación bit a bit con `esp_nn_depthwise_conv_s8_ansi` en todas las capas y con `shift`/bias extremos.
2. **Ampliar `kxk` a C % 8 ≠ 0:**
    - **Qué cambiar:** `kxk_rows` ya copia la entrada píxel a píxel a un paso cs > C cuando cs ≠ C (`:816-829`) y ya escribe la salida a través de `tmp` + `memcpy` cuando no puede almacenar directamente (`:865-869`). Hoy lo impide la condición `ch % 8 == 0 && ch >= 16` (`dispatch.h:425`).
    - **Qué falta verificar:**
        - el modo de almacén para colas de menos de 8 lanes;
        - el tamaño de scratch (`esp_nn_dw_s8_kxk_scratch_size_esp32s3`), que debe reflejar el mismo despacho en TFLM (`esp_nn_conv_dispatch_esp32s3.h:495-528`).
    - **Prueba:** bit a bit contra la referencia ANSI, más el reajuste del cálculo de scratch del glue.
3. **Conversión y copia en C de `dw_s16_chpad`:** vectorizar la expansión con relleno de canales y la compactación de la salida. Hoy son escalares, con 6 y 4 instrucciones por elemento, y convierten toda la entrada aunque el stride sea 2. Su peso es menor (≈ 10-25 % según la capa).
4. **`dw_s8_opt` con C ≤ 3:**
    - **Qué cambiar:** usar `kxk` con cs = 16, con 13 de 16 lanes vacíos.
    - **Previsión:** el modelo da ≈ 2,1 × 16/3 ≈ 11 c/MAC útil, frente a 26-29. Es una inferencia del modelo, no una medición.
    - **Prueba:** la misma comparación bit a bit.

Ninguna de estas propuestas modifica los motores en esta fase. Cualquier cambio de kernel debe ir en una rama propia, separado de los cambios de arquitectura, y probarse bit a bit antes de medirse en la placa.

## Regla ciega

- **Qué no se abrió:**
    - archivos de ciclos o tiempos medidos: `ciclos-por-capa*`, `ciclos-por-ruta`, `operadores.csv` y `tiempos*`;
    - el directorio `registros/`;
    - los documentos de Fase I y el protocolo: `mcu-fase1-*`, `protocolo-experimentos-fisicos.md`, `fase1-nanou.md` y `PLAN.md`;
    - los PR #76 a #81.
- **Qué se vio solo por nombre:** dos listados de directorio mostraron los nombres de `tmp-rutas/rutas-dw/ciclos-por-capa-56868ce.csv` y de `results/modelos/tinyai-tflite-auditado/*/operadores.csv`. No se abrió su contenido.
- **Qué se leyó del firmware:** las líneas de `main.cc` que definen cómo se miden los ciclos (perfilador). Ninguna contiene cifras.
- **Conclusión:** no se vio ninguna cifra medida.

## Limitaciones

- **El intervalo se apoya en supuestos de latencia** (sección «Supuestos») que no se pudieron citar de la documentación de Espressif o Cadence. La búsqueda web del 2026-12-07 no encontró tablas de latencia PIE.
- **Hay partes estimadas por inspección, no contadas:** el glue de TFLM, el control por fila de `kxk_rows`, la preparación de `kxk` por grupo de 16 y el modelo de PSRAM.
- **El recuento de riesgos es estático y local:** adyacencia dentro de cada bloque. No modela la interacción entre bloques ni los saltos condicionales que dependen de los datos. Los saltos raros (desbordamiento en la recuantización, bias nulo) se tratan como no tomados.
- **Alineaciones supuestas:** se supone la alineación a 16 B de los tensores de la arena de TFLM. Si `input`/`output` no estuvieran alineados, `dw_s16_3x3` iría a la referencia ANSI y este modelo no serviría para esa capa.
- **Nada de esto es una medición.** Las cifras de c/MAC son predicciones condicionales del modelo.

## Reproducción

```sh
# Desensamblado (scratchpad), de b-nanou y de b-int
xtensa-esp32s3-elf-ar x libesp-nn.a
xtensa-esp32s3-elf-objdump -dr <obj> > dis/<obj>.txt
# Recuento de un bloque
python -I scripts/vision/modelo_ciclos_dw.py contar dis/esp_nn_depthwise_conv_opt.c.obj.txt \
    'esp_nn_depthwise_conv_s8_ch_mult_1$isra$0' 59c-5b1 5c2-694
# Modelo (con D:/investigacion/NEUROYAMS-LAB/.tflite-venv)
python -I scripts/vision/modelo_ciclos_dw.py modelo \
    --capas D:/investigacion/NEUROYAMS-LAB/tmp-rutas/rutas-dw/capas-sin-ciclos.csv
```
