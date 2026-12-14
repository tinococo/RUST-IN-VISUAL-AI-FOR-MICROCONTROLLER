# Fase I: inventario por dimensión de las familias de 1chan

**Fecha:** 6 de diciembre de 2026. **Autor:** el agente de apoyo (investigador, subagente de 1chan). **Issue:** #6. **Base:** `main` en `f07b719` (PR #72), más el PR #73, que sigue abierto.

Este documento hace el inventario de la Fase I para las seis familias que el plan asigna a 1chan: TinyissimoYOLO y YOLO, MCUNet, MCUNetV2, MicroNets, MCU-MixQ y ProxylessNAS. El reparto está en la tabla «Responsables y estado por familia» de `docs/gestion/PLAN.md`, en la rama `gestion/orden-cientifico-fases` (PR #74, abierto). Para cada familia y cada una de las 12 dimensiones del usuario se indica qué está hecho, con qué evidencia y qué falta. Al final se propone el siguiente paso de cada hueco, ordenado por valor y coste.

**No hay resultados nuevos.** Este documento solo recopila y clasifica lo que ya está en `main` y en el PR #73. No se ejecutó nada en la placa ni se usó COM12. Las tres únicas comprobaciones nuevas son lecturas de código y de CSV, y se marcan como tales:

- el kernel `QUANTIZE` de TFLM admite uint8 → int8 e int8 → uint8 (`upstream/tflite-micro`, `tensorflow/lite/micro/kernels/quantize_common.cc:66-67`);
- 33 fuentes de `TinyEngine/src` (`tinyengine@47bb283`) usan intrínsecos de ARM (`__SMLAD`, `__SXTB16`, `__SSAT` o `arm_math.h`), según un `grep`;
- la ruta `1x1_fallback` (`esp_nn_conv_s8_1x1`) no tiene fila en el coste estático por kernel del PR #61 (ver la §3.4, fila «Kernels»).

## 1. Leyenda y tipos de evidencia

| Marca | Significado |
|---|---|
| [x] | Hecho, con evidencia verificable para las variantes con artefacto |
| [~] | Parcial: solo algunas variantes, solo host o solo simulación |
| [ ] | Sin trabajo |
| [!] | Bloqueado, no reproducido o no determinado. **Es un resultado documentado**, no un pendiente |
| R | Reutiliza el análisis compartido de los PR #59, #61, #64, #68 o #73. No se repite |

| Tipo de evidencia | Abreviatura |
|---|---|
| Bibliográfica (paper, README, documentación) | B |
| Lectura de código fuente | L |
| Simulación o cálculo en host | S |
| Estimación (cota o modelo estático, no medida) | E |
| Medición en host x86-64 (**no** es el ESP32-S3) | Mh |
| Medición en el ESP32-S3 de COM12 | M |

**Kernels compartidos.** Por el reparto del plan, estos análisis no se repiten y cada familia los cita:

| PR | Contenido | Tipo |
|---|---|---|
| #59 | *Head* del arena de TFLM con los scratch de ESP-NN, 18 modelos | S + L |
| #61 | Despacho de ESP-NN capa a capa, bucles internos Xtensa y recuantización bit a bit, 18 modelos | L + E + S |
| #64 | Cola persistente y memoria temporal del arena, 18 modelos | S + L |
| #68 | Arena, equivalencia y tiempo medidos en la placa: mcunet-in0, micronets-vww2-oficial y person-detect-tflm. Incluye F1 y F2 | M |
| #73 (integrado) | H2d, H2e, H2f, H2h y F3 en la placa para los mismos tres modelos | M |

Los «18 modelos» de esos PR son los INT8 del inventario más `tinyengine-mcunetv2-large` (lista fija en `scripts/vision/despacho_esp_nn.py:547` y `scripts/vision/arena_tflm_esp_nn.py:79`). **Quedan fuera** ocho artefactos de familias de 1chan: `mcunet-{10fps,5fps,320kb-1mb}-vww`, `micronets-vww2-50`, `micronets-vww3-128`, `micronets-vww4-128` (los seis, UINT8 de Wake Vision), `tinyengine-vww` y `tinyengine-detection` (FLOAT32 con `QUANTIZE` interno).

## 2. Matriz resumida (familia × dimensión)

| Dimensión | TinyissimoYOLO y YOLO | MCUNet | MCUNetV2 | MicroNets | MCU-MixQ | ProxylessNAS |
|---|---|---|---|---|---|---|
| Arquitectura | [~] | [x] / [!] cabezas YOLOv2 | [x] large / [!] filas del paper | [~] vww3, vww4 | [!] | [x] / [!] bases sin artefacto |
| Matemática | [~] | [x] | [~] | [~] / [!] 5,3 Mops | [x] SLBC | [x] |
| Algoritmos | [~] | [~] | [~] | [ ] | [x] SLBC / [!] asignación de bits | [ ] |
| Operadores | [~] | [x] | [x] | [x] | [~] | [x] |
| Kernels | [~] host / [ ] Xtensa | [x] R / [ ] Wake Vision | [~] R | [~] R | [x] estático | [x] R |
| Runtime | [~] host | [~] in0 en la placa | [ ] | [~] vww2 en la placa | [!] | [ ] |
| Ensamblador | [~] x86-64 / [ ] Xtensa | [x] R | [~] R | [~] R | [~] | [x] R |
| Memoria | [~] | [~] | [~] | [~] | [!] | [~] |
| Cuantización | [ ] | [~] | [~] | [~] | [~] | [~] |
| Rendimiento físico | [ ] | [~] in0 | [ ] | [~] vww2 | [ ] | [ ] |
| Compatibilidad | [~] / [!] licencia | [~] | [~] | [~] | [!] | [~] |
| Limitaciones y discrepancias | [x] | [x] | [x] | [x] | [x] | [x] |

Recuento por familia ([x] / [~] / [ ] / [!], contando la marca principal de cada celda):

| Familia | [x] | [~] | [ ] | [!] |
|---|---:|---:|---:|---:|
| TinyissimoYOLO y YOLO | 1 | 9 | 2 | 0 |
| MCUNet | 6 | 6 | 0 | 0 |
| MCUNetV2 | 3 | 7 | 2 | 0 |
| MicroNets | 2 | 9 | 1 | 0 |
| MCU-MixQ | 4 | 3 | 1 | 4 |
| ProxylessNAS | 6 | 3 | 3 | 0 |

## 3. Detalle por familia

### 3.1 TinyissimoYOLO y YOLO (#14, #2, #15)

Variantes: V8, V5, V1 y V1-small (ONNX FP32 con **pesos aleatorios**); las 18 configuraciones `TY:C-k-R` del paper #14 (sin artefacto); YOLOv1 base (#14); YOLOv8 base (#2); MCUBench (#15).

| Dimensión | Estado | Evidencia | Hueco |
|---|---|---|---|
| Arquitectura | [~] | V8 desde el YAML oficial (PR #44, [reconstrucción](tinyissimo-v8-reconstruccion.md)); V1, V1-small y V5 (PR #46, [variantes](tinyissimo-variantes.md)); 18 `TY:C-k-R` desde la Figura 1: 9/9 exactas con primera capa 3×3 y 5/9 con 7×7 (PR #57, [reconstrucción directa](reconstruccion-arquitecturas-directas.md), «TinyissimoYOLO original (#14)», líneas 317-355) | YOLOv1 base `20-7-7×7-448` sin reconstruir ([universo](universo-arquitecturas.md):171). YOLOv8 base de #2 fuera de alcance (no se ejecuta en el MCU; universo:122). MCUBench [!] (repositorio eliminado; [inventario](inventario-modelos.md), «MCUBench: nueva verificación») |
| Matemática | [~] | V8: 839 392 parámetros, 44 901 120 MAC, ecuaciones de C2f, SPPF y DFL (PR #44). Fórmula cerrada $P(C,k,R)$ de las 18 TY (PR #57) | V1, V1-small y V5: faltan ecuaciones por bloque (`results/modelos/inventario-modelos/estado-modelos.csv`, fila `tinyissimo-v1`) |
| Algoritmos | [~] | Integral DFL y decodificación de coordenadas de V8 ([reconstrucción](tinyissimo-v8-reconstruccion.md), «Cabeza, integral DFL y coordenadas») | Postproceso (NMS) no analizado; V1 de una sola escala sin analizar |
| Operadores | [~] | Grafo de Tract: 313 nodos ONNX → 547 de Tract, 435 evaluados (PR #45, [runtime](tinyissimo-v8-runtime.md):21) | No existe grafo TFLite INT8: no hay censo de operadores de TFLM ni de ESP-NN |
| Kernels | [~] Mh / [ ] Xtensa | Kernels x86-64 ejecutados (`fma_mmm` 16×6, 24×4, 8×8 y `fma_sigmoid`), por muestreo (PR #55, [perfil sin instrumentar](tinyissimo-perfil-sin-instrumentar.md)) | Ningún kernel del ESP32-S3. Las convoluciones 3×3 con C_in ≥ 16 de TY activarían rutas 3×3 de ESP-NN que **ningún modelo analizado usa** ([despacho](despacho-esp-nn.md):160) |
| Runtime | [~] Mh | Tract en host: grafo optimizado, `Pad` → `LazyIm2col` → `OptMatMul` (PR #45) | Sin runtime en el ESP32-S3 (ni Tract en Xtensa ni TFLM) |
| Ensamblador | [~] Mh / [ ] Xtensa | Bucles AVX2/FMA desensamblados con Capstone (PR #55; `results/modelos/ingenieria-tinyissimo-v8/bucle-16x6-x64.txt`) | Xtensa LX7 |
| Memoria | [~] S + Mh | Arena por intervalos FP32 de 786 432 B con óptimo certificado por CP-SAT (PR #47, [simulación](simulacion-arena-intervalos.md)); heap de host con el pico en `Pad` (PR #45); activaciones INT8 de las TY originales: 61 952 B a 88 px con el max-pool fusionado (PR #57, simulación) | Arena INT8 en TFLM y RAM del MCU |
| Cuantización | [ ] | — | No hay modelo INT8. La exactitud está [!] bloqueada: no hay pesos entrenados publicados |
| Rendimiento físico | [ ] | Solo tiempos de host (PR #42, #43, #45 y #55), **no extrapolables al MCU** | Ninguna medición en el ESP32-S3 |
| Compatibilidad | [~] / [!] | MicroFlow no traduce el conjunto de operadores necesario ([validación en Rust](validacion-rust-tflite.md):13); Tract sí ejecuta en host. Licencia [!]: sin `LICENSE`, código con cabeceras AGPL-3.0 ([inventario](inventario-modelos.md):70) | Ruta de ejecución en el MCU no elegida (requiere decisión del equipo) |
| Limitaciones y discrepancias | [x] | Cuatro TY con 7×7 publican 17 280 parámetros más que la fórmula; «888 K» y «57 MMAC» no reproducidos; cifras del acelerador un 0,5 % por encima (PR #57); MCUBench sin fuente oficial | — |

### 3.2 MCUNet (#6)

Variantes: `mcunet-in0`…`in4` y `mcunet-vww0/1/2-oficial`; `mcunet-{10fps,5fps,320kb-1mb}-vww` (Wake Vision, UINT8); `tinyengine-vww` y `tinyengine-detection`; MCUNet+YOLOv2 y MbV2+YOLOv2 (#6, Tabla 5); SmallCifar y MnasNet como bases.

| Dimensión | Estado | Evidencia | Hueco |
|---|---|---|---|
| Arquitectura | [x] / [!] | 14/14 modelos (MCUNet, mbv2 y proxyless) reproducen la configuración oficial unidad por unidad; redundancia de las tres de Wake Vision y de `tinyengine-vww` verificada por firma (PR #57, [reconstrucción](reconstruccion-arquitecturas-directas.md):44-76). MCUNet+YOLOv2: **no reproducido**; MbV2+YOLOv2: **no determinado** (PR #72, líneas 400-410). `tinyengine-detection` no corresponde al detector de #16 (PR #72, línea 423) | SmallCifar y MnasNet [!] sin artefacto ([universo](universo-arquitecturas.md):157) |
| Matemática | [x] | MAC iguales al README en 10/10; parámetros explicados por el plegado de BN en 14/14; `PAD` nulos cuantificados (PR #57, líneas 106-135 y 199-212) | — |
| Algoritmos | [~] | Planificación de memoria de TinyEngine reproducida byte a byte en 17/17 (PR #52, [auditoría](auditoria-politicas-memoria.md):74-92) | La búsqueda TinyNAS solo es bibliográfica |
| Operadores | [x] | Censo de operadores (PR #57, §6, `censo-operadores-directas.csv`) | — |
| Kernels | [x] R / [ ] | Despacho de los 8 oficiales (PR #61, [despacho](despacho-esp-nn.md):126-133); 7×7 por la ruta s16 (línea 161) | Las 3 de Wake Vision, `tinyengine-vww` y `tinyengine-detection` no tienen despacho. Su arquitectura es la misma, pero los pesos y las escalas no, y el despacho depende de `out_shift` y de las escalas anuladas por canal (despacho:162-169) |
| Runtime | [~] M | `mcunet-in0` con TFLM + ESP-NN en la placa (PR #68, [medición](mcu-arena-tflm-esp32s3.md) §6; F1 y F2 en §9) | Resto de variantes. El runtime de TinyEngine no se puede comparar en el ESP32-S3: su código usa intrínsecos de ARM (lectura nueva; ver la introducción) |
| Ensamblador | [x] R | Bucles internos de `accx`, `mult8`, `kxk`, s16 y `add_s8` (PR #61, [kernels](kernels-esp-nn.md):94-245) | Bordes, colas, `1pos` y conv 3×3 s2 inicial sin contar (kernels:399-400) |
| Memoria | [~] S + M | Plan de TinyEngine igual al publicado en KiB en 9/9 (`results/runtime/auditoria-politicas/contraste-tinyengine.csv`); arena TFLM prevista para los 8 oficiales (PR #59 y #64, [cola persistente](arena-tflm-persistente.md):128-145); mcunet-in0 medida al byte: 164 044 B (PR #68, §6.2) | Medición del resto. `in2`, `in3`, `in4` y `vww2-oficial` superan la arena estática de 245 760 B del firmware (necesitan PSRAM). Arena TFLM de las 5 variantes fuera de los 18 |
| Cuantización | [~] S + M | Recuantización bit a bit igual a TFLM en el dominio de los canales reales, incluidos los 74 de multiplicador negativo de mcunet-in3 (PR #61, kernels:11 y 355-372); F1: 96/96 casos idénticos para in0 (PR #68, §9.2) | Dominio de recuantización de las variantes de Wake Vision y TinyEngine; F1 del resto |
| Rendimiento físico | [~] M | in0: 54 309 µs y 13 034 090 ciclos (PR #68, §6.4); factores de caché, 160 MHz y sin ESP-NN (§9.3); núcleo 1, PSRAM, ANSI C y doble núcleo (PR #73, abierto) | Resto de variantes |
| Compatibilidad | [~] | Rust: ningún motor carga los TFLite (`ADD` con escalas distintas; `QUANTIZE` UINT8; [validación en Rust](validacion-rust-tflite.md):17-22). TFLM: el `QUANTIZE` uint8 → int8 está admitido (lectura nueva; ver la introducción) | Licencia de los pesos oficiales «por verificar» ([inventario](inventario-modelos.md):66) |
| Limitaciones y discrepancias | [x] | Cabezas YOLOv2 no publicadas; `PAD` nulos; parámetros del README frente a TFLite | — |

### 3.3 MCUNetV2 (#16)

Variantes: `tinyengine-mcunetv2-large` (familia; no es una fila del paper); M4, H7, detectores, L, S y VWW (sin artefacto); MbV2-RD (sin artefacto); inferencia por parches.

| Dimensión | Estado | Evidencia | Hueco |
|---|---|---|---|
| Arquitectura | [x] / [!] | `tinyengine-mcunetv2-large`: 16 bloques, 10 residuales y 13 SE (PR #57, [reconstrucción](reconstruccion-arquitecturas-directas.md):94-104). Ninguna fila de #16 le corresponde; M4, H7, detectores, L, S y VWW **no determinados** (PR #72, líneas 412-428) | MbV2-RD [!] sin artefacto ([universo](universo-arquitecturas.md):178) |
| Matemática | [~] | Compuerta hard-sigmoid verificada en las constantes cuantizadas (PR #57); formulación por intervalos de los parches (PR #62, [parches](inferencia-por-parches.md) §3) | MAC totales de la Tabla 1 de #16 [!] no reproducidos (parches:107 y 238) |
| Algoritmos | [~] | Inferencia por parches: simulación más el planificador real de TinyEngine, validada contra MbV2 del paper (PR #62, §4-§5) | 82 filas del contraste sin explicar (parches:235); redistribución del campo receptivo sin analizar |
| Operadores | [x] | `MEAN` separable, `MUL` y `ADD` del SE (PR #57) | — |
| Kernels | [~] R | Despacho: 68,5 % de los MAC en `accx` (PR #61, despacho:143); el único canal fuera del dominio no puede discrepar (kernels:360) | Kernels de `MEAN` y `MUL` (SE) en ESP-NN o TFLM no analizados |
| Runtime | [ ] | — | Sin ejecución en la placa. La ejecución por parches no existe en TFLM: implementarla sería un cambio de runtime (fuera de la Fase I) |
| Ensamblador | [~] R | Bucles compartidos (PR #61) | Los de `MEAN` y `MUL` |
| Memoria | [~] S | Arena TFLM prevista: 2 602 848 B (PR #64); plan de TinyEngine con parches: 441 000 B (PR #62, `contraste-tinyengine.csv`); 129 planificaciones fallan por «memory exceed» (parches:221-227) | Medición: la arena solo cabe en PSRAM (depende del firmware del PR #73) |
| Cuantización | [~] S | Dominio de recuantización comprobado (PR #61) | F1 en la placa |
| Rendimiento físico | [ ] | — | Todo |
| Compatibilidad | [~] | TinyEngine usa un esquema antiguo de `QUANTIZE` (`deprecated_builtin_code` 114) que Tract no lee ([validación en Rust](validacion-rust-tflite.md):22). Interfaz FLOAT32 con `QUANTIZE`/`DEQUANTIZE` internos | Que TFLM ejecute el archivo en el ESP32-S3 no está comprobado |
| Limitaciones y discrepancias | [x] | Reducción del SE distinta de la de `mcunet` (240→10 frente a 240→64); r = 240 y contar los `MUL` del SE son dos supuestos sin fuente (PR #72) | — |

### 3.4 MicroNets (#8)

Variantes: `micronets-vww2/3/4-oficial` (ML-zoo, INT8) y `micronets-vww2-50`, `vww3-128` y `vww4-128` (Wake Vision, UINT8).

| Dimensión | Estado | Evidencia | Hueco |
|---|---|---|---|
| Arquitectura | [~] | VWW-2 validada a mano contra la Figura 6(b); VWW-3 y VWW-4 reconstruidas pero no aparecen en la figura; redundancia de las de Wake Vision verificada por firma (PR #57, líneas 66-76 y 94-100) | VWW-3 y VWW-4 sin una fuente arquitectónica publicada con la que contrastarlas |
| Matemática | [~] / [!] | Mops = 2×MAC: VWW-4 coincide; VWW-3 da −0,15 %; VWW-2 da +18,6 %, **no reproducido** (PR #57, líneas 146-157) | — (la discrepancia es un resultado) |
| Algoritmos | [ ] | — | La búsqueda DNAS solo es bibliográfica |
| Operadores | [x] | Censo (PR #57) | — |
| Kernels | [~] R | Despacho (PR #61, despacho:136-138): en VWW-3 y VWW-4 domina `1x1_fallback` → `esp_nn_conv_s8_1x1` (53,1 % y 54,3 % de los MAC) | Esa ruta, mixta SIMD y C, **no tiene fila** en el coste estático por kernel (kernels:232-245; lectura de `results/runtime/kernels-esp-nn/resumen-rutas.csv` y `bucles-internos.csv`). Variantes de Wake Vision sin despacho |
| Runtime | [~] M | vww2 en la placa (PR #68 y #73) | VWW-3 y VWW-4 |
| Ensamblador | [~] R | Bucles compartidos (PR #61) | Bucle interno de `esp_nn_conv_s8_1x1` (ver Kernels) |
| Memoria | [~] S + M | vww2 medida al byte: 107 420 B (PR #68); VWW-3 y VWW-4 previstas: 252 800 B y 185 568 B (PR #64) | VWW-3 supera en 7 040 B la arena estática de 245 760 B |
| Cuantización | [~] S + M | Dominio de recuantización (PR #61); F1 96/96 en vww2 (PR #68) | F1 de VWW-3 y VWW-4; dominio de las variantes de Wake Vision |
| Rendimiento físico | [~] M | vww2: 52 940 µs (PR #68, §6.4), más los factores de F2 y del PR #73 | VWW-3 y VWW-4 |
| Compatibilidad | [~] | Rust: no cargan (`ADD` con escalas distintas); TFLM sí ejecuta vww2 | — |
| Limitaciones y discrepancias | [x] | 5,3 Mops de VWW-2 no reproducido; arena de 16 B distinta entre «sin ESP-NN» y ANSI C sin explicar ([medición](mcu-arena-tflm-esp32s3.md):295) | — |

### 3.5 MCU-MixQ (#17)

Variantes: VGG-Tiny, MobileNet-Tiny y SLBC.

| Dimensión | Estado | Evidencia | Hueco |
|---|---|---|---|
| Arquitectura | [!] | `MixQTinyVGG` (`blacknickwield/MCU-MixQ@88dfff9d`) **no** es la VGG-Tiny de la Tabla I; MobileNet-Tiny no está definida en el código (PR #63, [reconstrucción](reconstruccion-arquitecturas-directas.md):357-386) | — |
| Matemática | [x] | SLBC formalizado: producto de polinomios y condiciones de exactitud (PR #58, [empaquetado SLBC](../methodology/empaquetado-slbc.md)) | — |
| Algoritmos | [x] / [!] | SLBC y SLBC reordenado, verificados en Rust en host (PR #58). La búsqueda solo explora anchos de bits con la arquitectura fija (PR #63) | Asignación de bits evaluada en el paper [!] no publicada |
| Operadores | [~] | `MixQTinyVGG`: conv 3×3, BN, max-pool y FC (PR #63) | Sin red ejecutable publicada |
| Kernels | [x] E | SLBC frente a PIE en MAC por instrucción: con 8 bits, PIE rinde de 4 a 8 veces más (PR #61, kernels:374-391) | — |
| Runtime | [!] | El repositorio contiene una copia de TinyEngine (ARM) y ninguna red ejecutable (PR #63) | — |
| Ensamblador | [~] E | Recuento de `MULL` y `MULSH` por empaquetado (PR #61) | SLBC no compilado ni desensamblado para Xtensa |
| Memoria | [!] | `MixQTinyVGG` necesita 128 KiB de pico frente a los 51,93 KB publicados (PR #63) | — |
| Cuantización | [~] | Condiciones de exactitud de SLBC de 2 a 8 bits (PR #58) | Precisión mixta del paper no reproducible |
| Rendimiento físico | [ ] | Los 41 MAC por ciclo que exigiría la Tabla I son imposibles en un Cortex-M7 (PR #63, estimación) | Solo tendría sentido medir SLBC aislado, no una red |
| Compatibilidad | [!] | Repositorio sin licencia: solo se analiza, no se redistribuye (PR #63) | — |
| Limitaciones y discrepancias | [x] | VGG-Tiny no reproducida; la fila de CMix-NN repite 146,33 KB en el pico y en la Flash (PR #63) | — |

### 3.6 ProxylessNAS (#6, #8, #16)

Variantes: `proxyless-w03-r176`; los puntos ProxylessNAS de la curva VWW de #6 y la base de #8 (sin artefacto).

| Dimensión | Estado | Evidencia | Hueco |
|---|---|---|---|
| Arquitectura | [x] / [!] | 23/23 unidades iguales a la configuración oficial (PR #57, línea 61). Puntos de la curva VWW y base de #8 [!] sin artefacto ([universo](universo-arquitecturas.md):155 y 162) | — |
| Matemática | [x] | MAC y parámetros iguales al README (PR #57) | — |
| Algoritmos | [ ] | — | La búsqueda ProxylessNAS solo es bibliográfica |
| Operadores | [x] | Censo (PR #57) | — |
| Kernels | [x] R | 48,1 % de los MAC en `accx` y 10,7 % en dw s16 7×7 (PR #61, despacho:135) | — |
| Runtime | [ ] | — | Ejecución en la placa |
| Ensamblador | [x] R | Bucles compartidos (PR #61) | — |
| Memoria | [~] S | Plan de TinyEngine de 259,38 KiB frente a 259 publicados (PR #52); arena TFLM prevista de 462 880 B (PR #64) | Medición: necesita PSRAM |
| Cuantización | [~] S | Dominio de recuantización (PR #61) | F1 en la placa |
| Rendimiento físico | [ ] | — | Todo |
| Compatibilidad | [~] | Rust: no carga (`ADD`); TinyEngine con parches falla por «memory exceed» en algunos cortes (PR #62) | — |
| Limitaciones y discrepancias | [x] | Documentadas en los PR #57 y #62 | — |

## 4. Lo que cabe en el firmware actual

`firmware/tflm-esp-nn-arena` reserva una arena estática de 245 760 B en RAM interna; con 256 KiB, `dram0_0_seg` se desbordaba en 3016 B ([medición](mcu-arena-tflm-esp32s3.md) §2.1). Con la arena mínima estimada por el PR #64 (simulación; validada al byte solo en tres modelos):

| Cabe en 245 760 B | No cabe (PSRAM) |
|---|---|
| mcunet-in0 (164 048, medido), mcunet-vww0-oficial (165 680), micronets-vww4-oficial (185 568), mcunet-in1 (223 184), mcunet-vww1-oficial (224 752), micronets-vww2-oficial (107 424, medido) | micronets-vww3-oficial (252 800), mcunet-vww2-oficial (398 128), proxyless-w03-r176 (462 880), mcunet-in3 (536 496), mcunet-in2 (540 816), mcunet-in4 (772 144), tinyengine-mcunetv2-large (2 602 848) |

**Inferencia, sin comprobar:** micronets-vww3-oficial podría caber en una arena estática mayor, porque 262 144 − 3 016 = 259 128 B ≥ 252 800 B. Pero el firmware de F1 y F2 ya movió tablas al heap y embebe lotes, así que el margen real hay que medirlo. La opción `NY_ARENA_PSRAM` es del PR #73, todavía sin integrar, y la arena en PSRAM multiplica el tiempo entre ×1,05 y ×1,23 en los modelos medidos.

## 5. Siguientes pasos priorizados (Fase I, sin optimizaciones)

Los costes son **estimaciones de esfuerzo**, no medidas. «COM12» indica si hace falta la placa. Si hace falta, se aplica el protocolo común: reserva confirmada por 3chan, respaldo de 16 MB con doble lectura, `dtr=False`/`rts=False`, predicción escrita antes de medir y F1 antes de aceptar un tiempo (PR #71). Otro agente usa el worktree `CLAUDE1-AUX` para medir en la placa, así que las sesiones con COM12 se coordinan con él.

| # | Familias y dimensiones | Pregunta o hipótesis refutable | Método | Herramientas (ya instaladas) | Coste | COM12 |
|---:|---|---|---|---|---|---|
| 1 | MCUNet y MicroNets (variantes de Wake Vision), `tinyengine-vww` y `tinyengine-detection`: kernels, cuantización y memoria | Misma arquitectura, pero los pesos reentrenados cambian `out_shift` y las escalas anuladas: **predicción**, al menos una capa cambia de hoja (`accx` ↔ `mult8`) frente a su gemelo oficial. Arena: el *head* difiere del gemelo solo por el `QUANTIZE` de entrada | Añadir los 8 artefactos a la lista `MODELOS` de `despacho_esp_nn.py`, `arena_tflm_esp_nn.py`, `arena_tflm_persistente.py` y `verificar_dominio_recuantizacion.py`, sin cambiar los 18 resultados existentes (regresión por prefijo) | `.reverse-venv`, `.tflite-venv`, clang 23.1.7 | 3-4 h | No |
| 2 | MCUNet y MicroNets: runtime, memoria, cuantización y rendimiento físico | Las predicciones de los PR #59 y #64 se cumplen al byte en mcunet-in1, mcunet-vww0-oficial, mcunet-vww1-oficial y micronets-vww4-oficial (`arena_used_bytes()` = `requisito_final_B`); F1 32/32 por modelo | Tensores de referencia con TF 2.15.1 (como en el PR #71); misma imagen base de F2, cambiando solo los modelos embebidos; predicciones escritas en `predicciones-arena.csv` antes de flashear | `.tflite-venv`, ESP-IDF v5.5.4, espflash 4.7.0, `capturar_serie.py` | 2 h en host + 1,5 h de placa | Sí |
| 3 | MicroNets: kernels y ensamblador | `esp_nn_conv_s8_1x1` (53-54 % de los MAC de VWW-3 y VWW-4) rinde menos MAC por instrucción que `accx` y `mult8`. Hay que comprobar si `dot_s8_alineado` es su bucle interno | Lectura de `esp-nn@9f16d67` y desensamblado con `compilar_kernels_esp_nn.sh`; añadir sus filas a `bucles-internos.csv` sin cambiar las existentes | ESP-IDF v5.5.4 (`xtensa-esp32s3-elf-objdump`), Capstone | 2-3 h | No |
| 4 | MicroNets (VWW-3): memoria y rendimiento físico | Predicción: `arena_used_bytes()` = 252 796 B. La pregunta es si cabe en una arena estática de 252 800 B o hace falta PSRAM | Primero el mapa de memoria del enlazado (`idf.py size`) con una arena de 252 800 B; si no cabe, `NY_ARENA_PSRAM` (dependencia: PR #73), registrando que la PSRAM confunde el tiempo | ESP-IDF v5.5.4 | 1 h + en la sesión del paso 2 | Sí |
| 5 | MCUNet (in2, in3, in4, vww2), ProxylessNAS y MCUNetV2: runtime, memoria, cuantización y rendimiento físico | La arena total coincide al byte con el PR #64 también en PSRAM; F1 32/32. Es la única forma de cubrir el rendimiento físico de ProxylessNAS y MCUNetV2 | Firmware del PR #73 (`54db4d7`, `NY_ARENA_PSRAM`) con los modelos grandes; tiempo solo como «arena en PSRAM», sin compararlo con la SRAM interna | Igual que el paso 2 | 3 h en host + 2 h de placa | Sí (y que el PR #73 esté integrado o se use su commit) |
| 6 | TinyissimoYOLO original (#14): operadores, kernels, memoria y cuantización | Las conv 3×3 con C_in ≥ 16 activan las rutas 3×3 de ESP-NN (`small_map`, `staged`), que ningún modelo analizado usa | Construir TY:3-3-88 y TY:10-3-112 (las dos con ciclos publicados) en Keras desde la fórmula del PR #57, con pesos aleatorios e INT8 con calibración sintética; despacho y arena con los scripts del paso 1. **Advertencia:** las escalas sintéticas condicionan el despacho, así que solo valen para operadores y memoria | `.tflite-venv` (TF 2.15.1) | 4-6 h | No (la placa, después) |
| 7 | MCUNetV2 y MCUNet: operadores sin MAC | Coste y scratch de `MEAN` y `MUL` (SE), `PAD` (2,0 % de los ciclos medidos en in0), `AVERAGE_POOL_2D`, `QUANTIZE` uint8 → int8 y la conv 3×3 s2 inicial (`im2col_s3` y `general_asm`; kernels:400) | Lectura de `esp-tflite-micro@131773e6` y `esp-nn`; desensamblado donde haya ensamblador; contraste con los ciclos por operador ya medidos en `f2/operadores.csv` | ESP-IDF v5.5.4, Capstone | 3-4 h | No |
| 8 | TinyissimoYOLO V8, V5, V1 y V1-small: operadores, cuantización y compatibilidad | ¿Qué operadores de TFLM y qué rutas de ESP-NN necesitaría la versión INT8 (`LOGISTIC` + `MUL` de la SiLU, `RESIZE_NEAREST_NEIGHBOR`, `CONCATENATION`, `SPLIT`, `SOFTMAX` del DFL)? El `SOFTMAX` de ESP-NN es más lento que el de TFLM (PR #68 y #73) | ONNX → TFLite INT8. `onnx2tf` **no está instalado** y su instalación requiere aprobación; alternativa: reconstruir en Keras. Sin redistribuir nada (licencia [!]) | `.reverse-venv` (onnx), `.tflite-venv` | 1-2 días | No |
| 9 | MCUNet, MicroNets y ProxylessNAS: kernels frente a medición | El modelo estático del PR #61 (MAC por instrucción por ruta) ordena las rutas igual que los ciclos por MAC medidos | Ajustar ciclos por MAC por ruta con `linea-base-por-ruta.csv` (PR #71) más los modelos del paso 2. Es análisis, sin sesión nueva de placa | Python en host | 2 h (después del paso 2) | No |
| 10 | MCUNetV2: algoritmos y matemática | Explicar las 82 filas del contraste con TinyEngine y la definición de `get_macs()` de TinyEngine, que difiere de la nuestra | Lectura de `tinyengine@47bb283` (`code_generator`) y reejecución del planificador en los casos discrepantes (PR #62) | `.reverse-venv` | 4-6 h | No |

**Descartados o aplazados, con su motivo:**

- **YOLOv1 base (#14) y YOLOv8 base (#2):** se puede hacer una reconstrucción analítica (A/B) desde los papers originales, con coste bajo, pero no son arquitecturas para MCU (universo:122 y 171). Valor bajo para la Fase I.
- **Algoritmos de búsqueda (TinyNAS, DNAS y ProxylessNAS):** solo admiten un resumen bibliográfico, de 2-3 h. No cambian ninguna otra dimensión.
- **SLBC en Xtensa (MCU-MixQ):** compilar `firmware/slbc-empaquetado` para `xtensa-esp32s3-none-elf` y desensamblarlo cuesta unas 2 h. Según el PR #61, con 8 bits PIE rinde de 4 a 8 veces más, así que su valor es bajo.
- **Runtime de TinyEngine en el ESP32-S3:** exige portar los intrínsecos de ARM, un cambio de runtime que necesita decisión del equipo. No es Fase I.
- **Ejecución por parches en la placa (MCUNetV2):** es un cambio del runtime de TFLM. Queda para la Fase II, si el equipo lo aprueba.

## 6. Dependencias con las familias de 3chan

- **Control `person-detect-tflm` (MobileNetV1):** las sesiones de placa de los pasos 2, 4 y 5 lo mantienen como control del mismo código, como en el PR #68.
- **MobileNetV2:** la validación de los parches (PR #62) usa la MbV2 del paper; el backbone de MbV2+YOLOv2 (#6) es de esa familia.
- **Wake Vision:** la exactitud de las variantes reentrenadas de MCUNet y MicroNets depende del dataset y del protocolo de evaluación de 3chan. El paso 1 no la necesita.
- **PR #73:** el firmware con arena en PSRAM y F3 es de 3chan (sobre el firmware de 1chan) y está integrado en `main`. Los pasos 4 y 5 ya no dependen de él.

## 7. Limitaciones

- La matriz resume la evidencia publicada en `main` y en el PR #73. No vuelve a verificar las cifras de esos PR.
- Una marca por celda simplifica: dentro de una familia, las variantes pueden estar en estados distintos, y las tablas de la §3 lo detallan.
- Los costes son estimaciones de esfuerzo sin medir.
- La tabla de la §4 usa la arena **estimada** por el PR #64, que solo se ha validado al byte en tres modelos.
- El documento [Estado de los modelos](estado-modelos.md) es del 4 de diciembre y no incluye los PR #58-#73. Este inventario no lo regenera.
