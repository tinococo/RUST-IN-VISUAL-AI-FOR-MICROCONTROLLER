# NEUROYAMS: actividades pendientes

Actualizado: 2026-12-06 (Claude Code, 3chan). Leyenda: [ ] pendiente, [~] en curso, parcial o sin confirmar, [x] hecho, [!] bloqueado. El agente responsable se indica entre paréntesis cuando ya existe trabajo previo.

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

**Responsabilidades:**

- **1chan:** la investigación científica, la ingeniería inversa y, después, la optimización en Rust.
- **3chan:** la infraestructura experimental, la integración de motores, la compatibilidad y las herramientas de validación.
- **Coordinación:** los dos se coordinan por Claude Peers.

Toda la evidencia, el código, la metodología y los resultados se conservan en GitHub.

**Nomenclatura.** Las «Fase 3», «Fase 4» y «Fase 5» que aparecen más abajo son etapas del plan anterior, no las Fases I a III de este orden.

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
| F2 restante (H2d, H2e, H2f, H2h) y F3 | [~] | PR #73 en revisión. Revisión de 1chan aplicada: el umbral pasa a ser la «magnitud observada de un cambio de binario» (n=1); la confusión de H2h queda señalada; la robustez de H2b se mantiene con pesos absolutos y solo en las CONV_2D 1×1 |
| F4: F1 a través de NEUROYAMS LAB | [x] | PR #67: 576/576 |
| Mecanismos abiertos | [ ] | Causa física de H2b (latencia de flash, sin contadores de caché); por qué la reserva de 37 060 B del doble núcleo cae en PSRAM: antes de ella hay 61 719 B de heap interno libre, así que probablemente no había un bloque contiguo con `MALLOC_CAP_SIMD`, pero no se registró `heap_caps_get_largest_free_block()` (corrección de 3chan a la explicación de 1chan; en esa Invoke hay además 9 772 B transitorios); reinicio sin ESP-NN (no se reprodujo en 21 min); 16 B de diferencia en la arena de micronets entre «sin ESP-NN» y ANSI C en QEMU |
| Inferencia por parches de MCUNetV2 (etapa E) | [~] | PR #62: reproduce 1372/172 kB, el parche de 75² y 130 M MAC. Abiertos: MAC totales de la Tabla 1 (+10 %), 82 casos sin explicar frente a TinyEngine, barras amarillas de la Figura 1 y el código C de TinyEngine |
| MCUNet | [~] | Memoria validada frente a TinyEngine (PR #52); mcunet-in0 medido y bit-exacto en la placa (PR #68); parches (PR #62). Falta el resto de variantes en la placa |
| MicroNets | [~] | Análisis estático (PR #52); vww2 medido y bit-exacto en la placa (PR #68). TinyEngine no los admite. Faltan vww3 y vww4 en la placa |
| MobileNetV1 (person_detect, control) | [~] | Bit-exacto en la placa con ESP-NN (PR #68). Sigue abierto el fallo numérico registrado en el control de host (no se modificó la tolerancia) |
| ColabNAS y Wake Vision | [~] | Análisis estático (PR #52). Faltan el runtime y la exactitud; falta localizar el repositorio oficial de ColabNAS |
| Nano-U | [~] | Etapas A y B cerradas (PR #57). Es la última arquitectura del estudio experimental profundo, por orden del equipo |
| Preprocesado original de los modelos medidos | [~] | 3chan, PR #67: nivel A en mcunet-in0 y person-detect; hipótesis de nivel C en vww2 |
| STYOLO y STResNet | [!] pesos | Pesos bloqueados por SLA0044. Análisis arquitectónico desde arXiv:2601.05364 pendiente |
| MCUBench | [!] | No hay fuente oficial: el repositorio de Deeplite fue eliminado |
| Paper #1 | [!] | MDPI bloquea la descarga automatizada; falta el PDF del usuario |
| TinyissimoYOLO V8 en Xtensa LX7 y medición física en el ESP32-S3 | [ ] | P1 |
| H2h limpio: doble núcleo con la arena mínima frente a su control, con `largest_free_block` en la línea HEAP | [ ] | Propuesto en la revisión del PR #73, para separar el efecto del doble núcleo del scratch del *worker* en PSRAM |
| Resto de modelos de #59/#64 en la placa (15 de 18) | [ ] | Las predicciones de arena existen; falta medirlos |
| Etapa F en host (motor de referencia) | [ ] | Consultar antes al usuario |

## P1. Cerrar TinyissimoYOLO V8 (Issues #14, #15 y #18)

- [x] Puntos 1–8 de la Fase 4: rama `investigacion/tinyissimo-v8-runtime-medido` (Astra + Claude).
- [ ] **Fase II, bloqueado hasta la aprobación del equipo.** **Pad sin doble copia** (cambio de runtime, en una rama propia): copiar `tract-core 0.21.20` en `vendor/`, aplicar `[patch.crates-io]`, escribir en `Tensor::zero_aligned` / `uninitialized` sin `ArrayD` y remedir con `memoria_runtime` (fases + traza). Criterio: 8064 valores y 128 intermedias sin errores; comparar el crecimiento con 822 004 B (simulado: 543 252 B).
- [ ] Padding implícito en im2col: estudiar si `LazyIm2col` admite padding y cuánto ahorraría (278 784 B por cada Pad vivo). El estudio es Fase I; aplicarlo es Fase II.
- [x] Muestreo de CPU sin instrumentación (ETW con xperf y muestreador propio) de V8, V1, V1-small y V5, con explicación por operador: PR #55 (Claude). Kernel 16×6 decompilado con Ghidra vía REA (8 GB de heap): confirma el desensamblado de Capstone.
- [ ] Opcional: `/Brepro` para obtener un archivo binario idéntico.
- [ ] ELF Xtensa LX7 del mismo modelo (si es viable con Tract y `no_std`; si no, documentar el bloqueo) y desensamblado con `xtensa-esp32s3-elf-objdump`.
- [ ] Medición física en ESP32-S3: RAM interna/PSRAM por región, stack y ciclos. Requiere el hardware del operador.

## P2. Trabajo de Astra sin confirmar (coordinar antes de tocarlo)

- [x] `investigacion/simulacion-arena-v8`: PR #47.
- [x] `investigacion/variantes-tinyissimo-v1-v5`: PR #46. Perfil de runtime por variante en host: PR #55.
- [ ] `investigacion/auditoria-elegibilidad-visual`: preguntar al usuario o a Astra cuál era su objetivo.

## P2b. Siguiente bloque experimental (Claude)

- [~] **Fase II, en pausa hasta concluir la Fase I.** Validación en Rust de los TFLite (PR #53, llevado a `main` por el PR #54): ningún motor Rust probado valida los modelos entrenados. Pendiente:
    - Casos adicionales: nulo, mínimo y máximo, constante, patrones, varias semillas e imagen real.
    - Nano-U TinyAgri capa a capa.
    - **Decisión del equipo:** motor de referencia o kernels propios con la aritmética Q31 de TFLite.
- [ ] **A revisar con el orden científico:** analizar la recuantización de los modelos originales es Fase I; cargarlos en motores Rust es Fase II. **Bloque aprobado antes del orden: compatibilidad y recuantización de los TFLite** (33 sin motor Rust que los cargue; 2 de Nano-U difieren por el redondeo de la recuantización). Restos de V8 sin cambios de runtime: revisión de `LazyIm2col` (16 % de `OptMatMul` en `panel_bytes`) y del empaquetado C2f; réplicas del perfil con el sistema en reposo.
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
- [~] Corrección del desempate del planificador, separando el greedy genérico del de TFLM: PR #60, en revisión.
- [ ] Kernels de ESP-NN (C/D): despacho revisado; bucles Xtensa y recuantización sin verificar; 137 capas con escala < 2^-32 (¿canales muertos?).
- [ ] Inferencia por parches de MCUNetV2 (E): corregir la simulación, reproducir 1372/172 kB y explicar el 95/2288 frente a TinyEngine.
- [ ] Arquitecturas sin A/B (universo del PR #56): VGG-Tiny/MobileNet-Tiny (#17), MCUNetV2 M4/H7/L (#16), MCUNet+YOLOv2 (#6) y MobileNetV1 RGB (#2).
- [ ] Etapa F en host: consultar antes al usuario.
- [~] Kernels de ESP-NN (C/D): PR #61 en revisión (despacho, bucles, recuantización bit a bit, SLBC frente a PIE).
- [~] Inferencia por parches de MCUNetV2 (E): PR #62 en revisión (1372/172 kB reproducidos; 2206/2288 con TinyEngine).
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
4. Hecho el 2026-12-06, con el firmware esp-hal `neuroyams-lab-fw` (`results/neuroyams-lab/2026-12-06-validacion-placa/enlace.csv`): el caudal y la latencia del enlace USB por tamaño de trama, de 16 B a 16 KB, en los modos `parada_y_espera` y `rafaga` y con `ECO`. Era el siguiente paso del plan anterior: flashear `firmware/neuroyams-lab-fw/dispositivo` y medir con *Medir enlace*.
5. Cuando 1chan valide un modelo (tras la Fase II y con la aprobación del equipo):
    - actualizar `lab/modelos/<id>.json` a `validado`;
    - si procede, incorporar su motor al firmware mediante el trait `Motor`, sin intérprete propio y sin modificar los runtimes originales.
