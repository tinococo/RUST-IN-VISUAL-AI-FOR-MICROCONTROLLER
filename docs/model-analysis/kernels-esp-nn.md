# Kernels de ESP-NN en ESP32-S3: bucles internos, coste estático y recuantización

**Fecha:** 5 de diciembre de 2026. **Autor:** Claude Code (subagente científico); revisado, corregido y completado por Claude Code (1chan) el mismo día (sección «Verificación independiente»). **Base:** ESP-NN `9f16d67ff3fd238976f39904f8afcd8f6a1f43f6`, TFLite Micro `c30ea54c`, ESP-IDF v5.5.4 (solo cabeceras), GCC 16.1 y binutils 2.46 (`xtensa-esp32s3-elf`). **Complementa:** el [despacho por capa](despacho-esp-nn.md), que decide qué kernel ejecuta cada capa. Este documento no repite ese análisis: estudia qué hace cada kernel por dentro.

## Resumen

- **Conv 1×1, ruta `mult8` (`.S`):** el bucle interno tiene 19 instrucciones para 128 MAC (16 canales de entrada × 8 posiciones × 1 canal de salida), es decir, 6,74 MAC por instrucción. Con el epílogo y la recuantización, el coste por canal de salida y tesela de 8 posiciones es de $19(C/16-1)+106$ instrucciones para $8C$ MAC: 3,14 MAC por instrucción con $C=64$.
- **Conv 1×1, ruta ACCX (C con ensamblador en línea):** $26+2\,n_{blk}$ instrucciones por par de posiciones, con $n_{blk}=C/16\le 6$, para $32\,n_{blk}$ MAC, incluidas la recuantización y la escritura. Con $C=64$ son 34 instrucciones para 128 MAC, 17 instrucciones por salida.
- **Depthwise 5×5 (`kxk`):** el bucle MAC tiene 64 instrucciones para 400 MAC (25 tomas × 16 canales), 6,25 MAC por instrucción. El camino completo de un par de píxeles × 16 canales tiene 688 instrucciones para 800 MAC, porque la recuantización consume el 68 % de las instrucciones (466 de 688). Con 3×3 son 618 instrucciones para 288 MAC.
- **Depthwise 7×7 (ruta s16):** 3 instrucciones para 8 MAC por toma, con unas 27 de sobrecoste por fila del filtro; el total estimado es de unas 640 instrucciones por píxel y grupo de 8 canales (392 MAC).
- **Recuantización:** todas las variantes que ejecutan los kernels dominantes en la configuración por defecto son **bit a bit iguales** a `MultiplyByQuantizedMultiplier` de TFLM con doble redondeo si $\lvert x\,2^{ls}\rvert<2^{30}$. Ese dominio lo cumplen 115 552 de los 115 553 canales con multiplicador no nulo de los 18 modelos, y el canal restante tampoco puede discrepar. Los 2150 canales con multiplicador nulo y los 74 de **multiplicador negativo** (escalas de peso negativas en mcunet-in3) también coinciden (ver «Verificación independiente»). La igualdad está demostrada abajo y la emulación da **0 discrepancias** en 2,7 millones de casos realistas por variante. Las únicas diferencias aparecen cuando $\lvert x\,2^{ls}\rvert \ge 2^{30}$ o cuando $x\,2^{ls}=m=-2^{31}$. Un predicado exacto explica el 100 % de los casos discrepantes.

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

`scripts/vision/compilar_kernels_esp_nn.sh` compila 15 fuentes de ESP-NN para ESP32-S3 sin tocar `upstream/`. Los objetos van a un directorio temporal y en `results/kernels-esp-nn/desensamblado/` solo quedan los desensamblados (`objdump -d -r`), `compilacion.log` y `simbolos.txt`.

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

Los fragmentos son copias literales de `results/kernels-esp-nn/desensamblado/` (dirección, código y mnemónico). Las líneas que empiezan por `##` son anotaciones de este documento.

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

**Fecha:** 5 de diciembre de 2026. **Autor:** Claude Code (1chan). Revisión del trabajo anterior, que había quedado a medias y sin revisar.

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
- **SLBC** (`results/slbc-empaquetado/tabla.csv` del PR #58, con signo, T = 1 y operandos de 32 bits): con W = 32 basta `MULL` (1 instrucción) y con W = 64 hacen falta `MULL` + `MULSH` (2).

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
# -> results/kernels-esp-nn/desensamblado/*.txt, compilacion.log, simbolos.txt

# 2. Recuento de bucles (lee el paso 1)
python scripts/vision/analizar_bucles_esp_nn.py
# -> results/kernels-esp-nn/bucles-hw.csv, bucles-internos.csv

# 3. Emulación de la recuantización (Python 3.14.3, numpy 2.5.3; unos 10 s)
python scripts/vision/emular_recuantizacion_esp_nn.py
# -> results/kernels-esp-nn/recuantizacion-comparacion.csv
```

Variables opcionales del paso 1: `ESP_NN` (por defecto `../upstream/esp-nn`), `IDF`, `TC` y `SALIDA`. El paso 3 admite `--escala` para multiplicar el número de casos y `--salida` para cambiar la ruta del CSV.
