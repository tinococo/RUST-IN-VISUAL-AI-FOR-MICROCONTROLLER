# Matriz comparativa de cierre de la Fase I y propuesta para la Fase II

**Fecha:** 7 de diciembre de 2026. **Autor:** Claude Code (1chan). **Issue:** #6. **Estado:** propuesta para el equipo, con la decisión del usuario del 2026-12-07 registrada en la sección «Decisión del equipo». Revisada por 3chan (revisión publicada en el PR #83), cuyas correcciones se aplican en este documento.

Este documento cierra la Fase I con una matriz de todas las arquitecturas medidas y presenta al equipo una **propuesta** de tres modelos para la Fase II, como pidió el usuario («Finalización prioritaria», 2026-12-07). **La selección es del equipo:** nada de lo que sigue empieza la Fase II ni modifica ningún modelo, runtime o kernel.

## Decisión del equipo (2026-12-07)

**Decisión del usuario, con fecha 2026-12-07.** Los modelos de la Fase II son **colabnas-k2-c3, wv-anas-benalla y wv-benx13**. La propuesta original de este documento (§4.3 y §10) decía colabnas-k8-c5 en la plaza 1 y dejaba abierta la plaza 3 entre Nano-U y wv-benx13. Se conserva como historial; la decisión se añade sin reescribirla.

| Plaza | Propuesta original | Decisión |
|---|---|---|
| 1 | colabnas-k8-c5 | **colabnas-k2-c3**: la primera con los pesos del usuario (§4.2); la puntuación no distingue entre k2, k4 y k8 (§4.3) |
| 2 | wv-anas-benalla | **wv-anas-benalla** (sin cambios) |
| 3 | Nano-U o wv-benx13 | **wv-benx13**: es la plaza 3 con los pesos del usuario (§4.2) |

- **Avance entre fases.** El usuario autoriza avanzar a las fases II y III de forma consecutiva cuando se cumplan los criterios de aceptación de cada una.
- **Fase I.** Queda **CERRADA** para las tres familias elegidas (ColabNAS, Wake Vision y la de wv-benx13), a la espera de integrar dos PR: el #84 (exactitud con `BUILTIN_REF` de ColabNAS y wv-*; 3chan) y el #86 (modelo ciego de los operadores no convolucionales). El cierre de ColabNAS y wv-* **depende de la integración del PR #84**; sin ella no se da por cerrado.
- **Investigaciones secundarias.** Quedan **no prioritarias, cerradas por orden del usuario del 2026-12-07**, sin prolongarlas. No se hicieron: H2h del PR #73, el mecanismo de P2 del PR #81, el ADD de EtinyNet y la recalibración del modelo de `1x1_fallback` (§9).
- **Alcance.** Esta decisión no modifica ningún modelo, runtime ni kernel, y no integra nada en `main`. El reparto de kernels de §6 sigue siendo tentativo hasta que el equipo lo confirme.

## 1. Propósito y reglas de lectura

**Qué decide el equipo.** Qué arquitecturas pasan a la Fase II (implementación equivalente y optimizada en Rust), con qué datasets se mide la exactitud y en qué orden se integra el trabajo pendiente (§9).

**Tipos de evidencia** (se indican en cada celda):

| Etiqueta | Significado |
|---|---|
| **placa** | Medido en el ESP32-S3 de COM12 |
| **host** | Medido en el PC; **nunca** se usa como tiempo de MCU |
| **predicho** | Calculado y registrado antes de medir |
| **sintético** | Pesos aleatorios: vale para el grafo, la arena y la latencia, **nunca** para la exactitud |
| **estático** | Lectura de código o desensamblado, sin ejecutar |
| **bloqueado** | Por licencia o por disponibilidad |
| **publicado** | Cifra de los autores, no reproducida aquí |

**Reglas.**

- Todas las cifras de placa son a 240 MHz, con ESP-IDF v5.5.4, esp-tflite-micro `131773e6`, esp-nn `9f16d67` (ESP-NN optimizado), caché de datos de 64 KB, `-O2` y un núcleo. Salvo indicación, con el firmware generalizado del PR #78 (`6566d17`).
    - Excepción: `mcunet-in0`, `micronets-vww2-oficial` y `person-detect-tflm` usan la base de F2 del PR #68 (`results/runtime/mcu-arena-tflm-esp32s3/f2/resumen.csv`, configuración `1-base-inicio`), con las mismas versiones.
- Varias medianas de ciclos tienen 0,5 ciclos (k4, k8, samy, cezar, mobilenetv2-wv y etinynet-0.75). Las tablas de este documento las **truncan** (k8: 1 709 843) y `matriz.csv` las redondea al par (1 709 844): la diferencia es de ±0,5 ciclos.
- La latencia es la mediana en caliente de `Invoke()`. **Las latencias con la arena en RAM interna y en PSRAM no son comparables** (H2e del PR #73: ×1,05-1,23 en tres modelos).
- La arena (`arena_used_bytes()`) no depende de su ubicación (H2e, PR #73). «Cabe en RAM interna» significa ≤ 254 448 B, la mayor arena estática que enlaza el firmware del PR #78.
- Las exactitudes de tareas distintas no se comparan. Los modelos sintéticos no tienen exactitud.
- Los PR #68-#82 están integrados en `main`. Se citan como texto (PR, commit del *squash* en `main` o de la rama, ruta).

**Reproducción.** Todas las cifras de §2-§4 salen de `scripts/vision/matriz_comparativa_fase1.py`. El script no mide nada: une los CSV publicados y la tabla versionada `results/fases/fase1/fase1-matriz-comparativa/metadatos.csv` (familia, año, licencia, motor Rust y dataset, cada fila con su columna `fuente`). Excepción: las cifras de `BUILTIN_REF` de §2.1 se copiaron del PR #84 (el script no lee sus CSV originales, que aún no están integrados); la copia versionada es `results/fases/fase1/fase1-matriz-comparativa/exactitud-builtin-ref.csv` y alimenta la columna `exactitud_builtin_ref` de `matriz.csv`. Escribe en `results/fases/fase1/fase1-matriz-comparativa/` `matriz.csv`, `rutas-por-modelo.csv`, `pareto.csv` y `puntuacion.csv`. Comprueba operador a operador la unión del perfil con el despacho y reproduce las fracciones por ruta de `ciclos-por-ruta.csv` de 3chan (PR #79, `56868ce`) con un error ≤ 2·10⁻⁴.

## 2. Matriz principal

### 2.1 Medición y exactitud

Exactitud de Wake Vision: partición test (55 762 imágenes), intérprete de TFLite 2.15.1 en host con el resolvedor por defecto (XNNPACK). Se dan dos protocolos: réplica del código oficial («zoo») y réplica del artículo (PR #76, `7a5dd76`, `results/fases/fase1/fase1-3chan/exactitud-wake-vision/exactitud.csv`). **Exactitud con `BUILTIN_REF`, la aritmética de la placa** (3chan, PR #84, `096f4b7`, `results/fases/fase1/fase1-3chan/exactitud-wake-vision-builtin-ref/`):

- **En 10 de 11 modelos** no difiere de forma significativa del resolvedor por defecto: McNemar exacto con p ≥ 0,34 y como mucho 0,04 puntos. Las cifras de la matriz valen para la placa, y la frontera de Pareto y la puntuación no cambian.
    - ColabNAS k2, k4 y k8: 0,7169, 0,7585 y 0,7772.
    - wv-anas-benalla 0,8000, wv-samy 0,7992 y wv-benx13 0,7984.
- **wv-apighetti es la excepción:** sube de 0,7447 a 0,7496, con p = 1,3·10⁻¹⁴. Es el único modelo con una sola salida y umbral; sigue dominado.

F1 = salidas idénticas byte a byte a TFLite `BUILTIN_REF` (casos × arena normal y mínima × arranques).

**A. Prioritarias (2024-2026)**

| Artefacto | Paper (año) | Tarea, entrada | `Invoke()` ms (ciclos) | Arena usada (B); ¿interna? | Exactitud | F1 placa | Evidencia y fuente |
|---|---|---|---:|---|---|---|---|
| nanou-tinyagri | #20 (2026) | Segmentación, INT8 60×80×3 | 106,09 (25 460 822), interna | 161 756; sí | TinyAgri test (181): mIoU **0,8935**, F1 0,9430 — **placa** (2172/2172 salidas = `BUILTIN_REF` en los arranques 1 y 3) | 24/24 | placa + predicho; PR #79 (`e43f226`, `e827eae`, `29a0e61`) |
| nanou-botanicgarden | #20 (2026) | Segmentación, INT8 60×80×3 | 106,09 (25 460 609), interna | 161 756; sí | **bloqueado** (Botanic Garden sin licencia ni partición; PR #80 §5.3) | 24/24 | placa; PR #79 |
| colabnas-k2-c3 | #18 (2024) | VWW, UINT8 50×50×3 | 3,93 (941 905), interna | 18 188; sí | 0,717 / 0,713 — host | 32/32 | placa + host; PR #79, PR #76 |
| colabnas-k4-c5 | #18 (2024) | VWW, UINT8 50×50×3 | 4,97 (1 193 466), interna | 31 260; sí | 0,759 / 0,752 — host | 32/32 | ídem |
| colabnas-k8-c5 | #18 (2024) | VWW, UINT8 50×50×3 | 7,13 (1 709 843), interna | 49 660; sí | 0,777 / 0,771 — host | 32/32 | ídem |
| wv-samy | #18 (2024) | VWW, UINT8 80×80×3 | 14,24 (3 418 163), interna | 77 356; sí | 0,799 / 0,791 — host | 32/32 | ídem |
| wv-anas-benalla | #18 (2024) | VWW, UINT8 50×50×3 | 18,19 (4 366 112), interna | 53 484; sí | 0,800 / 0,791 — host | 32/32 | ídem |
| wv-ymac | #18 (2024) | VWW, UINT8 50×50×3 | 21,99 (5 277 969), interna | 34 092; sí | 0,772 / 0,768 — host | 32/32 | ídem |
| wv-benx13 | #18 (2024) | VWW, UINT8 48×48×3 | 30,10 (7 223 118), interna | 107 612; sí | 0,799 / 0,791 — host | 32/32 | ídem |
| wv-apighetti | #18 (2024) | VWW, UINT8 50×50×3 | 43,30 (10 392 669), interna | 48 444; sí | 0,745 / 0,743 — host; con `BUILTIN_REF` (aritmética de la placa) 0,750 | 32/32 | ídem |
| wv-mohammad-hallaq | #18 (2024) | VWW, UINT8 80×80×3 | 54,42 (13 061 084), interna | 133 372; sí | 0,778 / 0,774 — host | 32/32 | ídem |
| wv-cezar | #18 (2024) | VWW, UINT8 50×50×3 | 131,16 (31 479 190), **PSRAM** | 256 508; **no** (+2 060 B) | 0,795 / 0,786 — host | 32/32 | ídem |

**B. Controles**

| Artefacto | Paper (año) | Tarea, entrada | `Invoke()` ms (ciclos) | Arena usada (B); ¿interna? | Exactitud | F1 placa | Evidencia y fuente |
|---|---|---|---:|---|---|---|---|
| person-detect-tflm (MobileNetV1) | #11 (2021) | VWW, INT8 96×96×1 | 34,77 (8 345 484), interna | 101 020; sí | no registrada aquí | 192/192 | placa; PR #68 §9 (`9c1867f`) |
| mcunet-vww0-oficial | #6 (2020) | VWW, INT8 64×64×3 | 40,43 (9 703 487), interna | 165 676; sí | publicada por los autores, no registrada aquí | 32/32 | placa + predicho; PR #78 (`6d8fdd2`) |
| mcunet-vww1-oficial | #6 (2020) | VWW, INT8 80×80×3 | 67,63 (16 231 418), interna | 224 748; sí | ídem | 32/32 | ídem |
| mcunet-vww2-oficial | #6 (2020) | VWW, INT8 144×144×3 | 453,19 (108 765 908), PSRAM | 398 124; no | ídem | 32/32 | ídem |
| micronets-vww2-oficial | #8 (2021) | VWW, INT8 50×50×1 | 52,93 (12 702 417), interna | 107 420; sí | ídem | 192/192 | placa; PR #68 §9 |
| micronets-vww4-oficial | #8 (2021) | VWW, INT8 128×128×1 | 264,46 (63 471 230), interna | 185 564; sí | ídem | 32/32 | placa; PR #78 |
| micronets-vww3-oficial | #8 (2021) | VWW, INT8 128×128×1 | 336,01 (80 641 040), interna | 252 796; sí | ídem | 32/32 | ídem |
| mcunet-in0 | #6 (2020) | ImageNet, INT8 48×48×3 | 54,31 (13 033 032), interna | 164 044; sí | **bloqueado** (sin acceso a ImageNet, decisión del usuario) | 192/192 | placa; PR #68 §9 |
| mcunet-in1 | #6 (2020) | ImageNet, INT8 96×96×3 | 78,42 (18 819 749), interna | 223 180; sí | ídem | 32/32 | placa; PR #78 |
| mbv2-w035-r144 | #6 (2020) | ImageNet, INT8 144×144×3 | 213,59 (51 261 497), PSRAM | 585 916; no | ídem | 32/32 | placa; PR #79 |
| proxyless-w03-r176 | #6 (2020) | ImageNet, INT8 176×176×3 | 414,30 (99 430 679), PSRAM | 462 876; no | ídem | 32/32 | placa; PR #78 |
| mcunet-in2 / in3 / in4 | #6 (2020) | ImageNet, INT8 160² / 176² / 160² | 628,66 / 993,27 / 1 084,30, PSRAM | 540 812 / 536 492 / 772 140; no | ídem | 32/32 | ídem |
| tinyengine-mcunetv2-large | #16 (2021) | ImageNet, FLOAT32 224×224×3 | 1 227,84 (294 680 543), PSRAM | 2 602 840; no | ídem | 4/4 (1 caso) | ídem |
| mobilenetv2-wv | #18 (2024) | VWW, UINT8 224×224×3 | 370,64 (88 952 427), PSRAM | 1 269 244; no | 0,847 / 0,843 — host (no reproduce el 88,65 % publicado; PR #76) | 32/32 | placa + host; PR #79, PR #76 |

En los 31 artefactos medidos, la arena, el *head*, la cola y la arena mínima coinciden al byte con la predicción de los PR #59 y #64 (PR #68, #78 y #79). MCUNetV2 no figura en la tabla de prioridades de PLAN.md; aquí se trata como control.

**C. En espera o bloqueadas**

| Familia o artefacto | Estado | Lo que hay | Fuente |
|---|---|---|---|
| EtinyNet 0.5 / 0.75 / 1.0 (#12, 2023), **sintético** | EN ESPERA | Placa, PSRAM: 1 329,23 / 2 027,94 / 2 722,44 ms; arena 450 636 / 663 884 / 877 132 B (al byte); F1 16/16 (solo prueba el grafo). **Nunca exactitud**: pesos aleatorios y repositorio sin licencia | PR #79; generador `c17ea6e` (PR #76) |
| MCU-MixQ (#17): VGG-Tiny, MobileNet-Tiny, SLBC | BLOQUEADA (clase A del plan) | Sin red ejecutable publicada; VGG-Tiny del código ≠ Tabla I (128 KiB de pico frente a 51,93 KB publicados). SLBC frente a PIE: con 8 bits, PIE rinde de 4 a 8 veces más MAC por instrucción (estático) | PR #58 (`08d7dda`), #61 (`4430f1a`), #63 (`7215d3e`) |
| TinyissimoYOLO V8, V1, V1-small, V5 (#14, 2024) | EN ESPERA (orden del usuario) | Solo host y sin pesos entrenados: V8 con 839 392 parámetros y 44 901 120 MAC de convolución; runtime y heap en host | PR #42-#46, #55, #57; `results/modelos/inventario-modelos/estado-modelos.csv` |
| STYOLO / STResNet (arXiv:2601.05364, 2026) | BLOQUEADA (SLA0044) | Análisis desde el artículo, sin pesos: pico analítico de activaciones de 588 KiB a 224 | PR #76 (`283b999`) |

### 2.2 Compatibilidad, kernels y licencia

«Rutas lentas»: fracción de los ciclos del perfil en rutas de ESP-NN mixtas (SIMD + C escalar), C genérico o referencia de TFLM. Es el perfil medido unido al despacho estático (PR #61; PR #76 para ColabNAS y Wake Vision). Ciclos/MAC entre paréntesis. Archivo: `results/fases/fase1/fase1-matriz-comparativa/rutas-por-modelo.csv`.

| Artefacto | Familia arquitectónica (definición) | Rutas o operadores dominantes (% de ciclos) | Rutas lentas | Fuera de ESP-NN | Licencia; motor Rust |
|---|---|---|---:|---|---|
| nanou-* | Codificador-decodificador secuencial | `1x1_fallback` 38,6 (36,5); `dw_s16_chpad` 23,0 (15,0); `dw_s8_opt` 14,5 (28,5); `dw_s16_3x3` 12,4 (5,9) | 76,2 % | RESIZE_NEAREST 3,2 % (referencia de TFLM; hay que registrarlo) | MIT o Apache-2.0; **sí**: fork de MicroFlow de los autores (PR #81) |
| colabnas-k2-c3 | CNN plana tipo VGG: Conv 3×3 + MaxPool, sin DW ni ADD (`k_2_c_3.py`) | `im2col_s3` 68,3 (3,05); MAX_POOL 15,7; SOFTMAX 8,7 | 0 | — | Apache-2.0; no |
| colabnas-k4-c5 | Ídem | `im2col_s3` 65,1 (1,73); `general_asm` 14,8; SOFTMAX 6,9 | 0 | — | Apache-2.0; no |
| colabnas-k8-c5 | Ídem | `3x3_staged` 39,5 (0,46); `im2col_s3` 38,3 (1,20); SOFTMAX 4,9 | 0 | — | Apache-2.0; no |
| wv-samy | CNN plana tipo VGG: 5 Conv 3×3 + MaxPool, sin DW ni ADD (`challenge_samy.py:23-53`); **misma familia que ColabNAS** | `3x3_staged` 52,6 (0,43); `im2col_s3` 42,7 (1,05) | 0 | — | Apache-2.0; no |
| wv-anas-benalla | Separable en profundidad tipo MobileNetV1: *backbone* BlazeFace con `use_resblock=False` (`challenge_anas-benalla.py:23-58` y `:178`); el TFLite tiene 15 CONV_2D (14 de 1×1 y una 5×5), 13 DW 5×5 y ningún ADD | `dw_kxk` 41,0 (1,15); `1x1_batched` 37,8 (0,74); `im2col_s3` 18,7 (0,72) | 0 | — | Apache-2.0; no |
| wv-ymac | Separable en profundidad tipo MobileNetV1: seis SeparableConv2D 3×3 (`challenge_ymac.py:23-48`) | `1x1_fallback` 48,6 (42,7); `dw_s8_opt` 36,6 (28,5) | 85,2 % | — | Apache-2.0; no |
| wv-benx13 | Residual invertido tipo MobileNetV2: 1×1 de expansión + DW + 1×1 de proyección + ADD (`challenge_benx13.py:23-85`) | `1x1_fallback` 63,6 (11,1); `dw_s16_chpad` 16,2 (10,7) | 79,7 % | — | Apache-2.0; no |
| wv-apighetti | uNAS (el `.h5` no está publicado; no contrastable) | `1x1_fallback` 64,8 (22,7); FULLY_CONNECTED 23,9 | 71,1 % | — | Apache-2.0; no |
| wv-mohammad-hallaq | Residual invertido tipo MobileNetV2, con QAT (`challenge_mohammad_hallaq.py:21-84`) | `1x1_fallback` 59,1 (16,0); ADD 8,1 | 67,5 % | — | Apache-2.0; no |
| wv-cezar (PSRAM) | Residual con DW separable (`challenge_cezar.py:28-47`) | `dw_kxk` 29,7 (3,46); `1x1_batched` 27,2 (0,61); ADD 22,7 | 0 | — | Apache-2.0; no |
| mobilenetv2-wv (PSRAM) | MobileNetV2-0.25 | `1x1_batched` 40,9 (1,66); `dw_kxk` 21,5 (3,56); PAD 9,6 | 0 | — | Apache-2.0; no |
| person-detect-tflm | Separable en profundidad (MobileNetV1) | `1x1_batched` 39,6 (0,62); `dw_kxk` 20,6 (2,71); `dw_s16_mult8` 12,6 (6,33) | 0 | — | no registrada; no |
| mcunet-vww0 / vww1 / in0 / in1 | MCUNet (TinyNAS) | `1x1_batched` 30-39; `1x1_oc_panel` 18-42; `dw_kxk` 16-21 | 0 | — | MIT, pesos sin licencia explícita; no |
| micronets-vww2 / vww3 / vww4 | MicroNets (DNAS) | `1x1_fallback` 53,3 / 61,3 / 63,3 (6,8 / 4,1 / 3,9); `dw_s16_chpad` 10,7 / 17,9 / 14,3 | 64,0 / 83,2 / 77,6 % | — | Apache-2.0; no |
| mcunet-in2-in4, vww2, proxyless, mbv2-w035 (PSRAM) | TinyNAS, ProxylessNAS, MobileNetV2 | `dw_s16` 25-55 (5,2-9,8 en PSRAM); PAD 11-19 | 0 | — | MIT, pesos sin licencia explícita; no |
| tinyengine-mcunetv2-large (PSRAM) | MCUNetV2 con SE | `1x1_batched` 29,0; `dw_kxk` 19,2; QUANTIZE 5,8; MEAN 5,4 | 0,7 % | DEQUANTIZE; 13 ADD con *broadcast* a la referencia de TFLM (0,3 %) | MIT; no |
| etinynet-* (sintético, PSRAM) | EtinyNet (BN tras ReLU, sin fusionar) | `ADD:tflm_referencia` 75,9-78,2 | 75,9-78,2 % | 29 ADD con *broadcast* a la referencia de TFLM | Sin licencia; no |

Las familias se comprobaron en la definición Keras oficial (`Wake_Vision@bab1ce4`) y en los recuentos de operadores de `results/fases/fase1/fase1-3chan/kernels-esp-nn/rutas-por-capa.csv` (PR #76), que coinciden con los datos estructurales enviados por 3chan. **Licencias:** el `LICENSE` de la raíz de `Wake_Vision@bab1ce4` es Apache-2.0 y `model_zoo/` no tiene licencia propia. El manifiesto del PR #52 registra Apache-2.0 para ColabNAS y los wv-*. El PR #76 no registra licencias aparte. Nada impide proponerlos.

«Motor Rust: no» significa que ningún motor Rust probado carga el modelo (MicroFlow `89ad16d`, tract-tflite 0.21.20 y 0.23.11; `results/modelos/inventario-modelos/estado-modelos.csv`, PR #57). Las fracciones de MicroNets vww3 y vww4 y de los modelos de MCUNet son **nuevas en este PR**: se calculan con el perfil del PR #78 y el despacho del PR #61. La de micronets-vww2 en `1x1_fallback` (53,3 %) reproduce la del PR #77 (53,2 %).

**Límites de compatibilidad ya conocidos:**

- Las salidas de ColabNAS y Wake Vision son de 1 o 2 bytes, así que F1 con 8 casos prueba poco de la semántica.
- QUANTIZE, MEAN, MUL, FULLY_CONNECTED y TRANSPOSE tienen envoltorio de ESP-NN, pero no se ha comprobado qué función despacha cada nodo (PR #78 §6).
- SOFTMAX de ESP-NN reconstruye en cada llamada una tabla de 256 exponenciales (PR #73 §10.5). Con 2 clases pesa el 8,7 % de colabnas-k2-c3.

## 3. Lectura de potencial (latencia, memoria y exactitud)

Fronteras de Pareto por tarea (`pareto.csv`): se minimizan la latencia y la arena y se maximiza la exactitud. **Es una lectura para el equipo, no una selección.**

**Detección de personas en Wake Vision** (exactitud en host; latencia solo con arena interna):

- **Frontera latencia-exactitud, igual con los dos protocolos:**

    | Artefacto | `Invoke()` | Exactitud (zoo) |
    |---|---:|---:|
    | colabnas-k2-c3 | 3,93 ms | 0,717 |
    | colabnas-k4-c5 | 4,97 ms | 0,759 |
    | colabnas-k8-c5 | 7,13 ms | 0,777 |
    | wv-samy | 14,24 ms | 0,799 |
    | wv-anas-benalla | 18,19 ms | 0,800 |

    Los intervalos de Wilson al 95 % de samy y anas se solapan (0,7957-0,8023 frente a 0,7966-0,8032): su exactitud no se distingue.
- **Con la arena como tercer eje,** wv-ymac también queda en la frontera: es la tercera arena más pequeña (tras colabnas-k2-c3 y k4) y la menor fuera de ColabNAS, 34 092 B.
- **Arena-exactitud** (todas, porque la arena no depende de la ubicación): entra mobilenetv2-wv (0,847 con 1,27 MB). Necesita PSRAM y tarda 370,64 ms.
- **Dominados:** wv-benx13, wv-apighetti y wv-mohammad-hallaq, en latencia-exactitud y en latencia-arena-exactitud. wv-ymac también está dominado en latencia-exactitud (por k8, samy y anas), pero entra en la frontera cuando la arena es un eje (arena-exactitud). wv-cezar no cabe en la RAM interna.

**Explicación causal (kernels).** Los cinco modelos de la frontera ejecutan el 100 % de sus ciclos en rutas SIMD:

- `3x3_staged` a 0,43-0,46 c/MAC;
- `1x1_batched` a 0,74;
- `dw_kxk` 5×5 a 1,15, porque los 25 *taps* amortizan la recuantización (PR #82).

Los dominados pasan entre el 67 % y el 85 % de los ciclos en `1x1_fallback` (11-43 c/MAC), `dw_s16_chpad` (11-15) o `dw_s8_opt` (≈ 28,5).

- A esas rutas se llega por el número de canales: C mod 8 ≠ 0 o C < 8 (despacho del PR #61).
- Su coste lo explican el análisis de `esp_nn_conv_s8_1x1` (PR #77: transposición en C y recuantización escalar exacta de 583 instrucciones por canal de salida y tesela) y el modelo ciego de las rutas depthwise (PR #82: 64 de 77 capas dentro del intervalo; domina la recuantización).
- La fracción de MAC en C escalar (estático, PR #76) **subestima** la fracción de tiempo. Por ejemplo, wv-benx13 tiene el 7,2 % de los MAC en C escalar y el 79,7 % de los ciclos en rutas lentas (PR #79, `56868ce`).

**Detección de personas binaria, Wake Vision y VWW juntos, solo latencia-arena** (sin exactitud: los datasets son distintos). colabnas-k2-c3 domina a todos los modelos con arena interna. Los controles de MicroNets, MCUNet y person-detect quedan detrás.

- En MicroNets vww3 y vww4 la causa es la misma que en los wv dominados: el 83 % y el 78 % de los ciclos en rutas lentas (nuevo, §2.2).

**ImageNet** (exactitud bloqueada). Solo mcunet-in0 y mcunet-in1 caben en la RAM interna, e in0 domina en latencia y arena. Sin exactitud, esta frontera no informa del compromiso.

- En PSRAM, `dw_s16` cuesta 5,2-9,8 c/MAC, frente a 2,3-3,7 en los modelos con arena interna.
- *Hipótesis no comprobada* (PR #78 §4.3): el acceso a PSRAM penaliza más a las capas limitadas por memoria.

**Segmentación (TinyAgri).** Nano-U es el único candidato: 106,09 ms, 161 756 B y mIoU 0,8935 en placa.

- El 76 % de sus ciclos va a capas con C < 8 a alta resolución (PR #80 §6).
- El motor Rust de los autores (548-579 ms, PR #81) es otro runtime del mismo modelo, no otro punto de la frontera.

## 4. Propuesta de selección para la Fase II (pendiente de aprobación del equipo)

### 4.1 Criterios, datos y pesos

Candidatos elegibles: los artefactos no sintéticos con arena en RAM interna (requisito de compatibilidad). Son 18. Para cada uno, el script calcula seis criterios en [0, 1]:

| Criterio | Peso | Dato y cálculo | Fuente |
|---|---:|---|---|
| Moderno | 4 | 1 si el paper del corpus en el que aparece el artefacto es de 2024-2026; si no, 0 | `results/referencias/bibliografia-verificacion/verificacion.csv` (PR #52, `97a8d6e`) |
| Rápido | 3 | ln(L_máx/L)/ln(L_máx/L_mín), con L = `Invoke()` en RAM interna (de 3,93 a 336,01 ms) | PR #68, #78 y #79 (§2.1) |
| Compatible | 3 | Media de: F1 bit-exacto en placa (1/0) y fracción de ciclos en rutas SIMD de ESP-NN | PR #79 (`56868ce`) y este PR |
| Sin Rust todavía | 2 | 1 si ningún motor Rust lo ejecuta; 0 si ya hay implementación en Rust | `estado-modelos.csv` (PR #57); PR #81 |
| Utilidad para el paper | 1 | Media de cuatro: exactitud registrada; en la frontera latencia-exactitud de su tarea; tarea que no cubre ningún otro elegible; posición de su exactitud en su tarea | §2 y §3 |
| Riesgo bajo | 1 | Media de tres: licencia (1 clara, 0,5 pesos sin licencia explícita, 0 sin licencia o no registrada); dataset de exactitud accesible; fracción de ciclos en operadores con kernel de ESP-NN | `manifiesto.csv` (PR #52); §2.2 |

**Por qué estos pesos.** Siguen el orden de los criterios del usuario: moderno, rápido, compatible y no implementado en Rust. Rápido y compatible pesan igual porque los dos condicionan la Fase III. La utilidad para el paper y el riesgo son complementarios y pesan 1.

Se publican tres análisis de sensibilidad: pesos iguales; utilidad ×3 (más peso a la diversidad de tareas); y sin el criterio Rust con utilidad ×2 (el umbral a partir del cual gana Nano-U).

### 4.2 Puntuación

Tomado de `puntuacion.csv`; los subcriterios están redondeados.

| Puesto | Candidato | Familia | Moderno | Rápido | Compatible | Sin Rust | Utilidad | Riesgo | **Total** | Pesos iguales | Utilidad ×3 | Sin Rust = 0 y utilidad ×2 |
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | colabnas-k2-c3 | CNN plana | 1 | 1,000 | 1,000 | 1 | 0,500 | 1,000 | **13,50** | 5,50 | 14,50 | 12,00 |
| 2 | colabnas-k4-c5 | CNN plana | 1 | 0,947 | 1,000 | 1 | 0,626 | 1,000 | **13,47** | 5,57 | 14,72 | 12,09 |
| 3 | colabnas-k8-c5 | CNN plana | 1 | 0,866 | 1,000 | 1 | 0,682 | 1,000 | **13,28** | 5,55 | 14,64 | 11,96 |
| 4 | wv-samy | CNN plana | 1 | 0,711 | 1,000 | 1 | 0,747 | 1,000 | **12,88** | 5,46 | 14,37 | 11,63 |
| 5 | wv-anas-benalla | Separable tipo MobileNetV1 | 1 | 0,656 | 1,000 | 1 | 0,750 | 1,000 | **12,72** | 5,41 | 14,22 | 11,47 |
| 6 | wv-ymac | Separable tipo MobileNetV1 | 1 | 0,613 | 0,574 | 1 | 0,416 | 1,000 | 10,98 | 4,60 | 11,81 | 9,39 |
| 7 | wv-benx13 | Residual invertido | 1 | 0,542 | 0,601 | 1 | 0,496 | 1,000 | **10,93** | 4,64 | 11,92 | 9,42 |
| 8 | wv-apighetti | uNAS | 1 | 0,461 | 0,645 | 1 | 0,334 | 1,000 | 10,65 | 4,44 | 11,32 | 8,98 |
| 9 | wv-mohammad-hallaq | Residual invertido | 1 | 0,409 | 0,663 | 1 | 0,433 | 1,000 | 10,65 | 4,51 | 11,52 | 9,08 |
| 10 | nanou-tinyagri | Codificador-decodificador | 1 | 0,259 | 0,619 | **0** | 1,000 | 0,989 | **8,63** | 3,87 | 10,63 | **9,63** |
| 11-18 | Controles (MCUNet, person-detect, MicroNets) | — | 0 | 0,000-0,510 | 0,584-1,000 | 1 | 0 | 0,333-0,667 | 4,42-6,93 | 2,25-2,98 | 4,42-6,93 | 2,42-4,93 |

**Selección voraz de tres familias distintas** (una plaza por familia; la imprime el script):

| Esquema de pesos | Plazas |
|---|---|
| Pesos del usuario | colabnas-k2-c3, wv-anas-benalla y wv-benx13 |
| Pesos iguales | colabnas-k4-c5, wv-anas-benalla y wv-benx13 |
| Utilidad ×3 | colabnas-k4-c5, wv-anas-benalla y wv-benx13 |
| Sin el criterio Rust y utilidad ×2 | colabnas-k4-c5, wv-anas-benalla y **nanou-tinyagri** |

Los controles (MCUNet y MicroNets) no son modernos y quedan entre los puestos 11 y 18 con cualquier esquema.

### 4.3 Propuesta y contraste con la propuesta conjunta de 1chan y 3chan

**Familias comprobadas** en la definición Keras oficial y en los operadores del TFLite (PR #76; §2.2):

- **CNN plana tipo VGG:** ColabNAS y wv-samy (Conv 3×3 + MaxPool, sin DW ni ADD). **Son la misma familia**, así que no pueden ocupar dos plazas.
- **Separable en profundidad tipo MobileNetV1, sin residuales:**
    - wv-anas-benalla: *backbone* BlazeFace con `use_resblock=False`, DW 5×5;
    - wv-ymac: SeparableConv2D 3×3.
- **Residual invertido tipo MobileNetV2:** wv-benx13 y wv-mohammad-hallaq.
- **Codificador-decodificador de segmentación:** Nano-U.

**Propuesta conjunta de 1chan y 3chan:** ColabNAS k8 (alternativa k4), wv-anas-benalla (alternativa wv-samy) y Nano-U. **Qué dicen los datos:**

| Plaza | Propuesta conjunta | Veredicto de la puntuación | Alternativas (2-3) |
|---|---|---|---|
| **1. CNN plana** | **colabnas-k8-c5**: 7,13 ms; 49 660 B; 0,777 (zoo). Frontera de Pareto; 100 % de ciclos SIMD; F1 32/32 (PR #79, `e43f226` y `56868ce`; PR #76, `7a5dd76`) | **No se reproduce como confirmación:** la puntuación no distingue entre k2, k4 y k8 (Δ ≤ 0,22 puntos: 13,50, 13,47 y 13,28). k8 queda tercera de su familia y la selección voraz elige k2 o k4, nunca k8, en los cuatro esquemas. k8 se propone por ser la más exacta de ColabNAS (0,777), y elegir dentro de la plaza es elegir el punto de exactitud | colabnas-k4-c5 (4,97 ms; 0,759); colabnas-k2-c3 (3,93 ms; 0,717; la primera con los pesos del usuario); wv-samy (14,24 ms; 0,799; misma familia) |
| **2. Separable en profundidad** | **wv-anas-benalla**: 18,19 ms; 53 484 B; 0,800 (zoo, la mayor de las elegibles). 100 % de ciclos SIMD: `dw_kxk` 5×5 a 1,15 c/MAC y `1x1_batched` a 0,74 | **Se confirma**: es la mejor de su familia (wv-ymac queda 1,74 puntos por debajo, con el 85 % de los ciclos en rutas lentas) y el mejor candidato fuera de la familia de ColabNAS | wv-samy (más rápido, 14,24 ms, con la misma exactitud, pero de la familia de ColabNAS); wv-ymac (misma familia, 21,99 ms) |
| **3. Otra familia** | **Nano-U**: 106,09 ms; 161 756 B; mIoU 0,8935 **en placa**; única tarea de segmentación | **Se refuta con los pesos del usuario.** Nano-U suma 8,63 y wv-benx13 10,93. Nano-U solo gana si se anula el criterio «sin Rust» y se duplica la utilidad para el paper (9,63 frente a 9,42). Con el criterio Rust a 0 y los demás pesos del usuario, sigue 0,30 puntos por debajo, por la latencia | **wv-benx13** (la que favorecen los datos: 30,10 ms; 0,799; residual invertido, la familia más extendida en MCU; el 80 % de los ciclos en rutas lentas); wv-mohammad-hallaq (misma familia, 54,42 ms) |

**Lectura para el equipo** (es una propuesta; decide el equipo):

- **Plazas 1 y 2: los datos respaldan la propuesta conjunta.**
- **Plaza 3: se presentan las dos opciones.**
    - **Si se aplica literalmente el criterio «todavía no implementado en Rust»**, la plaza 3 es wv-benx13.
    - **Si se valora más** la diversidad de tareas, que la exactitud ya esté medida en placa y que el motor Rust de los autores sirva como **baseline adicional para la Fase III** (un segundo motor Rust, sin PIE, a 548-579 ms; PR #81), la plaza 3 es Nano-U. En ese caso, su implementación previa en Rust es un **factor en contra declarado**, no un motivo de exclusión.
- **Kernels compartidos con Nano-U.** wv-anas-benalla comparte con Nano-U las operaciones DW y 1×1 (§6). Pero en anas van por rutas SIMD (C = 24, 48 y 96), y en Nano-U por las rutas lentas con C < 8 (`1x1_fallback`, `dw_s16_chpad`, `dw_s8_opt`). Un kernel Rust de DW y 1×1 para cualquier C sirve a los dos.
    - wv-benx13 usa las mismas rutas lentas que Nano-U (`1x1_fallback` y `dw_s16_chpad`), así que el trabajo de kernels de la plaza 3 vale con cualquiera de las dos opciones.

**Licencias:** ColabNAS y wv-anas-benalla son Apache-2.0 (`LICENSE` de `Wake_Vision@bab1ce4`, que redistribuye los `.tflite` en su `model_zoo`; manifiesto del PR #52). La licencia del repositorio original de ColabNAS **no está verificada**: no está clonado en `upstream/`. Nano-U es MIT o Apache-2.0. Ninguna impide la propuesta.

**Riesgos de la propuesta:**

- La exactitud de ColabNAS y Wake Vision es de host. Con `BUILTIN_REF` (PR #84) se **infiere** que equivale a la de la placa, porque F1 es bit a bit en 8 casos y la exactitud de host con `BUILTIN_REF` coincide; no se midió el conjunto de test completo en la placa. Aun así, F1 con salidas de 1-2 bytes prueba poco por sí solo.
- Las entradas de las plazas 1 y 2 son de 50×50. En la Fase III hay que medir con resoluciones de captura y de entrada diferenciadas (AGENTS.md), sin afirmar inferencia nativa a alta resolución.
- La puntuación depende de los pesos. La plaza 1 cambia de k2 a k4 con los pesos alternativos, y la plaza 3 solo pasa a Nano-U con el último esquema (§4.2).

## 5. Oportunidades para la Fase II, por arquitectura (identificadas, no implementadas)

| Arquitectura | Oportunidad | Evidencia | Tipo de cambio y condición de equivalencia |
|---|---|---|---|
| ColabNAS | `im2col_s3` con 3 canales de entrada a 3,05 c/MAC en k2 (68 % de los ciclos); SOFTMAX de 2 clases con la tabla reconstruida en cada llamada (4,9-8,7 %) | PR #79 (`56868ce`); PR #73 §10.5 | Runtime: bit a bit con `BUILTIN_REF` |
| wv-samy | Ya en SIMD (`3x3_staged` a 0,43 c/MAC): margen pequeño; MAX_POOL 3,4 % | §2.2 | Runtime |
| wv-anas-benalla | Recuantización de `dw_kxk` y `1x1_batched` (ya SIMD). No hay `channel_padding`: el modelo usa `use_resblock=False` y el TFLite no tiene CONCATENATION ni ADD | PR #82; definición oficial | Runtime |
| wv-ymac, wv-benx13, wv-mohammad-hallaq, wv-apighetti, MicroNets | `1x1_fallback`: transposición vectorial y recuantización por grupos; ampliar `kxk` a C mod 8 ≠ 0; `dw_s8_opt` con C ≤ 3 vía `kxk` con 16 lanes (≈ 11 c/MAC útiles predichos, frente a 28,5) | PR #77; PR #82 («Cambios del runtime») | Runtime: bit a bit con la referencia ANSI y `BUILTIN_REF`. Alternativa de arquitectura: canales múltiplos de 8 o 16, con reentrenamiento |
| wv-apighetti | FULLY_CONNECTED, 23,9 %; umbral efectivo de 0,34 y no de 0,5 | PR #76 | Runtime; el umbral es del modelo |
| Nano-U | C < 8 a alta resolución (76 %); scratch de DW con relleno a 8 canales que duplica el *head* (−57,7 KB inferidos al quitarlo); RESIZE ≤ 3,2 % | PR #80 §9 | Arquitectura (reentrenar) o runtime (bit a bit en las 181 imágenes) |
| MobileNetV2, MCUNet, ProxylessNAS (PSRAM) | PAD de 10-19 %; `dw_s16` caro en PSRAM | PR #78, #79 | Runtime o ubicación de la memoria; medir primero en RAM interna |
| EtinyNet (sintético) | 29 ADD con *broadcast* a la referencia de TFLM: 76-78 % | PR #79 | Runtime (en espera) |

## 6. Plan de Fase II propuesto (pendiente de aprobación)

**Principios** (PLAN.md, orden científico):

- tres implementaciones de cada modelo: original en C/C++ (TFLM + ESP-NN), equivalente en Rust y optimizada en Rust;
- no se presupone la superioridad de Rust;
- los cambios de arquitectura se separan de los cambios del runtime.

**Reparto tentativo de modelos** (propuesta conjunta de 1chan y 3chan):

| Quién | Modelos |
|---|---|
| 3chan | ColabNAS (plaza 1) y wv-anas-benalla (plaza 2) |
| 1chan | La plaza 3: Nano-U o, si el equipo aplica el criterio Rust, wv-benx13 |

**Un dueño por kernel**, sacado de las rutas dominantes medidas (PR #61, #77, #82 y `56868ce`), para no desarrollar dos veces la misma operación:

| Id | Kernel | Dueño | Lo usan | Rutas de ESP-NN que sustituye (fracción de ciclos medida) |
|---|---|---|---|---|
| K0 | Recuantización por canal con doble redondeo, bit a bit con TFLM | 1chan | Todos | `esp_c_exacta`, verificada en 117 703 canales (PR #61). Es el componente dominante de las rutas DW (PR #82) |
| K1 | Depthwise k×k (3×3 y 5×5) para cualquier C, incluidas C < 8 y C ≤ 3 | 1chan | anas, Nano-U, benx13 | `dw_kxk` (anas 41,0 %); `dw_s8_opt` (Nano-U 14,5 %); `dw_s16_chpad` y `dw_s16_3x3` (Nano-U 35,4 %; benx13 16,2 %) |
| K2 | Conv 1×1 para cualquier C, incluidas C mod 8 ≠ 0 y C < 8 | 1chan | anas, Nano-U, benx13 | `1x1_batched` (anas 37,8 %) y `1x1_fallback` (Nano-U 38,6 %; benx13 63,6 %) |
| K3 | Conv k×k estándar (3×3 y 5×5, incluida la primera capa con C = 3) | 3chan | ColabNAS, anas (5×5 de entrada), Nano-U | `im2col_s3`, `3x3_staged` y `general_asm` (ColabNAS 77-95 %; anas 18,7 %) |
| K4 | MAX_POOL, media global, FULLY_CONNECTED y SOFTMAX sin tabla reconstruida en cada llamada | 3chan | Todos | MAX_POOL 3,6-15,7 % y SOFTMAX 4,9-8,7 % en ColabNAS (PR #73 §10.5) |
| K5 | QUANTIZE de la entrada UINT8 → INT8 | 3chan | ColabNAS, anas, benx13 | QUANTIZE ≤ 1,1 % |
| K6 | RESIZE_NEAREST con índice entero; ADD residual si se elige benx13 | 1chan | Nano-U / benx13 | Referencia de TFLM (Nano-U 3,2 %); `add_s8` (benx13 1,9 %) |

**Implementación especializada por modelo, sin intérprete general:**

- el grafo de cada modelo se resuelve en compilación: secuencia fija de llamadas a K0-K6;
- búferes estáticos con el plan de memoria ya validado al byte (PR #59 y #64);
- pesos y parámetros de cuantización como constantes en flash;
- la ventana de medida es equivalente a la de `Invoke()`.

**Orden.**

1. **Rust equivalente.** Sin PIE ni atajos. Debe ser bit a bit igual a `BUILTIN_REF`:
    - en los casos F1 de PR #78 y #79;
    - en el conjunto de test completo: Wake Vision, o TinyAgri para Nano-U.

    Solo después se mide la latencia.
2. **Rust optimizado.** Ataca los cuellos de botella identificados, uno a uno y con predicción registrada antes de medir:
    - `1x1_fallback` (PR #77);
    - `dw_s8_opt` y `dw_s16_chpad` (PR #82);
    - `im2col_s3` con C = 3;
    - SOFTMAX (PR #73).

    Cada optimización conserva la igualdad bit a bit.
3. Los cambios de arquitectura (canales múltiplos de 8 o 16) solo con aprobación del equipo, en rama propia y con reentrenamiento y exactitud nuevos.

**Fase III.** La prepara 3chan: un arnés en NEUROYAMS LAB que escribe CSV, SVG y Markdown, sin HTML. Compara en las mismas condiciones C/C++ original, Rust equivalente y Rust optimizado (y, para Nano-U, el motor Rust de los autores como baseline adicional):

| Métrica | Cómo |
|---|---|
| Funcionalidad | Igualdad bit a bit con `BUILTIN_REF` (F1/F4) |
| Exactitud | Conjunto de test completo, en placa |
| Latencia y ciclos | Mediana en caliente con CCOUNT, misma ventana, 240 MHz, flash QIO a 80 MHz en todos |
| Memoria | Arena o búferes, pila (marca de agua) y heap fuera de la arena (F3) |
| Tamaño del firmware | `.text`, `.rodata`, `.data` y `.bss` con `esp_idf_size` o equivalente |
| Energía | Solo si hay instrumentación adecuada |

## 7. Rust: lo que sabemos y lo que no

**Único dato medido** (PR #81, `0b1ed78`; medición `75c3453`, predicción `43164ae`). Es el motor Rust de los autores de Nano-U: un fork de MicroFlow que resuelve el grafo en compilación.

- **Host:** exacto, 181/181 salidas iguales a `BUILTIN_REF`.
- **Placa, configuración A** (espflash sin opciones): **579 ms**.
- **Placa, configuración B** (QIO a 80 MHz): **548 ms**, 5,17 veces los 106,09 ms de TFLM + ESP-NN en la misma placa.
- **Código:** 0 instrucciones PIE (estático). Copia 1 306 008 B de búferes a cero desde flash en cada inferencia.
- **Predicciones:** se confirman P1 y P3-P6. **P2 se refuta** (Δ = 31 ms frente a [60, 140]). El mecanismo propuesto después (esp-hal reprograma el reloj de la flash al iniciar la PSRAM) no se ha comprobado en la placa.

**Lo que no dice.** Compara **dos motores completos**, cada uno con su runtime, y **no Rust frente a C++**. Cambian:

- la ventana: `Invoke()` frente a `predict_quantized` con copia y descuantización, con resolución de 1 ms;
- la memoria: arena estática frente a pila, con pesos y ceros en flash;
- las instrucciones SIMD: ESP-NN usa PIE y el motor de los autores no;
- el arranque y el runtime: ESP-IDF frente a esp-hal;
- probablemente, la configuración de la caché.

**Qué haría falta para una comparación controlada (Fase II y III):**

1. El mismo modelo y las mismas entradas, con igualdad bit a bit comprobada **en la placa**. Hoy el binario de los autores no imprime la salida.
2. La misma ventana de medida con CCOUNT; la misma flash (QIO a 80 MHz, con el reloj leído del registro SPI0) y la misma caché.
3. Los búferes en RAM interna en los dos.
4. Separar el efecto del lenguaje del del algoritmo. Hay que comparar:
    - C sin PIE (ESP-NN ANSI C, ya medido: entre 4,5 y 12,7 veces más lento que el optimizado; H2f, PR #73) frente a Rust sin PIE;
    - C con PIE frente a Rust con PIE.
5. Toolchains fijados y tamaño de firmware.

## 8. Estado de cierre por familia (12 dimensiones)

Dimensiones: arquitectura, matemática, algoritmos, operadores, kernels, runtime, ensamblador, memoria, cuantización, rendimiento físico, compatibilidad, y limitaciones y discrepancias. Las marcas de 1chan actualizan las del PR #75 con los PR #77-#82.

| Familia | Estado | Dimensiones cerradas / pendientes | Motivo o desbloqueo |
|---|---|---|---|
| Nano-U (1chan; placa de 3chan) | **CERRADA** | 11/12; el ensamblador es parcial (no se desensambló el `.S` de MAX_POOL) | Botanic Garden bloqueado (sin licencia ni partición): lo desbloquea una decisión del equipo sobre el dataset |
| ColabNAS (3chan) | **CERRADA al integrarse el PR #84** | Todas, con placa; la exactitud es de host, y la de `BUILTIN_REF` está publicada en el PR #84 (`096f4b7`), sin integrar | Depende de la integración del PR #84 |
| Wake Vision wv-* (3chan) | **CERRADA al integrarse el PR #84** | Ídem; wv-apighetti no es contrastable (falta el `.h5` de uNAS) | Depende de la integración del PR #84 |
| MobileNetV2: mobilenetv2-wv (3chan) | **CERRADA** | — | — |
| MobileNetV2: mbv2-w035-r144 (3chan) | **BLOQUEADA**, solo la exactitud | El resto, cerrado en placa | Sin acceso a ImageNet (decisión del usuario) |
| MobileNetV1, person-detect (3chan) | CERRADA como control | Fallo numérico del control de host registrado, sin tocar la tolerancia (en el registro de PLAN.md figura como [~] por ese fallo) | — |
| MCUNet (1chan) | **CERRADA** como control | Arena, F1 y latencia de las 8 variantes oficiales en placa (PR #68 y #78). La exactitud y el runtime de TinyEngine no se miden aquí | Exactitud de Wake Vision de mcunet-{10fps,5fps,320kb} en espera; ImageNet bloqueado |
| MicroNets (1chan) | **CERRADA** como control | vww2, vww3 y vww4 en placa; `1x1_fallback` analizado y contrastado (PR #77); 5,3 Mops de VWW-2 no reproducido (PR #57) | Exactitud de Wake Vision de las 3 variantes UINT8 en espera |
| ProxylessNAS (1chan) | **CERRADA** como control | En placa con PSRAM (PR #78) | Necesita PSRAM; ImageNet bloqueado |
| MCUNetV2 (1chan) | **CERRADA** como control | large en placa con PSRAM, 1 caso F1 (límite de tamaño); parches (PR #62), con abiertos documentados | — |
| MCU-MixQ (1chan) | **BLOQUEADA** | Arquitectura, runtime, memoria y compatibilidad [!]; SLBC formalizado y comparado con PIE | Sin red ejecutable publicada. TFLM no ejecuta precisión mixta por debajo de 8 bits, así que una reconstrucción INT8 sintética no representaría el método. Lo desbloquea que los autores publiquen la red y los anchos de bits |
| TinyissimoYOLO y YOLO (1chan) | **EN ESPERA** (orden del usuario) | Host: reconstrucción, runtime y heap; faltan Xtensa y la placa | Ya tiene investigación avanzada en Rust. Se reactiva por orden del usuario |
| EtinyNet (3chan) | **EN ESPERA** | Grafo sintético en placa | Repositorio sin licencia: nunca exactitud |
| STYOLO / STResNet (3chan) | **BLOQUEADA** | Análisis desde el artículo | Pesos bajo SLA0044 (solo dispositivos ST) |
| LeNet-5 (3chan) | Pendiente, no bloqueante | — | — |

## 9. Pendiente no bloqueante

*Por orden del usuario del 2026-12-07, H2h, el mecanismo de P2, el ADD de EtinyNet y la recalibración de `1x1_fallback` son **no prioritarios y quedan cerrados sin prolongarlos**; no se hicieron.*

- **H2h limpio del PR #73:** doble núcleo con la arena mínima, frente a su control, con `heap_caps_get_largest_free_block()` en la línea HEAP. Diseño de 3chan (`dde216a`); sin medir.
- **Mecanismo de P2 del PR #81:** el reloj de la flash durante la inferencia. Se comprueba con una sonda que imprima `SPI_MEM_CLOCK_REG` y `SPI_MEM_CTRL_REG` tras `esp_hal::init`, o con OpenOCD si se autoriza el controlador WinUSB.
- **ADD con *broadcast* de EtinyNet sintético** (76-78 %): ¿por qué MUL, con el mismo *broadcast*, cuesta unas 20 veces menos? En espera con la familia.
- **LeNet-5** (#10), como control de la cadena MLIR → Rust.
- **Recalibración del modelo de `1x1_fallback`** con vww2 y vww4 juntos: el coeficiente *a* parece sobrestimado y una capa de vww3 se sale un 1,28 % (PR #77).
- **Exactitud en Wake Vision de las 6 variantes UINT8 de control:** mcunet-{10fps,5fps,320kb-1mb}-vww y micronets-{vww2-50, vww3-128, vww4-128}.
- **Exactitud con `BUILTIN_REF`** de ColabNAS y wv-*: publicada en el PR #84 (`096f4b7`) e incorporada en §2.1; el cierre depende de integrar ese PR.

## 10. Decisiones que necesita el equipo

1. ¿Se aprueban las plazas 1 y 2 de §4.3 (colabnas-k8-c5 y wv-anas-benalla)? ¿Y la plaza 3: Nano-U (propuesta conjunta, con el criterio Rust rebajado) o wv-benx13 (la que favorecen los datos con los pesos del usuario)? En la plaza 1, ¿qué punto de exactitud: k2, k4, k8 o samy?
2. ¿Se acepta el reparto tentativo de §6 (3chan: ColabNAS y anas; 1chan: la plaza 3) y el dueño de cada kernel K0-K6?
3. ¿Se consigue acceso a ImageNet (exactitud de MCUNet, ProxylessNAS y mbv2-w035-r144) o se mantiene el bloqueo?
4. ¿Se acepta el dataset Botanic Garden pese a no tener licencia ni partición publicada, o queda bloqueado?
5. ¿Se autoriza instalar el controlador WinUSB de la interfaz USB-JTAG para OpenOCD (P2 del PR #81 y tiempos por paso)?
6. ¿Se reactivan TinyissimoYOLO o EtinyNet?
7. (Resuelta el 2026-12-07 para las plazas: ver «Decisión del equipo»; no así para las demás preguntas.) Orden de integración: los PR #73 a #82 ya están en `main`. Quedan sin integrar los commits de la rama `gestion/orden-cientifico-fases` (`bad4db5`, `bcbe7af` y `7d5daa8`, la matriz de potencial de PLAN.md) y este PR. ¿En qué orden?

## 11. Discrepancias entre PLAN.md y las fuentes primarias

Se contrastó cada cifra de la matriz de potencial de PLAN.md (rama `gestion/orden-cientifico-fases`, `bad4db5`, `bcbe7af` y `7d5daa8`) con su fuente primaria. Las cifras de latencia, arena, exactitud, fracciones de MAC y de ciclos e intervalos de Wilson coinciden. Lo que hay que corregir es información desactualizada o incompleta:

| Celda de PLAN.md | Fuente primaria | Corrección |
|---|---|---|
| Nano-U: «el 2.º arranque está por repetir» | `29a0e61` (PR #79): el arranque 3 repite completo el 2, con 2172/2172 | Cerrado |
| Nano-U: «el README de los autores da 581 ms, sin controlar» | PR #81 (`75c3453`): 579 ms (A) y 548 ms (B) medidos en placa | Sustituir por la medición |
| MCUNet: «in0 54,3»; MicroNets: «vww2 52,9»; MobileNet: «person_detect 34,8» | Coinciden con la base de F2 (`f2/resumen.csv`: 54,31; 52,93 y 34,77 ms). La §6.4 del PR #68, con otro binario, da 54,31; 52,94 y 34,86 | Citar la base de F2 como fuente. person_detect redondea a 34,8 desde 34,77, no desde 34,86 |
| Falta ProxylessNAS; MCUNet in2-in4 y vww2 sin cifras | PR #78 | Añadidas en §2.1 |
| Registro: «MicroNets: faltan vww3 y vww4», «MCUNet: falta el resto de variantes», «F2 restante: PR #73 en revisión» | PR #78 y #73, integrados | Desactualizado |
| «EtinyNet (2022)» | El paper #12 del corpus es de 2023 (`verificacion.csv`). La fecha de 2022 del EtinyNet original no está verificada en el repositorio | Precisar la fuente del año |
| fase1-3chan.md: «wv-cezar no cabe en la arena de 245 760 B» | Esa es la arena del firmware del PR #68. Con el del PR #78 el límite es 254 448 B (PLAN.md lo dice bien) | Aclarar el firmware |

## Reproducción

```bash
python -I scripts/vision/matriz_comparativa_fase1.py
```

Entradas: los CSV de `results/` citados en el *docstring* del script y `results/fases/fase1/fase1-matriz-comparativa/metadatos.csv`. Salidas: `matriz.csv`, `rutas-por-modelo.csv`, `pareto.csv` y `puntuacion.csv` en el mismo directorio. Las definiciones de las familias son del repositorio de Wake Vision en `bab1ce4` (fuera de git, en `upstream/Wake_Vision`). Las rutas citadas están en la columna `fuente` de `metadatos.csv`.
