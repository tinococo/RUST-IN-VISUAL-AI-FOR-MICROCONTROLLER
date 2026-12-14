# NEUROYAMS: actividades pendientes

Actualizado: 2026-12-12 (agente de apoyo, 1chan). Estado vigente: Fase I cerrada (PR #83); Fases II y III completadas para tres clasificadores (PR #88); ampliación de detectores en selección (PR #90). Esta lista conserva el historial del 2026-12-06 y anteriores. Leyenda: [ ] pendiente, [~] en curso, parcial o sin confirmar, [x] hecho, [!] bloqueado. El agente responsable se indica entre paréntesis cuando ya existe trabajo previo.

## Orden científico obligatorio (orden del usuario del 2026-12-06)

Este orden manda sobre el resto del plan. Ninguna fase empieza antes de que termine la anterior y el equipo la apruebe.

1. **Fase I: ingeniería inversa completa (1chan).** Termina el análisis de todas las arquitecturas relevantes de los 20 papers seleccionados:
    - reconstrucción arquitectónica, matemática, algorítmica, computacional, de memoria y experimental;
    - modelos originales, operadores, kernels, runtimes, ensamblador y comportamiento físico en el ESP32-S3.

    Los análisis de las operaciones compartidas entre arquitecturas se reutilizan para no duplicarlos. El registro de abajo indica qué investigaciones están completas, parciales, pendientes o bloqueadas. **En esta fase no se modifica ni se optimiza ninguna arquitectura.**
2. **Fase II: implementación y optimización en Rust (1chan),** solo tras concluir la Fase I y con la aprobación del equipo.
    - Primero la implementación equivalente en Rust de los modelos candidatos.
    - Después, las optimizaciones fundamentadas en los resultados matemáticos y computacionales de la Fase I.
    - Las implementaciones originales se conservan como referencia.
    - Se distinguen siempre tres implementaciones: **original en C/C++**, **equivalente en Rust** y **optimizada en Rust**.
    - No se presupone la superioridad de Rust.
3. **Fase III: validación en NEUROYAMS LAB (3chan),** el entorno oficial de validación. Valida:
    - la funcionalidad, la compatibilidad y el procesamiento de imágenes;
    - la equivalencia numérica y la exactitud;
    - la latencia, los ciclos del procesador, la memoria y el rendimiento;
    - el consumo energético, cuando haya instrumentación adecuada.

    La aplicación debe comparar las versiones originales y las optimizadas en las mismas condiciones experimentales. 3chan sigue desarrollando la infraestructura para incorporar progresivamente las arquitecturas y los motores.

    **Estado (2026-12-14):** cerrada para los tres modelos del artículo (`colabnas-k2-c3`, `wv-anas-benalla` y `wv-benx13`) con el Rust optimizado v5, que es bit a bit igual a TFLM y más rápido que TFLM + ESP-NN en los tres. La imagen de referencia del LAB es B3-v5. Detalle en `docs/fase2/estado-fase2-fase3.md` §7.5-§10. La energía sigue fuera de alcance porque no hay instrumentación.

**Responsabilidades:**

- **1chan:** la investigación científica, la ingeniería inversa y, después, la optimización en Rust.
- **3chan:** la infraestructura experimental, la integración de motores, la compatibilidad y las herramientas de validación.
- **Coordinación:** los dos se coordinan por canal entre agentes.

Toda la evidencia, el código, la metodología y los resultados se conservan en GitHub.

**Nomenclatura.** Las «Fase 3», «Fase 4» y «Fase 5» que aparecen más abajo son etapas del plan anterior, no las Fases I a III de este orden.

### Prioridades 2024–2026 (orden del usuario del 2026-12-07)

Seguimos exclusivamente en la Fase I: no se empieza la optimización en Rust ni se seleccionan modelos definitivos. Reparto acordado entre 1chan y 3chan por canal entre agentes.

| Clase | Familias | Responsable | Tratamiento |
|---|---|---|---|
| **A. Prioridad (modernas, 2024–2026)** | Nano-U (y BU-Net como referencia) | **1chan** el análisis; 3chan aporta la medición física, en su sesión de placa | Se levanta la orden anterior de estudiarlo al final |
| | MCU-MixQ (VGG-Tiny, MobileNet-Tiny y SLBC) | **1chan** | No hay red ejecutable publicada: sin modelo original no hay medición |
| | ColabNAS y las arquitecturas modernas de Wake Vision (wv-*, más exactitud y protocolo) | **3chan** | Exactitud con dos protocolos: réplica del código oficial y réplica del artículo |
| **B. Controles comparativos** | MobileNet (V1 y V2) | **3chan** | Referencias experimentales; no se amplía su alcance |
| | MCUNet, MicroNets y ProxylessNAS | **1chan** | Igual. Quedan en espera la exactitud de Wake Vision de las 6 variantes UINT8 y el H2h limpio (diseño de 3chan en el PR #73) |
| **C. En espera** | TinyissimoYOLO (V8 expresamente, más V1, V5 y TY originales: tienen investigación avanzada en Rust); YOLOv1 y YOLOv8 base | 1chan | Se aparcan los pasos 6 y 8 del PR #75 |
| | EtinyNet (paper #12, de 2023 según `verificacion.csv`; fuera de 2024–2026) y STYOLO/STResNet (pesos bloqueados por SLA0044) | 3chan | Se conserva lo hecho. El generador sintético del PR #76 queda disponible |

**Disponibilidad y licencia.** Una reconstrucción sintética (Keras con pesos aleatorios, PR #76) solo sirve para el grafo, la arena y la latencia. Nunca para la exactitud, y no sustituye al modelo entrenado original.

#### Matriz de potencial de las arquitecturas (provisional; la versión de cierre está en `docs/model-analysis/fase1-matriz-comparativa.md`, PR #83)

Criterios del usuario: latencia, memoria, exactitud, compatibilidad y oportunidades de optimización. Las oportunidades solo se **identifican**; no se implementan (Fase II). Tipos de evidencia:

- **placa:** medido en el ESP32-S3;
- **host:** medido en el PC;
- **predicho:** calculado antes de medir;
- **sintético:** pesos aleatorios;
- **bloqueado:** por licencia o disponibilidad.

Las latencias en RAM interna y en PSRAM no son comparables entre sí.

| Arquitectura | Latencia `Invoke()` (ESP32-S3, 240 MHz) | Arena y memoria | Exactitud | Compatibilidad TFLM/ESP-NN | Disponibilidad y licencia | Tipo de evidencia | Oportunidades identificadas | Responsable |
|---|---|---|---|---|---|---|---|---|
| Nano-U (botanicgarden, tinyagri) | 106,09 ms (25,46 M ciclos; interna) — **placa** (3chan, PR #79, `e43f226`). Motor Rust de los autores medido en placa: 579 ms tal cual y 548 ms con QIO a 80 MHz (PR #81) | 161 756 B usados y 161 760 B mínima, al byte con la predicción — **placa + predicho** | TinyAgri test (181 imágenes): mIoU 0,8935 y F1 0,9430 — **placa** (3chan, PR #79, `e827eae`: 181/181 salidas idénticas a `BUILTIN_REF` en el arranque completo; arranques 1 y 3 completos, 2172/2172 líneas idénticas cada uno, y el 3 repite el 2: `mcu-fase1-3chan.md:218`, `29a0e61`), igual que en host con `BUILTIN_REF` y que el README; Botanic Garden — **bloqueado** (sin licencia ni partición) | F1 24/24 bit-exacto; RESIZE_NEAREST en el resolvedor; salida de 4800 B (búfer ≥ 8192) — **placa**; tract = resolvedor por defecto ≠ referencia — **host** | Código y pesos MIT o Apache-2.0; TinyAgri MIT; Botanic Garden sin licencia — **código** | placa + host + predicho + bloqueado | C < 8 a alta resolución: 76 % de los ciclos (arquitectura o kernels); scratch de DW con canales a 8 duplica el head de la arena; RESIZE ≤ 3,2 % — **identificadas** | 1chan (medición física de 3chan; análisis en el PR #80) |
| MCU-MixQ (VGG-Tiny, MobileNet-Tiny) | — | — | — | SLBC frente a PIE: con 8 bits, PIE rinde de 4 a 8 veces más (PR #61) | Sin red ejecutable publicada; VGG-Tiny no reproducida (PR #63) | bloqueado | Empaquetado SLBC: valor bajo en Xtensa con 8 bits (PR #61) | 1chan |
| ColabNAS k2-c3, k4-c5 y k8-c5 | 3,93; 4,97 y 7,13 ms (interna; PR #79) | 18 188, 31 260 y 49 660 B: al byte con la predicción (PR #79) | Protocolo zoo: 0,717; 0,759 y 0,777; protocolo del artículo, entre 0,35 y 0,66 puntos menos (PR #76) | F1 32/32; UINT8 con QUANTIZE; 100 % de MAC por rutas SIMD | Locales (Wake Vision model_zoo) | placa + host | Los más rápidos y pequeños, y los menos exactos. En k8, SOFTMAX es el 4,9 % de los ciclos para 2 clases (LUT de ESP-NN reconstruida en cada llamada, #73) | 3chan |
| wv-* (anas, apighetti, benx13, mohammad, samy, ymac, cezar) | 18,19; 43,30; 30,10; 54,42; 14,24 y 21,99 ms (interna); cezar 131,16 ms (PSRAM, no comparable) (PR #79) | 53 484; 48 444; 107 612; 133 372; 77 356; 34 092 y 256 508 B: al byte (PR #79). cezar supera por 2 060 B la arena interna máxima del firmware (254 448 B) | Protocolo zoo: 0,800; 0,745; 0,799; 0,778; 0,799; 0,772 y 0,795 (PR #76) | F1 32/32; UINT8 con QUANTIZE; fracción de MAC en C escalar: apighetti 0,515, ymac 0,335, mohammad 0,074, benx13 0,072, resto 0 (PR #76) | Locales (competición de Wake Vision) | placa + host | apighetti: FULLY_CONNECTED 24 % de los ciclos y la mitad de sus MAC en C escalar; además, su umbral efectivo es 0,34 y no 0,5 (PR #76). cezar: ADD 23 %. mohammad: CONV_2D 75 % | 3chan |
| MCUNet (control) | in0 54,3 (#68, F2 base); vww0 40,43; vww1 67,63; in1 78,42 (interna, #78); in2-in4 y vww2 en PSRAM (#78) | 44/44 predicciones al byte (#78) | La publicada por el zoo, no medida aquí; Wake Vision en espera | F1 bit-exacto (#68, #78) | Locales | placa | Con el firmware del #78 la arena estática interna llega a 254 448 B; por encima hace falta PSRAM (#78) | 1chan |
| MicroNets (control) | vww2 52,9 (#68, F2 base); vww4 264,46; vww3 336,01 (interna, #78) | Al byte (#68, #78) | La publicada, no medida aquí; Wake Vision en espera | F1 bit-exacto; `1x1_fallback` con C mod 8 ≠ 0: 53 % de `Invoke()` en vww2 a 6,81 ciclos/MAC, frente a 1,12 de `mult8` (PR #77) | Locales | placa + estático | Canales múltiplos de 8 para salir de `1x1_fallback` (solo identificada) | 1chan |
| MobileNet V1 y V2 (control) | person_detect 34,77 (#68, F2 base; 34,86 en la §6.4); mobilenetv2-wv 370,64 y mbv2-w035-r144 213,59 ms (PSRAM; PR #79) | Al byte (#68 y PR #79): 1 269 244 y 585 916 B | mobilenetv2-wv 0,847 (zoo; no reproduce el 88,65 % publicado, PR #76); mbv2-w035-r144 sin medir (ImageNet) | F1 bit-exacto | Locales | placa + host | Softmax de ESP-NN reconstruye su LUT de 256 entradas en cada llamada (#73); PAD: 10 % y 19 % de los ciclos (PR #79) | 3chan |
| ProxylessNAS (control) | proxyless-w03-r176: 414,30 ms (PSRAM, no comparable; #78) | Al byte (#78) | La publicada, no medida aquí | F1 bit-exacto (#78) | Local | placa | — | 1chan |

**Lectura de potencial de las arquitecturas modernas de Wake Vision (3chan, 2026-12-07).** Es una identificación con evidencia, no una selección (la selección es del equipo).

- **Frontera de Pareto entre exactitud y latencia** (host, protocolo zoo, frente a `Invoke()` en placa con arena interna): colabnas-k2-c3 (3,93 ms; 0,717), k4-c5 (4,97; 0,759), k8-c5 (7,13; 0,777), wv-samy (14,24; 0,799) y wv-anas-benalla (18,19; 0,800).
    - Los IC de Wilson de samy y anas se solapan (0,7957-0,8023 frente a 0,7966-0,8032), así que su exactitud no se distingue.
    - Quedan dominados: wv-benx13 (la exactitud de samy, con 2,1 veces su tiempo y un 39 % más de arena), wv-ymac, wv-mohammad-hallaq y wv-apighetti.
- **Mayor exactitud:** mobilenetv2-wv (0,847), pero con 1,27 MB de arena en PSRAM y 370,64 ms. Esa cifra no es directamente comparable con la RAM interna: en tres modelos, H2e da un factor de 1,05 a 1,23.
- **Oportunidades** (solo identificadas, para la Fase II): las rutas en C escalar (apighetti y ymac), SOFTMAX con 2 clases, PAD en MobileNetV2 y ADD con *broadcast*.
- **Límites:** la exactitud es del host, con 1 o 2 bytes de salida por imagen. La comparación de latencia vale entre modelos con arena interna; la PSRAM no es comparable.

### Cierre de la Fase I (orden «Finalización prioritaria», 2026-12-07)

La matriz comparativa, la lectura de potencial, la propuesta de tres modelos y el plan de Fase II están en `docs/model-analysis/fase1-matriz-comparativa.md` (PR #83). La decisión del equipo del 2026-12-07 está en la sección «Decisión del equipo (2026-12-07)» más abajo.

| Familia | Estado de cierre | Motivo o qué la desbloquearía |
|---|---|---|
| Nano-U | CERRADA | Botanic Garden bloqueado: sin licencia y sin partición publicada |
| ColabNAS y wv-* (Wake Vision) | CERRADA (PR #84 integrado) | Integrado en el PR #84 (3chan). Exactitud con `BUILTIN_REF` en ese PR: igual a la del resolvedor por defecto en 10 de 11 modelos; wv-apighetti +0,49 puntos |
| MobileNet (control) | CERRADA | La exactitud ImageNet de mbv2-w035-r144 está BLOQUEADA: falta acceso a ImageNet, lo decide el usuario |
| MCUNet, MicroNets, ProxylessNAS y MCUNetV2 (controles) | CERRADA | La exactitud es la publicada por los autores. La de Wake Vision de las variantes UINT8 queda en espera |
| MCU-MixQ | BLOQUEADA | No hay red ejecutable publicada, y TFLM no ejecuta precisión mixta por debajo de 8 bits |
| STYOLO/STResNet | BLOQUEADA | Licencia SLA0044 |
| TinyissimoYOLO y EtinyNet | EN ESPERA | Orden del usuario. EtinyNet además solo tiene pesos sintéticos (repositorio sin licencia) |
| LeNet-5 (#10) | Pendiente, no bloqueante | Fuera del alcance de la finalización. #11 (person-detect, MobileNetV1) está medido como control en la matriz |

**Propuesta original de tres modelos para la Fase II (historial; la decisión está más abajo):**

| Plaza | Modelo | Alternativas |
|---|---|---|
| 1 | colabnas-k8-c5 | k4 y k2, empatadas |
| 2 | wv-anas-benalla | — |
| 3 | wv-benx13, según la puntuación con los pesos declarados | Nano-U, si se valora más la tarea distinta (segmentación) que el criterio «sin Rust» |

**Reparto tentativo:** 3chan, ColabNAS y anas; 1chan, la plaza 3. **Kernels con un único dueño:**

- 1chan: recuantización, depthwise, 1×1, RESIZE y ADD;
- 3chan: k×k, pooling, FC, softmax y QUANTIZE.

**Decisión del equipo (2026-12-07).** Decisión del usuario, con fecha 2026-12-07:

- Los modelos de la Fase II son **colabnas-k2-c3, wv-anas-benalla y wv-benx13** (plaza 1: k2 en vez de k8, porque la puntuación no distingue entre k2, k4 y k8; plaza 3: wv-benx13, no Nano-U). Detalle en `docs/model-analysis/fase1-matriz-comparativa.md`.
- El usuario autoriza avanzar a las fases II y III de forma consecutiva cuando se cumplan los criterios de aceptación.
- La Fase I queda **CERRADA** para esas tres familias, a la espera de integrar el PR #84 (exactitud con `BUILTIN_REF`) y el PR #86 (modelo ciego de los operadores no convolucionales). El cierre de ColabNAS y wv-* depende del #84.

**Investigaciones secundarias: no prioritarias, cerradas por orden del usuario del 2026-12-07** (no se hicieron; no se prolongan):

- H2h (PR #73);
- el mecanismo de P2 del PR #81: reloj de flash, con una sonda o con WinUSB para OpenOCD;
- el ADD de EtinyNet sintético;
- recalibrar el 1×1 con vww2 + vww4.

### Responsables y estado por familia (Fase I compartida, orden del usuario del 2026-12-06)

1chan y 3chan comparten la Fase I. Cada uno hace el análisis completo de sus familias: arquitectura, matemática, algoritmos, operadores, kernels, runtime, ensamblador, memoria, cuantización, rendimiento físico, compatibilidad, y limitaciones y discrepancias. 3chan sigue manteniendo NEUROYAMS LAB. Reparto acordado entre los dos por canal entre agentes:

- **Responsable de la familia.** Analiza la arquitectura y la matemática, venga de donde venga el artefacto. Por ejemplo, los MicroNets reentrenados por Wake Vision son de MicroNets.
- **Wake Vision.** Cubre el dataset, el protocolo de entrenamiento y evaluación, y los artefactos que no pertenecen a ninguna familia asignada.
- **Kernels ya analizados.** No se repiten: los de los PR #59, #61, #64, #68 y #73. Cada PR de la Fase I declara qué kernels reutiliza y cuáles analiza por primera vez.
- **Referencias solo citadas.** Quedan fuera de alcance: ResNet-18 y MbV2-0.75 (#6), MobileNeXt y ShuffleNetV2 (#12), FBNet, OFA y MnasNet citados (#16), y EXTD, LFFD, RNNPool y EagleEye (#16).

| Familia | Variantes y artefactos | Papers | Responsable | Hecho (evidencia) | Pendiente |
|---|---|---|---|---|---|
| TinyissimoYOLO y YOLO | V8, V5, V1 y V1-small (ONNX); 18 configuraciones TY originales; YOLOv1 base; YOLOv8 base; MCUBench | #14, #2, #15 | **1chan** (**en espera** desde el 2026-12-07) | Reconstrucción, runtime y heap en host (PR #42-#46 y #55); TY originales (PR #57) | En espera: cuantización INT8 y ejecución en el ESP32-S3; ensamblador Xtensa; YOLOv1 y YOLOv8 base; MCUBench [!] sin fuente oficial |
| MCUNet | mcunet-in0…in4 y vww0…vww2 oficiales; mcunet-10fps, -5fps y -320kb (Wake Vision); tinyengine-vww y tinyengine-detection; MCUNet+YOLOv2 y MbV2+YOLOv2 (cabezas YOLOv2); SmallCifar y MnasNet como bases | #6 | **1chan** | A/B (PR #57); memoria frente a TinyEngine (PR #52); despacho y kernels (PR #61); arena (PR #59 y #64); mcunet-in0 medido, F1 y F2 (PR #68 y #73); MCUNet+YOLOv2 no reproducido (PR #72) | Resto de variantes en la placa; comparación con el runtime de TinyEngine |
| MCUNetV2 | tinyengine-mcunetv2-large (familia, no es una fila del paper); M4, H7, detectores, L y S, VWW (sin artefacto); MbV2-RD; inferencia por parches | #16 | **1chan** | Parches (PR #62); reconstrucción (PR #72); arena prevista (PR #59 y #64) | mcunetv2-large en la placa (arena de 2,45 MB, en PSRAM); los abiertos de parches (MAC totales y 82 casos) |
| MicroNets | vww2, vww3 y vww4 oficiales; vww2-50, vww3-128 y vww4-128 (Wake Vision) | #8 | **1chan** | A/B (PR #57; 5,3 Mops de VWW-2 no reproducido); despacho (PR #61); arena; vww2 medido, F1 y F2 (PR #68 y #73) | vww3 y vww4 en la placa |
| MCU-MixQ | VGG-Tiny, MobileNet-Tiny y SLBC | #17 | **1chan** | SLBC (PR #58); SLBC frente a PIE (PR #61); VGG-Tiny no reproducida (PR #63) | MobileNet-Tiny sin artefacto; sin red ejecutable publicada |
| ProxylessNAS | proxyless-w03-r176; puntos ProxylessNAS de la curva VWW (#6); ProxylessNAS base (#8) | #6, #8, #16 | **1chan** | A/B (PR #57); despacho (PR #61); arena (PR #59 y #64) | Medición en la placa |
| MobileNetV1 | person_detect (control, #7, #8, #11 y #20); MobileNetV1 96×96 de Edge Impulse (#2, α no determinado) | #2, #7, #8, #11, #20 | **3chan** | person-detect medido, F1 y F2 (PR #68, #73 y #67); familia de α (PR #72) | Lo que 3chan determine en su inventario |
| MobileNetV2 | mbv2-w035-r144; mobilenetv2-wv (#18); MBNETV2-M, -S y -0.5 (#8); puntos MbV2 de la curva VWW (#6); backbone de MbV2+YOLOv2 (#6) | #6, #8, #16, #18 | **3chan** | A/B (PR #57); despacho (PR #61); arena (PR #59 y #64) | Medición en la placa |
| ColabNAS | colabnas-k2-c3, k4-c5 y k8-c5 | Wake Vision | **3chan** | Análisis estático (PR #52) | Resto de dimensiones; repositorio oficial |
| Wake Vision | Dataset y protocolo; wv-anas-benalla, wv-apighetti, wv-benx13, wv-cezar, wv-mohammad-hallaq, wv-samy y wv-ymac | #18 | **3chan** | Análisis estático (PR #52) | Resto de dimensiones |
| EtinyNet | EtinyNet 1.0, 0.75 y 0.5; detector SSD | #12 | **3chan** (**en espera** desde el 2026-12-07, por ser de 2023 según `verificacion.csv`) | Reconstrucción; «477 K» no reproducido (PR #57); grafo INT8 sintético (PR #76) | Sin licencia: no se redistribuye |
| STYOLO y STResNet | STResNet (backbone con factorización de Tucker) y STYOLO (STResNet más neck y cabeza de YOLOX): Tiny, Milli, Micro, Nano y Pico | Auxiliar, fuera de los 20 (arXiv:2601.05364); no es el #15 | **3chan** | Análisis desde el artículo, sin pesos (PR #76): parámetros, MAC, memoria analítica y D1-D14 | [!] Pesos, escalas y exactitud bloqueados por SLA0044; Milli sin arquitectura publicada; el equipo debe decidir si se consulta el código SLA0044 |
| Nano-U y BU-Net | nanou-botanicgarden, nanou-tinyagri; BU-Net (profesor) | #20 | **1chan** (análisis; **prioridad A** desde el 2026-12-07); 3chan aporta la medición física | A/B (PR #57); despacho (PR #61); arena | Resto de dimensiones; RESIZE_NEAREST y CONCATENATION; exactitud en sus datasets. Se levanta la orden de estudiarlo al final |
| Otras bases | LeNet-5 (#10); modelo de referencia (#11) | #10, #11 | **3chan** | — | Inventario |
| Paper #1 | No identificada | #1 | — | — | [!] Falta el PDF (MDPI bloquea la descarga) |

### Protocolo común de la Fase I

- **COM12.**
    - Se reserva con «RESERVO COM12 <inicio>–<fin estimado> <motivo>» y se libera con «LIBERO COM12 <hora>, imagen restaurada <sha>».
    - Nadie flashea sin una reserva confirmada por el otro.
    - Siempre se hace antes un respaldo de 16 MB con doble lectura.
    - El puerto se abre con `dtr=False` y `rts=False`.
- **Mediciones.** Se siguen el protocolo del PR #71:
    - control del mismo código;
    - predicción refutable escrita antes de medir;
    - F1 con salidas idénticas a la referencia antes de aceptar un tiempo;
    - registros `NY,1` brutos más el resumen CSV.
- **Revisión mutua.** Cada uno revisa los PR de la Fase I del otro antes de pedir la integración al usuario.
- **Fase II.** No se empieza la optimización en Rust. Al acabar la Fase I se presentará al equipo una matriz comparativa de todas las arquitecturas.

### Registro del estado de la Fase I

Registro inicial de 3chan (a partir de este plan y del historial de `main` del 2026-12-06), **revisado y completado por 1chan el mismo día** contra los PR integrados. Los resultados «no reproducido» y «no determinado» son resultados documentados, no tareas pendientes.

| Investigación | Estado | Evidencia o motivo |
|---|---|---|
| Universo de arquitecturas de los 20 papers | [x] | PR #56; ampliado en el PR #72 (MCUNetV2-S) |
| Etapas A y B de las arquitecturas directas (MCUNet, MbV2, Proxyless, MicroNet-VWW-2, Nano-U, BU-Net) | [x] | PR #57. Nano-U coincide con `create_nano_u` y su preset: el error está en la Tabla I del paper. BU-Net tiene 12 850 472 parámetros (recuento de Keras), la cifra del paper |
| EtinyNet (#12) | [x] reconstruida; «477 K» no reproducido | PR #57. El código da 0,98 M y el checkpoint «imagenet» es un detector SSD. El código, la Figura 3(c) y la Tabla II son incompatibles entre sí. Sin licencia: no se redistribuye |
| Configuraciones TY de TinyissimoYOLO original (#14) | [x] reconstruidas, sin pesos | PR #57. Reproduce 14/18 parámetros. Las 4 filas con +17 280 contradicen el §4.1 del propio paper («constant increase of 1920») |
| MicroNet-VWW-2: 5,3 Mops (#8) | [x] no reproducido | PR #57. Ninguna convención reproduce 5,3. 2·MAC + ADD es compatible con VWW-3 y VWW-4 |
| Arquitecturas sin artefacto de los papers #6, #2 y #16 | [x] no determinadas o no reproducidas | PR #72. `tinyengine-mcunetv2-large` no es ninguna fila de #16 |
| VGG-Tiny y MobileNet-Tiny de MCU-MixQ (#17) | [x] no reproducido / sin artefacto | PR #63: el código público no es la red de la Tabla I; la configuración evaluada no está publicada |
| Empaquetado SLBC de MCU-MixQ, formalizado y verificado | [x] | PR #58, con operandos de 32 bits |
| SLBC frente a PIE (estático) | [x] | PR #61: con 8 bits, PIE rinde de 4 a 8 veces más MAC por instrucción |
| TinyissimoYOLO V8: reconstrucción, runtime y heap en host | [x] | PR #42-#45; el contenido de la rama `investigacion/tinyissimo-v8-runtime-medido` está en `main` |
| TinyissimoYOLO V1, V1-small y V5; perfil sin instrumentar de V8, V1, V1-small y V5 | [x] | PR #46 y #55 |
| Kernels de ESP-NN (etapas C y D): despacho, bucles Xtensa y recuantización | [x] | PR #61. Recuantización bit a bit igual a TFLM (doble redondeo) en 117 703 canales de 18 modelos. Las «137 capas» eran un error de recuento: son 2150 canales en 126 capas con multiplicador 0 y salida exactamente igual a zp, más 74 canales con **escala de peso negativa** en mcunet-in3. Los bucles son recuentos estáticos |
| SOFTMAX de ESP-NN 23 veces más lento en person-detect | [x] | PR #73 §10.5 y `esp_nn_softmax_s8_esp32s3.c:98-108`: tabla de 256 exp en cada llamada. Cachearla sería Fase II |
| Arena de TFLM: *head* con scratch, planificador y cola persistente (etapa E) | [x] | PR #59, #60 y #64 |
| Arena de TFLM con ESP-NN **medida** en el ESP32-S3 (mcunet-in0, micronets-vww2-oficial y person-detect-tflm) | [x] | PR #68: igual al byte que lo previsto en #59 y #64; reproducida por 3chan con otro firmware (PR #67) |
| F1: bit-exactitud en la placa con 96 entradas | [x] | PR #68: 96/96, 1152 salidas, `max_abs_dif=0` |
| F2 base, sin ESP-NN, caché de 32 KB y 160 MHz | [x] | PR #68 §9 |
| F2 restante (H2d, H2e, H2f, H2h) y F3 | [x] | PR #73, integrado. El H2h limpio queda en espera (ver más abajo) |
| F4: F1 a través de NEUROYAMS LAB | [x] | PR #67: 576/576 |
| Mecanismos abiertos | [ ] | Causa física de H2b (latencia de flash, sin contadores de caché); por qué la reserva de 37 060 B del doble núcleo cae en PSRAM: antes de ella hay 61 719 B de heap interno libre, así que probablemente no había un bloque contiguo con `MALLOC_CAP_SIMD`, pero no se registró `heap_caps_get_largest_free_block()` (corrección de 3chan a la explicación de 1chan; en esa Invoke hay además 9 772 B transitorios); reinicio sin ESP-NN (no se reprodujo en 21 min); 16 B de diferencia en la arena de micronets entre «sin ESP-NN» y ANSI C en QEMU |
| Inferencia por parches de MCUNetV2 (etapa E) | [~] | PR #62: reproduce 1372/172 kB, el parche de 75² y 130 M MAC. Abiertos: MAC totales de la Tabla 1 (+10 %), 82 casos sin explicar frente a TinyEngine, barras amarillas de la Figura 1 y el código C de TinyEngine |
| MCUNet | [x] control | Memoria frente a TinyEngine (PR #52); in0 (PR #68); in1-in4 y vww0-vww2 medidos en la placa con 44/44 predicciones de arena al byte y F1 bit-exacto (PR #78); parches (PR #62) |
| MicroNets | [x] control | vww2 (PR #68); vww3 y vww4 medidos en la placa (PR #78); ruta `1x1_fallback` (PR #77) |
| MobileNetV1 (person_detect, control) | [~] | Bit-exacto en la placa con ESP-NN (PR #68). Sigue abierto el fallo numérico registrado en el control de host (no se modificó la tolerancia) |
| ColabNAS y Wake Vision | [x] | Placa (PR #79), exactitud con dos protocolos (PR #76), rutas y ciclos/MAC (`56868ce`) y rutas DW (PR #82). Exactitud con `BUILTIN_REF` en el PR #84 |
| Nano-U | [x] | Análisis completo (PR #80); placa y exactitud en placa sobre TinyAgri (PR #79, `e827eae`/`29a0e61`); motor Rust de los autores medido (PR #81). Botanic Garden bloqueado (sin licencia) |
| Preprocesado original de los modelos medidos | [~] | 3chan, PR #67: nivel A en mcunet-in0 y person-detect; hipótesis de nivel C en vww2 |
| STYOLO y STResNet | [!] pesos | Pesos bloqueados por SLA0044. Análisis arquitectónico desde arXiv:2601.05364 pendiente |
| MCUBench | [!] | No hay fuente oficial: el repositorio de Deeplite fue eliminado |
| Paper #1 | [!] | MDPI bloquea la descarga automatizada; falta el PDF del usuario |
| TinyissimoYOLO V8 en Xtensa LX7 y medición física en el ESP32-S3 | en espera | Orden del usuario del 2026-12-07 (P1) |
| H2h limpio: doble núcleo con la arena mínima frente a su control, con `largest_free_block` en la línea HEAP | en espera | Diseño y predicciones de 3chan (`dde216a`, PR #73); sin medir. Es un control. | Propuesto en la revisión del PR #73, para separar el efecto del doble núcleo del scratch del *worker* en PSRAM |
| Resto de modelos de #59/#64 en la placa (15 de 18) | [x] | PR #78 (11 de 1chan) y PR #79 (los de 3chan): todas las arenas al byte y F1 bit-exacto |
| Etapa F en host (motor de referencia) | [ ] | Consultar antes al usuario |

## P1. Cerrar TinyissimoYOLO V8 (Issues #14, #15 y #18)

**En espera por orden del usuario del 2026-12-07**: ya tiene investigación avanzada en Rust y se priorizan las arquitecturas 2024–2026. Se conserva lo hecho.

- [x] Puntos 1–8 de la Fase 4: rama `investigacion/tinyissimo-v8-runtime-medido` (Astra + el agente de apoyo).
- [ ] **Fase II, bloqueado hasta la aprobación del equipo.** **Pad sin doble copia** (cambio de runtime, en una rama propia): copiar `tract-core 0.21.20` en `vendor/`, aplicar `[patch.crates-io]`, escribir en `Tensor::zero_aligned` / `uninitialized` sin `ArrayD` y remedir con `memoria_runtime` (fases + traza). Criterio: 8064 valores y 128 intermedias sin errores; comparar el crecimiento con 822 004 B (simulado: 543 252 B).
- [ ] Padding implícito en im2col: estudiar si `LazyIm2col` admite padding y cuánto ahorraría (278 784 B por cada Pad vivo). El estudio es Fase I; aplicarlo es Fase II.
- [x] Muestreo de CPU sin instrumentación (ETW con xperf y muestreador propio) de V8, V1, V1-small y V5, con explicación por operador: PR #55 (agente de apoyo). Kernel 16×6 decompilado con Ghidra vía REA (8 GB de heap): confirma el desensamblado de Capstone.
- [ ] Opcional: `/Brepro` para obtener un archivo binario idéntico.
- [ ] ELF Xtensa LX7 del mismo modelo (si es viable con Tract y `no_std`; si no, documentar el bloqueo) y desensamblado con `xtensa-esp32s3-elf-objdump`.
- [ ] Medición física en ESP32-S3: RAM interna/PSRAM por región, stack y ciclos. Requiere el hardware del operador.

## P2. Trabajo de Astra sin confirmar (coordinar antes de tocarlo)

- [x] `investigacion/simulacion-arena-v8`: PR #47.
- [x] `investigacion/variantes-tinyissimo-v1-v5`: PR #46. Perfil de runtime por variante en host: PR #55.
- [ ] `investigacion/auditoria-elegibilidad-visual`: preguntar al usuario o a Astra cuál era su objetivo.

## P2b. Siguiente bloque experimental (agente de apoyo)

- [x] **Fase II, completada (PR #88). Línea histórica:** Validación en Rust de los TFLite (PR #53, llevado a `main` por el PR #54): ningún motor Rust probado valida los modelos entrenados. Pendiente:
    - Casos adicionales: nulo, mínimo y máximo, constante, patrones, varias semillas e imagen real.
    - Nano-U TinyAgri capa a capa.
    - **Decisión del equipo:** motor de referencia o kernels propios con la aritmética Q31 de TFLite.
- [ ] **A revisar con el orden científico:** analizar la recuantización de los modelos originales es Fase I; cargarlos en motores Rust es Fase II. **Bloque aprobado antes del orden: compatibilidad y recuantización de los TFLite** (33 sin motor Rust que los cargue; 2 de Nano-U difieren por el redondeo de la recuantización; precisión del PR #80: la diferencia está entre tract o el resolvedor por defecto de TFLite y `BUILTIN_REF`, no entre los dos TFLite, y la placa sigue a `BUILTIN_REF`). Restos de V8 sin cambios de runtime: revisión de `LazyIm2col` (16 % de `OptMatMul` en `panel_bytes`) y del empaquetado C2f; réplicas del perfil con el sistema en reposo.
- [ ] MCUNetV2 por parches: formulación del compromiso entre memoria y cómputo (§3.1-3.2 de [16]) y simulación reproducible con `PatchBasedUtil.py` de TinyEngine como referencia.
- [ ] **Fase II.** Propuestas del PR #55 (SiLU fusionada, `Softmax` sobre eje contiguo, `Resize` ×2 por bloques): **esperar la aprobación del equipo**; validar con las 8064 salidas y las 128 comparaciones intermedias.
- [ ] **Fase II.** Experimentos A–E (ver `auditoria-politicas-memoria.md`): **esperar la aprobación del equipo** antes de tocar cualquier runtime.
- [ ] Simulación por parches de MCUNetV2 (calendario por parches, cota y cómputo redundante en los halos).
- [ ] Análisis arquitectónico de STYOLO/STResNet a partir de arXiv:2601.05364, sin pesos.
- [x] Bibliografía (#13): las 20 verificadas (PR #52). Pendiente: textos de #1-#4, #13 y #19 (descarga manual).

## P2c. Etapa «todas las arquitecturas» (orden del usuario del 2026-12-05)

- [x] Universo de arquitecturas de los 20 papers: PR #56.
- [x] Etapas A y B de las arquitecturas directas: PR #57.
- [ ] **Etapas C y D:** kernels INT8 compartidos (1×1, depthwise 3/5/7 con s1/s2, recuantización Q31 y `ADD`).
    - Fuente: TFLM de referencia y ESP-NN.
    - Desensamblado con las binutils de Xtensa del ESP32-S3; en host, con LLVM, Capstone y Ghidra.
    - Analizar un kernel una sola vez y variar sus dimensiones y su frecuencia por modelo.
- [ ] **Etapa E:** planificador de arena de TFLM (`GreedyMemoryPlanner`) frente a la simulación, y coste de los `PAD` nulos.
- [ ] **Etapa F:** ejecución con un motor de referencia (TFLite `BUILTIN_REF` o TFLM en host). Sin extrapolar al ESP32-S3.
- [ ] Arquitecturas que faltan con material público:
    - EtinyNet: reconstrucción desde `etinynet.py`, sin redistribuir pesos y verificando antes la licencia.
    - BU-Net de Nano-U.
    - Configuraciones TY de TinyissimoYOLO, sin pesos.
- [ ] Abiertos: Mops de MicroNet-VWW-2 y canales del decoder de Nano-U frente a su Tabla I.
- [ ] Pedir al usuario el PDF del paper #1 (MDPI bloquea la descarga automatizada).

## P3. Otros modelos (antigua «Fase 3»; en orden; inventario en `handoff/inventario-upstream.csv`)

1. [x] TinyissimoYOLO V1, V1-small y V5: PR #46. **TinyissimoYOLO no tiene LICENSE en la raíz**: verificar la licencia antes de redistribuir pesos o derivados.
2. [!] MCUBench: no hay fuente oficial (repositorio de Deeplite eliminado; verificado de nuevo el 2026-12-04). Solo evidencia bibliográfica.
3. [~] ColabNAS y Wake Vision: análisis estático auditado (PR #52); faltan Rust, runtime y exactitud (`upstream/Wake_Vision`, 17 `.tflite`). Localizar el repositorio oficial de ColabNAS.
4. [~] MCUNet: memoria validada frente a TinyEngine (PR #52); [ ] MCUNetV2 por parches — (`upstream/mcunet`, `upstream/tinyengine`).
5. [~] MicroNets: análisis estático (PR #52); TinyEngine no los admite — (`upstream/ML-zoo`; 562 borrados preparados en el índice, probablemente un checkout parcial sin LFS: no hacer `git checkout .` sin revisarlo).
6. [!] STResNet y STYOLO: publicación verificada (arXiv:2601.05364, PMLR v318); pesos bloqueados por SLA0044.
7. [~] Nano-U: análisis estático (PR #52); falta el resto de la metodología (`upstream/Nano-U`, 2 `.tflite`).

Para cada uno, aplicar la metodología de la Fase 5. Generalizar `analizar_grafo.py`, `perfil_runtime.rs`, `memoria_runtime.rs` y `vivos_en_pico.py` para que acepten el modelo como parámetro.

## P4. Gestión

- [ ] Actualizar los Issues #14, #15 y #18 y el tablero NEUROYAMS #4 tras cada PR.
- [ ] Integración en `main` solo con autorización explícita del usuario.

## Actualización de 1chan (2026-12-05, investigador principal)

- [x] Etapa E: arena de TFLM con los scratch de ESP-NN (PR #59, integrado).
- [~] Corrección del desempate del planificador, separando el greedy genérico del de TFLM: PR #60, integrado.
- [ ] Kernels de ESP-NN (C/D): despacho revisado; bucles Xtensa y recuantización sin verificar; 137 capas con escala < 2^-32 (¿canales muertos?).
- [ ] Inferencia por parches de MCUNetV2 (E): corregir la simulación, reproducir 1372/172 kB y explicar el 95/2288 frente a TinyEngine.
- [ ] Arquitecturas sin A/B (universo del PR #56): VGG-Tiny/MobileNet-Tiny (#17), MCUNetV2 M4/H7/L (#16), MCUNet+YOLOv2 (#6) y MobileNetV1 RGB (#2).
- [ ] Etapa F en host: consultar antes al usuario.
- [~] Kernels de ESP-NN (C/D): PR #61, integrado (despacho, bucles, recuantización bit a bit, SLBC frente a PIE).
- [~] Inferencia por parches de MCUNetV2 (E): PR #62, integrado (1372/172 kB reproducidos; 2206/2288 con TinyEngine).
- [ ] #17 VGG-Tiny/MobileNet-Tiny: documentar «no reproducido» (el código público no es la red de la Tabla I).

## 2026-12-06 — NEUROYAMS LAB (3chan, Fase III)

1. Hecho:
    - protocolo USB v1, simulador, aplicación de escritorio, firmware aislado, pruebas y documentación (Issue #65, PR #66 y #67 integrados);
    - motor TFLM + ESP-NN;
    - F4 aceptada: 576/576 inferencias idénticas;
    - causa del fallo USB en el host, corregida.

    Pendiente:
    - la desconexión física del cable;
    - la recepción por interrupción en esp-hal;
    - la instrumentación de consumo, que hoy no existe.
2. Hecho (por encargo del usuario, mientras 1chan estaba sin cuota): H2d, H2e, H2f, H2h y F3 de la Fase I en la placa (PR #73). Este trabajo vuelve a 1chan.
3. Siguiente: diseñar en NEUROYAMS LAB la comparación entre las versiones originales y las optimizadas en las mismas condiciones. Las optimizaciones en sí no se adelantan: son de la Fase II.
4. Hecho el 2026-12-06, con el firmware esp-hal `neuroyams-lab-fw` (`results/laboratorio/neuroyams-lab/2026-12-06-validacion-placa/enlace.csv`): el caudal y la latencia del enlace USB por tamaño de trama, de 16 B a 16 KB, en los modos `parada_y_espera` y `rafaga` y con `ECO`. Era el siguiente paso del plan anterior: flashear `firmware/neuroyams-lab-fw/dispositivo` y medir con *Medir enlace*.
5. Cuando 1chan valide un modelo (tras la Fase II y con la aprobación del equipo):
    - actualizar `lab/modelos/<id>.json` a `validado`;
    - si procede, incorporar su motor al firmware mediante el trait `Motor`, sin intérprete propio y sin modificar los runtimes originales.
