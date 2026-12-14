# Fase II: diseño técnico de los motores Rust equivalente y optimizado

**Fecha:** 7 de diciembre de 2026. **Autor:** el agente de apoyo (subagente investigador). **Rama:** `implementacion/fase2-rust-modelos`, creada desde `main` en `0b1ed78`. **Issue:** pendiente de asignar por el equipo.

**Base:**

- firmware del LAB del PR #85 (rama `infraestructura/neuroyams-lab-modelos-a`, `805ee9a`);
- operadores no convolucionales del PR #86 (rama `investigacion/fase1-otros-ops-3chan`, `da9a15f`);
- mediciones de la Fase I en la placa del PR #79 (`results/fases/fase1/fase1-3chan-placa/`).

Este documento es un **diseño cerrado para programadores**. No implementa ningún kernel, no toca el firmware ni la placa y no modifica TFLM, ESP-NN ni ESP-IDF.

## 0. Tipos de evidencia

| Marca | Significado |
|---|---|
| **[F]** | Fuente ajena leída, con archivo:línea |
| **[M]** | Medido en la placa en la Fase I (PR #79), reutilizado sin medir de nuevo |
| **[P]** | Probado en este trabajo: script ejecutado, compilación o desensamblado, con su salida en `results/fases/fase2/` |
| **[H]** | Hipótesis o inferencia. Ninguna cifra [H] es una medición |

Fuentes citadas:

- **TFLM:** `esp-tflite-micro@131773e6` (clon en `NEUROYAMS-LAB/tmp-mcu/esp-tflite-micro`). Es la versión enlazada en el firmware del LAB (`idf/herramientas/compilar.ps1:9-10,22-23` del PR #85). Las rutas `micro/kernels/...` cuelgan de `tensorflow/lite/`.
- **TFLite 2.15.1** (la versión del oráculo `BUILTIN_REF` en `.tflite-venv`): fuentes del tag `v2.15.1` descargadas para lectura el 2026-12-07 desde `raw.githubusercontent.com/tensorflow/tensorflow`. No se guardan en el repositorio. Las rutas `kernels/...` cuelgan de `tensorflow/lite/`.
- **ESP-NN:** `9f16d67` (v1.6.0).

## 1. Alcance: tres implementaciones

| Implementación | Definición operativa | Motor en el protocolo v1 |
|---|---|---|
| **Original C/C++** | TFLM + ESP-NN del firmware del LAB, sin cambios | `tflm-esp-nn` (existente) |
| **Equivalente en Rust** | Código AOT generado desde el `.tflite`. Llama a kernels `no_std` que portan **la semántica de los kernels de referencia de TFLM/TFLite**, operador a operador, con el mismo plan de memoria que TFLM. Bit a bit idéntica a `BUILTIN_REF` | `rust-equivalente` (nuevo) |
| **Optimizada en Rust** | El mismo generador con pases de optimización (§5) fundados en la Fase I. Bit a bit idéntica a la equivalente y a `BUILTIN_REF` | `rust-optimizado` (nuevo) |

Restricciones:

- no hay intérprete propio: el código se genera AOT y los kernels son comunes;
- no se cambian arquitecturas ni se reentrena;
- no se presupone que Rust sea más rápido: el resultado puede ser cualquiera.

La placa con TFLM + ESP-NN reproduce `BUILTIN_REF` en estos tres modelos [M]: F1, 32/32 casos idénticos por modelo, `lab/modelos/<id>.json` → `validacion.numerica` (PR #79).

## 2. Inventario de los tres modelos

Script: `scripts/fase2/inventariar_fase2.py` [P]. Lee los `.tflite` de `upstream/` y comprueba el SHA-256 del contrato del LAB. Salidas en `results/fases/fase2/inventario/`:

- `modelos.csv`
- `operadores.csv`: 86 filas
- `multiplicadores.csv`: 2716 filas, el par `(multiplicador, shift)` por canal calculado como TFLM
- `union-operadores.csv`

### 2.1 Modelos [P]

| Modelo | Entrada | Salida (uint8) | Ops | MAC | Pesos + sesgos | Arena TFLM sin scratch¹ | `arena_used_bytes` en la placa² |
|---|---|---|---:|---:|---:|---:|---:|
| `colabnas-k2-c3` | 1×50×50×3 uint8, s=1, zp=0 | [1,2], s=1/256, zp=0 (SOFTMAX) | 13 | 226 736 | 974 B | 15 008 B | 18 188 B [M] |
| `wv-anas-benalla` | 1×50×50×3 uint8, s=1, zp=0 | [1,2], s=1/256, zp=0 (SOFTMAX) | 33 | 4 882 640 | 52 712 B | 30 016 B | 53 484 B [M] |
| `wv-benx13` | 1×48×48×3 uint8, s=1, zp=0 | [1,2], s=0,0204, zp=130 (sin SOFTMAX) | 40 | 1 674 512 | 42 972 B | 45 072 B | 107 612 B [M] |

¹ *Head* del `GreedyMemoryPlanner` reproducido por `scripts/vision/planificador_tflm.py`, sin scratch.
² Incluye el scratch de ESP-NN y la cola persistente (`results/fases/fase1/fase1-3chan-placa/arena-contraste.csv`). En `wv-benx13` el *head* medido es 90 576 B: el scratch de ESP-NN añade unos 45 KB.

### 2.2 Unión de operadores: los kernels comunes [P]

**Nueve operadores:** `QUANTIZE`, `PAD`, `CONV_2D`, `DEPTHWISE_CONV_2D`, `MAX_POOL_2D`, `ADD`, `MEAN`, `FULLY_CONNECTED` y `SOFTMAX`.

| Operador | Versión | colabnas / anas / benx13 | Variantes que debe cubrir el kernel |
|---|---|---|---|
| QUANTIZE | 1 | 2 / 2 / 2 | uint8→int8 y int8→uint8, siempre con la misma escala y Δzp = ±128 |
| PAD | 2 | 0 / 0 / 9 | Solo espacial y simétrico (1,1) o (2,2); valor = zp de salida = −128 |
| CONV_2D | 3 | 4 / 15 / 16 | 3×3 s1 SAME, 5×5 s2 SAME, 3×3 s2 VALID, 1×1 s1; RELU, RELU6 o NONE; pesos por canal |
| DEPTHWISE_CONV_2D | 3 | 0 / 13 / 8 | 3×3 y 5×5, s1/s2, SAME/VALID, multiplicador de profundidad 1; RELU6 o NONE; por canal |
| MAX_POOL_2D | 2 | 3 / 0 / 0 | 2×2 s2 VALID, C = 2, 4, 6 |
| ADD | 2 | 0 / 0 / 3 | Sin broadcast, escalas distintas, sin activación |
| MEAN | 2 | 1 / 1 / 1 | Ejes [1,2], `keep_dims` = 0 |
| FULLY_CONNECTED | 4 | 2 / 1 / 1 | Pesos por tensor con zp = 0; RELU o NONE |
| SOFTMAX | 2 | 1 / 1 / 0 | [1,2], β = 1, salida s = 1/256 y zp = −128 |

Hechos de cuantización que fija el inventario [P]:

- **Pesos:** CONV y DW son por canal (eje 0 en CONV, eje 3 en DW). FC es por tensor. Todos los puntos cero de los pesos son 0.
- **Desplazamientos:** el `shift` de `QuantizeMultiplier` está en [−8, −4] (colabnas), [−13, −5] (anas) y [−12, −4] (benx13). Siempre es negativo, así que `left_shift` = 0.
- **QUANTIZE:** los seis tienen escala efectiva 1,0 y Δzp = ±128. Toman el camino rápido `x ^ 0x80` de `Requantize` [F: `micro/kernels/internal/reference/requantize.h:32-50`].
- **Activaciones:** el rango cuantizado de RELU/RELU6 resulta [−128, 127] en todas las capas. TFLM lo calcula en `float` [F: `micro/kernels/kernel_util.cc:49-91`, `Quantize` :51], y el script lo emula en float32.
- **Padding:** los desplazamientos `pad_h` y `pad_w` (*pad* + *offset*) se calculan como `ComputePaddingWithOffset` [F: `micro/kernels/padding.h:51-64`]. Ejemplos: 5×5 s2 SAME en 50 → 1+1; DW 5×5 s1 SAME → 2+0; 5×5 s2 SAME en 4 → 1+1.

### 2.3 Lema A: el orden de acumulación no cambia el resultado [P]

`operadores.csv` incluye, por capa, `cota_acumulador`:

$$\max_c \Big(\sum_k |w_{ck}| \cdot \max|x+o_x| + |b_c|\Big)$$

y `cota_productos_s8` = $\max_c \sum_k |w_{ck}|\cdot 128$.

| Modelo | Máx. `cota_acumulador` | Máx. `cota_productos_s8` | Máx. términos por salida |
|---|---:|---:|---:|
| colabnas-k2-c3 | 492 978 (op 7) | 246 016 | 54 |
| wv-anas-benalla | 1 229 765 (op 28) | 608 000 | 96 |
| wv-benx13 | 1 540 233 (op 36) | 772 736 | 128 |

Todas las cotas son menores que $2^{21}$. Consecuencias:

1. Ninguna suma parcial int32 desborda, sea cual sea el orden. Por tanto, son exactos:
    - reordenar pesos;
    - partir la suma por carriles SIMD;
    - plegar el offset en el sesgo, con $b'_c = b_c + o_x\sum_k w_{ck}$.
2. Se cumple la precondición $|x\,2^{ls}| < 2^{30}$ de la «Proposición (dominio seguro)» de [Kernels de ESP-NN](../model-analysis/kernels-esp-nn.md#recuantizacion-y-equivalencia-bit-a-bit). Se cumple también la $|x|<2^{29}$ del Lema 3, porque todos los shift están en [−13, −4] ⊂ [−21, −1]. Las recuantizaciones rápidas ACCX/FASTREQ4/KXK son, pues, bit-exactas en **todas** las capas de estos modelos. El generador debe volver a comprobarlo y registrarlo en el manifiesto (§8).
3. La `cota_productos_s8` llega a 772 736 > $2^{19}$. Un acumulador SIMD de 20 bits por carril desbordaría si sumara todos los términos de una salida. La anchura de QACC en modo s8 está pendiente de verificar en el TRM (véase el riesgo R1). En modo s16, [Kernels de ESP-NN](../model-analysis/kernels-esp-nn.md) documenta 8 carriles de 40 bits.

## 3. Semántica bit a bit de cada kernel

Los kernels de la implementación equivalente transcriben estas funciones. TFLite 2.15.1 en `BUILTIN_REF` llama a las **mismas** funciones de referencia:

- `reference_integer_ops::ConvPerChannel`: [F: `kernels/conv.cc:789`];
- `DepthwiseConvPerChannel`: `kernels/depthwise_conv.cc:426`;
- `FullyConnected`: `kernels/fully_connected.cc:1084`;
- `MaxPool`: `kernels/pooling.cc:316-320`;
- `reference_integer_ops::Add`: `kernels/add.cc:343`;
- `reference_ops::QuantizedMeanOrSum`: `kernels/reduce.cc:490-511,650-653`;
- `reference_ops::Softmax`: `kernels/activations.cc:1122-1125`;
- `reference_ops::Requantize`: `kernels/quantize.cc:78-80`.

### 3.1 Parámetros que TFLM calcula en `Prepare`

El generador los calcula en tiempo de generación con la **misma aritmética**: double o float donde lo indica cada cita.

| Parámetro | Cálculo | Fuente [F] |
|---|---|---|
| Escala efectiva por canal (CONV, DW) | `(double)s_in * (double)s_w[c] / (double)s_out`, en ese orden | `micro/kernels/kernel_util.cc:405-421` |
| Escala efectiva de FC | `((double)s_in * (double)s_w) / (double)s_out` | `kernel_util.cc:484-495` |
| `QuantizeMultiplier` | `frexp` en double, `TfLiteRound(q·2³¹)` (mitades alejándose de 0), corrección si $q=2^{31}$, `shift < −31` → 0. Sin `TFLITE_SINGLE_ROUNDING` ni `TFLITE_EMULATE_FLOAT` | `micro/kernels/internal/quantization_util.cc:54-105` |
| Rango de activación | `TfLiteRound(f / scale)` en **float32** + zp; RELU: [max(qmin, q(0)), qmax]; RELU6: [max(qmin, q(0)), min(qmax, q(6))] | `kernel_util.cc:49-91` |
| MEAN | `QuantizeMultiplier((double)s_in/(double)s_out)`; en Eval, `shift' = min(63−clz(n), 32, 31+shift)` y `mult' = (mult << shift')/n` | `micro/kernels/reduce_common.cc:243-247`; `internal/reference/reduce.h:431-445` |
| ADD | `left_shift = 20`; `2·max(s1,s2)`; multiplicadores con `QuantizeMultiplierSmallerThanOneExp` | `micro/kernels/add_common.cc:47-67` |
| SOFTMAX | `PreprocessSoftmaxScaling(β, s_in, 5)` y `diff_min = −CalculateInputRadius(5, left_shift)` | `micro/kernels/softmax_common.cc:110-133`; `quantization_util.cc:283,339` |
| QUANTIZE | `QuantizeMultiplier(s_in/s_out)` → (2³⁰, 1) en los seis | `micro/kernels/quantize_common.cc:64-78` |

`scripts/fase2/inventariar_fase2.py` implementa ya las cuatro primeras filas y sirve de referencia para el generador.

### 3.2 Recuantización

- **`MultiplyByQuantizedMultiplier`** (doble redondeo, la compilación por defecto) [F: `micro/kernels/internal/common.cc:77-88`]: `RDBPOT(SRDHM(x·2^ls, m), rs)`, con `ls = max(shift,0)` y `rs = max(−shift,0)`. La variante int64 (`:90-112`) no se usa en estos modelos, porque MEAN acumula en int32.
- **`SaturatingRoundingDoublingHighMul`** [F: `internal/fixedpoint.h:328`]: satura solo en `a = b = INT32_MIN`. *Nudge* de $2^{30}$ o $1-2^{30}$ y división entre $2^{31}$ truncando.
- **`RoundingDivideByPOT`** [F: `fixedpoint.h:356`]: con máscara y umbral `(mask >> 1) + [x<0]`.
- **`MultiplyByQuantizedMultiplierSmallerThanOneExp`** (ADD) = `RDBPOT(SRDHM(x, m), −shift)` [F: `common.h:390-394`].
- **`MultiplyByQuantizedMultiplierGreaterThanOne`** (SOFTMAX) = `SRDHM(x·2^ls, m)` [F: `common.h:396-400`].
- **Paso por canal:** acumulador + sesgo → `MBQM(acc, m[c], s[c])` → `+ zp_salida` → clamp [act_min, act_max] → int8. Así en CONV [F: `internal/reference/integer_ops/conv.h:118-131`], DW [F: `integer_ops/depthwise_conv.h:103-117`] y FC por tensor [F: `integer_ops/fully_connected.h:160-178`]. El acumulador suma `w·(x + input_offset)`, con `input_offset = −zp_in`. Los taps fuera de la imagen se omiten (`is_point_inside_image`).
- **Forma rápida en Xtensa** [P, `results/fases/fase2/toolchain/srdhm-xtensa.txt`]: la transcripción literal de SRDHM con división truncada baja a 45 instrucciones, con `mull` + `mulsh` y sin `__muldi3`. La forma suelo del Lema 1 de [Kernels de ESP-NN](../model-analysis/kernels-esp-nn.md), `(a·b + 2³⁰) >> 31`, baja a 13. Es exacta salvo en `a = b = INT32_MIN`, imposible aquí porque `m ∈ [2³⁰, 2³¹)`.
- **Implementación equivalente:** usa la forma literal.
- **Implementación optimizada:** usa la forma suelo (§5, O7).

### 3.3 QUANTIZE

`Requantize` con `same_scale` y uint8→int8 con Δzp = 128, o int8→uint8 con Δzp = −128, se reduce a `out = in ^ 0x80` [F: `requantize.h:32-50`]. TFLite 2.15.1 usa el mismo `reference_ops::Requantize` [F: `kernels/quantize.cc:73-83`]. El glue de ESP-NN solo tiene LUT para int8→int8 [F: `micro/kernels/esp_nn/quantize.cc:60-80`]; uint8↔int8 cae en la referencia.

### 3.4 CONV_2D, DEPTHWISE_CONV_2D y FULLY_CONNECTED

- **CONV:** pesos en disposición OHWI y bucle `(b, y, x, oc, ky, kx, ic)` [F: `integer_ops/conv.h:27-137`].
- **DW:** pesos en 1HWC; `oc = ic·dm + m` [F: `integer_ops/depthwise_conv.h:25-123`].
- **FC por tensor:** `acc += (w + filter_offset)·(x + input_offset)`, con `filter_offset = 0` en los cuatro FC [F: `integer_ops/fully_connected.h:137-180`].
- **Padding:** solo se necesitan *pad top* y *pad left*. El inferior y el derecho quedan implícitos en el bucle.
- **Orden de suma:** por el Lema A, el orden de acumulación es libre.

### 3.5 MAX_POOL_2D

Máximo de la ventana recortada a la imagen, clamp de activación y salida int8 [F: `integer_ops/pooling.h:87-142`]. La operación es exacta en cualquier orden.

### 3.6 MEAN

`QuantizedMeanOrSum` [F: `micro/kernels/internal/reference/reduce.h:368-461`]:

- `temp_sum` en int32;
- `shifted_sum = temp_sum − zp_in·n`;
- multiplicador reescalado por `1/n`;
- `MBQM(int32)` + zp_out, con clamp.

TFLite 2.15.1 usa **la misma** aritmética entera en `BUILTIN_REF` [F: `kernels/internal/reference/reduce.h:319-415`]. El glue de ESP-NN usa `ReduceInt8ContiguousFast`, que declara la misma aritmética [F: `micro/kernels/esp_nn/reduce.cc:62-64,161-171`].

### 3.7 ADD

[F: `integer_ops/add.h:106-123`]:

- `x' = (x + off)·2^20` en cada entrada;
- `MBQM<1(x', m_i, s_i)` en cada entrada;
- suma;
- `MBQM<1(·, m_o, s_o)` + zp_o, con clamp.

### 3.8 PAD

Copia con relleno; valor = `output_zero_point` si no hay `constant_values` [F: `micro/kernels/pad.cc:61-65`; TFLite: `kernels/pad.cc:250-258`].

### 3.9 SOFTMAX int8

[F: `micro/kernels/internal/reference/softmax.h:70-145`]:

- `max_in_row`;
- para cada `diff = x − max ≥ diff_min`: `MBQM>1(diff, input_multiplier, input_left_shift)` → `FixedPoint<int32,5>` → `exp_on_negative_values` [F: `fixedpoint.h:711-760`] → `Rescale<12>` y suma;
- `GetReciprocal(sum, 12, &num_bits_over_unit)` [F: `micro/kernels/internal/common.h:968`];
- `RDBPOT(shifted_scale·exp, num_bits_over_unit + 31 − 8) − 128`, con clamp.

TFLite 2.15.1 en `kReference` calcula los mismos parámetros [F: `kernels/activations.cc:550-562`] y llama a `reference_ops::Softmax` (`:1122-1125`). ESP-NN reconstruye en cada llamada una tabla de 256 entradas que solo depende de constantes del operador (`esp_nn_softmax_s8_esp32s3.c:98-109`, citado en el PR #86).

## 4. Evidencia de la Fase I por modelo

Script: `scripts/fase2/evidencia_fase1.py` [P]. Salidas:

- `results/fases/fase2/inventario/ciclos-fase1-por-capa.csv`: ruta de ESP-NN, ciclos calientes medianos, fracción y optimización asignada;
- `ciclos-fase1-por-optimizacion.csv`.

Origen de los ciclos [M]: `results/fases/fase1/fase1-3chan-placa/operadores.csv`, con arena interna, 2 arranques y el firmware de medición `tflm-esp-nn-arena`. **Es otro firmware que el del LAB**: los ciclos de TFLM de la Fase III se miden de nuevo (§9).

| Modelo | Suma de ops [M] | Capas dominantes [M] (ruta, ciclos, c/MAC) |
|---|---:|---|
| colabnas-k2-c3 | 941 540 | op1 CONV 3×3 3→2 `im2col_s3` 374 595 (39,8 %, 2,78); op3 CONV 2→4 177 356 (18,8 %, 3,94); **op2 MAX_POOL C=2 ANSI 123 650 (13,1 %)**; op5 CONV 91 100; **op11 SOFTMAX 82 052 (8,7 %)** |
| wv-anas-benalla | 4 346 725 | op1 CONV 5×5 s2 3→24 `im2col_s3` 811 608 (18,7 %, 0,72); 13 DW 5×5 `dw_kxk` 1 781 953 (41 %, 1,15 agregado); 14 CONV 1×1 `1x1_batched` 1 642 141 (37,8 %, 0,74); SOFTMAX 84 517 (1,9 %) |
| wv-benx13 | 7 221 205 | **3 CONV 1×1 `1x1_fallback` (C_in = 12, 12, 36): 4 592 831 (63,6 %, 11,1 agregado)**; **2 DW `dw_s16_chpad` (C = 12, 36): 1 166 029 (16,1 %, 10,7)**; 3 ADD 140 202 (1,9 %); 9 PAD 72 659 (1,0 %) |

Los mecanismos de las rutas lentas ya están documentados:

- **`1x1_fallback`:** con `C mod 8 ≠ 0`, ESP-NN hace una recuantización escalar exacta de 583 instrucciones por canal de salida y tesela, y la transposición en C ([Kernels de ESP-NN, «Ruta `esp_nn_conv_s8_1x1`»](../model-analysis/kernels-esp-nn.md#ruta-esp_nn_conv_s8_1x1-1x1_fallback)).
- **`dw_s16_chpad`:** relleno de canales en C escalar y dos llamadas `ver1` por cada grupo de 8 salidas ([Rutas depthwise lentas](../model-analysis/rutas-dw-esp-nn.md)).
- **SOFTMAX:** tabla de 256 entradas reconstruida en cada llamada, H2 confirmada [M].
- **MAX_POOL con C % 4 ≠ 0:** ANSI, a 84 ciclos por elemento frente a 1,7–7,1 en las rutas S3 (H4) [M] (PR #86).

### 4.1 Qué no repetir del motor Rust de los autores de Nano-U (PR #81)

El motor Rust de los autores de Nano-U fue **5,17 veces** más lento que TFLM + ESP-NN [M]. Las causas visibles en su código emitido son [F, `fase1-nanou-motor-autores.md` §2.4 y §5]:

| Error de MicroFlow/Nano-U | Regla de diseño de la Fase II |
|---|---|
| Copia de 38 412 B de un búfer a cero desde la flash al inicio de cada paso: 1,3 MB por inferencia (`lib.rs:580`) | Plan de memoria estático. Ningún kernel inicializa su salida: cada kernel escribe todos sus elementos |
| `__divsf3` por elemento de salida para cuantizar 6.0 (`relu6_max`) aunque no se use | Todos los parámetros (multiplicadores, rangos y sesgos plegados) son constantes generadas. **Prohibido el punto flotante** en `invocar` (se comprueba en el desensamblado) |
| Producto de 64 bits emulado con comprobaciones de acarreo | Forma suelo de SRDHM, 13 instrucciones [P] |
| 0 instrucciones PIE: MAC escalar con `sext` + `mull` | Kernels PIE en la variante optimizada (§6) |
| Pila de 151 196 B y pesos plegados como inmediatos repartidos por los pasos | Arena explícita (la de TFLM, §7.3) y pesos en `static` alineados, en secciones con nombre |
| Ventana de tiempo distinta (`predict_quantized` con E/S y resolución de 1 ms) | La misma ventana CCOUNT que `Invoke()` (§7.4) |

## 5. Optimizaciones propuestas

Los ahorros son **[H]**: se derivan de los ciclos [M] de la tabla anterior y del c/MAC que el propio ESP-NN alcanza [M] en rutas comparables. Antes de medir, PT3 debe registrar una predicción refutable en un commit, como en el PR #81.

| Id | Optimización | Capas que ataca [M] | Ahorro [H] | Riesgo bit a bit y condición de equivalencia |
|---|---|---|---|---|
| **O1** | SOFTMAX de 2 clases sin reconstruir la tabla. Con depth = 2 la salida solo depende de `d = max − min` ∈ [0, 255]: tabla `[u8; 2]×256` generada en Python con la transcripción exacta de §3.9 | colabnas 82 052 (8,7 %); anas 84 517 (1,9 %) | ≈ 77–82 k por modelo. **La equivalente quizá también gane aquí**: 2 exponenciales frente a 256 | **Nulo**: el dominio entero es de 2¹⁶ pares y se prueba **exhaustivamente** contra la equivalente |
| **O2** | MAX_POOL con C % 4 ≠ 0 en SWAR de 32 bits, o PIE `ee.vmax.s8` con cola | colabnas op2 (C = 2) 123 650 y op6 (C = 6) 18 929 | Con 2–8 c/elem: ≈ 130–140 k (14–15 % de colabnas) | Nulo: el máximo es exacto en cualquier orden. La SWAR con signo requiere la comparación por carril con sesgo `^0x80`: prueba exhaustiva por carril |
| **O3** | CONV 1×1 con C_in % 8 ≠ 0 en PIE: carriles = canales de salida (16 por vector, relleno con pesos 0), entrada difundida (`ee.vldbc.8`), sesgo plegado con $o_x\sum w$ y recuantización por pares (Lema 3/4) | benx13 op5, op6, op9: 4 592 831 (63,6 %) | A 0,8–2 c/MAC (ESP-NN `1x1_batched` mide 0,74–0,95): 0,33–0,83 M → **ahorro ≈ 3,8–4,3 M (52–59 % de benx13)** | Bajo **si** el generador verifica el Lema A y la anchura de QACC por bloque de términos (R1). Prueba: capa a capa contra la equivalente y en la placa |
| **O4** | DW 3×3 con C ∈ {12, 36} en estilo `kxk`: carriles de 16 con relleno, recuantización por pares | benx13 op4, op8: 1 166 029 (16,1 %) | `kxk` mide 1,15–2,5 c/MAC → 0,13–0,27 M; ahorro ≈ 0,9–1,0 M (12–14 %) | Ídem O3 |
| **O5** | Fusionar PAD en el consumidor: padding explícito asimétrico; los taps fuera se omiten | benx13: 9 PAD, 72 659 (1,0 %); además libera arena | ≤ 72 k | Nulo si el valor de relleno = zp de entrada del consumidor. **Verificado en los 9 PAD**: zp_salida del PAD = zp_entrada del consumidor = −128 [P] |
| **O6** | CONV con pocos canales (C_in ∈ {2, 3, 4, 6}): especialización por forma (const generics), *patch* im2col en registros o PIE `accx` y recuantización rápida | colabnas op1, 3, 5, 7: 694 998 (73,8 %, 3,07 c/MAC); anas op1 y benx13 op2 ya están a 0,72 y 0,91 c/MAC | colabnas: a 1–2 c/MAC, 0,23–0,45 M → ahorro 0,25–0,47 M (26–50 %). En anas y benx13, objetivo **paridad**, sin ahorro esperado | Bajo (Lema A). Riesgo de rendimiento: código mayor (I-cache de 32 KB) |
| **O7** | Paridad con ESP-NN en el resto: recuantización con forma suelo y multiplicadores y sesgos plegados precalculados; DW `kxk` y 1×1 por lotes en PIE | anas 3,44 M (79 %); benx13 1,07 M | **Objetivo paridad (0 %)**. Rust puede quedar más lento: es la incógnita principal de anas | Bajo (Proposición de dominio seguro + Lema A) |
| **O8** | ADD con constantes plegadas, escalar optimizado; vectorizar requiere demostrar el SRDHM por carril | benx13: 140 202 (40,6 c/elem) | A 15–25 c/elem: 50–90 k (0,7–1,2 %) | Escalar, nulo. Vectorial: exige la demostración pendiente del PR #86 |
| **O9** | Fusionar los QUANTIZE ±128: la primera capa lee uint8 con `input_offset` = 0 (`w·(x_u8−128+128)`), y el último operador escribe `^0x80` | 6 QUANTIZE: 10–13 k por modelo | ≈ 10 k (1,1 % colabnas) | Nulo: identidad algebraica exacta. En benx13, QUANTIZE→PAD→CONV se fusiona entero (relleno uint8 = 0) |
| O10 | Copiar los pesos a SRAM | Pesos ≤ 52,7 KB, frente a 64 KB de DCache | No estimable: en caliente ya residen en caché | Nulo. Cambia la RAM: se informa como variante aparte, no en la comparación principal |
| O11 | Dos núcleos (reparto por filas de salida) | Todo | No estimable | Nulo. Exige una tarea *worker* en `plataforma.c`. **Variante etiquetada aparte**: TFLM mide en un núcleo (el reparto de ESP-NN está inactivo, PR #86) |

Totales [H], condicionados a que O7 alcance la paridad:

- **colabnas-k2-c3:** 0,47–0,70 M ciclos, frente a 0,94 M (0,50–0,74×);
- **wv-anas-benalla:** ≈ 4,25 M, paridad (0,98×), con riesgo de quedar por encima;
- **wv-benx13:** 1,7–2,4 M, frente a 7,2 M (0,24–0,33×).

La **equivalente** es escalar y no usa PIE, así que se espera [H] que sea varias veces más lenta en las capas donde ESP-NN usa PIE a menos de 1 c/MAC (casi todo anas). Puede ser comparable o mejor en las rutas lentas escalares de ESP-NN (`1x1_fallback`, `dw_s16_chpad`) y en SOFTMAX. No se da cifra: la medirá la Fase III.

## 6. Toolchain y PIE desde Rust

**Toolchain [P]:**

- `rustup toolchain list` → `esp` y `stable-x86_64-pc-windows-msvc`;
- `rustc +esp -vV` → `rustc 1.97.0-nightly (8ea53bcd7 2026-07-08) (1.97.0.0)`, LLVM 21.1.3;
- `cargo 1.97.0-nightly (c980f4866 2026-06-30)`.

El target `xtensa-esp32s3-none-elf` no viene precompilado: se usa `build-std`.

**`nucleo-ffi` hoy [F, PR #85]:**

- crate `neuroyams-lab-idf-ffi`, `crate-type = ["staticlib"]`, `edition = 2024`; perfil *release* con `lto`, `codegen-units = 1`, `opt-level = 2` y `panic = "abort"`;
- `rust-toolchain.toml` → `channel = "esp"`;
- `.cargo/config.toml` → `target = "xtensa-esp32s3-none-elf"` y `build-std = ["core", "alloc"]`.

La compila `idf/herramientas/compilar.ps1:34-41` con `cargo +esp build --release` (:36). `idf/main/CMakeLists.txt:10-19` la enlaza con `add_prebuilt_library` a partir de `NY_NUCLEO_LIB`. El enlace es con GCC 14.2.0 de ESP-IDF v5.5.4 (ABI *windowed*).

**`asm!` con `ee.*`: funciona en compilación [P].** `scripts/fase2/probar_asm_pie.py` → `results/fases/fase2/toolchain/asm-pie.json`:

- genera un `asm!` por cada uno de los **72 mnemónicos PIE** que usa ESP-NN: 67 de los `.S` y 5 que solo están en ensamblador en línea de C;
- compila con `#![feature(asm_experimental_arch)]` y `cargo +esp build --release`: 0 errores;
- desensambla con `xtensa-esp32s3-elf-objdump` (esp-14.2.0_20260121): los 72 mnemónicos se decodifican con el mismo nombre y no hay bytes inválidos.

Incluye `ee.vmulas.s8.qacc`, `ee.vmulas.s8.accx.ld.ip.qup`, `ee.vldbc.8`, `ee.src.q.ld.ip`, `ee.srcmb.s16.qacc`, `ee.st.qacc_*`, `ee.vmax.s8`, `ee.vcmp.*` y `ee.zero.accx`. `rsr.ccount` también ensambla [P]: es la misma instrucción que `esp_cpu_get_cycle_count`.

**Límites:**

- Esto prueba la **codificación** (LLVM y binutils coinciden), no la **semántica en ejecución**.
- QEMU 9.2.2 no emula al menos `ee.vldbc.16` ([Arena en QEMU y ESP32-S3, §3](../model-analysis/mcu-arena-tflm-esp32s3.md)). La corrección de los kernels PIE solo se puede comprobar en la placa.
- `asm_experimental_arch` es inestable y exige el nightly `esp`, que ya se usa.

## 7. Arquitectura de integración

### 7.1 Crates nuevos

| Ruta | Crate | Tipo | Contenido |
|---|---|---|---|
| `firmware/neuroyams-kernels/` | `neuroyams-kernels` | `no_std`, sin `alloc` | `aritmetica` (SRDHM, RDBPOT y MBQM, en sus variantes), `referencia` (los 9 kernels equivalentes), `opt` (kernels optimizados portables) y `opt::pie` (`cfg(target_arch = "xtensa")`, característica `pie`) |
| `firmware/neuroyams-modelos-aot/` | `neuroyams-modelos-aot` | `no_std`, sin `alloc` | Incluye el código generado: `include!(concat!(env!("NY_AOT_DIR"), "/<modelo>/<variante>.rs"))`, con 3 modelos × 2 variantes, y la tabla `MODELOS` |
| `firmware/neuroyams-lab-fw/motor-aot/` | `neuroyams-lab-motor-aot` | `no_std` + `alloc` | `MotorAot`: implementa `nucleo::motor::Motor` sobre `neuroyams-modelos-aot` |
| `scripts/fase2/generar_aot.py` | — | Python (`.tflite-venv`) | Generador AOT (§8) |
| `scripts/fase2/oraculo_builtin_ref.py` | — | Python (`.tflite-venv`) | Fixtures y oráculo (§9) |

`nucleo-ffi` añade como dependencias `neuroyams-lab-motor-aot` (características `equivalente` y `optimizado`) y registra los motores después de `MotorTflm` (`idf/nucleo-ffi/src/lib.rs:426-427`).

### 7.2 Interfaces (firmas cerradas)

```rust
// neuroyams-kernels
pub mod aritmetica {
    pub fn srdhm(a: i32, b: i32) -> i32;                       // fixedpoint.h:328, literal
    pub fn rdbpot(x: i32, exponente: i32) -> i32;              // fixedpoint.h:356
    pub fn mbqm(x: i32, mult: i32, shift: i32) -> i32;         // common.cc:80-87
    pub fn mbqm_menor_que_uno(x: i32, mult: i32, shift: i32) -> i32; // common.h:390-394
    pub fn mbqm_mayor_que_uno(x: i32, mult: i32, shift: i32) -> i32; // common.h:396-400
    pub fn srdhm_suelo(a: i32, b: i32) -> i32;                 // Lema 1; exige !(a == b == i32::MIN)
}
#[derive(Clone, Copy)] pub struct Forma { pub n: u16, pub h: u16, pub w: u16, pub c: u16 }
pub struct Conv<'a> {
    pub stride: (u8, u8), pub dilatacion: (u8, u8), pub pad: (u8, u8), // (arriba, izquierda)
    pub off_entrada: i32, pub off_salida: i32, pub act: (i8, i8),
    pub mult: &'a [i32], pub shift: &'a [i8],                         // por canal de salida
}
pub struct Fc { pub off_entrada: i32, pub off_salida: i32, pub act: (i8, i8), pub mult: i32, pub shift: i8 }
pub struct Pool { pub ventana: (u8, u8), pub stride: (u8, u8), pub pad: (u8, u8), pub act: (i8, i8) }
pub struct Mean { pub zp_entrada: i32, pub zp_salida: i32, pub mult: i32, pub shift: i32 } // sin reescalar por n
pub struct Add { pub off1: i32, pub off2: i32, pub off_salida: i32, pub left_shift: u8,
                 pub m1: i32, pub s1: i32, pub m2: i32, pub s2: i32, pub mo: i32, pub so: i32, pub act: (i8, i8) }
pub struct Softmax { pub mult_entrada: i32, pub left_shift_entrada: i32, pub diff_min: i32 }
pub mod referencia {
    use super::*;
    pub fn conv2d(p: &Conv, fe: Forma, e: &[i8], fw: Forma /*OHWI*/, w: &[i8], b: &[i32], fs: Forma, s: &mut [i8]);
    pub fn depthwise(p: &Conv, dm: u16, fe: Forma, e: &[i8], fw: Forma /*1HWC*/, w: &[i8], b: &[i32], fs: Forma, s: &mut [i8]);
    pub fn fully_connected(p: &Fc, e: &[i8], w: &[i8], b: &[i32], s: &mut [i8], profundidad: usize, salidas: usize);
    pub fn max_pool(p: &Pool, fe: Forma, e: &[i8], fs: Forma, s: &mut [i8]);
    pub fn mean_hw(p: &Mean, fe: Forma, e: &[i8], s: &mut [i8]);   // ejes [1,2], keep_dims = 0
    pub fn add(p: &Add, a: &[i8], b: &[i8], s: &mut [i8]);
    pub fn pad(fe: Forma, e: &[i8], pad_hw: [(u8, u8); 2], fs: Forma, s: &mut [i8], valor: i8);
    pub fn requantize_u8_s8(e: &[u8], s: &mut [i8], mult: i32, shift: i32, zp_e: i32, zp_s: i32);
    pub fn requantize_s8_u8(e: &[i8], s: &mut [u8], mult: i32, shift: i32, zp_e: i32, zp_s: i32);
    pub fn softmax(p: &Softmax, filas: usize, profundidad: usize, e: &[i8], s: &mut [i8]);
}

// neuroyams-modelos-aot (código generado + tipos comunes)
#[derive(Clone, Copy)] pub struct Rango { pub ini: u32, pub len: u32 }
pub struct InfoModelo {
    pub nombre: &'static str,             // = nombre_dispositivo del contrato del LAB
    pub variante: &'static str,           // "equivalente" | "optimizada"
    pub sha256_tflite: [u8; 32], pub sha256_pesos: [u8; 32],
    pub arena_bytes: u32, pub scratch_bytes: u32,
    pub entrada: Rango, pub salida: Rango,
    pub forma_entrada: &'static [usize], pub forma_salida: &'static [usize],
    pub escala_entrada: f64, pub zp_entrada: i64, pub escala_salida: f64, pub zp_salida: i64,
    pub operadores: &'static [&'static str],   // nombres de los pasos ejecutados (con fusiones, "PAD+DEPTHWISE_CONV_2D")
}
pub trait Perfil { fn inicio(&mut self, paso: u16); fn fin(&mut self, paso: u16); }
pub struct EntradaModelo {
    pub info: &'static InfoModelo,
    pub invocar: fn(arena: &mut [u8]),                       // sin perfil: lo que se cronometra
    pub invocar_perfil: fn(arena: &mut [u8], p: &mut dyn Perfil),
}
pub static MODELOS_EQUIVALENTE: [EntradaModelo; 3];
pub static MODELOS_OPTIMIZADO: [EntradaModelo; 3];
// Precondiciones de invocar: arena.len() >= arena_bytes + scratch_bytes y arena alineada a 16 B.

// motor-aot
pub trait FuenteArena { fn tomar(&mut self) -> Option<&'static mut [u8]>; }   // arena compartida (§7.3)
pub struct MotorAot<A: FuenteArena> { /* nombre, tabla, arena, activo, perfil, sha_dispositivo */ }
impl<A: FuenteArena> MotorAot<A> {
    pub fn new(nombre: &'static str, modelos: &'static [EntradaModelo], arena: A,
               sha_blob: fn(&str) -> Option<[u8; 32]>) -> Self;
}
impl<A: FuenteArena> Motor for MotorAot<A> { /* nombre, tipo = "neuronal", modelos, configurar, inferir, memoria, por_operador */ }
```

Detalles:

- **Alias de la arena.** El código generado obtiene los tramos con un ayudante `fn tramos(arena, e: Rango, s: Rango) -> (&[i8], &mut [i8])`, que usa `split_at_mut` y hace `assert!` de que no se solapan. En la variante optimizada, los kernels *in situ* reciben un solo `&mut`.
- **Reinterpretación u8↔i8:** con `core::slice::from_raw_parts`, que tiene la misma disposición.

### 7.3 Arena y C: cambios mínimos en el firmware del LAB

La DRAM está al límite: 256 KiB de arena desbordan `dram0_0_seg` (`idf/main/CMakeLists.txt:81`). Por eso los motores Rust **reutilizan `g_arena`** (240 KiB, alineada a 16 B, en la RAM interna; `ny_tflm.cc:77`). Así tienen la misma región de memoria que TFLM y no añaden `.bss`. Se añaden al final de `NyPlataformaC`, en `ny_plataforma.h` y en su réplica `#[repr(C)]` de `nucleo-ffi/src/lib.rs`, a la vez:

```c
uint8_t *(*arena_compartida)(size_t *n);   /* ny_tflm_liberar() + devuelve g_arena y NY_ARENA_BYTES */
void (*sha256)(const uint8_t *p, size_t n, uint8_t out[32]);   /* mbedtls_sha256 */
size_t (*pila_marcar)(void);               /* pinta la pila libre de la tarea con 0xA5; devuelve el SP */
size_t (*pila_pico)(size_t sp_ref);        /* bytes usados por debajo de sp_ref desde el marcado */
```

Requisitos:

- `ny_tflm_liberar()` en `ny_tflm.cc` llama a `Destruir()` y deja `g_interprete = nullptr`. Después, `tflm_invocar` devuelve `NY_E_NO_PREPARADO` (`ny_tflm.cc:230`) y `tflm-esp-nn` se reprepara en su `CONFIGURAR`.
- `pila_*` usa `esp_cpu_get_sp()` y `pxTaskGetStackStart(NULL)`. PT2 debe comprobar su disponibilidad en IDF v5.5.4.
- No se toca TFLM, ESP-NN ni ESP-IDF: solo el *glue* del firmware.

### 7.4 Medición de ciclos: la misma ventana que TFLM

TFLM mide, en `ny_tflm_invocar` (`ny_tflm.cc:229-242`): `memcpy` de la entrada **fuera**, `c0 = esp_cpu_get_cycle_count()`, `Invoke()` y `c1`. `MotorAot::inferir` hace lo mismo:

1. Copia la entrada a `arena[entrada]` fuera de la ventana.
2. `c0 = rsr.ccount`, `invocar(arena)` y `c1 = rsr.ccount`; `ciclos_motor = c1 − c0`.
3. Copia la salida fuera de la ventana.

Condiciones comunes a los tres motores:

- la ventana incluye los QUANTIZE, igual que en TFLM;
- las tres implementaciones están en el mismo binario, la misma tarea y el mismo núcleo, con la misma arena, la misma caché (`sdkconfig.defaults`: DCache de 64 KB) y la misma flash QIO a 80 MHz;
- en el modo `inspeccion`, `invocar_perfil` registra CCOUNT por paso, igual que el `MicroProfiler` de TFLM (`ny_tflm.cc:84-101`);
- la sesión ya mide, además, los ciclos de la llamada completa (`sesion.rs:591-605`).

### 7.5 Protocolo v1: cambios mínimos y retrocompatibles

- **Sin cambio de `VERSION`.** `CONFIGURAR` ya selecciona el motor por nombre (`sesion.rs:456`), e `IDENTIDAD.motores` e `IDENTIDAD.modelos` ya llevan motor, nombre y SHA (`sesion.rs:112-150`). Los motores nuevos aparecen solos.
- **Único campo nuevo:** `memoria.pila_bytes`, opcional, en `JMemoria` (`sesion.rs:171-180`), a `null` si no se mide. PT2 actualiza `docs/lab/protocolo-usb.md` y verifica que la aplicación ignora las claves que no conoce. El cliente lee diccionarios con `.get()` (`lab/neuroyams_lab/motores.py:189-202`).
- **Componentes:** `IDENTIDAD.componentes` añade `rustc_esp` y `generador_aot` (versión y commit) y `aot_<modelo>_pesos` (el SHA-256 calculado en el dispositivo).
- **Memoria del motor (`MemoriaMotor`):** `arena_total` = NY_ARENA_BYTES, `arena_bytes` = `arena_bytes` del plan, `scratch_bytes` = `scratch_bytes` del plan y `persistente_bytes` = 0. En Rust, los multiplicadores viven en la flash.

### 7.6 SHA-256 del modelo

- **Al generar:** el SHA-256 del `.tflite` debe coincidir con `lab/modelos/<id>.json` → `sha256`; si no, el generador aborta. Se emiten `SHA256_TFLITE` y `SHA256_PESOS` (sobre el `pesos.bin` exacto).
- **En el dispositivo:**
    - `MotorAot::modelos()` informa `sha256 = SHA256_TFLITE` **solo si** coincide con el SHA que el firmware calculó sobre el blob embebido del mismo nombre (`tflm_modelo(i).sha256`, calculado en `ny_tflm.cc:177` y servido en `:188-194`). Así la comprobación de contrato de la aplicación (`motores.py:131-136`) funciona sin cambios.
    - Además, al arrancar se calcula `sha256(pesos estáticos)` y se publica en `componentes`.
    - Si alguno no coincide, el modelo se anuncia con `sha256: null` y un `LOG`.

### 7.7 Tamaño del binario y RAM

- **Flash y RAM estática:** builds diferenciales con el mismo `sdkconfig` y `idf.py size --format json2`:
    - B0: solo los motores de diagnóstico, con la característica `sin-tflm` y la opción de CMake `NY_CON_TFLM=OFF`;
    - B1: + `tflm-esp-nn`;
    - B2: + `rust-equivalente`;
    - B3: + `rust-optimizado`.

  Los deltas de `.text` + `.rodata` (flash) y de `.data` + `.bss` (DRAM) atribuyen el tamaño a cada motor. Los blobs `.tflite` de los 3 modelos cuentan en TFLM; los pesos generados, en Rust, porque cada uno lleva su copia. Los pesos van en secciones `.rodata.ny_aot.<modelo>`, que se suman también con `xtensa-esp32s3-elf-size -A`.
- **Arena:** TFLM informa de `arena_used_bytes`; Rust, de `arena_bytes + scratch_bytes`.
- **Pila:** `memoria.pila_bytes`, con el mismo método de pintado para los tres motores. El pintado se hace fuera de la ventana de CCOUNT.

## 8. Generador AOT (`scripts/fase2/generar_aot.py`)

- **Lenguaje:** Python, en `.tflite-venv`. Reutiliza el esquema de TFLite como `inventariar_fase2.py` y `scripts/vision/planificador_tflm.py`. Se descarta `build.rs`: exigiría un *parser* de flatbuffers en Rust y acceso al `.tflite` en cada `cargo build`.
- **Uso:**

  ```text
  python -I scripts/fase2/generar_aot.py --lab <NEUROYAMS-LAB> --contratos <lab/modelos> --modelos colabnas-k2-c3,wv-anas-benalla,wv-benx13 --variante equivalente|optimizada|ambas --salida <NY_AOT_DIR>
  ```

- **Salida por modelo** (`<salida>/<modelo>/`):
    - `equivalente.rs` y `optimizada.rs`: constantes, plan e `invocar`;
    - `pesos-<variante>.bin`: pesos y sesgos en el orden de los kernels, cada tramo alineado a 16 B. Se incluye con `include_bytes!` dentro de un `#[repr(C, align(16))]`;
    - `manifiesto-<variante>.json`: SHA del `.tflite` y de los pesos, versión y commit del generador, y por paso los operadores TFLite cubiertos, las formas, los rangos de la arena, los multiplicadores y las precondiciones verificadas (Lema A, dominio de la recuantización rápida y zp de relleno).
- **Dónde no se escribe:** **fuera del repositorio** (`NY_AOT_DIR`, por defecto `NEUROYAMS-LAB/tmp-fase2/aot`). Los `.tflite` no se copian al repositorio (`idf/main/modelos.S:1-4`), y los pesos generados son una copia de su contenido. La reproducibilidad la dan los SHA y el determinismo: dos ejecuciones deben producir los mismos bytes.
- **Plan de memoria:**
    - *equivalente*: los *offsets* del `GreedyMemoryPlanner` de TFLM (`planificador_tflm.arena_tflm`), alineados a 16 B. Da la misma *head* que TFLM sin scratch (15 008 / 30 016 / 45 072 B). Los kernels de referencia no usan scratch; el acumulador de MEAN es un `[i32; C]` en la pila, con C ≤ 64.
    - *optimizada*: el mismo planificador sobre el grafo ya fusionado (sin PAD ni QUANTIZE), con los búferes de scratch como pseudotensores de vida de un paso.
- **Dónde viven los pesos:**
    - por defecto, `static` en `.rodata` → flash (DROM con caché), como el flatbuffer de TFLM;
    - la variante O10 (`--pesos-sram`) los coloca en `.data` (DRAM) y se mide aparte.
- **Disposición de los pesos:**
    - *equivalente*: la de TFLite (OHWI, 1HWC y OI);
    - *optimizada*: reordenada por kernel (bloques de 16 canales de salida con relleno a 0, por ejemplo). Es una permutación con ceros; el Lema A garantiza la exactitud.
- **Sesgos plegados** (optimizada): $b'_c = b_c + o_x\sum_k w_{ck}$, en int64 en Python, con un `assert` de que cabe en int32. Si la capa tiene padding, no se pliega: los taps omitidos no aportan $o_x w$. En ese caso se pliega solo en el interior y los bordes se corrigen, o no se pliega.
- **Prohibiciones:** el código generado no contiene `f32`/`f64` en `invocar`, ni bucles sobre operadores interpretados en tiempo de ejecución, ni `alloc`.

## 9. Plan de pruebas

**Fixtures** (`scripts/fase2/oraculo_builtin_ref.py`, en `.tflite-venv`):

- **Sintéticas, en el repositorio** (`results/fases/fase2/fixtures/`), por modelo:
    - 32 entradas uint8: todo 0, todo 255, damero 0/255, gradientes horizontal y vertical, canal único a 255 y 26 uniformes con las semillas 0..25;
    - salida de `tf.lite.Interpreter(..., experimental_op_resolver_type=BUILTIN_REF, experimental_preserve_all_tensors=True, num_threads=1)`;
    - SHA-256 de **cada tensor intermedio** (`intermedios.json`, por índice de tensor).

  Los tensores intermedios completos no se versionan: se escriben en `NY_FIXTURES_DIR`.
- **Wake Vision, fuera del repositorio:** 500 imágenes de `NEUROYAMS-LAB/datasets/wake-vision/test`, preprocesadas con el protocolo `zoo` (`scripts/vision/evaluar_wake_vision.py:82-85`). Se escriben en `NY_FIXTURES_WV`, identificadas solo por el SHA-256 de los bytes del tensor. **Nunca** se imprimen ni se versionan nombres de archivo ni imágenes. El repositorio solo guarda agregados: conteos y tasas de igualdad.

**Host** (`cargo test`, en el host x86_64):

1. Aritmética: `srdhm`, `rdbpot` y `mbqm*` frente a una transcripción en Python (`scripts/fase2/oraculo_aritmetica.py`). Bordes: `INT32_MIN`, ±2³⁰, `shift` ∈ [−31, 7] y exponentes de 0 a 31, más 10⁶ casos aleatorios con semilla fija.
2. Modelos: 3 modelos × 32 sintéticas. La salida debe ser idéntica y el SHA de cada intermedio también, en la variante equivalente.
3. Comparación capa a capa **cuando falla**: con `NY_FIXTURES_DIR`, el test vuelca el primer tensor discrepante (índice, operador, número de bytes distintos y máximo |Δ|).
4. Wake Vision: 3 × 500, salida idéntica (`#[ignore]` sin `NY_FIXTURES_WV`).
5. Exhaustivas:
    - SOFTMAX [1,2]: 65 536 pares;
    - MAX_POOL SWAR: las 2¹⁶ combinaciones de cada par de carriles;
    - QUANTIZE: 256 valores.
6. Determinismo del generador (dos ejecuciones, mismos bytes) y SHA.
7. Compilación para `xtensa-esp32s3-none-elf` (`cargo +esp build --release`). Después, un desensamblado sin `__divsf3`, `__mulsf3`, `__adddf3`, `__muldi3` ni `__divdi3` ni instrucciones de coma flotante (`*.s`) en el `.text` de kernels y modelos.

**Regla:** si la equivalente discrepa de `BUILTIN_REF`, **no se relaja la tolerancia (0)**. Se localiza la capa, se registra el hallazgo y se contrasta con TFLM. Si TFLite 2.15.1 y TFLM discreparan entre sí, sería un hallazgo nuevo que habría que documentar.

**Placa** (Fase III, PT4):

- las mismas 32 sintéticas y las 500 de Wake Vision a través del protocolo;
- cada motor se compara byte a byte con `BUILTIN_REF` y los motores entre sí;
- los kernels PIE pasan además una autoprueba en la placa (PT3.4) antes de la Fase III, porque QEMU no los emula.

## 10. Criterios de aceptación

**Fase II:**

| Criterio | Equivalente | Optimizada |
|---|---|---|
| Bit a bit en el host frente a `BUILTIN_REF`: 3 × 32 sintéticas, salida | 100 % idéntica | 100 % idéntica |
| Intermedios (SHA por tensor) | 100 % idénticos | Idénticos en todos los tensores que existan tras las fusiones |
| 3 × 500 de Wake Vision (fuera del repositorio) | 100 % idéntica | 100 % idéntica |
| Pruebas exhaustivas y de aritmética | Verdes | Verdes, más las precondiciones del manifiesto |
| Compilación `xtensa-esp32s3-none-elf` (*release*) | Sí, sin coma flotante ni divisiones de 64 bits | Sí, ídem, con la característica `pie` |
| Ejecución de los kernels PIE | — | Autoprueba en la placa (PT3.4), condición previa a la Fase III |

**Fase III** (en el firmware del LAB, con los tres motores en el mismo binario):

| Medida | Criterio |
|---|---|
| Equivalencia | N = 32 sintéticas + 500 de Wake Vision por modelo y motor. 0 bytes distintos frente a `BUILTIN_REF` y entre motores |
| Exactitud | Top-1 sobre las 500 etiquetadas, con intervalo de Wilson (`evaluar_wake_vision.wilson`). Idéntica entre motores por construcción, y se verifica |
| Latencia | `ciclos_motor`, mediana de k = 11 invocaciones (la primera se informa aparte como fría), en 8 entradas y 2 arranques. Dispersión (máx − mín)/mediana ≤ 2 %; si no, se repite y se marca. Se informa el cociente Rust/TFLM sin umbral de superioridad, y se contrasta con la predicción de PT3.0 |
| Memoria | Arena (TFLM `arena_used_bytes` frente a Rust `arena + scratch`), `pila_bytes` y deltas de `.data` + `.bss` (B0–B3). Debe caber: arena ≤ NY_ARENA_BYTES y pila ≤ 16 384 − 1 024 B |
| Flash | Deltas de `.text` + `.rodata` de B0–B3, incluidos los blobs y los pesos |
| Atribución | Ciclos por paso (`inspeccion`). La suma de los pasos ≈ el total, y se informa la sobrecarga del perfilador |

## 11. Paquetes de trabajo

```mermaid
graph LR
  PT11[PT1.1 kernels equivalentes] --> PT14[PT1.4 integración host + xtensa]
  PT12[PT1.2 generador AOT] --> PT14
  PT13[PT1.3 oráculo y fixtures] --> PT14
  PT14 --> PT22[PT2.2 motor-aot]
  PT21[PT2.1 glue C y FFI] --> PT22
  PT22 --> PT23[PT2.3 app y builds diferenciales]
  PT14 --> PT3[PT3.0-3.3, 3.5 optimizaciones portables]
  PT3 --> PT34[PT3.4 kernels PIE + autoprueba en placa]
  PT22 --> PT34
  PT4[PT4 arnés Fase III] --> F3[Ejecución Fase III]
  PT23 --> F3
  PT34 --> F3
```

**En paralelo desde el inicio:** PT1.1, PT1.2, PT1.3, PT2.1 y PT4, porque las interfaces de la §7.2 están cerradas. Dentro de PT3, PT3.1, PT3.2, PT3.3 y PT3.5 son independientes entre sí.

**Precondición de PT2:** el PR #85 integrado en `main`, o PT2 rebasado sobre su rama.

### PT1: kernels y generador equivalentes, con pruebas en el host (`programador`)

| PT | Archivos | Interfaz | Aceptación |
|---|---|---|---|
| PT1.1 | `firmware/neuroyams-kernels/{Cargo.toml, src/lib.rs, src/aritmetica.rs, src/referencia/*.rs}`, `tests/aritmetica.rs`; `scripts/fase2/oraculo_aritmetica.py` | `aritmetica::*`, `referencia::*` y los tipos de la §7.2 | Prueba 1 de la §9 verde; `cargo +esp build` verde; sin `unsafe` salvo la reinterpretación u8/i8 |
| PT1.2 | `scripts/fase2/generar_aot.py`, `firmware/neuroyams-modelos-aot/{Cargo.toml, src/lib.rs}` | CLI de la §8; `InfoModelo`, `EntradaModelo` y `MODELOS_EQUIVALENTE` | Genera los 3 modelos; determinista; aborta si no coincide el SHA; manifiestos con precondiciones |
| PT1.3 | `scripts/fase2/oraculo_builtin_ref.py`, `results/fases/fase2/fixtures/` (sintéticas, SHA de intermedios) | `--modelos`, `--sinteticas 32`, `--wake-vision N --salida-wv <fuera del repositorio>` | 3 × 32 fixtures; las de Wake Vision sin nombres; el registro solo con agregados |
| PT1.4 | `firmware/neuroyams-modelos-aot/tests/{modelos.rs, wake_vision.rs}` | `NY_AOT_DIR`, `NY_FIXTURES_DIR` y `NY_FIXTURES_WV` | Pruebas 2–4, 6 y 7 de la §9 verdes para la **equivalente** |

### PT2: integración en el firmware y la aplicación del LAB (`programador`, **sin flashear** hasta que se reserve COM12)

| PT | Archivos | Interfaz | Aceptación |
|---|---|---|---|
| PT2.1 | `idf/main/{ny_plataforma.h, ny_tflm.cc, plataforma.c}`, `idf/nucleo-ffi/src/lib.rs` (réplica `repr(C)`) | Los 4 punteros nuevos y `ny_tflm_liberar` (§7.3) | `idf.py build` verde; las pruebas de `nucleo` y `protocolo` verdes |
| PT2.2 | `firmware/neuroyams-lab-fw/motor-aot/`, `nucleo/src/{motor.rs, sesion.rs, plataforma.rs}` (`pila_bytes`, `Plataforma::pila_*` con `None` por defecto), registro en `nucleo-ffi` | `MotorAot`, `FuenteArena` | Prueba de sesión en el host con una `FuenteArena` simulada: `IDENTIDAD` lista los 2 motores nuevos; `CONFIGURAR` + `INFERIR` producen la salida del fixture; `ciclos_motor` presente |
| PT2.3 | `idf/herramientas/compilar.ps1` (paso 0: `generar_aot.py`; opción `-Variante B0..B3`), `idf/main/CMakeLists.txt` (`NY_CON_TFLM`), `lab/neuroyams_lab/{validacion_modelos.py, presentacion.py}` (`--motor`) y `docs/lab/protocolo-usb.md` | Builds B0–B3 | Los 4 builds compilan; tabla de tamaños; la aplicación ofrece los 3 motores; simulador y pruebas del LAB verdes |

### PT3: optimizaciones (`programador`; PT3.4, `investigador` o `cientifico` para las demostraciones de carriles)

| PT | Contenido | Aceptación |
|---|---|---|
| PT3.0 | Predicción refutable por modelo y motor (ciclos y memoria), con intervalos, en `results/fases/fase2/prediccion-fase3.json`. Commit **antes** de medir | Commit existente antes de la primera medición de la Fase III |
| PT3.1 | O1 SOFTMAX por tabla `d`, O9 fusión de QUANTIZE | Exhaustiva de 65 536 pares + §9 para la optimizada |
| PT3.2 | O5 fusión de PAD, O2 MAX_POOL SWAR | §9 + exhaustiva por carril; precondición de zp en el manifiesto |
| PT3.3 | O7 escalar: SRDHM suelo, sesgo plegado, multiplicadores constantes y especialización por forma (O6, escalar) | §9; precondiciones (Lema A y dominio) verificadas por capa en el manifiesto |
| PT3.4 | Kernels PIE (O3, O4 y O6/O7 vectoriales) con `asm!`; modelo de carriles en Rust portable para el host; autoprueba en la placa (binario aparte o modo del motor) con kernel PIE frente a referencia en formas y parámetros aleatorios y extremos | Compila; el modelo de carriles es igual a la referencia en el host; 0 discrepancias en la autoprueba en la placa; anchura de QACC citada del TRM |
| PT3.5 | O8 ADD escalar | §9 |
| PT3.6 (opcional) | O10 pesos en SRAM y O11 dos núcleos, como variantes etiquetadas | Se miden aparte; no entran en la comparación principal |

### PT4: arnés de la Fase III (`programador`; se puede desarrollar con el simulador y el motor `tflm-esp-nn`)

- **Archivos:** `scripts/fase2/arnes_fase3.py` y `scripts/fase2/informe_fase3.py`.
- **Medición:**
    1. Usa `lab/neuroyams_lab/cliente.py` y `MotorDispositivo` para conectar a COM12 o al simulador.
    2. Por cada motor de {`tflm-esp-nn`, `rust-equivalente`, `rust-optimizado`} y cada modelo: `CONFIGURAR` en `benchmark` y luego en `inspeccion`; envía las fixtures y ejecuta `INFERIR` con `repeticiones = 11`.
    3. Compara con `BUILTIN_REF`.
- **Salidas:**
    - `results/fases/fase3/<fecha>/medidas.csv` (fila por motor × modelo × entrada × repetición);
    - `resumen.csv`;
    - `equivalencia.csv`;
    - `memoria.csv`;
    - `procedencia.json` (commits, SHA, IDENTIDAD completa y `sdkconfig`);
    - SVG de latencias y memoria;
    - `informe.md`.

  Ningún nombre de imagen privada en ninguna salida.
- **Protocolo de la placa:** reserva de COM12 por canal entre agentes, respaldo de la flash y restauración, como en el PR #79.
- **Aceptación:**
    - ejecución completa contra el simulador;
    - con la placa, los criterios de la Fase III de la §10.

## 12. Riesgos principales

| Id | Riesgo | Mitigación |
|---|---|---|
| R1 | Semántica PIE no verificada en ejecución: anchura y saturación de QACC en modo s8, alineación de `ee.vld.128`. QEMU no emula todo PIE | Modelo de carriles en el host; bloques de términos acotados por el Lema A; autoprueba en la placa (PT3.4); citar el TRM |
| R2 | Divergencia entre `BUILTIN_REF` (TF 2.15.1) y TFLM en algún caso no cubierto por F1 (32 casos). Las fuentes leídas coinciden en los 9 operadores | 3 × 500 de Wake Vision en el host; regla de no relajar la tolerancia; registro del hallazgo |
| R3 | DRAM al límite | Arena compartida (§7.3); builds diferenciales B0–B3 que detectan desbordes |
| R4 | Comparación injusta: ventana, perfilador, disposición del binario | Misma ventana y mismo binario (§7.4); el TFLM de la Fase III se mide en este firmware, y la Fase I solo sirve de control de cordura (alerta si difiere > 2 %) |
| R5 | Crecimiento de código por especialización (I-cache de 32 KB) | Deltas de `.text` por build; limitar la monomorfización a las formas presentes |
| R6 | Toolchain nightly y `asm_experimental_arch` inestable | `rust-toolchain.toml` fijo en `esp`; `rustc_esp` en `IDENTIDAD.componentes` |
| R7 | Pesos generados fuera del repositorio | SHA en el manifiesto y en el dispositivo; generador determinista |
| R8 | PR #85 integrado | PT2 se rebasa sobre `main` cuando se integre |
| R9 | Equivalencia de las fusiones (PAD, QUANTIZE, sesgo plegado con padding) | Precondiciones verificadas por el generador y escritas en el manifiesto; tests de intermedios |

## 13. Limitaciones

- Ningún ahorro de la §5 se ha medido: son hipótesis [H] condicionadas a la paridad de O7.
- No se ha leído el TRM del ESP32-S3 para la anchura de los carriles de QACC en modo s8.
- La prueba PIE es solo de codificación.
- Las fuentes de TFLite 2.15.1 se leyeron del tag público, no de un clon local; deben clonarse si PT1 necesita citarlas en commits.
- Las funciones de IDF `pxTaskGetStackStart` y `esp_cpu_get_sp` no se han comprobado en v5.5.4.
- No se ha medido ni flasheado nada: COM12 lo usaba otra tarea.

## 14. Reproducción

```text
# Inventario (en .tflite-venv)
python -I scripts/fase2/inventariar_fase2.py --lab D:/investigacion/NEUROYAMS-LAB --salida results/fases/fase2/inventario
# Cruce con la Fase I (Python de la biblioteca estándar)
python -I scripts/fase2/evidencia_fase1.py --inventario results/fases/fase2/inventario/operadores.csv \
    --placa results/fases/fase1/fase1-3chan-placa --salida results/fases/fase2/inventario
# Prueba de asm! con PIE (cargo +esp y binutils de ESP-IDF)
python -I scripts/fase2/probar_asm_pie.py --esp-nn D:/investigacion/NEUROYAMS-LAB/upstream/esp-nn \
    --binutils C:/Espressif/tools/xtensa-esp-elf/esp-14.2.0_20260121/xtensa-esp-elf/bin \
    --trabajo <temporal> --salida results/fases/fase2/toolchain/asm-pie.json
```

`results/fases/fase2/toolchain/srdhm-xtensa.txt` contiene la fuente y el desensamblado de la prueba de SRDHM. Se generó a mano con `cargo +esp build --release` y `xtensa-esp32s3-elf-objdump -d`, como se describe en su cabecera.
