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
| III | Validación en NEUROYAMS LAB: **TFLM + ESP-NN (C/C++ original)** frente a **Rust equivalente** frente a **Rust optimizado** | **En curso en la placa** (COM12) |

**Modelos aprobados por el usuario** (Issue #87, PR #83), todos de Wake Vision, para la detección de personas:

| Modelo | Familia | Por qué se eligió (Fase I) |
|---|---|---|
| `colabnas-k2-c3` | CNN plana (ColabNAS) | El más rápido: 3,93 ms [M-placa] |
| `wv-anas-benalla` | Separable tipo BlazeFace | 0,800 de exactitud [M-host], todo por rutas SIMD de ESP-NN |
| `wv-benx13` | Residual invertida tipo MobileNetV2 | Pasa el 64 % del tiempo en la ruta lenta `1x1_fallback` de ESP-NN [M-placa]: es la mayor oportunidad de optimización |

## 2. Fase II: qué se construyó

Todo está en dos ramas, sin integrar en `main` (integrar lo decide el usuario):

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
| PT1.3 | Oráculo `BUILTIN_REF` y fixtures (32 entradas sintéticas por modelo, con el SHA de cada tensor intermedio) | `results/fase2/fixtures/` |
| PT1.4 | Pruebas del host y compilación para el ESP32-S3 | **96/96 salidas y 2656 intermedios idénticos** con las sintéticas. **1500/1500 salidas idénticas** en 3 × 500 imágenes de Wake Vision, con 359, 417 y 410 aciertos, los mismos que `BUILTIN_REF` [M-host]. Compila para `xtensa-esp32s3-none-elf` sin coma flotante ni `__muldi3`/`__divdi3` |
| PT2.1 | Unión C/Rust (FFI) en el firmware del LAB: arena compartida con TFLM, SHA-256 y medición de pila | Compila con ESP-IDF v5.5.4 |
| PT2.2 | `MotorAot`, un motor del LAB para cualquier variante Rust, con la **misma ventana de medición de ciclos (CCOUNT) que TFLM** (las copias de entrada y salida quedan fuera) | 5 pruebas de sesión verdes en el host |
| PT2.3 | Builds diferenciales B0 a B3, opción `--motor` en el LAB y documentación del protocolo USB | 147 pruebas del LAB verdes |

**Hallazgo durante PT1.4.** Con `experimental_preserve_all_tensors`, TFLite 2.15.1 ejecuta ADD en el sitio (*in situ*): el volcado de su primer operando contiene ya la salida. Afecta a 96 casos de `wv-benx13`. Se admite solo si la salida del ADD coincide por SHA con la referencia; no se relajó nada.

### 2.3 Versión optimizada (paquetes PT3)

**Primero, la predicción (PT3.0).** Antes de escribir una línea de código optimizado y antes de medir nada se registró una **predicción refutable** (commit `164d1e7`, `results/fase2/prediccion-fase3.json`). Es el mismo método del PR #81: si la medición cae fuera del intervalo, la predicción queda refutada y se dice. Son millones de ciclos por inferencia [H]:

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
- **Registros brutos:** `results/fase2/optimizada/autoprueba-placa/` (commit `e365add`).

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
5. Integración de la rama optimizada en la de la Fase II y **un PR** con todo (Fases II y III), **sin integrarlo en `main`**: eso es decisión del usuario. Comentario final en el Issue #87.
6. Si algo falla (la placa se cuelga o aparece alguna discrepancia de bytes), **no se ajusta nada**: se documenta como resultado y se investiga la causa.

## 5. Lo que necesitaré del usuario por la mañana

- **Revisar e integrar el PR** de las Fases II y III.
- **Si la placa se quedara colgada:** el RST manual. Se indicará en el registro.

## Registro de la noche

| Hora UTC | Evento |
|---|---|
| 04:36 | Respaldo de 16 MB × 2, SHA `941c0775…` en ambas lecturas |
| 05:03 | Flasheo de la autoprueba PIE |
| ~05:08 | Autoprueba PIE: 6000 casos, 0 fallos, `resultado=OK` |
| 05:08 | Flasheo de B3, hash verificado |
| 05:09 | Arranque 1 del arnés de la Fase III: conectado, tramas reales en curso |
