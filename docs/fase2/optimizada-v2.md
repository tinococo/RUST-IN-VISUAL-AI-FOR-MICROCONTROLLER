# Motor Rust optimizado, segunda iteración (v2): diagnóstico de la v1, predicción y diseño

Documento de la segunda iteración de la Fase II (Issue #87), autorizada por el usuario el 2026-12-09. Rama `implementacion/fase2-optimizada-v2`, creada desde `implementacion/fase2-optimizada` (`8823cdf`). La v1 se conserva tal cual: es un resultado medido.

| Etiqueta | Significado |
|---|---|
| **[M-placa]** | Medido en el ESP32-S3 |
| **[M-host]** | Medido en el PC |
| **[P]** | Demostrado, contado en el desensamblado o comprobado exhaustivamente |
| **[H]** | Hipótesis o predicción, sin medir |

## 1. Diagnóstico de la v1

### 1.1 Qué se midió [M-placa]

Fase III, arranque 1 (2026-12-09), build B3 (`D:/nyb/b3/neuroyams_lab_fw_idf.elf`, SHA-256 `458e3178…67dd`). Equivalencia perfecta en los 9 pares motor × modelo, pero el optimizado v1 es más lento que TFLM + ESP-NN: 5,2× en `colabnas-k2-c3`, 5,6× en `wv-anas-benalla` y 1,9× en `wv-benx13` (`ciclos_motor`, mediana). Los datos por paso son de `por_paso.csv` (modo `inspeccion`, SHA-256 `520ce629…f767`), en el worktree de medición; aquí solo se leen.

Las CONV y las DW concentran la pérdida (suma de los pasos, ciclos):

| Modelo | Ruta v1 | Capas | v1 | TFLM | v1/TFLM | Ciclos perdidos |
|---|---|---:|---:|---:|---:|---:|
| colabnas-k2-c3 | `pie_conv` | 4 | 4 715 198 | 759 481 | 6,21 | 3 955 717 |
| wv-anas-benalla | `pie_conv` | 15 | 13 517 808 | 2 726 212 | 4,96 | 10 791 596 |
| wv-anas-benalla | `pie_dw` | 13 | 11 699 724 | 1 946 462 | 6,01 | 9 753 262 |
| wv-benx13 | `pie_conv` | 16 | 9 294 355 | 5 711 921 | 1,63 | 3 582 434 |
| wv-benx13 | `pie_dw` (PAD fusionado) | 8 | 4 329 706 | 1 723 070 | 2,51 | 2 606 636 |

### 1.2 Método [P]

1. Desensamblado de `optimizado::conv::conv::<Pie>` (0x4204e518, 3073 B) y `optimizado::dw::dw::<Pie>` (0x4204f11c, 2175 B) del ELF B3 con `xtensa-esp32s3-elf-objdump` (esp-14.2.0_20260121, ESP-IDF v5.5.4). Copia en `results/fases/fase2/v2/desensamblado-v1/`.
2. Recuento de instrucciones por región del camino caliente (direcciones en `scripts/fase2/diagnostico_v1.py`).
3. Modelo de instrucciones dinámicas por capa: cada región multiplicada por su número de ejecuciones, que sale de las formas del manifiesto (píxeles, bloques de 16 carriles, tramos de QACC, canales reales, columnas copiadas). `memcpy`/`memset` de la ROM se cuentan a 20 instrucciones por llamada (estimación estática de `esp32s3_rev0_rom.elf`, 0x40056f44 y 0x400570c8).
4. Contraste con los ciclos por paso medidos: `results/fases/fase2/v2/diagnostico-v1.csv`.

Reproducción:

```text
python -I scripts/fase2/diagnostico_v1.py --aot D:/investigacion/NEUROYAMS-LAB/tmp-fase2-opt/aot-b3 \
    --por-paso <arranque1>/por_paso.csv --dis-conv results/fases/fase2/v2/desensamblado-v1/conv_v1.s \
    --dis-dw results/fases/fase2/v2/desensamblado-v1/dw_v1.s --csv results/fases/fase2/v2/diagnostico-v1.csv
```

### 1.3 Coste por región [P]

| Región (v1) | Instrucciones | Se ejecuta |
|---|---:|---|
| MAC de CONV: `ee.vldbc.8.ip` + `ee.vld.128.ip` + `ee.vmulas.s8.qacc` + `addi` + `bnez` | 5 | por término y bloque de 16 canales de salida |
| MAC de DW: 2 × `ee.vld.128.xp` + `ee.vmulas.s8.qacc` + `addi` + `bnez` | 5 | por toma y bloque de 16 canales |
| Volcado de QACC y desempaquetado de 16 carriles de 20 bits con **40 `l8ui`** y desplazamientos (el compilador no usa cargas de palabra: `from_le_bytes` sobre `&[u8]`) | 227 (CONV), 244 (DW) | por píxel y bloque |
| Recuantización escalar por canal: 4 comprobaciones de límites, 6 cargas desde la pila, SRDHM de 64 bits con acarreo (`mull`, `mulsh`, `src`), RDBPOT con desplazamiento variable (`ssl`/`sll`/`ssr`/`sra`), clamp y `s8i` | **53** (CONV), 53 (DW) | por salida |
| Cabecera de bloque, selección de fila y de tramo, con comprobaciones de límites y derrames a la pila | 46 + 31/fila + 45/tramo (CONV) | por píxel y bloque |
| Copia de filas: una llamada a `memcpy` (y en DW otra a `memset`) **por columna** y por fila del núcleo, y cada fila de entrada se copia `kh` veces | ≈ 55 (CONV) y ≈ 100 (DW) por columna | por fila de salida |

### 1.4 El modelo cuadra con lo medido [P + M-placa]

Con el modelo de 1.2, el cociente ciclos medidos / instrucciones modeladas (CPI) es casi constante:

- **CONV** (35 capas): CPI agregado **1,573**; mediana 1,595; mínimo 1,500.
- **DW** (21 capas): CPI agregado **1,680**; mediana 1,704; mínimo 1,619.

En las capas grandes (más de 300 000 ciclos) el CPI está entre 1,50 y 1,70. Las capas pequeñas llegan a 2-4: tienen costes fijos por llamada que el modelo no cuenta, como el prólogo, la puesta a cero de los búferes de volcado y las cachés frías. Por tanto, el modelo explica los ciclos medidos con un CPI estable; la diferencia con TFLM está en el **número de instrucciones**, no en paradas del procesador.

Reparto de las instrucciones modeladas:

| Ruta | MAC | Control | Volcado + desempaquetado | Recuantización | Copias |
|---|---:|---:|---:|---:|---:|
| CONV (35 capas) | 12,5 % | 14,7 % | 19,1 % | **47,6 %** | 5,1 % |
| DW (21 capas) | 7,1 % | 14,0 % | 16,9 % | **49,5 %** | 12,5 % |

### 1.5 Explicación cuantitativa del ×5-6 [P + M-placa]

Instrucciones por salida int8 en capas representativas, frente a los ciclos por salida de TFLM + ESP-NN [M-placa] y a los recuentos estáticos de ESP-NN de la Fase I [P, PR #61 y #77, `docs/model-analysis/kernels-esp-nn.md`]:

| Capa | v1: instr./salida (recuant. + desemp. + control + MAC + copias) | v1: ciclos/salida | TFLM: ciclos/salida | ESP-NN (Fase I): instr./salida |
|---|---|---:|---:|---|
| anas paso 3, CONV 1×1 24→24 | 93 = 53 + 19 + 10 + 10 + 0 | 140 | 23,7 | `mult8`/ACCX: 14-20 (C múltiplo de 16) |
| anas paso 9, CONV 1×1 48→48 | 90 = 53 + 14 + 8 + 15 + 0 | 140 | 20,3 | ACCX: 15-17 |
| anas paso 2, DW 5×5 C = 24 | 120 = 53 + 20 + 19 + 10 + 18 | 197 | 31,8 | `kxk` 5×5: 21,5 |
| colabnas paso 1, CONV 3×3 3→2 | 436 = 53 + 114 + 124 + 68 + 68 (+10) | 691 | 84,2 | — |
| benx13 paso 4, CONV 1×1 12→36 | 88 = 53 + 19 + 10 + 5 + 0 | 132 | 148,5 (`1x1_fallback`) | `1x1_fallback`, C = 12: 822/8 ≈ 103 (sin la transposición) |

Conclusiones:

1. **La causa principal no es el MAC.** El bucle PIE supone el 7-15 % de las instrucciones. Son 5 instrucciones por cada 16 MAC, sin cargas fusionadas, frente a 1 en el bucle ACCX de ESP-NN.
2. **La recuantización escalar cuesta 53 instrucciones por salida**, frente a unas 12 en la forma ACCX de ESP-NN (Lema 3 de la Fase I). Ella sola supera el coste total por salida de TFLM: 53 × 1,57 ≈ 83 ciclos, frente a 20-32.
3. **El desempaquetado byte a byte de QACC** cuesta unas 14 instrucciones por carril, mientras que con cargas de palabra bastan unas 3,5.
4. **Carriles desperdiciados:** con C_out = 2 (colabnas paso 1), 14 de los 16 carriles calculan ceros, y el volcado y el control se pagan por bloque de 16. Por eso la primera CONV de colabnas sale a 436 instrucciones por salida.
5. **Copias:** en DW suponen el 13 %, porque `memcpy` + `memset` se llaman por columna y cada fila se copia `kh` veces.
6. Con un CPI de 1,5-1,7, los 90-120 instr./salida de la v1, frente a los 15-25 de ESP-NN, explican el **×5-6**. En `wv-benx13`, ESP-NN cae en rutas escalares lentas (`1x1_fallback`, `dw_s16_chpad`), de unas 100 instr./salida, y la v1 solo pierde 1,9×.

**Limitaciones.** El recuento de `memcpy`/`memset` es una estimación (20 instrucciones). Las regiones se eligieron a mano en el desensamblado y no se midió el número de ejecuciones de cada una: es un modelo, contrastado solo a través del CPI resultante.

## 2. Diseño de la v2 y predicción PT3.0-bis

### 2.1 Principios

Se atacan las causas de 1.5 por orden de instrucciones perdidas:

1. recuantización (≈ 48 %);
2. volcado y desempaquetado (≈ 18 %);
3. control (≈ 14 %);
4. copias (5-13 %);
5. MAC (7-13 %).

La igualdad bit a bit se mantiene con la misma estrategia que la v1: modelo portable en el host, pruebas aleatorias y exhaustivas, y autoprueba en la placa de cada instrucción PIE nueva.

**Recuantización rápida «ACCX» (Lema 3 de la Fase I, `docs/model-analysis/kernels-esp-nn.md`).** Por canal se precalculan cuatro palabras: `b4 = 4·b'`, `m`, `r = 1 + 2^rs + o_y·2^(rs+1)` y `sh = rs + 1`. Por salida, con `acc` el acumulador sin sesgo:

```text
t = 4·acc + b4                  (addx4)
u = mulsh(t, m)                 (= ⌊x·m / 2^30⌋, x = acc + b')
y = (u + r − 2·[u < −1]) >> sh  (addi, srai 31, add, addx2, ssr, sra)
y = clamp(y, act_min, act_max)
```

Es igual a `MBQM(x, m, −rs) + o_y` si |x| < 2^29, m ∈ [2^30, 2^31), 1 ≤ rs ≤ 21 y |o_y| ≤ 128. En los tres modelos se cumple: rs ∈ [4, 13], |x| ≤ 898 018 < 2^20 [P, manifiestos]. Coste: 8 instrucciones de cálculo, más 4 cargas, el clamp y el `s8i`. En la v1 eran 53.

### 2.2 CONV: `conv_accx` (carriles = términos, acumulador ACCX)

- Por píxel de salida, la ventana del núcleo (`kh` filas de `kw·cin` bytes) se carga en `q0..q(nv−1)` con cargas no alineadas. Es el patrón de ESP-NN `ee.ld.128.usar.ip` ×2 + `ee.src.q` (`esp_nn_conv_esp32s3.c:483-492`), con `nv = kh·⌈kw·cin/16⌉ ≤ 6`.
- Por canal de salida, el producto escalar se acumula en ACCX (40 bits) con `ee.vmulas.s8.accx.ld.ip`, que carga los pesos de forma fusionada. Siguen `rur.accx_0`, la recuantización ACCX y `s8i`, todo en un único bloque `asm!`. Presupuesto [H]: `nv + 22` instrucciones por salida y `5·nv + 20` por píxel.
- **Modo filas** (núcleos k×k o con relleno, incluido el PAD fusionado): por fila de salida se copian las `kh` filas de entrada a un scratch, con el relleno `−o_x` y una holgura que cubre la lectura de las cargas no alineadas. Es una copia de fila entera por fila del núcleo, no por columna como en la v1.
- **Modo directo** (1×1 sin relleno): se lee la entrada en su sitio. Los últimos píxeles, cuyas ventanas pasarían del final del tensor, se copian a un búfer de la pila.
- Con C_out pequeño no se desperdician carriles: cada salida es una reducción de `nv` vectores. Esto resuelve la primera CONV de colabnas (C_out = 2).
- Pesos: `[oc][fila][segmento][16]`, con ceros fuera de `kw·cin`. Sesgo plegado `b' = b + o_x·Σw` y relleno virtual `−o_x`, como en la v1.
- La CONV con `nv > 6` (solo `wv-benx13` paso 27, C_in = 128) conserva la ruta v1.

### 2.3 DW: `dw_anillo` (carriles = canales, QACC)

- Anillo de `kh` filas de entrada rellenas (canales a C16 con 0, espacio con `−o_x`). Cada fila de entrada se copia **una sola vez**, con palabras de 32 bits, y no `kh` veces con `memcpy` por columna. El scratch tiene el mismo tamaño que en la v1.
- MAC: un bloque `asm!` por píxel y bloque de 16 canales recorre las `kh` filas (tabla de punteros) con cargas fusionadas: `ee.vld.128.ip` de pesos + `ee.vmulas.s8.qacc.ld.xp`, 2 instrucciones por toma (5 en la v1).
- Volcado de QACC y desempaquetado de 20 bits con cargas de palabra alineadas (unas 3,5 instrucciones por carril, frente a 14) y recuantización ACCX por canal.
- Presupuesto [H]: `kh·(2·kw + 6) + 73` por píxel y bloque, 18 por salida y `C/2 + (C16 − C)/4 + 6` por columna copiada.

### 2.4 Predicción refutable (PT3.0-bis) [H]

Se registra en un commit propio antes de implementar y de medir: `results/fases/fase2/prediccion-fase3-v2.json` (`scripts/fase2/prediccion_fase3_v2.py`). Ciclos del motor (`ciclos_motor`, mediana):

- los pasos que no cambian se toman de la v1 medida, ±5 %;
- CONV/DW, presupuesto × [0,9; 1,2] × CPI [1,35; 1,80];
- en las capas de ≤ 49 píxeles se suma el exceso fijo de la v1 con un factor de 0,5 a 1,2;
- se aplica la relación `ciclos_motor / suma de pasos` de la v1.

| Modelo | TFLM + ESP-NN [M-placa] | v1 [M-placa] | v2: mín.-máx. (central) [H] | v2/TFLM [H] |
|---|---:|---:|---:|---:|
| colabnas-k2-c3 | 0,943 M | 4,91 M | 0,68-1,07 M (0,82) | 0,72-1,13 |
| wv-anas-benalla | 4,42 M | 24,95 M | 5,13-9,39 M (6,71) | 1,16-2,12 |
| wv-benx13 | 7,24 M | 13,51 M | 3,26-5,74 M (4,14) | 0,45-0,79 |

Lectura:

- se predice que la v2 recupera el ×3,5-5 de la v1 en los tres modelos;
- **anas seguiría más lento que TFLM**: las rutas SIMD de ESP-NN procesan 1×1 y DW con 15-22 instrucciones por salida, frente a las 24-28 del presupuesto de la v2;
- colabnas quedaría en torno a la paridad;
- benx13 quedaría claramente por debajo de TFLM.

**Criterio de refutación.** Para cada modelo, la predicción queda refutada si la mediana medida cae fuera de [mín., máx.]. **Memoria [H]:** la arena de la v2 estará entre la de la v1 − 64 B y la de la v1 + 1024 B.

## 3. Implementación de la v2 y equivalencia bit a bit

### 3.1 Qué cambió en cada kernel

| Causa en la v1 (§1.5) | v2 | Archivo |
|---|---|---|
| Recuantización escalar de 53 instrucciones por salida | Recuantización ACCX con 4 parámetros por canal precalculados por el generador. En CONV va en el mismo `asm!` que el producto escalar; en DW, en un bucle `asm!` por lotes (`recuantizar_lote`). Unas 21 instrucciones por salida, incluidas las cargas, el clamp, el `s8i` y el bucle | `optimizado/aritmetica.rs`, `accx.rs` |
| Desempaquetado byte a byte de QACC (≈ 14 por carril) | `desempaquetar_palabras`: 5 cargas de palabra alineadas por mitad (≈ 3,5 por carril) | `dw_anillo.rs` |
| MAC sin cargas fusionadas (5 por toma) | DW: `ee.vmulas.s8.qacc.ld.xp` + `ee.vld.128.ip`, 2 por toma, con las filas en una tabla de direcciones construida una vez por fila de salida. CONV: `ee.vmulas.s8.accx.ld.ip`, 1 por vector de 16 términos | `dw_anillo.rs`, `accx.rs` |
| Carriles desperdiciados con C_out pequeño | CONV con carriles = términos: cada salida es una reducción de `nv` vectores, sea cual sea C_out | `conv_accx.rs` |
| Copias con `memcpy` por columna y cada fila copiada `kh` veces | DW: anillo en el que cada fila se copia una vez, con palabras de 32 bits. CONV: una copia de fila entera por fila del núcleo (modo filas) o lectura en el sitio (modo directo) | `dw_anillo.rs`, `conv_accx.rs` |
| Comprobaciones de límites y derrames a la pila dentro del bucle | Las comprobaciones se hacen una vez por capa (`assert!` de tamaños) y los bucles calientes van en `asm!` | todos |

Rutas por modelo [P, `results/fases/fase2/v2/generacion-resumen.json`]:

- colabnas: 4 CONV `accx_conv` (modo filas).
- anas: 15 `accx_conv` (1 en filas y 14 en directo) y 13 `dw_anillo`.
- benx13: 15 `accx_conv`, 8 `dw_anillo` y 1 `pie_conv` de la v1 (paso 27, C_in = 128, `nv = 8`).

Los demás pasos no cambian. La arena es la misma que en la v1: 15 008, 34 672 y 29 536 B [P, plan del generador]. La variante equivalente no cambia: mismos SHA-256 de `equivalente.rs`.

### 3.2 Demostraciones [P]

1. **Recuantización ACCX:** Lema 3 de la Fase I, demostrado de nuevo en `aritmetica.rs` (`recuantizar_accx`). Precondiciones: `|acc + b'| < 2^29`, `m ∈ [2^30, 2^31)`, `1 ≤ rs ≤ 21` y `|zp| ≤ 128`. El generador las verifica por capa y las escribe en el manifiesto (`rs_le_21`, `cota_menor_2e29`, `zp_salida_int8`). La prueba `precondiciones_del_manifiesto` las vuelve a comprobar y recalcula `param_accx` canal a canal.
2. **ACCX exacto:** cada salida suma como mucho `nv·16 ≤ 96` productos s8 × s8, así que `|Σ| ≤ 96·2^14 < 2^31 < 2^39`. Los 32 bits bajos (`rur.accx_0`) son el entero exacto y el orden de suma es libre (Lema A). Las posiciones de la ventana con peso 0 (fuera de `kw·cin`) no aportan nada, sea cual sea el byte leído.
3. **Relleno virtual:** el mismo argumento de la v1. El modo filas escribe `−o_x` en las columnas y filas de relleno (también en el PAD fusionado, que el generador exige que valga `−o_x`). Con `b' = b + o_x·Σw`, cada toma de relleno aporta 0.
4. **Memoria de las ventanas no alineadas:** el patrón `ld.128.usar` ×2 + `src.q` lee los 32 bytes `[⌊d/16⌋·16, +32)`.
    - En modo filas, cada fila tiene `L = ⌈((W_out−1)·sw·cin + 16·nseg + 16)/16⌉·16` bytes. La última ventana empieza en `(W_out−1)·sw·cin + 16·(nseg−1)`, así que su lectura termina antes de `L`. La holgura se pone a 0.
    - En modo directo, cada píxel cuya ventana saldría de la entrada (o que empieza antes de una entrada no alineada) se copia antes a un búfer alineado de 128 bytes de la pila.
    - El modelo portable aborta si alguna ventana sale de su fuente.
5. **Anillo:** la fila rellena `rp` va a la ranura `rp mod kh`. En la fila de salida `oy` se usan las `kh` filas consecutivas `oy·sh … oy·sh + kh − 1`, que caen en ranuras distintas. Las que se cargan (de `max(cargadas, oy·sh)` en adelante) solo sustituyen a filas de índice menor que `oy·sh`, que ya no se usan. Por tanto, cada fila se copia una vez y ninguna se sobrescribe mientras se usa.
6. **Carriles de 20 bits en DW:** con `kh·kw ≤ 31`, `|suma parcial| ≤ 31·2^14 < 2^19`. El modelo lo comprueba en cada suma.

### 3.3 Resultados en el host [M-host, P]

Resumen en `results/fases/fase2/v2/pruebas-host.json`.

- **Kernels** (`cargo test --release`, 36 pruebas verdes):
    - Lema 3 exhaustivo en `|x| ≤ 2^21`: los acumuladores de los modelos cumplen `|x| ≤ 898 018`. Se prueba para cada `rs ∈ [1, 21]`, 3 puntos cero y 5 multiplicadores extremos.
    - 10^7 casos aleatorios del Lema 3 en todo su dominio.
    - Desempaquetado por palabras igual al de la v1 en 2·10^6 volcados.
    - Autoprueba v2 con los modelos portables: 4 semillas × 1500 casos (750 `conv_accx` y 750 `dw_anillo`), **0 discrepancias** frente a `referencia::conv2d` y `referencia::depthwise`, y 0 omitidos.
    - La autoprueba v1 conserva sus huellas: `7520727d`, `52d50354`, `814d9b82` y `02727bd1`.
- **Modelos** (`NY_AOT_DIR=D:/nyb/aot-v2`, 14 pruebas verdes):
    - **96/96 sintéticas** idénticas a `BUILTIN_REF`, con 2272 intermedios idénticos por SHA-256 (más 96 alias del ADD in situ).
    - **1500/1500** imágenes de Wake Vision idénticas. Aciertos: 359, 417 y 410, los de `BUILTIN_REF`.
    - Las fixtures de Wake Vision se regeneraron con `oraculo_builtin_ref.py` desde `datasets/wake-vision/test` en una copia aislada, y salieron byte a byte iguales a las anteriores.
- **Xtensa** (`results/fases/fase2/v2/xtensa-pie.json`): sin coma flotante, sin `__muldi3`/`__divdi3` y sin instrucciones de la FPU. Hay 255 instrucciones `ee.*` en `conv_accx` y 38 en `dw_anillo`.

### 3.4 Autoprueba en la placa (pendiente: la ejecuta 1chan)

El firmware `neuroyams-autoprueba-pie` 0.2.0 ejecuta primero la v1 (líneas `NY-AUTOPRUEBA-PIE`, huellas sin cambios) y después la v2 (líneas `NY-AUTOPRUEBA-PIE-V2`). Huellas esperadas del host: `results/fases/fase2/v2/autoprueba-esperado-host.json` (`8aa75963`, `0f8d44a7`, `5885f3c8` y `af397b2a`).

Instrucciones nuevas que valida:

- `ee.ld.128.usar.ip`, `ee.src.q`;
- `ee.zero.accx`, `ee.vmulas.s8.accx` y su forma `.ld.ip`, `rur.accx_0`;
- `ee.vmulas.s8.qacc.ld.xp`;
- la secuencia escalar `addx4`/`mulsh`/`addx2`/`ssr`/`sra` de los dos bucles `asm!` de recuantización.

Criterio: `casos_con_fallo = 0` y `omitidos = 0` con PIE, y la huella de PIE igual a la del modelo en la placa y a la del host.

### 3.5 Contraste estático con el presupuesto de la predicción [P]

Recuento de instrucciones en el ELF de B3-v2, hecho **después** de registrar la predicción y sin modificarla:

| Región | Presupuesto (§2) | Código emitido |
|---|---:|---:|
| `conv_accx`: un canal de salida (MAC + recuantización + `s8i` + bucle) | `nv + 22` | `nv + 22` (`zero.accx`, `vld`, `nv` MAC, 4 `l32i`, `rur`, 8 de cálculo, 2 de clamp, `s8i` y 4 de bucle) |
| `dw_anillo`: una fila del núcleo | `2·kw + 6` | `2·kw + 6` |
| `dw_anillo`: recuantización por salida (`recuantizar_lote`) | 18 | **21** (con el compilador, antes del `asm!`, eran 27) |

La recuantización del DW supera el presupuesto en 3 instrucciones por salida. El presupuesto de las demás regiones (control por píxel, desempaquetado y copias) no se ha recontado.

## 4. Builds y comandos exactos

El código generado y los builds viven fuera del repositorio:

- código AOT: `D:\nyb\aot-v2`;
- B3-v2: `D:\nyb\b3v2`, con la biblioteca Rust en `D:\nyb\b3v2-rust`;
- autoprueba: `D:\nyb\autoprueba-v2`.

```powershell
# Código AOT v2 (lo regenera también compilar.ps1; es determinista: mismos SHA-256 en dos ejecuciones)
D:\investigacion\NEUROYAMS-LAB\.tflite-venv\Scripts\python.exe -I scripts\fase2\generar_aot.py `
    --lab D:\investigacion\NEUROYAMS-LAB --contratos lab\modelos --variante ambas --salida D:\nyb\aot-v2

# Build B3-v2 (TFLM + ESP-NN, rust-equivalente y rust-optimizado v2 en el mismo binario)
cd D:\investigacion\NEUROYAMS-LAB\CLAUDE1-FASE2-V2\firmware\neuroyams-lab-fw\idf
.\herramientas\compilar.ps1 -Build D:\nyb\b3v2 -Variante B3 -NyAotDir D:\nyb\aot-v2

# Autoprueba PIE v2 (bare metal; incluye también la de la v1)
cd D:\investigacion\NEUROYAMS-LAB\CLAUDE1-FASE2-V2\firmware\neuroyams-autoprueba-pie
$env:CARGO_TARGET_DIR = 'D:\nyb\autoprueba-v2'; cargo +esp build --release
```

| Artefacto | Ruta | SHA-256 |
|---|---|---|
| ELF de B3-v2 | `D:\nyb\b3v2\neuroyams_lab_fw_idf.elf` | `19599061a02b3286d5645bcfc801c6e7c0add835dcc2b45899527957270bd458` |
| App de B3-v2 | `D:\nyb\b3v2\neuroyams_lab_fw_idf.bin` | `2f8379b3a09671b79d3954cc736da41603a5b4d761202ebd8d1c106742e812d6` |
| ELF de la autoprueba v2 | `D:\nyb\autoprueba-v2\xtensa-esp32s3-none-elf\release\neuroyams-autoprueba-pie` | `ff75dec15130f00a2124a8380802066697114a2d8b3c5e72df7e8874fb2e497e` |

Diferencias de tamaño de B3-v2 frente al B3 v1 medido (`results/fases/fase2/v2/tamanos-b3v2.json`):

- `.flash.text`: +1236 B;
- `.flash.rodata`: +18 624 B. Son los parámetros ACCX: 16 B por canal, en lugar de los 9 B por canal de M, RS y el sesgo;
- DRAM (`.dram0.data` y `.dram0.bss`) e IRAM: sin cambios;
- arena: la misma.

`IDENTIDAD.componentes` anuncia `rust_optimizado_version = 2.0.0`. El motor se sigue llamando `rust-optimizado`.

**Para 1chan (placa, COM12).** El orden es el mismo de la Fase III de la v1:

1. respaldo;
2. autoprueba;
3. B3-v2;
4. arnés en dos arranques;
5. restauración.

```text
espflash flash --chip esp32s3 --port COM12 D:\nyb\autoprueba-v2\xtensa-esp32s3-none-elf\release\neuroyams-autoprueba-pie
#   criterio: results/fases/fase2/v2/autoprueba-esperado-host.json (v1 y v2), línea final resultado=OK
cd D:\nyb\b3v2; python -m esptool --chip esp32s3 -p COM12 -b 460800 --before default_reset --after hard_reset write_flash "@flash_args"
<lab-venv>\python scripts\fase2\arnes_fase3.py --puerto COM12 --arranque 1 --fixtures-wv <fixtures-wv> --salida results\fase3\<fecha>-v2-arranque1
```

La comparación con la predicción se hace contra `results/fases/fase2/prediccion-fase3-v2.json` (`ciclos_motor` de `rust-optimizado`).

## 5. Lo que no está demostrado

- **La semántica de PIE en ejecución** de las instrucciones nuevas: ventanas `ee.ld.128.usar.ip` + `ee.src.q`, ACCX (`ee.vmulas.s8.accx[.ld.ip]`, `rur.accx_0`), `ee.vmulas.s8.qacc.ld.xp`, y `ssr`/`sra` dentro de `asm!`. Se tomó de ESP-NN y el host solo prueba el modelo portable. Lo decide la autoprueba en la placa. Sin ella no se debe ejecutar la Fase III de la v2.
- **La latencia entre el último `ee.vmulas.s8.accx` y `rur.accx_0`:** hay cuatro cargas escalares en medio (ESP-NN pone dos `nop`). Si el hardware necesitara más, la autoprueba lo detectaría como discrepancia.
- **SAR dentro de `asm!`:** el bloque modifica SAR sin declararlo, como hace ESP-NN en C. LLVM pone `ssr` inmediatamente antes de cada desplazamiento variable, pero no está demostrado que nunca reutilice un SAR anterior a través del bloque.
- **Ciclos:** la PT3.0-bis es una predicción. La recuantización del DW tiene 3 instrucciones más por salida que el presupuesto (§3.5), y las demás regiones no se han recontado.
- **mkdocs:** la documentación compila con `python -m mkdocs build --strict` en un entorno aislado (`D:\nyb\venv-docs`, `requirements-docs.txt`).
