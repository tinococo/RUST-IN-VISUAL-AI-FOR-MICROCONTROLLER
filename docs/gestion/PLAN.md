# NEUROYAMS: actividades pendientes

Actualizado: 2026-12-05 (Claude Code). Leyenda: [ ] pendiente, [~] en curso o sin confirmar, [x] hecho. El agente responsable se indica entre paréntesis cuando ya existe trabajo previo.

## P1. Cerrar TinyissimoYOLO V8 (Issues #14, #15 y #18)

- [x] Puntos 1–8 de la Fase 4: rama `investigacion/tinyissimo-v8-runtime-medido` (Astra + Claude).
- [ ] **Pad sin doble copia** (cambio de runtime, en una rama propia): copiar `tract-core 0.21.20` en `vendor/`, aplicar `[patch.crates-io]`, escribir en `Tensor::zero_aligned` / `uninitialized` sin `ArrayD` y remedir con `memoria_runtime` (fases + traza). Criterio: 8064 valores y 128 intermedias sin errores; comparar el crecimiento con 822 004 B (simulado: 543 252 B).
- [ ] Padding implícito en im2col: estudiar si `LazyIm2col` admite padding y cuánto ahorraría (278 784 B por cada Pad vivo).
- [x] Muestreo de CPU sin instrumentación (ETW con xperf y muestreador propio) de V8, V1, V1-small y V5, con explicación por operador: PR #55 (Claude). Kernel 16×6 decompilado con Ghidra vía REA (8 GB de heap): confirma el desensamblado de Capstone.
- [ ] Opcional: `/Brepro` para obtener un archivo binario idéntico.
- [ ] ELF Xtensa LX7 del mismo modelo (si es viable con Tract y `no_std`; si no, documentar el bloqueo) y desensamblado con `xtensa-esp32s3-elf-objdump`.
- [ ] Medición física en ESP32-S3: RAM interna/PSRAM por región, stack y ciclos. Requiere el hardware del operador.

## P2. Trabajo de Astra sin confirmar (coordinar antes de tocarlo)

- [x] `investigacion/simulacion-arena-v8`: PR #47.
- [x] `investigacion/variantes-tinyissimo-v1-v5`: PR #46. Perfil de runtime por variante en host: PR #55.
- [ ] `investigacion/auditoria-elegibilidad-visual`: preguntar al usuario o a Astra cuál era su objetivo.

## P2b. Siguiente bloque experimental (Claude)

- [~] Validación en Rust de los TFLite (PR #53, llevado a `main` por el PR #54): ningún motor Rust probado valida los modelos entrenados. Pendiente:
    - Casos adicionales: nulo, mínimo y máximo, constante, patrones, varias semillas e imagen real.
    - Nano-U TinyAgri capa a capa.
    - **Decisión del equipo:** motor de referencia o kernels propios con la aritmética Q31 de TFLite.
- [ ] **Siguiente bloque aprobado: compatibilidad y recuantización de los TFLite** (33 sin motor Rust que los cargue; 2 de Nano-U difieren por el redondeo de la recuantización). Restos de V8 sin cambios de runtime: revisión de `LazyIm2col` (16 % de `OptMatMul` en `panel_bytes`) y del empaquetado C2f; réplicas del perfil con el sistema en reposo.
- [ ] MCUNetV2 por parches: formulación del compromiso entre memoria y cómputo (§3.1-3.2 de [16]) y simulación reproducible con `PatchBasedUtil.py` de TinyEngine como referencia.
- [ ] Propuestas del PR #55 (SiLU fusionada, `Softmax` sobre eje contiguo, `Resize` ×2 por bloques): **esperar la aprobación del equipo**; validar con las 8064 salidas y las 128 comparaciones intermedias.
- [ ] Experimentos A–E (ver `auditoria-politicas-memoria.md`): **esperar la aprobación del equipo** antes de tocar cualquier runtime.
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

## P3. Fase 3: otros modelos (en orden; inventario en `handoff/inventario-upstream.csv`)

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

## 2026-12-06 — NEUROYAMS LAB (3chan)

1. Hecho: protocolo USB v1, simulador, aplicación de escritorio, firmware aislado, pruebas y documentación (Issue #65, PR pendiente de revisión).
2. Siguiente, con autorización y la placa libre: flashear `firmware/neuroyams-lab-fw/dispositivo` y medir el caudal y la latencia del enlace USB por tamaño de trama con *Medir enlace*. Registrar el commit del firmware y las versiones.
3. Cuando 1chan valide un modelo:
    - actualizar `lab/modelos/<id>.json` a `validado`;
    - si procede, incorporar su motor al firmware mediante el trait `Motor`, sin intérprete propio y sin modificar los runtimes originales.
