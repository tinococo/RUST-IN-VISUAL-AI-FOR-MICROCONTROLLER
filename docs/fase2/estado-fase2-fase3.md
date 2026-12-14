# Estado de las Fases II y III: qué se está haciendo y por qué

Documento de seguimiento redactado por 1chan para el equipo. Empezó el 2026-12-09 hacia las 05:20 UTC (00:20, hora de Lima) y se actualiza durante la noche en la sección [Registro de la noche](#registro-de-la-noche).

Cada cifra lleva su tipo de evidencia:

| Etiqueta | Significado |
|---|---|
| **[M-placa]** | Medido en el ESP32-S3 |
| **[M-host]** | Medido en el PC |
| **[P]** | Demostrado o comprobado exhaustivamente |
| **[H]** | Hipótesis o predicción, todavía sin medir |

## 1. Dónde estamos en el proyecto

NEUROYAMS tiene tres fases y termina en la tercera (orden científico de `AGENTS.md` y orden de «Finalización prioritaria» del 2026-12-07).

| Fase | Contenido | Estado |
|---|---|---|
| I | Ingeniería inversa de las arquitecturas de los 20 papers | **Cerrada.** Matriz comparativa del PR #83, en `main` |
| II | Implementación en Rust: una versión **equivalente** (bit a bit igual a TFLite `BUILTIN_REF`) y otra **optimizada**, también bit a bit igual | **Terminada en código y verificada en el host.** La autoprueba PIE pasó en la placa |
| III | Validación en NEUROYAMS LAB: **TFLM + ESP-NN (C/C++ original)** frente a **Rust equivalente** frente a **Rust optimizado** | **Cerrada el 2026-12-14** con el optimizado v5 (§7.5, §8 y §9). La energía queda fuera porque no hay instrumentación |

**Modelos aprobados por el usuario** (Issue #87, PR #83), todos de Wake Vision, para la detección de personas:

| Modelo | Familia | Por qué se eligió (Fase I) |
|---|---|---|
| `colabnas-k2-c3` | CNN plana (ColabNAS) | El más rápido: 3,93 ms [M-placa] |
| `wv-anas-benalla` | Separable tipo BlazeFace | 0,800 de exactitud [M-host], todo por rutas SIMD de ESP-NN |
| `wv-benx13` | Residual invertida tipo MobileNetV2 | Pasa el 64 % del tiempo en la ruta lenta `1x1_fallback` de ESP-NN [M-placa]: es la mayor oportunidad de optimización |

## 2. Fase II: qué se construyó

Todo está en dos ramas, integrado en `main` (integrar lo decide el usuario):

- `implementacion/fase2-rust-modelos`: la versión equivalente y la integración en el LAB;
- `implementacion/fase2-optimizada`: la versión optimizada. Contiene también toda la equivalente.

Para ir más rápido trabajaron en paralelo dos subagentes, cada uno con sus propios archivos. El diseño técnico completo está en `docs/fase2/diseno-rust.md`.

### 2.1 Principio de diseño

- **Sin intérprete.** Un generador AOT (*ahead of time*, `scripts/fase2/generar_aot.py`) lee cada `.tflite` y escribe código Rust específico para ese modelo: una llamada por capa, con formas, multiplicadores y desplazamientos ya calculados. Así no se paga el coste de interpretar el grafo en la placa.
- **Kernels comunes** en el crate `firmware/neuroyams-kernels`. Hay dos familias:
    - `referencia`: la transcripción línea a línea de la aritmética de tflite-micro;
    - `optimizado`: kernels con las optimizaciones, algunas con instrucciones vectoriales PIE del ESP32-S3.
- **Bit a bit, sin excepciones.** Ninguna tolerancia: la salida y los tensores intermedios deben ser byte a byte iguales a `BUILTIN_REF`, el resolvedor de referencia de TFLite. La Fase I demostró que es exactamente lo que ejecuta TFLM + ESP-NN en la placa (F1 de los PR #68, #78 y #79).
- **Sin coma flotante ni divisiones de 64 bits** en el código de la placa. Se comprueba desensamblando el ELF.

### 2.2 Versión equivalente (paquetes PT1.1 a PT2.3)

| Paquete | Qué hace | Evidencia |
|---|---|---|
| PT1.1 | Kernels de referencia (conv, depthwise, FC, max-pool, mean, add, pad, requantize, softmax) y la aritmética de TFLM (SRDHM, RDBPOT) | Oráculo Python con 10⁶ casos aleatorios por función, más bordes [M-host] |
| PT1.2 | Generador AOT y crate `neuroyams-modelos-aot` | Determinista: dos ejecuciones dan los mismos bytes [M-host] |
| PT1.3 | Oráculo `BUILTIN_REF` y fixtures (32 entradas sintéticas por modelo, con el SHA de cada tensor intermedio) | `results/fases/fase2/fixtures/` |
| PT1.4 | Pruebas del host y compilación para el ESP32-S3 | **96/96 salidas y 2656 intermedios idénticos** con las sintéticas. **1500/1500 salidas idénticas** en 3 × 500 imágenes de Wake Vision, con 359, 417 y 410 aciertos, los mismos que `BUILTIN_REF` [M-host]. Compila para `xtensa-esp32s3-none-elf` sin coma flotante ni `__muldi3`/`__divdi3` |
| PT2.1 | Unión C/Rust (FFI) en el firmware del LAB: arena compartida con TFLM, SHA-256 y medición de pila | Compila con ESP-IDF v5.5.4 |
| PT2.2 | `MotorAot`, un motor del LAB para cualquier variante Rust, con la **misma ventana de medición de ciclos (CCOUNT) que TFLM** (las copias de entrada y salida quedan fuera) | 5 pruebas de sesión verdes en el host |
| PT2.3 | Builds diferenciales B0 a B3, opción `--motor` en el LAB y documentación del protocolo USB | 147 pruebas del LAB verdes |

**Hallazgo durante PT1.4.** Con `experimental_preserve_all_tensors`, TFLite 2.15.1 ejecuta ADD en el sitio (*in situ*): el volcado de su primer operando contiene ya la salida. Afecta a 96 casos de `wv-benx13`. Se admite solo si la salida del ADD coincide por SHA con la referencia; no se relajó nada.

### 2.3 Versión optimizada (paquetes PT3)

**Primero, la predicción (PT3.0).** Antes de escribir una línea de código optimizado y antes de medir nada se registró una **predicción refutable** (commit `164d1e7`, `results/fases/fase2/prediccion-fase3.json`). Es el mismo método del PR #81: si la medición cae fuera del intervalo, la predicción queda refutada y se dice. Son millones de ciclos por inferencia [H]:

| Modelo | TFLM + ESP-NN | Rust equivalente | Rust optimizado | Optimizado / TFLM |
|---|---|---|---|---|
| colabnas-k2-c3 | 0,89–1,02 | 8,0–12,9 | 0,47–1,26 | 0,46–1,40 |
| wv-anas-benalla | 4,15–4,72 | 145–231 | 3,74–9,61 | 0,79–2,32 |
| wv-benx13 | 6,86–7,80 | 53–88 | 2,09–5,39 | 0,27–0,78 |

Cómo leerla:

- **La equivalente es escalar**, sin PIE, así que se espera mucho más lenta que ESP-NN, que sí usa PIE.
- **La optimizada solo tiene opciones claras de ganar en `wv-benx13`**, donde ESP-NN cae en rutas escalares lentas.
- **En `wv-anas-benalla` el objetivo es la paridad**, porque ESP-NN ya va por rutas SIMD.
- **Ya hay un resultado negativo:** la arena optimizada de anas es 34 672 B [P], por encima del techo predicho de 34 112 B, así que esa predicción de memoria queda refutada (registrado en el Issue #87).

**Optimizaciones implementadas** (`firmware/neuroyams-kernels/src/optimizado/`):

| Id | Qué hace | Por qué sigue siendo bit a bit |
|---|---|---|
| O3, O4, O6, O7 | CONV y DW con **instrucciones vectoriales PIE**: 16 canales por vector, acumulador QACC de 16 carriles de 20 bits (`ee.vldbc.8.ip`, `ee.vld.128.ip`, `ee.vmulas.s8.qacc`, `ee.st.qacc_*`). Cubren las 56 CONV/DW de los tres modelos | El sesgo se pliega con un relleno virtual (demostrado). El generador comprueba por capa que ninguna suma parcial salga de 20 bits («Lema A»). El volcado de QACC se probó de forma exhaustiva con 2²⁰ valores × 16 carriles. La recuantización usa SRDHM «suelo» más el Lema R1, con prueba exhaustiva en \|x\| ≤ 2²² más 3·10⁶ casos aleatorios [P] |
| O1 + O9 | SOFTMAX de 2 clases con una tabla precalculada, en lugar de reconstruir 256 exponenciales en cada llamada (el defecto de ESP-NN encontrado en el PR #73), con la QUANTIZE final fusionada | Exhaustivo en los 2 × 2¹⁶ pares posibles [P] |
| O2 | MAX_POOL en SWAR: 4 bytes por registro de 32 bits | Exhaustivo por carril [P] |
| O5 | PAD fusionado con la capa siguiente (los 9 PAD de benx13) | Precondición comprobada en el manifiesto: el relleno es igual al punto cero de entrada |
| O8 | ADD por tablas | Exhaustivo, 3 × 2¹⁶ pares [P] |
| O9 | QUANTIZE de entrada como `xor` por palabras | Identidad algebraica, más pruebas aleatorias |

Quedan sin aplicar: MEAN, que sigue con la referencia, y O10 y O11 (pesos en SRAM y dos núcleos), que no se implementaron.

**Resultado en el host [M-host].**

- 96/96 sintéticas idénticas.
- 2272 intermedios idénticos, más 96 alias del ADD in situ.
- **1500/1500 imágenes de Wake Vision idénticas.**
- Autoprueba con el modelo de carriles: 6000 casos, 0 discrepancias.
- La equivalente no cambió: sus archivos generados son idénticos byte a byte.

### 2.4 Autoprueba PIE en la placa (PT3.4), ya hecha

QEMU no emula las instrucciones PIE, así que la única forma de saber si los kernels vectoriales hacen lo que el modelo dice es ejecutarlos en el chip.

- **Firmware:** `neuroyams-autoprueba-pie` (ELF `fe6c4c43…`). Ejecuta cada kernel PIE frente al modelo portable con formas y parámetros aleatorios y extremos.
- **Resultado [M-placa]:** 4 semillas × (750 CONV + 750 DW) = **6000 casos, 0 fallos y 0 omitidos**. Las huellas de los resultados (7520727d, 52d50354, 814d9b82 y 02727bd1) coinciden en la placa y en el PC. El firmware termina con `resultado=OK`.
- **Registros brutos:** `results/fases/fase2/optimizada/autoprueba-placa/` (commit `e365add`).

## 3. Fase III: qué se está midiendo ahora mismo

### 3.1 Uso de la placa

El usuario autorizó COM12 el 2026-12-09.

1. **Respaldo** de la flash de 16 MB, con dos lecturas idénticas: SHA-256 `941c0775…`, la imagen de referencia del LAB. Está en `respaldos-flash/2026-12-09-fase3-1chan/`.
2. **Autoprueba PIE**, la descrita arriba.
3. **Flasheo de B3**, el firmware del LAB con los **tres motores en el mismo binario**: app `28652649…`, `write_flash` con verificación de hash en las tres particiones.
4. **Arnés de la Fase III** (`scripts/fase2/arnes_fase3.py`) en dos arranques. Empezó el 2026-12-09 a las 05:09 UTC.
5. **Al final:** restauración de `941c0775…`, relectura de los 16 MB y comprobación del SHA y del arranque del LAB.

### 3.2 Qué mide el arnés

Para cada motor {`tflm-esp-nn`, `rust-equivalente`, `rust-optimizado`} y cada modelo:

- **Equivalencia:** 32 entradas sintéticas y 500 imágenes de Wake Vision. Criterio: **0 bytes distintos** frente a `BUILTIN_REF` y entre motores.
- **Exactitud:** top-1 sobre las 500 imágenes etiquetadas, con intervalo de Wilson. Debe ser idéntica entre motores por construcción, y se comprueba.
- **Latencia:** `ciclos_motor`, la mediana de 11 invocaciones en 8 entradas. La primera invocación (fría) se informa aparte. La dispersión debe ser ≤ 2 %.
- **Memoria:** la arena (`arena_used_bytes` de TFLM frente a arena + scratch de Rust) y el pico de pila.
- **Atribución:** ciclos por capa en el modo `inspeccion`.
- **Flash:** las diferencias de `.text`/`.rodata` entre builds. B3 − B2 = **+151 220 B** de flash y **+0 B** de DRAM estática; B2 − B1 = +142 620 B.

Se necesitan dos arranques para comprobar que no hay efectos de un solo arranque. Después, `scripts/fase2/informe_fase3.py` junta los dos y genera `informe.md` y los gráficos SVG. Contrasta cada medida con la predicción de PT3.0.

### 3.3 Qué NO se puede concluir aunque todo salga bien

- **Compara motores completos en una misma placa,** no «Rust frente a C++» en abstracto. TFLM + ESP-NN es una biblioteca general; los motores Rust son código generado para cada modelo.
- **La exactitud se mide sobre 500 imágenes,** no sobre las 55 762 del test completo. Las cifras completas son de la Fase I (PR #84).
- **No se mide energía:** no hay instrumentación.
- **Las tres optimizaciones no aplicadas (O10, O11 y MEAN) podrían cambiar las cifras;** quedan fuera de alcance.

## 4. Qué va a pasar esta noche

1. Termina el arranque 1. El arnés escribe `medidas.csv`, `equivalencia.csv`, `memoria.csv`, `por_paso.csv` y `resumen.csv`.
2. Reinicio por software (`espflash board-info`) y **arranque 2**.
3. Informe de la Fase III, con los SVG y el contraste con la predicción.
4. Restauración de la imagen del LAB, verificada por SHA.
5. Integración de la rama optimizada en la de la Fase II y **un PR** con todo (Fases II y III), integrado en `main` (PR #88) tras la decisión del usuario. Comentario final en el Issue #87.
6. Si algo falla (la placa se cuelga o aparece alguna discrepancia de bytes), **no se ajusta nada**: se documenta como resultado y se investiga la causa.

## 5. Lo que necesitaré del usuario por la mañana

- **Revisar e integrar el PR** de las Fases II y III.
- **Si la placa se quedara colgada:** el RST manual. Se indicará en el registro.

## 6. Resultados de la Fase III con la v1 del optimizado (2026-12-09, [M-placa])

**Fuente:** `results/fases/fase3/2026-12-09/informe.md`, que se genera con `scripts/fase2/informe_fase3.py` a partir de dos arranques: `results/fases/fase3/2026-12-09-arranque1` y `-arranque2`.

- **Firmware:** B3, commit `9e7adf04c2dc`, con los tres motores en el mismo binario, a 240 MHz.
- **Arranques:** el 2 se hizo tras un reinicio por watchdog. Los dos reproducen las medianas con una diferencia inferior al 0,01 %.
- **Registros brutos:** `sesion/tramas.jsonl.gz` y `consola.log` se versionan. El volcado binario `comunicacion.bin` (42 MB por arranque) se guarda fuera del repositorio, en `NEUROYAMS-LAB/evidencia-fase3/`, con su SHA-256 en `sesion/SHA256SUMS`.

### 6.1 Equivalencia y exactitud

**18 de 18 combinaciones** (3 motores × 3 modelos × 2 arranques) dan **0 bytes distintos** frente a `BUILTIN_REF` y entre motores, en 32 entradas sintéticas y 500 imágenes de Wake Vision cada una. La exactitud top-1 sobre las 500 imágenes es idéntica en los tres motores y coincide con `BUILTIN_REF`:

| Modelo | Top-1 | IC de Wilson 95 % |
|---|---|---|
| colabnas-k2-c3 | 71,80 % | 67,70–75,57 % |
| wv-anas-benalla | 83,40 % | 79,89–86,40 % |
| wv-benx13 | 82,00 % | 78,39–85,12 % |

### 6.2 Latencia (`ciclos_motor`, mediana sin la invocación fría, arranque 1)

Las dispersiones están entre el 0,05 % y el 1,87 %, todas por debajo del 2 %.

| Modelo | TFLM + ESP-NN | Rust equivalente | Rust optimizado v1 | Equivalente / TFLM | Optimizado / TFLM |
|---|---|---|---|---|---|
| colabnas-k2-c3 | 943 432 (3,93 ms) | 12 988 280 | 4 911 837 | 13,8 | **5,2** |
| wv-anas-benalla | 4 421 690 (18,4 ms) | 219 507 328 | 24 951 000 | 49,6 | **5,6** |
| wv-benx13 | 7 237 321 (30,2 ms) | 84 622 531 | 13 511 290 | 11,7 | **1,9** |

**Contraste con la predicción PT3.0 (`164d1e7`):**

- **TFLM:** se cumplen los 3 intervalos.
- **Equivalente:** se cumplen anas y benx13. **colabnas se refuta por poco:** 12,99 M frente a un máximo de 12,9 M.
- **Optimizado:** **los 3 se refutan.** Es entre 2 y 10 veces más lento de lo previsto.

**Atribución por operador** (modo `inspeccion`, `por_paso.csv`):

- **Lo que sí mejora:** SOFTMAX (107 k → 0,6 k ciclos, gracias a la tabla de la O1), FULLY_CONNECTED (×0,36–0,40) y MEAN (×0,69–0,88).
- **Lo que hunde a la v1:**
    - las **CONV y DW con PIE**, entre 5 y 6 veces más lentas que ESP-NN en colabnas y anas;
    - la CONV de entrada con C_in = 3 de colabnas: 0,42 M → 3,46 M;
    - el PAD+DW fusionado de benx13: 4,33 M, frente a 1,74 M de PAD+DW en TFLM.

### 6.3 Memoria y flash

| Modelo | Arena TFLM (B) | Arena equivalente | Arena optimizada | Pila TFLM (B) | Pila equivalente | Pila optimizada |
|---|---|---|---|---|---|---|
| colabnas-k2-c3 | 18 188 | 15 008 | 15 008 | 2 544 | 752 | 1 040 |
| wv-anas-benalla | 53 484 | 30 016 | 34 672 | 2 848 | 688 | 992 |
| wv-benx13 | 107 612 | 45 072 | 29 536 | 2 832 | 688 | 992 |

- **Los motores Rust usan menos arena** (entre −17 % y −73 %) **y menos pila**, entre 2,5 y 4 veces menos, porque el planificador AOT conoce el grafo en compilación.
- **Flash:** el equivalente añade +142 620 B (B2 − B1) y el optimizado +151 220 B más (B3 − B2). Ninguno añade DRAM estática, porque la arena es compartida.

### 6.4 Conclusión provisional

- **Lo que se demuestra:** Rust puede reproducir **bit a bit** la inferencia INT8 de TFLM + ESP-NN en el ESP32-S3, con menos memoria.
- **Lo que se refuta:** con la v1 del optimizado, Rust **no** es más rápido que ESP-NN; es entre 1,9 y 5,6 veces más lento.
- **El motivo está medido:** los kernels de convolución con PIE de la v1 son poco eficientes. No usan las cargas fusionadas, copian filas y tienen poco paralelismo en la convolución de entrada.
- **Siguiente paso:** una **v2** que ataca exactamente esos bucles, con su predicción registrada antes de medir. Se medirá con el mismo protocolo, y la v1 se conserva como resultado.

## 7. Segunda iteración: el optimizado v2 (2026-12-09, [M-placa])

Detalle técnico en `docs/fase2/optimizada-v2.md`.

### 7.1 Diagnóstico de la v1 [P + M-placa]

Se desensamblaron `optimizado::conv` y `optimizado::dw` del ELF B3 y se construyó un modelo de instrucciones por región (`scripts/fase2/diagnostico_v1.py`). Cuadra con los ciclos medidos por paso, con un CPI casi constante: 1,57 en CONV y 1,68 en DW.

**La v1 ejecutaba entre 90 y 120 instrucciones por salida, frente a 15-25 de ESP-NN.** Se repartían así:

| Parte | Peso |
|---|---|
| Recuantización escalar | 48 % |
| Desempaquetado de QACC byte a byte | 17-19 % |
| Control | 14 % |
| Copias | 5-13 % |
| El MAC PIE propiamente dicho | 7-13 % |

La CONV de entrada de colabnas usaba solo 2 de los 16 carriles.

### 7.2 Qué cambió

- **`conv_accx`:** cada salida es una reducción en el acumulador ACCX sobre los términos de la ventana, con las ventanas no alineadas cargadas al estilo de ESP-NN (`ee.ld.128.usar.ip` + `ee.src.q`), cargas fusionadas y la recuantización ACCX dentro del mismo `asm!` (Lema 3 de la Fase I, con sus precondiciones verificadas por capa).
- **`dw_anillo`:** depthwise con un anillo de filas (cada fila se copia una sola vez), `ee.vmulas.s8.qacc.ld.xp` y la recuantización por lotes.

**Se mantiene bit a bit [M-host]:** 96/96 sintéticas, 2272 intermedios y 1500/1500 imágenes de Wake Vision.

**Predicción PT3.0-bis** (`f641708`), registrada antes de implementar y de medir: colabnas 0,68-1,07 M, anas 5,13-9,39 M y benx13 3,26-5,74 M.

### 7.3 Autoprueba PIE v2 en la placa

**12 000 casos (v1 + v2), 0 fallos.** Las huellas coinciden con las del PC y el firmware termina con `resultado=OK` (`results/fases/fase2/v2/autoprueba-placa/`). Valida en el chip `ee.ld.128.usar.ip`, `ee.src.q`, ACCX con `rur.accx_0` y `ee.vmulas.s8.qacc.ld.xp`.

### 7.4 Fase III de la v2

Build B3-v2 (`8c9bdd79`), dos arranques, `results/fases/fase3/2026-12-09-v2/`. El equivalente no cambió y no se repite.

- **Equivalencia:** 12/12 combinaciones con 0 bytes distintos (32 sintéticas + 500 de Wake Vision).
- **Exactitud:** idéntica a la de TFLM.

| Modelo | TFLM + ESP-NN | Rust optimizado v1 | **Rust optimizado v2** | **v2 / TFLM** | Predicción v2 |
|---|---|---|---|---|---|
| colabnas-k2-c3 | 945 000 | 4 911 837 | **923 023** | **0,977 (−2,3 %)** | Se confirma |
| wv-anas-benalla | 4 410 800 | 24 951 000 | **7 087 236** | **1,607 (+61 %)** | Se confirma |
| wv-benx13 | 7 230 586 | 13 511 290 | **4 068 778** | **0,563 (−44 %)** | Se confirma |

- **Reproducibilidad:** los dos arranques coinciden con una diferencia inferior al 0,01 %.
- **Predicción v2:** se confirma en los 3 modelos y en **57 de 74 pasos** (`contraste-prediccion-v2*.csv`).
- **Dispersión marcada:** la del optimizado en benx13 es del **2,68 %**, por encima del 2 % del criterio. Es igual en los dos arranques, y la dispersión dentro de cada entrada es del 0,076 %. Por tanto, la variación viene de la entrada y no es ruido de medida; la causa concreta es una hipótesis [H] sin comprobar.
- **Memoria:** la arena es la misma que en la v1 (15 008, 34 672 y 29 536 B frente a 18 188, 53 484 y 107 612 B de TFLM). La pila es de 832-960 B, frente a 2 832-2 864 B de TFLM.
- **Flash:** B3-v2 − B3-v1 = +1 236 B de `.text` y +18 624 B de `.rodata` (los parámetros ACCX). La DRAM no cambia.

### 7.5 Iteraciones v3 a v5: Rust por delante en los tres modelos (2026-12-13/14, [M-placa])

Objetivo acordado con el usuario: que el optimizado también supere a ESP-NN en `wv-anas-benalla`. Cada versión se validó con la autoprueba PIE en la placa (12 000 casos, 0 fallos, huellas iguales a las del PC) y con el arnés de la Fase III. Los resultados están en `results/fases/fase3/2026-12-14-v{3,4,5}-arranque*`.

Cambios principales:

- **v3:** recuantización por teselas.
- **v4:** recuantización con dos salidas intercaladas.
- **v5:**
    - recuantización fusionada con la extracción de QACC;
    - MAC de la depthwise desenrollado 3×3 y 5×5, generado por `scripts/fase2/generar_mac_dw.py`;
    - copia de las columnas del anillo en ensamblador;
    - 1×1 con canalización, variante alineada y variante por parejas para C = 16m+8, generada por `scripts/fase2/generar_conv1x1.py`.

| Modelo | TFLM + ESP-NN | v2 | v3 | v4 | **v5** | **v5 / TFLM** |
|---|---|---|---|---|---|---|
| colabnas-k2-c3 | 949 553 | 923 023 | 883 142 | 883 139 | **893 717** | **0,941 (−5,9 %)** |
| wv-anas-benalla | 4 416 062 | 7 087 236 | 6 681 426 | 6 549 911 | **4 278 105** | **0,969 (−3,1 %)** |
| wv-benx13 | 7 237 841 | 4 068 778 | 3 780 079 | 3 764 504 | **2 928 173** | **0,405 (−59,5 %)** |

Las cifras son medianas de `ciclos_motor` del arranque 1. El informe consolidado de los dos arranques está en `results/fases/fase3/2026-12-14-v5/informe.md`.

- **Equivalencia:** 0 bytes distintos en las 12 combinaciones (32 sintéticas + 500 de Wake Vision por combinación y arranque). El top-1 es idéntico al de TFLM: 359, 417 y 410 de 500.
- **Reproducibilidad:** los arranques 1 y 2 difieren menos de un 0,01 %.
- **colabnas** es un 1,2 % más lento que en la v3 y la v4. Sigue por delante de TFLM. La v5 no está afinada para su perfil.
- **Dispersión marcada en benx13:** un 4,15 % en los dos arranques, frente a un 0,10-0,15 % dentro de cada entrada. Depende de la entrada, como ocurría en la v2. La hipótesis [H], sin comprobar, es que la causa son las ramas de la recuantización que dependen de los datos.
- **Memoria:**
    - la arena no cambia respecto a la v2;
    - la pila del optimizado pasa de 832-960 B a 760 B en colabnas, 2 848 B en anas y 2 664 B en benx13, por los búferes de teselas y de pesos en la pila;
    - sigue por debajo de la de TFLM: 2 544, 3 072 y 2 832 B.
- **Flash:** B3-v5 − B3-v2 = +12 876 B de `.flash.text` y +704 B de `.flash.rodata`, por los kernels desenrollados. IRAM y DRAM no cambian (`results/fases/fase2/v5/tamanos-b3v5.json`).

## 8. Conclusiones de las Fases II y III

1. **Equivalencia [M-placa]:** los motores Rust (equivalente, optimizado v1 y v2) reproducen **bit a bit** la inferencia INT8 de TFLM + ESP-NN en el ESP32-S3 en los tres modelos: 0 bytes distintos en 30 combinaciones motor × modelo × arranque, con 532 entradas cada una. Por eso la exactitud es idéntica.
2. **Latencia:**
    - **El Rust equivalente** (escalar, transcripción de la referencia) es entre 12 y 50 veces más lento. Es lo esperado sin PIE.
    - **El Rust optimizado v5** es más rápido que TFLM + ESP-NN en los tres modelos y en los dos arranques:
        - un **59,5 % más rápido en wv-benx13**, porque evita las rutas escalares lentas de ESP-NN con C mod 8 ≠ 0 que identificó la Fase I;
        - un **5,9 % más rápido en colabnas-k2-c3**;
        - un **3,1 % más rápido en wv-anas-benalla**, donde ESP-NN ya va por rutas SIMD muy afinadas. Con la v2 era un 61 % más lento (§7.5).
    - **La v1 era entre 1,9 y 5,6 veces más lenta:** demuestra que el lenguaje no determina el resultado; lo determina el código máquina de los bucles internos.
3. **Memoria:** Rust usa **menos arena** (entre −17 % y −73 %) y **menos pila** que TFLM (760-2 848 B frente a 2 544-3 072 B), porque el plan de memoria es AOT y no hay intérprete. Ocupa **~150-180 KB más de flash** por motor, porque los tres conviven en el mismo binario. La v5 añade 13,6 KB a la v2.
4. **Método:** las predicciones registradas antes de medir funcionaron como control:
    - PT3.0 se refutó para la v1;
    - el diagnóstico con el desensamblado explicó el porqué con un CPI casi constante;
    - PT3.0-bis se confirmó para la v2 en 3 de 3 modelos.
5. **Lo que no se afirma:**
    - superioridad general de Rust: es un resultado por modelo y por ruta de kernel;
    - energía: no hay instrumentación;
    - exactitud del test completo: solo 500 imágenes; las cifras completas son del PR #84;
    - causas no comprobadas: la dispersión de benx13, que depende de la entrada, sería trabajo futuro, fuera del alcance acordado.

## 9. Incorporación al LAB (2026-12-09, aprobada por el usuario)

- **Nueva imagen de referencia:** el build **B3-v2**, con los tres motores, pasa a ser la imagen de referencia del LAB (SHA-256 `e27b6bd2…`, estable entre arranques). Detalle en `docs/lab/validacion-lab-b3v2.md`.
- **Validación con las herramientas del LAB** en los tres motores × tres modelos:
    - el SHA del modelo coincide;
    - en la semántica, el dispositivo da lo mismo que el host (3/3).
- **Regresión F4:** 576/576 inferencias idénticas.
- **Reconexión por RTS:** correcta.
- **Contratos:** los tres modelos quedan con `lab: validado` y `motores_validados` = los tres motores.
- **GUI:** probada en vivo con B3-v5 el 2026-12-14 (ver §10).

## 10. Cierre de la Fase III con B3-v5 (2026-12-14, aprobado por el usuario)

- **Nueva imagen de referencia:** el build **B3-v5** (optimizado v5), SHA-256 `82436cf0…8939`, estable entre arranques. Sustituye a B3-v2. Detalle en `docs/lab/validacion-lab-b3v5.md`.
- **Validación con las herramientas del LAB** en los tres motores × tres modelos:
    - el SHA del modelo coincide;
    - en la semántica, el dispositivo da lo mismo que el host (3/3).
- **Regresión F4:** 576/576 inferencias idénticas.
- **Reconexión por RTS:** 3/3 correctas.
- **GUI en vivo:**
    - en «Comparación C++ vs Rust», 20,22 ms frente a 19,17 ms, con 100/100 salidas idénticas;
    - en «Proceso del modelo», las salidas son idénticas;
    - en la expo, 110/110 fotogramas coinciden;
    - en la pestaña «Evolución de Rust», la progresión v2-v5.
- **Contratos:** los tres modelos apuntan a la imagen B3-v5 y a su evidencia.
- **Fuera de alcance:**
    - la energía, porque no hay instrumentación (el plan la pide «cuando haya instrumentación adecuada»);
    - la exactitud del test completo, que es la de la Fase I (PR #84).

## Registro de la noche

| Hora UTC | Evento |
|---|---|
| 04:36 | Respaldo de 16 MB × 2, SHA `941c0775…` en ambas lecturas |
| 05:03 | Flasheo de la autoprueba PIE |
| ~05:08 | Autoprueba PIE: 6000 casos, 0 fallos, `resultado=OK` |
| 05:08 | Flasheo de B3, hash verificado |
| 05:09 | Arranque 1 del arnés de la Fase III: conectado, tramas reales en curso |
| 05:25 aprox. | El arranque 1 se interrumpe al cerrarse la sesión. Iba al 83 % (4315 inferencias) y no había escrito resultados. Se conserva fuera del repositorio |
| 14:14-14:16 | La placa queda en modo descarga (`boot:0x0`) y no responde a HOLA. Se recupera con `esptool --after watchdog_reset` |
| 14:17-14:34 | Arranque 1 completo, en un proceso desacoplado de la sesión: 9/9 medidos |
| 14:34-14:52 | Arranque 2 completo: 9/9 medidos, medianas iguales al arranque 1 con diferencia inferior al 0,01 % |
| 14:52-14:55 | Restauración de `941c0775…`. La relectura de 16 MB da el mismo SHA y el LAB responde a HOLA (`neuroyams-lab-fw-idf 0.2.0`, `805ee9a8e59c`) |
| 15:16-15:20 | Respaldo antes de la v2 (`941c0775…`). Autoprueba PIE v2: 12 000 casos, 0 fallos |
| 15:23 | Flasheo de B3-v2, con el hash verificado y HOLA respondido (`8c9bdd79`, tres motores) |
| 15:24-15:28 | Fase III de la v2, arranques 1 y 2: 6/6 medidos cada uno, 0 bytes distintos |
| 15:28-15:31 | Restauración de `941c0775…`: relectura idéntica y el LAB responde |
| 15:44-15:47 | Respaldo de `941c0775…` y flasheo de B3-v2 como nueva imagen de referencia del LAB, con lectura `e27b6bd2…` |
| 15:48-15:50 | Validación en el LAB (3 motores × 3 modelos), F4 576/576 y reconexión por RTS correcta |
| 15:52 | Relectura de 16 MB tras la validación: `e27b6bd2…`, idéntica |

