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

1. Desensamblado de `optimizado::conv::conv::<Pie>` (0x4204e518, 3073 B) y `optimizado::dw::dw::<Pie>` (0x4204f11c, 2175 B) del ELF B3 con `xtensa-esp32s3-elf-objdump` (esp-14.2.0_20260121, ESP-IDF v5.5.4). Copia en `results/fase2/v2/desensamblado-v1/`.
2. Recuento de instrucciones por región del camino caliente (direcciones en `scripts/fase2/diagnostico_v1.py`).
3. Modelo de instrucciones dinámicas por capa: cada región multiplicada por su número de ejecuciones, que sale de las formas del manifiesto (píxeles, bloques de 16 carriles, tramos de QACC, canales reales, columnas copiadas). `memcpy`/`memset` de la ROM se cuentan a 20 instrucciones por llamada (estimación estática de `esp32s3_rev0_rom.elf`, 0x40056f44 y 0x400570c8).
4. Contraste con los ciclos por paso medidos: `results/fase2/v2/diagnostico-v1.csv`.

Reproducción:

```text
python -I scripts/fase2/diagnostico_v1.py --aot D:/investigacion/NEUROYAMS-LAB/tmp-fase2-opt/aot-b3 \
    --por-paso <arranque1>/por_paso.csv --dis-conv results/fase2/v2/desensamblado-v1/conv_v1.s \
    --dis-dw results/fase2/v2/desensamblado-v1/dw_v1.s --csv results/fase2/v2/diagnostico-v1.csv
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
