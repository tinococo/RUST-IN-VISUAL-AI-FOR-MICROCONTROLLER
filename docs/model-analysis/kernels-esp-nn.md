# Kernels de ESP-NN en ESP32-S3: bucles internos, coste estático y recuantización

**Fecha:** 5 de diciembre de 2026. **Autor:** el agente de apoyo (subagente científico); revisado, corregido y completado por el agente de apoyo (1chan) el mismo día (sección «Verificación independiente»). **Base:** ESP-NN `9f16d67ff3fd238976f39904f8afcd8f6a1f43f6`, TFLite Micro `c30ea54c`, ESP-IDF v5.5.4 (solo cabeceras), GCC 16.1 y binutils 2.46 (`xtensa-esp32s3-elf`). **Complementa:** el [despacho por capa](despacho-esp-nn.md), que decide qué kernel ejecuta cada capa. Este documento no repite ese análisis: estudia qué hace cada kernel por dentro.

## Resumen

- **Conv 1×1, ruta `mult8` (`.S`):** el bucle interno tiene 19 instrucciones para 128 MAC (16 canales de entrada × 8 posiciones × 1 canal de salida), es decir, 6,74 MAC por instrucción. Con el epílogo y la recuantización, el coste por canal de salida y tesela de 8 posiciones es de $19(C/16-1)+106$ instrucciones para $8C$ MAC: 3,14 MAC por instrucción con $C=64$.
- **Conv 1×1, ruta ACCX (C con ensamblador en línea):** $26+2\,n_{blk}$ instrucciones por par de posiciones, con $n_{blk}=C/16\le 6$, para $32\,n_{blk}$ MAC, incluidas la recuantización y la escritura. Con $C=64$ son 34 instrucciones para 128 MAC, 17 instrucciones por salida.
- **Depthwise 5×5 (`kxk`):** el bucle MAC tiene 64 instrucciones para 400 MAC (25 tomas × 16 canales), 6,25 MAC por instrucción. El camino completo de un par de píxeles × 16 canales tiene 688 instrucciones para 800 MAC, porque la recuantización consume el 68 % de las instrucciones (466 de 688). Con 3×3 son 618 instrucciones para 288 MAC.
- **Depthwise 7×7 (ruta s16):** 3 instrucciones para 8 MAC por toma, con unas 27 de sobrecoste por fila del filtro; el total estimado es de unas 640 instrucciones por píxel y grupo de 8 canales (392 MAC).
- **Recuantización:** todas las variantes que ejecutan los kernels dominantes en la configuración por defecto son **bit a bit iguales** a `MultiplyByQuantizedMultiplier` de TFLM con doble redondeo si $\lvert x\,2^{ls}\rvert<2^{30}$. Ese dominio lo cumplen 115 552 de los 115 553 canales con multiplicador no nulo de los 18 modelos, y el canal restante tampoco puede discrepar. Los 2150 canales con multiplicador nulo y los 74 de **multiplicador negativo** (escalas de peso negativas en mcunet-in3) también coinciden (ver «Verificación independiente»). La igualdad está demostrada abajo y la emulación da **0 discrepancias** en 2,7 millones de casos realistas por variante. Las únicas diferencias aparecen cuando $\lvert x\,2^{ls}\rvert \ge 2^{30}$ o cuando $x\,2^{ls}=m=-2^{31}$. Un predicado exacto explica el 100 % de los casos discrepantes.
- **Conv 1×1, ruta `1x1_fallback` (`esp_nn_conv_s8_1x1`; añadido el 6 de diciembre de 2026, PR #77).** Su bucle interno no es `dot_s8` ni otra rutina del PR #61. Cada grupo de 8 canales × 8 posiciones gasta 47 instrucciones para 64 MAC, porque incluye una llamada a `memcpy` de la ROM. Cada salida cuesta unas 73 instrucciones de recuantización escalar exacta. Con la calibración en los ciclos medidos de micronets-vww2-oficial (F2), predice entre 3,84 y 4,03 ciclos/MAC para las 17 capas de esta ruta en micronets-vww4-oficial. Ver [«Ruta `esp_nn_conv_s8_1x1`»](#ruta-esp_nn_conv_s8_1x1-1x1_fallback).

## Tipo de evidencia

| Clave | Tipo | Qué cubre |
|---|---|---|
| (a) | Lectura de la fuente de ESP-NN y TFLM | Semántica declarada, condiciones de despacho y comentarios de los autores |
| (b) | Desensamblado de objetos compilados aquí | Instrucciones, MAC y bytes por iteración: recuento **estático**, no ciclos |
| (c) | Emulación en host (Python y numpy) de la aritmética entera | Equivalencia numérica de la recuantización |
| (d) | No medido | Ciclos, latencias y bloqueos del pipeline, caché, PSRAM, doble núcleo y ejecución en ESP32-S3 |

Nada de este documento es una medición en el dispositivo. Un recuento de instrucciones no equivale a ciclos: las instrucciones `ee.*` con carga fusionada, `mull`/`mulsh` y los accesos a memoria tienen latencias distintas que aquí no se consultaron.

## Método

### Compilación (b)

`scripts/vision/compilar_kernels_esp_nn.sh` compila 15 fuentes de ESP-NN para ESP32-S3 sin tocar `upstream/`. Los objetos van a un directorio temporal y en `results/runtime/kernels-esp-nn/desensamblado/` solo quedan los desensamblados (`objdump -d -r`), `compilacion.log` y `simbolos.txt`.

- **Fuentes `.S`:** `-O2 -mlongcalls`.
- **Fuentes `.c`:** las banderas privadas del componente para ESP32-S3 según `CMakeLists.txt` (`-O2 -mlongcalls -fno-unroll-loops -Wno-unused-function -Werror=vla`) más las globales de ESP-IDF (`-std=gnu17 -ffunction-sections -fdata-sections`).
- **`sdkconfig.h` mínimo**, forzado con `-include`. Define `CONFIG_IDF_TARGET_ESP32S3`, `CONFIG_IDF_TARGET_ARCH_XTENSA`, `CONFIG_NN_OPTIMIZED` y `CONFIG_ESP32S3_DATA_CACHE_SIZE=0x10000` (como el `bench_app`). `CONFIG_NN_SKIP_NUDGE` queda sin definir, que es su valor por defecto en `Kconfig.projbuild:35-38`. La variante `mqm_asm_skip_nudge` se compila aparte con `-DSKIP_NUDGE` para comparar.
- **Cabeceras de ESP-IDF v5.5.4:** solo `esp_nn_conv_esp32s3.c` las necesita.
- **Resultado:** 15 de 15 objetos sin errores ni advertencias. Los SHA-256 truncados están en `compilacion.log`, por ejemplo `conv_s8_mult8_1x1 0f35527c534a6bd6`, `dw_s8_kxk be43023f0a5dd28d` y `mqm_ver1_asm f9e43de7330452ba`.

Hasta llegar a ese resultado se corrigieron tres errores de compilación, todos en la reproducción del entorno y no en ESP-NN:

1. `implicit declaration of function 'esp_nn_dot_s8_unaligned_esp32s3'`: faltaba `sdkconfig.h`. Se corrigió con `-include`.
2. `fatal error: esp_memory_utils.h: No such file or directory`: se corrigió añadiendo las rutas de componentes de ESP-IDF.
3. `unknown type name '__FILE'`: lo provocaba `newlib/platform_include`, que entraba en conflicto con el newlib del toolchain. Se corrigió quitando esa ruta.

### Recuento de bucles (b)

`scripts/vision/analizar_bucles_esp_nn.py` lee los desensamblados y clasifica cada instrucción según estas tablas:

| Instrucciones | MAC o bytes contados |
|---|---|
| `ee.vmulas.s8.*` | 16 MAC |
| `ee.vmulas.s16.*`, `ee.vsmulas.s16.*` | 8 MAC |
| Carga vectorial fusionada (`.ld.ip`, `.ld.xp`, `.ld.incp`), `ee.vld.128`, `ee.ld.128.usar`, `ld.qr` | 16 bytes |
| `ee.vld.l/h.64` | 8 bytes |
| `ee.vldbc.8/16/32` | 1, 2 o 4 bytes |

El analizador escribe dos tablas:

- `bucles-hw.csv`: los 60 bucles hardware (`loop`, `loopgtz`, `loopnez`) de los 15 objetos.
- `bucles-internos.csv`: 34 regiones seleccionadas, con las direcciones de cada tramo.

Cada región se mide de una de tres formas:

- **Cuerpo de un bucle hardware:** las instrucciones desde el `loop*` hasta su etiqueta de fin.
- **Lista de tramos:** varios intervalos de direcciones, cada uno con el fin excluido.
- **Camino ejecutado:** tramos con su número de pasadas, que reproducen la secuencia real de un par de píxeles de `kxk_row`.

### Emulación de la recuantización (c)

`scripts/vision/emular_recuantizacion_esp_nn.py` transcribe a numpy `int64` cada variante de ESP-NN, instrucción a instrucción desde el `.S` o línea a línea desde el C, y la compara con la referencia de TFLM. El desborde de 32 bits se modela con dos funciones explícitas: `envolver32` para las operaciones escalares y `saturar32` para `ee.vadds.s32`.

- **Casos:** 12 clases con un total de 5 102 576 casos y semilla 20261205.
- **Autocomprobación:** los resultados se contrastan contra una transcripción independiente en enteros de Python, con 32 576 casos y 0 fallos.
- **Mecanismos:** para cada variante con discrepancias, un predicado exacto, evaluado sin calcular la variante, debe marcar exactamente los casos discrepantes. La columna `casos_que_cumplen_mecanismo` es igual a `discrepancias_int32` en las 180 filas de `recuantizacion-comparacion.csv`, y `no_explicadas_por_mecanismo` vale 0 en todas.

## Ecuación INT8 y offset de entrada

TFLM (`reference/integer_ops/conv.h:126-128`, `depthwise_conv.h:110`) calcula:

$$
y=\mathrm{clamp}\Big(o_y+\mathcal{R}_{m,s}\big(b+\textstyle\sum_k (x_k+o_x)\,w_k\big),\,-128,\,127\Big),
$$

donde $\mathcal{R}_{m,s}$ es `MultiplyByQuantizedMultiplier` y $o_x$ es `input_offset`, el cero de la entrada cambiado de signo. ESP-NN aplica $o_x$ de dos maneras algebraicamente equivalentes: sumándolo a cada activación o plegándolo en el sesgo con $b'=b+o_x\sum_k w_k$.

| Kernel | Tratamiento de $o_x$ | Evidencia |
|---|---|---|
| 1×1 `mult8` (`.S`) | Se suma en s16 durante la transposición (`ee.vldbc.16 q5` con `input_offset`, `ee.vadds.s16`), una vez por elemento y tesela, y se reutiliza en todos los canales de salida | (a) `esp_nn_conv_s8_mult8_1x1_esp32s3.S:325,348,358`; (b) `0x172`–`0x19e` |
| 1×1 ACCX | Plegado: `b = bias[oc] + in_offset * sum`, con `sum` = $\sum w$ de la fila | (a) `esp_nn_conv_s8_1x1_accx_esp32s3.c:463,671` |
| Depthwise `kxk` | Plegado en el sesgo (`mull sum, sum, off`). El padding guarda $-o_x$, de modo que $x+o_x=0$ en las tomas fuera de la imagen | (a) `esp_nn_depthwise_conv_s8_kxk_esp32s3.c:7-12,709,721` |
| Depthwise s16 (k=7) | Se suma en la conversión s8→s16 (`esp_nn_aligned_s8_to_s16_with_offset_esp32s3`) | (a) despacho; (b) `common_s8_to_s16.txt` |

En la transposición, $x+o_x$ con $x\in[-128,127]$ y $o_x\in[-127,128]$ cae en $[-255,255]$. Cabe en s16, así que la saturación de `ee.vadds.s16` nunca actúa.

**Cota de 31 tomas en `kxk`.** `kxk` acumula productos s8×s8 *sin* offset en los carriles de 20 bits de QACC. El peor caso es $(-128)(-128)=2^{14}$. Con $T$ tomas, el acumulador cabe en un carril con signo solo si $T\cdot 2^{14}\le 2^{19}-1$. Con 31 tomas, $31\cdot 2^{14}=507\,904\le 524\,287$; con 32 tomas, $32\cdot 2^{14}=2^{19}$ desborda. Esto coincide con `ESP_NN_DW_S8_KXK_MAX_TAPS 31` y su comentario (`esp_nn_conv_dispatch_esp32s3.h:405-410`). Plegar $o_x$ en el sesgo exige además que $-o_x$ quepa en int8, de ahí la condición $o_x\in[-127,128]$. Una 7×7 tiene 49 tomas y por eso va a la ruta s16.

## Bucles internos

Los fragmentos son copias literales de `results/runtime/kernels-esp-nn/desensamblado/` (dirección, código y mnemónico). Las líneas que empiezan por `##` son anotaciones de este documento.

### Conv 1×1, `esp_nn_conv_s8_mult8_1x1_esp32s3` (`.S`)

Con la entrada ya transpuesta a s16 y $o_x$ sumado, cada `ee.vsmulas.s16.qacc.ld.incp` multiplica un vector de 8 posiciones (s16) por **un** peso escalar, el carril `sel` de `q7` o `q6`. El producto se acumula en QACC en modo 8×40 bits mientras se carga el vector del canal siguiente.

```text
 1e9:	48a976        	loopgtz	a9, 235 <.mac16_loop_end>
 1ec:	e1f03c8e 	ee.vsmulas.s16.qacc.ld.incp	q2, a8, q0, q7, 0
 1f0:	e1f97c8e 	ee.vsmulas.s16.qacc.ld.incp	q3, a8, q1, q7, 1
 1f4:	e0f2bc8e 	ee.vsmulas.s16.qacc.ld.incp	q0, a8, q2, q7, 2
 1f8:	e0fbfc8e 	ee.vsmulas.s16.qacc.ld.incp	q1, a8, q3, q7, 3
 1fc:	e1f43c8e 	ee.vsmulas.s16.qacc.ld.incp	q2, a8, q0, q7, 4
 200:	e1fd7c8e 	ee.vsmulas.s16.qacc.ld.incp	q3, a8, q1, q7, 5
 204:	e0f6bc8e 	ee.vsmulas.s16.qacc.ld.incp	q0, a8, q2, q7, 6
 208:	e0fffc8e 	ee.vsmulas.s16.qacc.ld.incp	q1, a8, q3, q7, 7
## pesos 0-7 del canal de salida (mitad baja de q7, ya en s16)
 20c:	b38154        	ee.vld.128.ip	q7, a5, 16
## carga los 16 pesos s8 del bloque siguiente
 20f:	e1703c8e 	ee.vsmulas.s16.qacc.ld.incp	q2, a8, q0, q6, 0
   ... (8 vsmulas con q6, pesos 8-15)
 22b:	e07ffc8e 	ee.vsmulas.s16.qacc.ld.incp	q1, a8, q3, q6, 7
 22f:	be6f14        	ee.vcmp.lt.s8	q6, q7, q5
 232:	fc73d4        	ee.vzip.8	q7, q6
## extiende a s16 el signo de los 16 pesos nuevos: q7 (0-7) y q6 (8-15)
```

| Región | Instr. | MAC | Bytes cargados | MAC/instr. |
|---|---:|---:|---:|---:|
| `mac16`, filtro alineado (`0x1e9`) | 19 | 128 | 272 | 6,74 |
| `mac16u`, filtro no alineado (`0x399`) | 21 | 128 | 288 | 6,10 |
| `mac8`, `in_ch % 16 == 8` (`0x46d`) | 14 | 64 | 160 | 4,57 |
| Transposición de 8 canales × 8 posiciones (`0x13a`) | 34 | 0 | 64 (128 escritos) | — |
| Epílogo por canal de salida: bloque pelado, volcado de QACC, FASTREQ4 ×2, clamp y escritura | 106 | 128 | 344 | 1,21 |

Los 272 bytes del bucle `mac16` son las 16 cargas fusionadas de activaciones s16 más una carga de 16 pesos s8: dos bytes de activación y un octavo de byte de peso por MAC.

### Conv 1×1, `esp_nn_conv_s8_1x1_accx_esp32s3` (C con ensamblador en línea)

Los pesos de un canal de salida ($n_{blk}$ bloques de 16) quedan fijos en `q0`–`q3`. Las activaciones llegan en flujo por `q6`/`q7`. Cada `ee.vmulas.s8.accx.ld.ip` suma 16 productos en el acumulador escalar ACCX de 40 bits. La recuantización y el `s8i` están **dentro** del bucle de pares. Ejemplo con $n_{blk}=4$ ($C=64$):

```text
 42d:	67ac76        	loopgtz	a12, 498 <...+0x498>
 430:	250804        	ee.zero.accx
 433:	f30281af 	ee.vmulas.s8.accx.ld.ip	q6, a10, 16, q6, q0
 437:	f38ac1af 	ee.vmulas.s8.accx.ld.ip	q7, a10, 16, q7, q1
 43b:	f30291af 	ee.vmulas.s8.accx.ld.ip	q6, a10, 16, q6, q2
 43f:	f38ad1af 	ee.vmulas.s8.accx.ld.ip	q7, a10, 16, q7, q3
 443:	e36000        	rur.accx_0	a6
## acc de la posición 1; se repite para la posición 2 (0x446-0x45f)
 459:	a066f0        	addx4	a6, a6, a15
## 4*acc + 4*b'
 45c:	b266e0        	mulsh	a6, a6, a14
## u = mulsh(4v, m) = floor(v*m / 2^30)
 462:	d61b      	addi.n	a13, a6, 1
 467:	31dfd0        	srai	a13, a13, 31
## -[u < -1]
 46d:	669a      	add.n	a6, a6, a9
## + (1 + 2^rs + o_y*2^(rs+1)), precalculado (accx_round_term)
 46f:	906d60        	addx2	a6, a13, a6
## - 2[u < -1]
 474:	b16060        	sra	a6, a6
## >> (rs+1)
 47c:	436630        	min	a6, a6, a3
 482:	536640        	max	a6, a6, a4
 488:	004b62        	s8i	a6, a11, 0
```

Por par de posiciones son $26+2\,n_{blk}$ instrucciones y $32\,n_{blk}$ MAC (el analizador detecta los bucles de pares `0x295`–`0x565` y los de una posición `0x621`–`0x88d`):

| $C$ | $n_{blk}$ | Instr./par | MAC/par | MAC/instr. | Instr./salida |
|---:|---:|---:|---:|---:|---:|
| 16 | 1 | 28 | 32 | 1,14 | 14 |
| 32 | 2 | 30 | 64 | 2,13 | 15 |
| 64 | 4 | 34 | 128 | 3,76 | 17 |
| 96 | 6 | 38 | 192 | 5,05 | 19 |

### Depthwise k=3 y k=5, `kxk_row` (`esp_nn_depthwise_conv_s8_kxk_esp32s3.c`)

Cada `ee.vmulas.s8.qacc` multiplica elemento a elemento 16 canales de un píxel de entrada por los 16 pesos de una toma y acumula en los 16 carriles de 20 bits. El cuerpo `KXK_MAC_55` (`0x24`–`0xf0`) desenrolla las 25 tomas: 23 `ee.vmulas.s8.qacc.ld.xp`, 2 `ee.vmulas.s8.qacc` y 27 `ee.vld.128.xp`. Primera fila del filtro:

```text
  24:	250844        	ee.zero.qacc
  29:	8da794        	ee.vld.128.xp	q1, a9, a7
## pesos de las tomas 0-4 (q1-q5)
  ...
  34:	a82a      	add.n	a10, a8, a2
## puntero a la fila de entrada (tabla de filas, a12)
  39:	8d27a4        	ee.vld.128.xp	q0, a10, a7
  3c:	bd27a4        	ee.vld.128.xp	q6, a10, a7
  42:	f39b07ae 	ee.vmulas.s8.qacc.ld.xp	q7, a10, a7, q0, q1
  46:	f01397af 	ee.vmulas.s8.qacc.ld.xp	q0, a10, a7, q6, q2
  4a:	f393d7af 	ee.vmulas.s8.qacc.ld.xp	q6, a10, a7, q7, q3
  4e:	f01b279e 	ee.vmulas.s8.qacc.ld.xp	q1, a9, a7, q0, q4
  52:	f193a79f 	ee.vmulas.s8.qacc.ld.xp	q2, a9, a7, q6, q5
## 5 MAC de la fila 0; las últimas cargas ya traen pesos de la fila 1
```

`kxk_row` procesa los píxeles **por pares**. Primero vuelca el QACC del píxel A a la pila (`0x105`–`0x11d`), luego calcula B y recuantiza los dos juntos (`KXK_DGROUP_2PX`, `0x47d`–`0x722`, dos pasadas de 8 canales × 2 píxeles). La recuantización es escalar: 16 `mulsh` y 16 `mull` por pasada, con `ee.vcmp`, `ee.andq` y `ee.vsubs` para la división redondeada.

| Región | Instr. | MAC | MAC/instr. |
|---|---:|---:|---:|
| `MAC_55` (1 píxel × 16 canales, 25 tomas) | 64 | 400 | 6,25 |
| `MAC_33` (1 píxel × 16 canales, 9 tomas) | 28 | 144 | 5,14 |
| Recuantización por pares, una pasada (8 canales × 2 píxeles) | 233 | 0 | — |
| **Camino completo de un par 5×5** (2 píxeles × 16 canales, de la carga al int8 escrito) | **688** | **800** | **1,16** |
| **Camino completo de un par 3×3** | **618** | **288** | **0,47** |

En el par 5×5, el bucle MAC suma $2\times 64=128$ instrucciones (19 %) y la recuantización $2\times 233=466$ (68 %). Salen 21,5 instrucciones por salida en 5×5 y 19,3 en 3×3. Para esta ruta, en recuento estático, **el cuello de botella no es el MAC sino la recuantización por canal**. Que también lo sea en ciclos no está medido (d).

### Depthwise k=7, `esp_nn_depthwise_conv_s16_mult1_esp32s3` (`.S`)

La entrada se convierte primero a s16 sumando $o_x$ (`common_s8_to_s16`: 10 instrucciones por 32 elementos). Según el comentario de `kxk` (líneas 9-10), cada fila se convierte una vez por cada fila de salida a la que contribuye, es decir, $k_h$ veces. El bucle de tomas es mínimo:

```text
 22e:	08a976        	loopgtz	a9, 23a <...+0x23a>
 231:	8d2ca4        	ee.vld.128.xp	q0, a10, a12
## 8 canales de entrada (s16)
 234:	8dac84        	ee.vld.128.xp	q1, a8, a12
## 8 pesos (s16)
 237:	1a2884        	ee.vmulas.s16.qacc	q0, q1
## 8 MAC en 8 carriles de 40 bits
```

El bucle de tomas, con 3 instrucciones para 8 MAC, solo recorre el ancho del filtro. Cada fila añade 27 instrucciones (`0x208`–`0x231` y `0x23a`–`0x257`: punteros con `mull`/`addx2`, `loopgtz` y avance), y cada grupo de 8 canales añade 100 más (`0x1e5`–`0x208` y `0xda`–`0x1e2`). Esas 100 instrucciones cubren el volcado de QACC, la reconstrucción con `ee.srcmb.s16.qacc`, el sesgo, dos `callx8` a ver1 (102 instrucciones cada una), $o_y$, el clamp y `ee.vst.l.64`. Estimación estática para un píxel interior y 8 canales:

$$
I_{7\times7}\approx 7\,(27+7\cdot 3)+100+2\cdot 102=640\ \text{instrucciones para}\ 392\ \text{MAC}\;(0{,}61\ \text{MAC/instr.};\ 80\ \text{instr./salida}),
$$

más unas $7\cdot 10/32\approx 2{,}2$ instrucciones por salida de conversión. Es la ruta con menos MAC por instrucción de las dominantes, aunque solo pesa el 4,9 % de los MAC del censo.

### `add_s8` (`esp_nn_add_s8_esp32s3.S`)

`.vector_loop` procesa 8 elementos en 292 instrucciones (36,5 por elemento). Recuantiza dos entradas y la salida con la secuencia del ASM genérico, multiplicación de 64 bits y suma de redondeo con `ee.vadds.s32`.

## Coste estático por kernel

| Kernel (ruta) | Unidad | Instrucciones | MAC | Fórmula o nota |
|---|---|---:|---:|---|
| 1×1 `mult8` | 1 OC × 8 posiciones | $19(C/16-1)+106$ | $8C$ | Más $34\,C/8$ de transposición por tesela, amortizada entre los $C_{out}$; más la descarga de la tesela 8×8 cada 8 OC (no contada) |
| idem, $C=64$ | | 163 | 512 | 3,14 MAC/instr., 20,4 instr./salida |
| idem, $C=128$ | | 239 | 1024 | 4,28 MAC/instr. |
| 1×1 ACCX | 2 posiciones × 1 OC | $26+2\,n_{blk}$ | $32\,n_{blk}$ | Con $C=64$: 3,76 MAC/instr., 17 instr./salida |
| DW 5×5 `kxk` | 2 píxeles × 16 canales | 688 | 800 | 1,16 MAC/instr.; recuantización 68 % |
| DW 3×3 `kxk` | 2 píxeles × 16 canales | 618 | 288 | 0,47 MAC/instr.; recuantización 75 % |
| DW 7×7 s16 | 1 píxel × 8 canales | ≈ 640 | 392 | Estimación con 7 filas completas; 0,61 MAC/instr. |
| `add_s8` | 8 elementos | 292 | — | 36,5 instr./elemento |
| 1×1 `esp_nn_conv_s8_1x1` (`1x1_fallback`). **Fila añadida por el PR #77** | 1 OC × 8 posiciones | $694+47G+81R+[G>0]$ si $R>0$; $692+47G+[G>0]$ si $R=0$ | $8C$ | $G=\lfloor C/8\rfloor$, $R=C \bmod 8$. GCC 14.2 (firmware de F2). Incluye las 21 instrucciones de `memcpy` de la ROM por grupo (30 si el filtro no está alineado a 4 B). Más $49+576G$ por tesela (transposición en C) y las posiciones sobrantes. Ver [«Ruta `esp_nn_conv_s8_1x1`»](#ruta-esp_nn_conv_s8_1x1-1x1_fallback) |
| idem, $C=28$ | | 1160 | 224 | 5,18 instr./MAC; ≈ 5,8 ciclos/MAC con la calibración de F2 (sin la transposición) |
| idem, $C=268$ | | 2570 | 2144 | 1,20 instr./MAC; ≈ 1,6 ciclos/MAC con la calibración de F2 (sin la transposición) |

Las fórmulas suponen $C$ múltiplo de 16 y pesos alineados a 16 bytes. Los restos (`mac8`, `mac16u`, `conv_s8_1x1_1pos` para posiciones sueltas y la recuantización `REQUANT4` exacta) tienen sus propias filas en `bucles-internos.csv`.

## Recuantización y equivalencia bit a bit

### Referencia de TFLM

Con la compilación por defecto, sin `TFLITE_SINGLE_ROUNDING`, TFLM (`kernels/internal/common.cc:77-85`) calcula:

$$
\mathcal{R}_{m,s}(x)=\mathrm{RDBPOT}\big(\mathrm{SRDHM}(x\cdot 2^{ls},\,m),\,rs\big),\qquad ls=\max(s,0),\ rs=\max(-s,0).
$$

- `SaturatingRoundingDoublingHighMul` (SRDHM) devuelve $2^{31}-1$ si $a=b=-2^{31}$. En otro caso suma un *nudge* de $2^{30}$ si $ab\ge0$ o de $1-2^{30}$ si $ab<0$, y divide entre $2^{31}$ truncando hacia cero.
- `RoundingDivideByPOT` (RDBPOT) calcula $(x\gg e)+[\,x\,\&\,(2^e-1)>(2^e-1)\gg 1+[x<0]\,]$.

`QuantizeMultiplier` (`quantization_util.cc:54`, con los ajustes de las líneas 77 y 92) genera $m\in[2^{30},2^{31})$ o $m=0$ para escalas positivas, así que $m=-2^{31}$ no aparece en un modelo TFLite.

### Lemas

**Lema 1 (SRDHM como suelo).** Si no se da $a=b=-2^{31}$, entonces $\mathrm{SRDHM}(a,b)=\lfloor (ab+2^{30})/2^{31}\rfloor$: el redondeo al más cercano de $ab/2^{31}$, con los empates hacia $+\infty$.

*Demostración.* Si $ab\ge0$, el numerador es positivo y truncar equivale a tomar el suelo. Si $ab<0$, sea $t=ab+1-2^{30}<0$. Al truncar se obtiene $-\lfloor -t/2^{31}\rfloor=\lceil t/2^{31}\rceil=\lfloor (t+2^{31}-1)/2^{31}\rfloor=\lfloor (ab+2^{30})/2^{31}\rfloor$. $\square$

Las variantes de ESP-NN calculan exactamente ese suelo. El ASM forma el producto de 64 bits con `mulsh`/`mull`, suma $2^{30}$ con acarreo (`saltu`) y extrae los bits 62..31 con `src`, tras `ssai 31` (`esp_nn_multiply_by_quantized_mult_esp32s3.S:51-93`; (b) `mqm_asm.txt` `0x40`–`0x6a`). El caso $a=b=-2^{31}$ da $2^{62}+2^{30}$, que tras el desplazamiento envuelve a $-2^{31}$, mientras que TFLM satura a $2^{31}-1$.

**Lema 2 (división redondeada).** Para $e\ge1$, la fórmula de ESP-NN $(r+2^{e-1}-[r<0])\gg e$, con desplazamiento aritmético, es igual a $\mathrm{RDBPOT}(r,e)$, el redondeo de $r/2^e$ con los empates alejándose de cero, siempre que la suma no desborde 32 bits.

*Demostración.* Para $r\ge0$: $\lfloor (r+2^{e-1})/2^e\rfloor$. Para $r<0$: el redondeo con empates alejándose de cero vale $-\lfloor(-r+2^{e-1})/2^e\rfloor=\lceil (r-2^{e-1})/2^e\rceil=\lfloor (r+2^{e-1}-1)/2^e\rfloor$. $\square$

La suma solo puede desbordar si $r\ge 2^{31}-2^{e-1}$. Entonces `ee.vadds.s32` satura a $2^{31}-1$ y el resultado es $2^{31-e}-1$, una unidad por debajo del correcto. Esa es la condición `mec_suma_redondeo`. Si la suma envolviera en lugar de saturar, el conjunto de casos discrepantes sería el mismo, solo cambiaría su valor. La variante ver1 no suma: calcula la máscara con `ee.andq`, el umbral con `ee.vsr.32` y `ee.vsubs.s32` y el ajuste con `ee.vcmp.gt.s32` (`mqm_ver1_asm.txt` `0xdf`–`0x115`), como TFLM, y no puede desbordar.

**Lema 3 (plegado de FASTREQ4 y ACCX).** Sean $ls=0$ (en FASTREQ4 se incluye $2^{ls}$ en $x$), $\lvert x\rvert<2^{29}$, $m\in[2^{30},2^{31})$ y $1\le rs\le21$. Sea $u=\mathrm{mulsh}(4x,m)=\lfloor xm/2^{30}\rfloor$. Entonces

$$
\mathcal{R}_{m,s}(x)+o_y=\Big(u+1+2^{rs}-2[u<-1]+o_y\,2^{rs+1}\Big)\gg(rs+1).
$$

*Demostración.* Por el Lema 1, $\mathrm{SRDHM}=\lfloor (xm/2^{30}+1)/2\rfloor=\lfloor (u+1)/2\rfloor=:q$. Además $[q<0]=[u+1<0]=[u<-1]$. Como $\lfloor(\lfloor a/2\rfloor+c)/2^{rs}\rfloor=\lfloor (a+2c)/2^{rs+1}\rfloor$ para enteros, el Lema 2 con $c=2^{rs-1}-[q<0]+o_y2^{rs}$ da la fórmula. No hay desborde, porque $\lvert u\rvert<2^{30}$ y $2^{rs}+\lvert o_y\rvert 2^{rs+1}\le 2^{21}+2^{29}$. $\square$

Esto es literalmente lo que ejecuta ACCX (`addx4`, `mulsh`, `addi`/`srai 31`, `addx2`, `sra`; fragmento anterior) y la macro `FASTREQ4` con `.fast_requant_done` (`esp_nn_conv_s8_mult8_1x1_esp32s3.S:80,446-468`). El despacho solo los usa si $\lvert acc\rvert<(K\ll15)+\lvert b\rvert<2^{29}$ y $-21\le s\le-1$ (`esp_nn_conv_s8_1x1_accx_esp32s3.c:45-49,515-517,623-630`; `.S:247-249`).

**Lema 4 (`kxk` 2X).** Con $ls=0$ y $\lvert x\rvert<2^{30}$, `KXK_REQ_PAIR_2X` y `KXK_DLANE_2PX` guardan $2x$, porque el sesgo se duplica en la línea 976. Si $2xm=H\,2^{32}+L$, entonces $\lfloor (xm+2^{30})/2^{31}\rfloor=H+[L\ge2^{31}]$: la palabra alta de `mulsh` más el bit 31 de `mull` (líneas 186-196 y 275-296). La división sigue el esquema de ver1. $\square$

**Proposición (dominio seguro).** Si $\lvert x\,2^{ls}\rvert<2^{30}$ y $m\in[0,2^{31})$, todas las variantes de ESP-NN de la tabla siguiente salvo `esp_asm_sin_nudge` coinciden bit a bit con TFLM; las rutas rápidas, dentro de sus precondiciones.

*Demostración.* Con $\lvert x\,2^{ls}\rvert<2^{30}$ queda excluido el caso min·min. Además $\lvert r\rvert\le\lfloor((2^{30}-1)(2^{31}-1)+2^{30})/2^{31}\rfloor=2^{30}-1<2^{31}-2^{rs-1}$ para todo $rs\le31$, así que la suma del Lema 2 no desborda. Las rutas rápidas tienen sus propias precondiciones (Lemas 3 y 4), que el despacho comprueba. $\square$

En una convolución int8, $\lvert acc\rvert\le K\cdot255\cdot128+\lvert b\rvert$: con $K=1024$ el término de los productos queda por debajo de $2^{25}$. Con $ls=0$, el caso habitual porque el multiplicador real $s_x s_w/s_y$ suele ser menor que 1, la condición $\lvert x\rvert<2^{30}$ se cumple siempre que $\lvert b\rvert<2^{30}-32\,640\,K$.

### Variantes emuladas y resultados (c)

| Variante | Fuente (a) | Quién la usa en 9f16d67 |
|---|---|---|
| `esp_c_exacta` | `common_functions.h:91-146` | `esp_nn_requantize` por defecto (`:323-330`) |
| `esp_c_rapida` | `common_functions.h:304-318` | `esp_nn_requantize` solo con `CONFIG_NN_SKIP_NUDGE` |
| `esp_asm` | `esp_nn_multiply_by_quantized_mult_esp32s3.S` | Nadie: el símbolo no tiene llamadores en la fuente |
| `esp_asm_sin_nudge` | idem con `-DSKIP_NUDGE` | Nadie |
| `esp_asm_ver1` | `esp_nn_multiply_by_quantized_mult_ver1_esp32s3.S` (fija `use_nudge` sin condición, línea 17) | Depthwise s16 (k=7), `3x3_padded` y `kx1`: reubicaciones en (b) |
| `kxk_general` / `kxk_2x` | `kxk.c:153` / `:191,275` | Depthwise `kxk` (k=3, 5) |
| `esp_requant_s3` | `esp_nn_conv_inline_esp32s3.h:22-35` | Conv en C |
| `fc_requant` | `esp_nn_fc_requant_esp32s3.h:17-34` | Fully connected |
| `conv1x1_fastreq4` / `conv1x1_req4` | `esp_nn_conv_s8_mult8_1x1_esp32s3.S:80` / `:24,641-674` | 1×1 `mult8`, con y sin cota |
| `accx_rapida` | `esp_nn_conv_s8_1x1_accx_esp32s3.c:74` (`REQUANT_STORE`) | 1×1 ACCX |
| `add_s8_asm` / `add_s8_asm_resto` | `esp_nn_add_s8_esp32s3.S:123-245,365` | `ADD` int8 |

Cada celda da las discrepancias en int32 sobre los casos que cumplen la precondición de la variante (— si ninguno la cumple). Las clases se describen en el CSV, que incluye además `shift_positivo_desborde` (300 000 casos en los que $x\,2^{ls}$ desborda int32, comportamiento indefinido también en TFLM; se emula envolviendo) y las discrepancias en int8 tras el clamp.

| Variante | conv realista | salida int8 | doble ≠ simple | entrada ADD | empate SRDHM | empate RDBPOT | shift > 0 | aleatorio TFLite | x extremo | mín·mín | m extremos |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `esp_c_exacta` | 0/1 000 000 | 0/1 000 000 | 0/200 000 | 0/500 000 | 0/200 000 | 0/300 000 | 0/300 000 | 0/1 000 000 | 0/300 000 | 0/128 | 0/2 448 |
| `esp_asm_ver1` | 0/1 000 000 | 0/1 000 000 | 0/200 000 | 0/500 000 | 0/200 000 | 0/300 000 | 0/300 000 | 0/1 000 000 | 0/300 000 | **32**/128 | **11**/2 448 |
| `kxk_general` | 0/1 000 000 | 0/1 000 000 | 0/200 000 | 0/500 000 | 0/200 000 | 0/300 000 | 0/300 000 | 0/1 000 000 | 0/300 000 | **32**/128 | **11**/2 448 |
| `kxk_2x` | 0/1 000 000 | 0/1 000 000 | 0/200 000 | 0/500 000 | 0/96 883 | 0/219 777 | — | 0/500 923 | — | — | 0/1 056 |
| `esp_requant_s3` | 0/1 000 000 | 0/1 000 000 | 0/200 000 | 0/500 000 | 0/200 000 | 0/300 000 | 0/300 000 | 0/1 000 000 | 0/300 000 | 0/64 | 0/2 244 |
| `fc_requant` | 0/1 000 000 | 0/1 000 000 | 0/200 000 | 0/500 000 | 0/200 000 | 0/300 000 | 0/300 000 | 0/1 000 000 | 0/300 000 | 0/64 | 0/2 244 |
| `conv1x1_fastreq4` | 0/1 000 000 | 0/1 000 000 | 0/200 000 | 0/343 831 | 0/32 148 | 0/76 611 | 0/68 938 | 0/171 900 | — | — | 0/924 |
| `accx_rapida` | 0/1 000 000 | 0/1 000 000 | 0/200 000 | 0/328 249 | 0/30 685 | 0/76 611 | — | 0/163 993 | — | — | 0/480 |
| `conv1x1_req4` | 0/1 000 000 | 0/1 000 000 | 0/200 000 | 0/500 000 | **1 157**/200 000 | **4 897**/300 000 | 0/300 000 | **6 175**/1 000 000 | **33 678**/300 000 | **31**/64 | **45**/2 244 |
| `esp_asm` | 0/1 000 000 | 0/1 000 000 | 0/200 000 | 0/500 000 | **1 157**/200 000 | **4 897**/300 000 | 0/300 000 | **6 175**/1 000 000 | **33 678**/300 000 | **94**/128 | **64**/2 448 |
| `add_s8_asm` | 0/1 000 000 | 0/1 000 000 | 0/200 000 | 0/500 000 | **1 157**/200 000 | **4 897**/300 000 | — | **6 175**/1 000 000 | **33 678**/300 000 | **94**/128 | **61**/1 632 |
| `add_s8_asm_resto` | 0/1 000 000 | 0/1 000 000 | 0/200 000 | 0/500 000 | **1 157**/200 000 | **4 897**/300 000 | — | **6 175**/1 000 000 | **33 678**/300 000 | **94**/128 | **61**/1 632 |
| `esp_c_rapida` | 0/1 000 000 | 0/1 000 000 | 0/200 000 | 0/500 000 | **1 157**/200 000 | **4 897**/300 000 | 0/300 000 | **6 175**/1 000 000 | **33 678**/300 000 | **94**/128 | **64**/2 448 |
| `esp_asm_sin_nudge` | **24 040**/1 000 000 | **23 783**/1 000 000 | **100 428**/200 000 | **15 591**/500 000 | **13 768**/200 000 | **77 508**/300 000 | **144 919**/300 000 | **37 570**/1 000 000 | **38 548**/300 000 | **94**/128 | **447**/2 448 |
| `tflm_simple` (contexto) | **23 917**/1 000 000 | **23 937**/1 000 000 | **200 000**/200 000 | **7 888**/500 000 | **3 186**/200 000 | **149 977**/300 000 | 0/300 000 | **15 578**/1 000 000 | **4 724**/300 000 | **1**/32 | **262**/1 632 |

Lectura de la tabla:

1. **Clases realistas** (conv realista, salida int8, doble ≠ simple y entrada ADD; 2,7 millones de casos): todas las variantes con la configuración por defecto dan **0** discrepancias. En «doble ≠ simple», los 200 000 casos en los que los redondeos doble y simple de TFLM difieren, ESP-NN reproduce el **doble**.
2. **`esp_asm_ver1` y `kxk_general`:** las 43 discrepancias son todas min·min ($x2^{ls}=m=-2^{31}$), un caso imposible con `QuantizeMultiplier`.
3. **`conv1x1_req4`, `esp_asm`, `add_s8_asm*` y `esp_c_rapida`:** entre 45 983 y 46 065 discrepancias en total por variante, todas explicadas por el desborde de la suma de redondeo (Lema 2) o por min·min. Exigen $\lvert x2^{ls}\rvert\ge2^{30}$. Ejemplo: $x=1\,073\,741\,825$, $m=2\,147\,483\,646$, $s=-31$; TFLM da 1 y `conv1x1_req4` da 0.
4. **`esp_asm_sin_nudge`:** no es exacta (621 846 discrepancias, de ellas 24 040 en conv realista). Solo se compila con `-DSKIP_NUDGE` y la función no tiene llamadores. `CONFIG_NN_SKIP_NUDGE=y` no la usa: cambia `esp_nn_requantize` por `esp_c_rapida`, que sigue sumando el *nudge*.

**Veredicto.** En la configuración por defecto de ESP-NN 9f16d67, la recuantización de los kernels dominantes (1×1 `mult8` con FASTREQ4 o REQUANT4, ACCX, depthwise `kxk` y s16 con ver1, y `add_s8`) es **bit a bit igual** a `MultiplyByQuantizedMultiplier` de TFLM con doble redondeo en todo el dominio TFLite ($\lvert x2^{ls}\rvert<2^{30}$, $m\in[2^{30},2^{31})$). Está demostrado (Lemas 1-4 y la proposición) y la emulación lo confirma con 0 discrepancias. Fuera de ese dominio hay discrepancias de una unidad, todas explicadas. Si TFLM se compila con `TFLITE_SINGLE_ROUNDING`, ESP-NN **no** coincide: un 2,4 % de los casos realistas difieren en int32.

Esto es coherente con el antecedente del proyecto. La referencia de TFLite reproduce 14 400 de 14 400 valores de una depthwise de Nano-U, y las 36 diferencias frente al redondeo exacto del producto real son propias del doble redondeo. ESP-NN, al reproducir el doble redondeo, debería heredar las mismas 36. No se ha ejecutado esa capa con ESP-NN, así que es una consecuencia del veredicto, no una medición.

## Verificación independiente (1chan)

**Fecha:** 5 de diciembre de 2026. **Autor:** el agente de apoyo (1chan). Revisión del trabajo anterior, que había quedado a medias y sin revisar.

**Reproducibilidad.**

- `compilar_kernels_esp_nn.sh` con GCC 16.1, binutils 2.46 y las cabeceras de ESP-IDF v5.5.4 de `C:\esp\v5.5.4\esp-idf` (`git describe`: `v5.5.4`): los 17 desensamblados y `simbolos.txt` son **idénticos byte a byte**; solo cambia la fecha de `compilacion.log`.
- `analizar_bucles_esp_nn.py` reproduce exactamente `bucles-hw.csv` y `bucles-internos.csv`.
- `emular_recuantizacion_esp_nn.py` reproducía `recuantizacion-comparacion.csv` antes de los cambios de abajo. Se ejecuta con el Python del sistema **sin** `-I`, porque numpy está en el site-packages de usuario.

**Comprobación manual del recuento.** El cuerpo del bucle de la 1×1 `mult8` (`conv_s8_mult8_1x1.txt`, de `0x1ec` a `0x232`) tiene 19 instrucciones: 16 `ee.vsmulas.s16.qacc.ld.incp` de 8 MAC cada una, más `ee.vld.128.ip`, `ee.vcmp.lt.s8` y `ee.vzip.8`. Son 128 MAC, como dice la tabla. Esta ruta multiplica en **s16** (8 MAC por instrucción); la ACCX usa `ee.vmulas.s8.accx` (16 MAC por instrucción).

**Lemas.** Se rehicieron los Lemas 1-4 y la proposición. Son correctos y **ninguno depende del signo de m**: el Lema 3 solo exige |m| ≤ 2³¹, y el caso min·min solo es posible con m = −2³¹.

**Dominio en los 18 modelos del despacho.** `scripts/vision/verificar_dominio_recuantizacion.py` escribe `dominio-recuantizacion.csv`. Acota canal a canal |x·2^ls| ≤ (Σ|w_c|·max|x_in−zp| + |b_c|)·2^ls con los pesos, sesgos y escalas reales, y calcula (m, e) con `QuantizeMultiplier`. Resultados para 899 capas int8 y 117 703 canales:

| Grupo | Canales | Resultado |
|---|---:|---|
| m ≠ 0 dentro del dominio (cota < 2³⁰) | 115 552 | Igualdad bit a bit por la proposición |
| m ≠ 0 fuera del dominio | 1 | tinyengine-mcunetv2-large, paso 137 (1×1), canal 23: cota 2^30,0007, rs = 21. El desborde del Lema 2 exige r ≥ 2³¹ − 2^(rs−1) = 2 146 435 072, y r ≤ 539 724 962. min·min es imposible. **No puede discrepar** |
| m = 0 (\|d\| < 2⁻³², 126 capas) | 2 150 | TFLM y ESP-NN dan 0 (Lema 1). Solo 33 tienen los pesos a cero y 747 el sesgo saturado (±2³¹−1). Como \|x\|·d ≤ 9,1·10⁻³ < 0,5, el redondeo exacto también da 0: la salida es el punto cero y la anulación no pierde información |
| m < 0 | 74 | Solo en 14 CONV_2D de **mcunet-in3**, que tiene **escalas de peso negativas** por canal. m mínimo = −2 130 885 302; ninguno vale −2³¹ |

**Multiplicadores negativos.** La emulación anterior solo probaba m < 0 en la clase `mult_extremos`, y excluía `esp_requant_s3`, `fc_requant` y `conv1x1_req4` con la precondición m ≥ 0. Esa precondición viene del comentario del `.S` («exact reference result for mult >= 0», `esp_nn_conv_s8_mult8_1x1_esp32s3.S:20-21`). Pero `mulsh` da la palabra alta con signo y `src` + el bit 30 de `lo` calcula ⌊(P + 2³⁰)/2³¹⌋ para cualquier P, así que la fórmula es exacta con los dos signos. Cambios:

1. Nueva clase `conv_realista_m_negativo`, añadida al final para no alterar el flujo aleatorio de las demás: 1 000 000 de casos con |x| < 2²⁹, m ∈ [−2³¹+1, −2³⁰] y shift ∈ [−21, −1]. **0 discrepancias** en todas las variantes por defecto; solo discrepa `esp_asm_sin_nudge`, que nadie usa.
2. Las precondiciones de `esp_requant_s3`, `fc_requant` y `conv1x1_req4` pasan a m > −2³¹. `tflm_simple` conserva m ≥ 0, porque el redondeo simple de TFLM exige multiplicadores no negativos. Cambian 6 filas de las 180 anteriores, solo en las clases min·min y m extremos, y la tabla de arriba ya las refleja. Todas las discrepancias nuevas están fuera del dominio y las explica el mecanismo: `no_explicadas_por_mecanismo` sigue siendo 0 en las 195 filas.
3. Comprobación aparte, con |x| < 2³⁰, m < 0 y shift ∈ [−31, 0]: `conv1x1_req4`, `esp_requant_s3` y `fc_requant` dan 0 discrepancias en 1 000 000 de casos cada una.

**Veredicto revisado.** Para los 117 703 canales de las 899 capas CONV_2D/DEPTHWISE_CONV_2D int8 de los 18 modelos, la recuantización por defecto de ESP-NN 9f16d67 es bit a bit igual a la de TFLM con doble redondeo, **también en los 74 canales con multiplicador negativo**. La evidencia es analítica (lemas y cotas del peor caso con los parámetros reales) y de emulación en host. **No se ha ejecutado en el ESP32-S3.**

**Referencia de comparación.** La referencia es TFLM con **doble redondeo** porque esp-tflite-micro@131773e6 no define `TFLITE_SINGLE_ROUNDING`: no está en `common_flags` (`CMakeLists.txt:129-133`) ni en ningún otro `CMakeLists.txt` o `Kconfig` del componente. `common.h` y `common.cc` de su copia de TFLM tienen el mismo blob que tflite-micro@c30ea54c, y en ellos `#if TFLITE_SINGLE_ROUNDING` (`common.h:343`, `common.cc:31`) vale 0 si la macro no está definida, así que se compila la rama de doble redondeo. Si un proyecto la definiera, la conclusión no sería válida: ESP-NN difiere entonces en un 2,4 % de los casos realistas.

## Comparación matemática entre SLBC y PIE

Cifras estáticas de MAC por instrucción de multiplicación. No son ciclos: no incluyen el empaquetado, la extracción, las cargas ni la recuantización.

- **PIE** (instrucciones vectoriales del ESP32-S3, según el desensamblado de arriba): `ee.vmulas.s8.*` hace 16 MAC y `ee.vsmulas.s16.*`/`ee.vmulas.s16.*` hacen 8. Los bucles internos medidos estáticamente rinden 6,74 MAC por instrucción (1×1 `mult8`, s16) y 6,25 (dw 5×5 `kxk`), con las cargas incluidas.
- **SLBC** (`results/runtime/slbc-empaquetado/tabla.csv` del PR #58, con signo, T = 1 y operandos de 32 bits): con W = 32 basta `MULL` (1 instrucción) y con W = 64 hacen falta `MULL` + `MULSH` (2).

| Bits (a = b) | SLBC W = 32 | SLBC W = 64 | PIE s8 | PIE s16 |
|---|---:|---:|---:|---:|
| 8 | 2 MAC/instr. (2, 1, 16) | 4 / 2 = 2 (2, 2, 17) | 16 | 8 |
| 4 | 4 (2, 2, 9) | 12 / 2 = 6 (4, 3, 9) | 16 | 8 |
| 2 | 12 (4, 3, 5) | 25 / 2 = 12,5 (5, 5, 6) | 16 | 8 |

Lectura:

- **Con 8 bits,** las instrucciones vectoriales nativas rinden entre 4 y 8 veces más MAC por instrucción que SLBC en el núcleo escalar, antes incluso de sumar a SLBC el coste de empaquetar y extraer.
- **Solo con 2 bits** SLBC supera a la ruta s16 en MAC por multiplicación, y aun así queda por debajo de la ruta s8.
- **La conclusión es de cómputo estático, no de rendimiento medido.** Sugiere que SLBC solo tiene sentido en el ESP32-S3 para precisiones de 2 a 3 bits o en núcleos sin SIMD. Es una técnica publicada (MCU-MixQ y HiKonv) y aquí solo se compara.

## Limitaciones

- **Semántica supuesta y no verificada con el TRM:** que `ee.vadds.s32` satura y que `ee.vsr.32` es aritmético, como sugieren los comentarios de ESP-NN. Si `ee.vadds.s32` envolviera, los casos discrepantes serían exactamente los mismos. Si `ee.vsr.32` fuese lógico, las rutas que lo aplican a valores negativos (ASM genérico, REQUANT4 y `add_s8`) fallarían de forma masiva, lo que contradiría el uso que ESP-NN hace de ellas.
- **MAC y ancho de los carriles:** los 16 MAC de `ee.vmulas.s8.*`, los 8 de `ee.vmulas.s16.*` y `ee.vsmulas.s16.*` y los carriles de 20 y 40 bits de QACC proceden de los comentarios de ESP-NN y de `tie.h` (ESP-IDF v5.5.4), no del TRM.
- **Estático no es ciclos.** No se midieron latencias, bloqueos, conflictos de caché o PSRAM ni el reparto en doble núcleo. Las cifras de instrucciones no permiten estimar tiempos en el ESP32-S3.
- **Configuración de la compilación:** el `sdkconfig.h` es mínimo y se compilaron objetos sueltos, no un firmware enlazado. Con LTO u otras banderas, el código C (ACCX y `kxk`) podría cambiar. Los `.S` no cambian.
- **Caminos parciales:** las regiones cubren el caso común (canales múltiplos de 16, pesos alineados y píxeles interiores). Los bordes, las colas de 8 canales, `1pos`, la descarga de la tesela 8×8 y el despacho de primer nivel no se contaron. La ruta s16 7×7 es una estimación compuesta, no un camino medido de punta a punta.
- **Despacho:** qué ruta ejecuta cada capa se toma del [documento de despacho](despacho-esp-nn.md). Aquí solo se usan sus condiciones, citadas de la fuente. Tampoco se analizó la conv 3×3 s2 con 3 canales de entrada (4,2 % de los MAC), que según ese documento pasa por im2col hacia las rutas 1×1.

## Reproducción

Desde la raíz del worktree, con Git Bash, el toolchain `esp` de Rust y ESP-IDF v5.5.4 en `C:\esp\v5.5.4\esp-idf`:

```bash
# 1. Compilar y desensamblar (el directorio de compilación es temporal y externo)
bash scripts/vision/compilar_kernels_esp_nn.sh "$TMPDIR/neuroyams-esp-nn-build"
# -> results/runtime/kernels-esp-nn/desensamblado/*.txt, compilacion.log, simbolos.txt

# 2. Recuento de bucles (lee el paso 1)
python scripts/vision/analizar_bucles_esp_nn.py
# -> results/runtime/kernels-esp-nn/bucles-hw.csv, bucles-internos.csv

# 3. Emulación de la recuantización (Python 3.14.3, numpy 2.5.3; unos 10 s)
python scripts/vision/emular_recuantizacion_esp_nn.py
# -> results/runtime/kernels-esp-nn/recuantizacion-comparacion.csv
```

Variables opcionales del paso 1: `ESP_NN` (por defecto `../upstream/esp-nn`), `IDF`, `TC` y `SALIDA`. El paso 3 admite `--escala` para multiplicar el número de casos y `--salida` para cambiar la ruta del CSV.

## Ruta `esp_nn_conv_s8_1x1` (1x1_fallback)

**Fecha:** 6 de diciembre de 2026. **Autor:** el agente de apoyo (1chan, subagente científico). **Issue:** #6, paso 3 del inventario del PR #75 (análisis de kernels de las familias MicroNets y MCUNet). **Base:** ESP-NN `9f16d67` (v1.6.0), esp-tflite-micro `131773e6` y ESP-IDF v5.5.4 con GCC 14.2.0 (`esp-14.2.0_20260121`) y binutils 2.43.1. Es el toolchain con el que se compiló el firmware medido en F2. Esta sección amplía el documento y no cambia las anteriores.

El despacho atribuye a `1x1_fallback` → `esp_nn_conv_s8_1x1` el 53,1 % de los MAC de micronets-vww3-oficial y el 54,3 % de los de micronets-vww4-oficial ([despacho](despacho-esp-nn.md), tabla por modelo). La tabla de coste estático del PR #61 no tenía fila para esa ruta.

**Qué se reutiliza y qué se analiza por primera vez.**

| Elemento | Origen | Uso aquí |
|---|---|---|
| Ruta por capa (`rutas-por-capa.csv`), supuestos S1-S7 y fracción de MAC escalares | PR #61 (despacho) | Lista de capas `1x1_fallback`. La fracción escalar se contrasta con el recuento de este apartado |
| Recuantización `esp_c_exacta` (`common_functions.h:91-146`) y su igualdad bit a bit con TFLM | PR #61 | Es la que ejecuta esta ruta. No se vuelve a emular |
| Bucle `mac16` de `mult8` y su coste estático | PR #61 | Comparación de instrucciones por MAC |
| Scratch que el *getter* reserva para las capas `1x1_fallback` | PR #59 | Se comprueba que basta para el búfer de transposición |
| Multiplicadores y desplazamientos por canal en la cola persistente de la arena (`esp_nn/conv.cc:100-106`) | PR #64 | Lo que lee la recuantización está en SRAM interna, no en flash |
| Ciclos por operador en caliente y cocientes de frecuencia y caché (F2) | PR #68, §9.3 de [la arena en el ESP32-S3](mcu-arena-tflm-esp32s3.md) | Contraste y calibración. No se mide nada nuevo |
| Configuraciones de núcleo 1, PSRAM, ANSI C y doble núcleo | PR #73 (integrado en `main`) | Contraste cualitativo |
| `esp_nn_conv_s8_1x1`: transposición en C, bucle `mac_8pos_8ch_simd`, extracción de QACC, resto de canales, posiciones sobrantes y `memcpy` de la ROM | **Nuevo** | Este apartado |

La clave de evidencia es la de la tabla «Tipo de evidencia»: (a) fuente, (b) desensamblado, (c) emulación y (d) medición, aquí solo reanalizada. Ninguna cifra de este apartado se ha medido en la placa para este trabajo.

### Condiciones de despacho (a)

Cadena de llamadas de una `CONV_2D` int8 con dilatación 1:

1. esp-tflite-micro `conv.cc`. `Prepare` pide el scratch con `esp_nn_get_conv_scratch_size` (`:159-163`). `EvalQuantizedPerChannel` comprueba la dilatación (`:187`), fija `input_offset = -input_zero_point` (`:197`) y el scratch (`:235`), y llama a `esp_nn_conv_s8` (`:265`), que en ESP32-S3 es `esp_nn_conv_s8_esp32s3` (`include/esp_nn_esp32s3.h:341`).
2. `esp_nn_conv_s8_esp32s3` (`src/convolution/esp_nn_conv_esp32s3.c`):

| Orden | Condición | Cita | Resultado |
|---|---|---|---|
| 1 | `input_offset < -127` | `:889` | ANSI. Inalcanzable en int8 |
| 2 | Conv agrupada (`channels != filter_dims->channels`) | `:897-921` | Reempaquetado o ANSI. Ningún modelo |
| 3 | 1×1, padding 0 y stride 1 | `:925-926` | Rama 1×1 |
| 3a | `channels % 8 == 0` y `(input | out_data) & 7 == 0` | `:929-930` | Paneles o lotes → ACCX o `mult8` (`:933-1036`) |
| 3b | En otro caso | `:1037-1043` | **`esp_nn_conv_s8_1x1`**, con `scratch_buffer` sin comprobar `NULL` (esa comprobación llega en `:1047`, después) |

Consecuencias:

- **Cuándo se llega.** A `esp_nn_conv_s8_1x1` se llega si y solo si la capa es 1×1 con stride 1 y sin padding, y además $C \bmod 8 \ne 0$ o la entrada o la salida no están alineadas a 8 B. En ese caso no se intenta ni `mult8` ni ACCX, que exige además $C \bmod 16 = 0$.
- **Causa en MicroNets.** Con S2 (arena alineada a 16 B), la única causa es $C \bmod 8 \ne 0$. El script lo comprueba en las 48 capas `1x1_fallback` de MicroNets: 11 en vww2, 20 en vww3 y 17 en vww4. En vww4, $C \in \{4, 12, 14, 28, 44, 52, 68, 172, 268\}$ y $R = C \bmod 8 = 4$ en todas salvo con $C=14$ ($R=6$). Las familias MCUNet no tienen ninguna capa en esta ruta.
- **Transposición en C.** Dentro de la función, la transposición SIMD exige `in_channels % 8 == 0` y la entrada alineada a 8 B (`esp_nn_conv_s8_1x1_esp32s3.c:176-177`). En las 48 capas se usa, por tanto, la transposición **en C** (`transpose_8x8_s16_c`, `:29-37`). Esto precisa la descripción del [despacho](despacho-esp-nn.md), según la cual esta ruta «transpone y multiplica con SIMD»: solo el MAC es SIMD.
- **Un solo núcleo.** La ruta no tiene versión de doble núcleo. Los bloques `ESP_NN_DUAL_CORE_SUPPORTED` de la rama 1×1 están dentro de la rama `mult8` (`esp_nn_conv_esp32s3.c:948-981` y `:996-1030`).
- **Scratch.** El búfer de transposición necesita $128\lfloor C/8\rfloor$ B más 15 de alineación (`:183`, `:191-192`). El *getter* reserva $128\lceil C/8\rceil+64$ B en la rama 1×1 (`esp_nn_conv_dispatch_esp32s3.h:347-364`), así que basta.

### Código ejecutado y bucle interno (a, b)

**Objeto analizado.** Es el del firmware medido en F2 base (`tmp-mcu/b-f2-base`, fuera del repositorio), compilado con las banderas de ESP-IDF (`-O2 -mlongcalls -fno-unroll-loops …`). Pruebas de identidad:

- El `.text` del objeto y la función en el ELF medido (`0x4202628c`, 1579 B) son **idénticos byte a byte** salvo 18 bytes, todos en el campo de 16 bits de los 9 `l32r`.
- El SHA-256 del `.bin` es `da4f8b79…7fcb`, el de F2 base.

Listado: `results/runtime/kernels-esp-nn/desensamblado/conv_s8_1x1_fallback_f2.txt`.

**Sensibilidad al compilador.** GCC 14.2 con el `sdkconfig.h` mínimo y las banderas del PR #61 genera la misma secuencia de 574 instrucciones. GCC 16.1, el compilador del PR #61, genera 551, también con la llamada a `memcpy`. Los recuentos de este apartado valen para GCC 14.2. Por la misma razón, las cifras del PR #61 de los kernels escritos en C (ACCX y `kxk`), obtenidas con GCC 16.1, podrían no coincidir con el firmware. No se ha comprobado.

Por cada tesela de 8 posiciones ($T=\lfloor P/8\rfloor$ teselas):

1. **Transposición** de los $G=\lfloor C/8\rfloor$ grupos de 8 canales a s16, con $o_x$ sumado (`:191-200`). En C son 8 instrucciones por elemento (`l8ui`, `sext`, `add`, `s16i` y el control, en `0x14d`-`0x15e`) y no usa un bucle hardware: 576 instrucciones por grupo.
2. **Por cada canal de salida** (`:203-259`):
    1. `ee.zero.qacc`.
    2. $G$ llamadas en línea a `mac_8pos_8ch_simd` (`:122-154`).
    3. Extracción de QACC.
    4. Los $R=C \bmod 8$ canales restantes en C escalar.
    5. Recuantización y escritura de las 8 salidas.
3. **Posiciones sobrantes** ($P \bmod 8$): todo en C escalar, con el bucle de canales desenrollado de 3 en 3 (`:263-284`).

**Bucle interno** (bloque `0x2be`-`0x30a`, una pasada por canal de salida, grupo y tesela):

```text
 2be:	8c0c      	movi.n	a12, 8
 2c0:	06bd      	mov.n	a11, a6
 2c2:	01ad      	mov.n	a10, a1
 2c4:	000081        	l32r	a8, fffc02c4 <esp_nn_conv_s8_1x1+0xfffc02c4>
			2c4: R_XTENSA_ASM_EXPAND	memcpy
 2c7:	0008e0        	callx8	a8
## memcpy(f_aligned, filt + cg*8, 8): copia 8 pesos a la pila alineada (.c:126)
 2ca:	048d      	mov.n	a8, a4
 2cc:	019d      	mov.n	a9, a1
 2ce:	edffa4        	ee.zero.q	q5
 2d1:	b98094        	ee.vld.l.64.ip	q7, a9, 0
 2d4:	830184        	ee.vld.128.ip	q0, a8, 16
 2d7:	838184        	ee.vld.128.ip	q1, a8, 16
 2da:	be6f14        	ee.vcmp.lt.s8	q6, q7, q5
 2dd:	fc73d4        	ee.vzip.8	q7, q6
## 8 pesos s8 extendidos a s16 en q7; q0 y q1: canales 0 y 1 (8 posiciones s16 cada uno)
 2e0:	e1f03c8e 	ee.vsmulas.s16.qacc.ld.incp	q2, a8, q0, q7, 0
   ... (5 más con carga fusionada, carriles 1-5)
 2f8:	be7ac4        	ee.vsmulas.s16.qacc	q2, q7, 6
 2fb:	befbc4        	ee.vsmulas.s16.qacc	q3, q7, 7
## 8 x (vector de 8 posiciones x peso escalar) = 64 MAC en los 8 carriles de 40 bits
 2fe:	80a082        	movi	a8, 128
 301:	331b      	addi.n	a3, a3, 1
 303:	668b      	addi.n	a6, a6, 8
 305:	448a      	add.n	a4, a4, a8
 307:	b39237        	bne	a2, a3, 2be <esp_nn_conv_s8_1x1+0x2be>
```

**Respuestas sobre el bucle interno.**

- **¿Es `dot_s8_aligned` u otra rutina del PR #61?** No. El objeto solo tiene una reubicación externa, `memcpy`; no llama a `esp_nn_dot_s8_aligned_esp32s3` ni a otra función de ESP-NN. Su instrucción de MAC, `ee.vsmulas.s16.qacc(.ld.incp)`, es la misma que la del bucle `mac16` de `mult8`. Pero aquí se agrupa en bloques de 8 canales, no de 16, y sin bucle hardware. Además, cada bloque copia los pesos con `memcpy` y los extiende a s16 por separado.
- **Instrucciones PIE.**
    - MAC: `ee.zero.qacc`, `ee.zero.q`, `ee.vld.l.64.ip`, `ee.vld.128.ip`, `ee.vcmp.lt.s8`, `ee.vzip.8`, `ee.vsmulas.s16.qacc.ld.incp` (6) y `ee.vsmulas.s16.qacc` (2).
    - Extracción: `ee.st.qacc_l.l.128.ip`, `ee.st.qacc_l.h.32.ip`, `ee.st.qacc_h.l.128.ip` y `ee.st.qacc_h.h.32.ip`.
    - La transposición SIMD (`ee.vldbc.16`, `ee.vld.l/h.64.xp`, `ee.vzip.8/16/32`, `ee.vadds.s16` y `ee.vst.128.ip`, en `0xa6`-`0x12e`) está compilada, pero no se ejecuta en ninguna capa de MicroNets.
- **MAC por instrucción.**
    - Cada `ee.vsmulas.s16.*` hace 8 MAC (con el mismo supuesto, no verificado con el TRM, que en el PR #61).
    - El bloque del grupo tiene 26 instrucciones, más 21 de `memcpy` en la ROM: 47 para 64 MAC, es decir, 1,36 MAC por instrucción. En el bucle `mac16` de `mult8` son 6,74.
- **`memcpy`.** Es la función de la ROM, a través del trampolín `__call_memcpy` (`0x400011f4`, `l32r` + `jx`): el símbolo `memcpy` del ELF es absoluto y apunta a esa dirección. Con $n=8$ y el destino alineado a 16, se ejecutan 21 instrucciones si el origen está alineado a 4 B y 30 si no lo está (`results/runtime/kernels-esp-nn/desensamblado/rom_memcpy_esp32s3.txt`). Los filtros 1×1 de los tres flatbuffers empiezan en un desplazamiento múltiplo de 16 y el firmware los embebe con `.balign 16`. La dirección `filtro + oc·C + cg·8` es, por tanto, múltiplo de 4 si $C \bmod 4 = 0$: así ocurre en vww2 y en vww4 salvo con $C=14$, donde la mitad de los canales de salida dan un origen no alineado. En vww3, con $C$ impar, no está alineado en 3 de cada 4.
- **Carga y alineación.**
    - Los pesos se copian a `f_aligned`, en la pila y alineado a 16, porque `ee.vld.l.64.ip` ignora los bits bajos de la dirección (comentario en `:119-121`).
    - Las activaciones transpuestas (`tbuf`, en el scratch y alineado a 16) se cargan con `ee.vld.128.ip` y con las cargas fusionadas `.ld.incp`: 16 B por carga, 2 B de activación por MAC.
- **Extracción de QACC.** Los 8 carriles de 40 bits se vuelcan a la pila y cada `int32` se lee en los desplazamientos 0, 5, 10 y 15 (`:224-238`). En C, `*(int32_t *)(qraw + 5)` es un acceso desalineado. GCC 14.2 (y también 16.1) lo resuelve con `l8ui` y `l16ui`, desplazamientos y `or`, sin un `l32i` desalineado (`0x1fa`-`0x2b8`). Son 68 instrucciones por canal de salida y tesela.
- **Resto de canales.** Por cada canal restante hay un bucle hardware de 8 posiciones (`0x33e`-`0x367`). Son 9 instrucciones por MAC, con `mull` y con lectura y escritura de `qacc[p]` en la pila, más 9 de control: 81 por canal y tesela.
- **Recuantización.** Es `esp_nn_multiply_by_quantized_mult` en línea (`common_functions.h:140-146`), llamada directamente (`:253`, `:278`), sin pasar por la macro `esp_nn_requantize`. `CONFIG_NN_SKIP_NUDGE` no la cambia. Es la variante `esp_c_exacta` del PR #61. Cuesta 72 instrucciones por salida (sesgo, producto de 64 bits con `mulsh`/`mull`, *nudge*, desplazamiento redondeado, $o_y$, *clamp*, `s8i` y control) más 1 de contador en 7 de cada 8 salidas: 583 por canal de salida y tesela. En el epílogo de `mult8` (`FASTREQ4`) son unas 13 por salida.

**Equivalencia numérica (demostración y reutilización).** Sean $x\in[-128,127]$ y $o_x\in[-127,128]$ (S7).

1. La transposición calcula `(int16_t)(x + o_x)`, que es exacto porque $\lvert x+o_x\rvert\le255$.
2. Cada producto cumple $\lvert(x+o_x)w\rvert\le255\cdot128=32\,640$. Un carril acumula como mucho $8G\le C$ productos. Con $C<65\,793$, $\lvert\sum\rvert<2^{31}$: no desborda ni el carril de 40 bits ni el `int32`, y los 32 bits bajos del carril son la suma exacta.
3. El resto de canales y el sesgo se suman en `int32`, como en TFLM (`reference/integer_ops/conv.h`).
4. La recuantización es `esp_c_exacta`, igual bit a bit a la de TFLM con doble redondeo, con 0 discrepancias en las 13 clases del PR #61, incluido min·min.
5. Después vienen $o_y$, el *clamp* y la conversión a `int8`, también como en TFLM.

Por tanto, la ruta es **bit a bit igual** a la referencia de TFLM, con el mismo supuesto sobre `ee.vsmulas.s16.qacc` (acumulación exacta en carriles de 40 bits) que el PR #61. Hay una corroboración medida de extremo a extremo: en F1, micronets-vww2-oficial, que usa esta ruta en 11 capas, dio 32/32 casos idénticos con las dos arenas (PR #68, §9.2). Solo se compara la salida final, no cada capa.

### Coste estático (b)

`scripts/vision/analizar_conv_s8_1x1.py` divide la función en sus 66 bloques básicos y comprueba que coinciden con su tabla. Asigna a cada bloque su número de pasadas en función de $P$, $C$ y $K$ y **verifica la conservación del flujo**: lo que entra en cada bloque desde sus predecesores, con los saltos tomados de cada rama, es igual a sus pasadas. También verifica que los MAC contados son $P\cdot C\cdot K$. Ambas comprobaciones se hacen en 648 formas, que incluyen los bordes ($P<8$, $C<3$, $G=0$, $R=0$, sin sesgo, transposición SIMD y desbordes min·min) y las 48 capas reales. Además, la fracción de MAC escalares de cada capa coincide con `fraccion_mac_c_escalar` del despacho del PR #61 en las 48 capas.

Coste por unidad, con sesgo y `memcpy` alineado:

| Parte | Instrucciones | Comprobación |
|---|---|---|
| 1 canal de salida × 8 posiciones | $694+47G+81R+[G>0]$ ($R>0$); $692+47G+[G>0]$ ($R=0$); +9 por cada `memcpy` no alineado; −1 en el último canal de la tesela | Diferencia de recuentos con $K$ y $K+1$; coincide para $C\in\{4,\dots,268\}$ |
| Por tesela, sin los canales de salida | $49+576G$ ($G>0$); 38 ($G=0$) | Ídem con $P$ y $P+8$ |
| Por posición sobrante y canal de salida | $80+26\lfloor C/3\rfloor+[r_3>0]\;(1+11r_3)$, con $r_3=C \bmod 3$ | Ídem con $P \bmod 8$ |

| $C$ | $G$ | $R$ | Instr. por OC × 8 pos. | MAC | Instr./MAC (sin la transposición) |
|---:|---:|---:|---:|---:|---:|
| 4 | 0 | 4 | 1018 | 32 | 31,81 |
| 12 | 1 | 4 | 1066 | 96 | 11,10 |
| 28 | 3 | 4 | 1160 | 224 | 5,18 |
| 76 | 9 | 4 | 1442 | 608 | 2,37 |
| 268 | 33 | 4 | 2570 | 2144 | 1,20 |
| 64 (solo con punteros desalineados) | 8 | 0 | 1069 | 512 | 2,09 |

Con $C=64$, la ruta `mult8` del PR #61 ejecuta 163 instrucciones para los mismos 512 MAC: 6,6 veces menos. La recuantización escalar exacta (583 instrucciones por canal de salida y tesela) domina cuando $C$ es pequeño. Cuando $C$ es grande domina el grupo de 47 instrucciones, en el que 21 son de `memcpy`. Las instrucciones de cada capa, separadas por partes, están en `results/runtime/kernels-esp-nn/conv-s8-1x1-coste-capas.csv`.

### Contraste con la medición existente de F2 (d, reanálisis)

micronets-vww2-oficial, el modelo de la familia medido en F2 (PR #68), ya tiene **11 capas** en esta ruta. Su índice de operador en F2 es `paso − 1`, porque `despacho_esp_nn.py` numera desde 1, y el `.tflite` medido es el mismo que el del despacho (SHA-256 `0c295ece…324c`, en `procedencia.json`). En F2 base, con la mediana en caliente:

- Esas 11 capas suman **6 756 086 ciclos**: el **53,2 %** de `Invoke()` (12 702 417) para el 31,6 % de los MAC. Son 6,81 ciclos/MAC, la misma cifra que el PR #71 obtuvo en frío.
- Las 15 capas `mult8` puras de vww2 hacen 1,12 ciclos/MAC y las 17 de mcunet-in0, 1,47 (`results/runtime/kernels-esp-nn/conv-s8-1x1-rutas-f2.csv`).

| Paso | Mapa | C | K | MAC | Instr. (b) | Instr./MAC | % instr. en grupo + `memcpy` | Ciclos F2 (d) | Ciclos/MAC | Ciclos/instr. | Residuo del ajuste | Residuo sin su forma | Ciclos 160 MHz / 240 MHz |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2 | 25×25 | 12 | 4 | 30 000 | 382 088 | 12,74 | 3,8 % | 431 428 | 14,38 | 1,129 | 1,30 % | 1,62 % | 0,995 |
| 4 | 25×25 | 4 | 8 | 20 000 | 639 150 | 31,96 | 0,0 % | 694 273 | 34,71 | 1,086 | −0,26 % | −1,53 % | 0,997 |
| 7 | 13×13 | 28 | 24 | 113 568 | 629 848 | 5,55 | 11,3 % | 709 607 | 6,25 | 1,127 | −0,77 % | −0,86 % | 0,998 |
| 10 | 13×13 | 28 | 20 | 94 640 | 531 104 | 5,61 | 11,2 % | 600 733 | 6,35 | 1,131 | −0,57 % | −0,63 % | 0,998 |
| 16 | 7×7 | 28 | 152 | 208 544 | 1 118 216 | 5,36 | 11,5 % | 1 265 497 | 6,07 | 1,132 | 0,16 % | 0,98 % | 0,995 |
| 21 | 7×7 | 28 | 152 | 208 544 | 1 118 216 | 5,36 | 11,5 % | 1 263 573 | 6,06 | 1,130 | 0,01 % | 0,83 % | 0,996 |
| 25 | 7×7 | 28 | 152 | 208 544 | 1 118 216 | 5,36 | 11,5 % | 1 264 922 | 6,07 | 1,131 | 0,12 % | 0,94 % | 0,995 |
| 39 | 4×4 | 76 | 32 | 38 912 | 102 803 | 2,64 | 26,3 % | 132 224 | 3,40 | 1,286 | 1,15 % | 1,56 % | 0,972 |
| 44 | 4×4 | 76 | 16 | 19 456 | 56 659 | 2,91 | 23,9 % | 74 414 | 3,83 | 1,313 | −1,58 % | −2,09 % | 0,970 |
| 50 | 4×4 | 28 | 56 | 25 088 | 133 523 | 5,32 | 11,8 % | 160 505 | 6,40 | 1,202 | 0,86 % | 1,08 % | 0,973 |
| 54 | 4×4 | 28 | 56 | 25 088 | 133 523 | 5,32 | 11,8 % | 158 910 | 6,33 | 1,190 | −0,13 % | 0,09 % | 0,982 |

**Lectura.**

1. **El recuento estático explica los ciclos medidos.** Los ciclos por MAC medidos varían 10 veces entre capas, de 3,40 a 34,71, mientras que los ciclos por instrucción solo varían entre 1,086 y 1,313. En las 7 capas de más de 400 000 ciclos están entre 1,086 y 1,132. La capa de $C=4$, la más cara por MAC (34,7 ciclos/MAC, el 5,5 % de `Invoke()` con el 0,6 % de los MAC), es pura recuantización y control escalar, y tiene el CPI más bajo.
2. **Calibración** (`conv-s8-1x1-calibracion.csv`). Se ajusta por mínimos cuadrados $\text{ciclos}=a\,I_g+b\,I_r+O$, donde:
    - $I_g$ son las instrucciones del grupo 8×8 más `memcpy`;
    - $I_r$ es el resto, código C escalar;
    - $O$ es una constante por operador: envoltorio de TFLM, despacho, perfilador y fallos de caché en frío.

    Resultado: $a=1{,}4827$, $b=1{,}0748$ y $O=9176$ ciclos. El residuo máximo es del 1,58 %. Si cada forma distinta (8 en total) se predice con el ajuste hecho sin ella, el residuo máximo es del 2,09 %. Con un CPI único los residuos llegan al 7,2 %. Interpretación, no demostrada: el grupo, con la llamada con ventana (`callx8`, `entry` y `retw`), el `jx` del trampolín, los saltos de `memcpy` y las dependencias entre cargas PIE, cuesta unos 1,48 ciclos por instrucción, y el código escalar unos 1,07. $O$ es un parámetro efectivo: supera los 7119 ciclos de la `CONV_2D` más pequeña de vww2 porque también absorbe costes que dependen de la capa, como los primeros accesos a los pesos.
3. **Límite de cómputo, no de memoria.** Al pasar de 240 a 160 MHz, el número de ciclos casi no cambia (cociente de 0,970 a 0,998). En las `mult8` de `1x1_oc_panel` de mcunet-in0, en cambio, baja a 0,71-0,75. Con 32 KB de caché, los ciclos cambian como mucho un 0,45 %.
4. **Contraste con el PR #73 (integrado).**
    - Con el *worker* de doble núcleo, estas capas no se aceleran (cociente de 0,9885 a 1,0053), mientras que las tres `mult8` de vww2 con mapas de 25×25 y 13×13 (pasos 5, 8 y 13) bajan a 0,66-0,80. En las 15 `mult8` el cociente va de 0,66 a 1,03, porque no se reparten las de menos de 32 posiciones, ni las de menos de 64 si tienen más de 96 canales (`esp_nn_conv_esp32s3.c:999-1000`). Es lo que predice la lectura del código: esta ruta no tiene versión de doble núcleo.
    - Con los kernels ANSI C de ESP-NN, estas capas solo son de 1,49 a 3,38 veces más lentas; esas tres `mult8`, de 11,7 a 16,0 (en las 15, de 0,94 a 17,6).
    - Con la arena en PSRAM, cuestan entre un 0,3 % y un 2,4 % más.

### Predicción refutable para la placa (micronets-vww4-oficial)

**Registro.** La predicción se escribió el 6 de diciembre de 2026 **en paralelo** a la medición de vww3 y vww4 del PR #78 y **sin acceso a sus registros**. Su commit (`afcc9f8`, 23:25:47 UTC) es, sin embargo, unos 21 minutos posterior a esa captura (23:04:42-23:08:10 UTC). Es una predicción ciega, pero no prerregistrada, y Git no puede demostrar que fuera ciega, así que su confirmación tiene menos peso probatorio (corrección de la revisión mutua de 3chan). Ni F2 (PR #68) ni el PR #73 incluyen vww3 ni vww4. El modelo de conteo sale solo del desensamblado. La calibración ($a$, $b$, $O$) usa solo las 11 capas de vww2 y queda fija antes de ver ninguna medición de vww4.

**Método.** Para cada capa, la predicción central es $a\,I_g+b\,I_r+O$. El intervalo va desde el mínimo hasta el máximo de las predicciones de los 8 ajustes que dejan fuera una forma, ensanchado por el residuo máximo del ajuste (±1,58 %).

**Condiciones de validez.** Las de F2 base: el mismo firmware (`tflm-esp-nn-arena`), ESP-IDF v5.5.4 con GCC 14.2, ESP-NN `9f16d67`, esp-tflite-micro `131773e6`, 240 MHz, 64 KB de caché de datos y arena en SRAM interna. La arena de vww4 con scratch es de 131 328 B ([arena de TFLM con ESP-NN](arena-tflm-esp-nn.md)), así que cabe. Además: modelo embebido con `.balign 16`, ciclos por operador como mediana en caliente con el mismo perfilador y un núcleo. Si cambia alguna de estas condiciones, la predicción no se aplica.

| Paso | Mapa | C | K | MAC | Instr. (b) | Instr./MAC | % instr. en grupo + `memcpy` | Ciclos predichos | Intervalo de ciclos | Ciclos/MAC |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| 4 | 64×64 | 4 | 4 | 65 536 | 2 103 859 | 32,10 | 0,0 % | 2 270 331 | 2 228 676 – 2 335 164 | 34,01 – 35,63 |
| 5 | 64×64 | 4 | 8 | 131 072 | 4 188 723 | 31,96 | 0,0 % | 4 511 071 | 4 427 285 – 4 639 781 | 33,78 – 35,40 |
| 8 | 32×32 | 12 | 14 | 172 032 | 1 990 195 | 11,57 | 4,2 % | 2 182 527 | 2 137 651 – 2 234 239 | 12,43 – 12,99 |
| 10 | 32×32 | 14 | 16 | 229 376 | 2 604 083 | 11,35 | 4,0 % | 2 850 981 | 2 791 867 – 2 919 069 | 12,17 – 12,73 |
| 15 | 16×16 | 28 | 32 | 229 376 | 1 244 723 | 5,43 | 11,6 % | 1 405 861 | 1 371 797 – 1 429 012 | 5,98 – 6,23 |
| 29 | 8×8 | 44 | 268 | 754 688 | 2 712 051 | 3,59 | 18,6 % | 3 129 530 | 3 038 177 – 3 185 820 | 4,03 – 4,22 |
| 31 | 8×8 | 268 | 40 | 686 080 | 974 899 | 1,42 | 50,9 % | 1 259 431 | 1 194 422 – 1 290 004 | 1,74 – 1,88 |
| 34 | 8×8 | 44 | 268 | 754 688 | 2 712 051 | 3,59 | 18,6 % | 3 129 530 | 3 038 177 – 3 185 820 | 4,03 – 4,22 |
| 36 | 8×8 | 268 | 52 | 891 904 | 1 221 619 | 1,37 | 52,8 % | 1 585 338 | 1 500 979 – 1 624 634 | 1,68 – 1,82 |
| 39 | 8×8 | 52 | 268 | 891 904 | 2 817 427 | 3,16 | 21,5 % | 3 283 892 | 3 182 776 – 3 345 183 | 3,57 – 3,75 |
| 41 | 8×8 | 268 | 44 | 754 688 | 1 057 139 | 1,40 | 51,6 % | 1 368 067 | 1 296 608 – 1 401 548 | 1,72 – 1,86 |
| 44 | 8×8 | 52 | 192 | 638 976 | 2 026 419 | 3,17 | 21,4 % | 2 363 800 | 2 291 887 – 2 407 617 | 3,59 – 3,77 |
| 47 | 8×8 | 68 | 172 | 748 544 | 1 956 819 | 2,61 | 26,4 % | 2 323 355 | 2 246 528 – 2 369 041 | 3,00 – 3,17 |
| 49 | 8×8 | 172 | 68 | 748 544 | 1 188 467 | 1,59 | 45,2 % | 1 505 533 | 1 434 685 – 1 540 628 | 1,92 – 2,06 |
| 51 | 8×8 | 68 | 172 | 748 544 | 1 956 819 | 2,61 | 26,4 % | 2 323 355 | 2 246 528 – 2 369 041 | 3,00 – 3,17 |
| 53 | 8×8 | 172 | 48 | 528 384 | 867 507 | 1,64 | 43,7 % | 1 096 154 | 1 046 057 – 1 121 129 | 1,98 – 2,12 |
| 56 | 8×8 | 68 | 288 | 1 253 376 | 3 251 379 | 2,59 | 26,6 % | 3 857 044 | 3 727 277 – 3 933 671 | 2,97 – 3,14 |

**Predicciones.** El índice de operador en el perfil es `paso − 1`.

- **P1, agregado.** Las 17 capas `1x1_fallback` de micronets-vww4-oficial (10 227 712 MAC) suman entre **39 250 659 y 41 180 463 ciclos**, con un valor central de 40 445 802. Son **3,84-4,03 ciclos/MAC** y 163,5-171,6 ms a 240 MHz.
- **P2, por capa.** Cada capa cae dentro de su intervalo de la tabla. Los ciclos por MAC deben ordenarse por $C$: entre 34 y 36 con $C=4$ y entre 1,7 y 1,9 con $C=268$.
- **P3, frente a `mult8`** (derivada de P1). Los ciclos por MAC agregados son **2,61-2,74 veces** los de las 17 capas `mult8` de `1x1_batched` de mcunet-in0 medidas en F2 (1,472 ciclos/MAC), y 3,41-3,58 veces los de las 15 de vww2 (1,124).
- **P4, cota inferior.** `Invoke()` de micronets-vww4-oficial no baja de 39,25 millones de ciclos (163,5 ms a 240 MHz), porque solo estas capas ya los suman.

**Criterios de refutación.**

- P1 queda refutada si la suma medida cae fuera del intervalo.
- P2 queda refutada si alguna capa cae fuera de su intervalo. Hay que informar de cuántas caen fuera y en qué sentido.
- Una refutación con las condiciones de validez cumplidas indicaría que la calibración en vww2 no se extrapola. En vww4 la fracción de instrucciones del grupo llega al 52,8 %, frente al 26,3 % de vww2, así que el candidato más probable es el coeficiente $a$, que se ajustó en un rango más estrecho. El recuento de instrucciones no se pondría en duda por ello: está verificado por conservación del flujo.

**vww3, como referencia secundaria** (`conv-s8-1x1-prediccion.csv`). La predicción es de 48 183 426 a 50 617 815 ciclos para sus 20 capas (4,02-4,22 ciclos/MAC). Es menos fiable por dos motivos. Con $C$ impar, el 74 % de las llamadas a `memcpy` siguen el camino no alineado, de 30 instrucciones, que vww2 no ejercita (el 61 % de las llamadas de vww3). Y la fracción del grupo llega al 60,6 %.

### Contraste con la medición del PR #78 (revisión de 3chan)

En la configuración `interna` del PR #78, micronets-vww4-oficial se midió con arena estática de 254 448 B en SRAM, a 240 MHz y con 64 KB de caché de datos. Cumple las condiciones de validez, con una salvedad: el binario no es el de F2 base. Las fuentes, el compilador y las banderas son los mismos, pero no se comparó el código máquina. Las cifras medidas son medianas en caliente del perfil por operador.

| Punto | Predicho | Medido | Resultado |
|---|---|---|---|
| P1 | 39 250 659-41 180 463 ciclos (3,84-4,03 ciclos/MAC) | 40 183 714 ciclos (−0,65 % del centro), 3,929 ciclos/MAC | se confirma |
| P2 | cada capa en su intervalo | 17 de 17 dentro | se confirma |
| P3 | 2,61-2,74 veces `mult8` | 2,669 | se confirma |
| P4 | `Invoke()` ≥ 39,25 M ciclos | 63 471 230 ciclos (264,46 ms) | se confirma; la cota es muy holgada |

- **Error sistemático por capa según $C$:** de +0,4 % con $C$ pequeño a −1,9 % con $C$ grande. *Inferencia:* el coeficiente $a$ está algo sobrestimado.
- **vww3, referencia secundaria:** el agregado medido, 49 430 306 ciclos (4,122 ciclos/MAC), cae dentro del intervalo. Una de sus 20 capas, el paso 2 con $C=9$ y 1 817 246 ciclos, queda un 1,28 % por encima de su límite superior. Para vww3 no se registró una predicción formal por capa.
- **Detalle completo:** el comentario de revisión de 3chan en el PR #77.

### Limitaciones de este apartado

- **Ciclos.** Los ciclos de vww3 y vww4 de la tabla son una predicción calibrada, no una medición. La medición del PR #78 está en el contraste anterior. Las 11 capas de vww2 tienen 8 formas distintas, y en ellas el grupo pesa como mucho el 26 % de las instrucciones. El ajuste no separa el coste de la llamada con ventana, el de `memcpy` y el de las cargas PIE. Tampoco se consultaron latencias en el TRM.
- **Desbordes de la ventana de registros.** Se supone que las llamadas repetidas a `memcpy`, siempre a la misma profundidad, no provocan desbordes ni recargas de la ventana tras la primera. No se ha comprobado.
- **Semántica PIE.** Los 8 MAC por `ee.vsmulas.s16.*` y los carriles de 40 bits se toman, como en el PR #61, de los comentarios de ESP-NN y de `tie.h`, no del TRM.
- **Supuestos de forma.** El recuento supone sesgo presente (verificado en los flatbuffers de MicroNets), ningún caso min·min y filtros alineados a 16 en el flatbuffer (verificado). La alineación de `memcpy` en el firmware de la medición futura es un supuesto.
- **Compilador.** Con GCC 16.1 el código es distinto (551 instrucciones estáticas). No se calculó su recuento dinámico.
- **Alcance.** No se proponen ni se evalúan alternativas (Fase II).

### Reproducción de este apartado

```bash
# Opcional: regenera los dos listados desde el objeto y el ELF de F2 y la ROM del ESP32-S3
# (toolchain de ESP-IDF en C:\Espressif\tools; build en ../tmp-mcu/b-f2-base, fuera del repositorio)
python scripts/vision/analizar_conv_s8_1x1.py --generar
# Recuento, verificación del flujo, contraste con F2 y predicción (Python del sistema, sin numpy)
python scripts/vision/analizar_conv_s8_1x1.py
# -> results/runtime/kernels-esp-nn/conv-s8-1x1-{bloques,coste-capas,calibracion,prediccion,rutas-f2}.csv
```

Dos ejecuciones de `--generar` producen listados idénticos byte a byte. El SHA-256 del objeto es `f2b2a102…88f9` y el de la ROM `esp32s3_rev0_rom.elf` (esp-rom-elfs 20241011), `c0ce0f33…4cfd`.
