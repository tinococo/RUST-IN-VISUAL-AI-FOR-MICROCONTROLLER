## Estado final (2026-12-14)

- **Investigación:** las Fases I, II y III están cerradas para ColabNAS-k2-c3, WV-Anas-Benalla y WV-Benx13. El Rust optimizado v5 es bit a bit igual a TFLM + ESP-NN y más rápido en los tres modelos (−5,9 %, −3,1 % y −59,5 %). Detalle en `docs/fase2/estado-fase2-fase3.md` §7.5-§10 y en el diario del 2026-12-14.
- **Alcance del artículo:** termina en la clasificación con Wake Vision. La detección y el conteo de personas (MOT17, detectores, preprocesado RGB del puente) quedan fuera.
- **Placa:** la imagen de referencia es **B3-v5**, SHA-256 `82436cf0f978c605e126b320c1e82ce7247e2cc64efc49e848c9ef1b6ef28939`, en `respaldos-flash/2026-12-14-lab-b3v5/flash-referencia-lab-b3v5.bin`. Tras cada sesión en la placa se restaura esa imagen y se verifica el SHA. Sustituye a B3-v2.
- **Repositorio:**
    - en GitHub y en local solo queda la rama `main`;
    - el 2026-12-14 se quitaron los 28 worktrees y las 41 ramas locales restantes, ya fusionadas o fuera del alcance final;
    - antes se respaldaron en `respaldos-git/2026-12-14-cierre/`: `todas-las-ramas.bundle` (las 42 ramas) y un `.tar`/`.diff` por worktree con los cambios sin commit, entre ellos el trabajo de detección sin publicar (`implementacion/prepro-puente`, `implementacion/lab-rgb-placa`, `experimento/carrera-puente` e `investigacion/preparar-detectores-placa`);
    - para recuperar una rama: `git fetch <bundle> <rama>:<rama>`.
- **Manuscrito:** se mantiene fuera de este repositorio público hasta que se apruebe su publicación (`paper/README.md`). Sus figuras se regeneran con `results/graficas-matlab/graficas_neuroyams_en.m`.

> **Nota del 2026-12-12:** este traspaso conserva el historial hasta el 2026-12-04. El estado vigente está en `docs/gestion/nueva-direccion-lab.md` y en `docs/fase2/estado-fase2-fase3.md`.

# NEUROYAMS: transferencia entre agentes (Codex «Astra» ↔ el agente de apoyo)

Actualizado: 2026-12-04 (tarde, etapa 2), por el agente de apoyo (Opus 5.5). Normas obligatorias: `RUST-IN-VISUAL-AI-FOR-MICROCONTROLLER/AGENTS.md`. Pendientes en `PLAN.md` y herramientas en `ENVIRONMENT.md`. Los logs completos están en `handoff/` y en `results/` de cada rama.

## Estado científico consolidado (en `main`, PR #41–#44)

- TinyissimoYOLO V8, FP32, 128×128, pesos **sin entrenar**: 23 bloques, 313 nodos ONNX, 399 tensores, 839 392 parámetros y 44 901 120 MAC de convolución. Pico lógico de activaciones: 786 432 B (768 KiB) en la primera SiLU.
- Validación en Rust con Tract: 8064 valores dentro de tolerancia (atol 1e-4, rtol 1e-3) frente a ONNX Runtime y PyTorch, con una entrada sintética.
- Escalabilidad host de 96 a 256 px (PR #43). Cinco kernels x86-64 alcanzados con breakpoints (PR #44).
- Controles: BloodMNIST lineal y MobileNet V1, que tiene un fallo numérico registrado sin corregir. No son objetivos principales.

## Esta sesión: rama `investigacion/tinyissimo-v8-runtime-medido` (worktree principal)

Astra midió y el agente de apoyo completó, documentó y publicó: **PR #45** (commits `28baadf` de Astra y `a14b29b` del agente de apoyo), en el tablero como «In review», con comentarios en los Issues #14, #15 y #18. integrado en `main`. Nuevos resultados, todos de host x86-64:

1. **Build reproducible:** `.text` idéntica (13 255 168 B). Solo difieren 28 B: sellos de tiempo y GUID del PDB (`results/runtime/runtime-v8/compilacion/comparacion-pe.txt`).
2. **Grafo de Tract:** 547 nodos, 435 evaluados. Cada Conv se ejecuta como `Pad`→`LazyIm2col`→`OptMatMul`. Validación intermedia: 128/128 dentro de tolerancia.
3. **Memoria:** heap base en inferencia de 5 303 944 B y pico de 6 125 948 B (**+822 004 B**). El pico está en `/model.1/conv/Conv.pad`, no en la SiLU: Tract ya escribe el `Mul` sobre la `Conv`. Causa verificada en el código fuente de `tract-core 0.21.20`: `Pad::eval_t` crea un `ArrayD` y `Tensor::from_datum` lo copia, de modo que coexisten dos copias de 278 784 B. Una simulación sin ese temporal (no es una medición) da +543 252 B.
4. **Tiempo:** Tract 4,750 ms frente a ORT 2,158 ms de media (1 hilo, 300 observaciones). En el perfil instrumentado, el Softmax del DFL es 10× más lento que en ORT y los `Resize` ocupan el 13 %. Falta confirmarlo con WPR.
5. **C2f 4 y 6:** 730,7 µs frente a 501,3 µs de mediana, con la misma carga en MAC. Empaquetado del 11 % frente al 8 %.

## Estado de GitHub (2026-12-04, tarde)

- **En `main`:** #45 a #49, #50 (revierte #48) y #51 (navegación de MkDocs). El PR #48 está **revertido**: no restaurarlo; su evidencia está en `evidencia/pr48-a19021f/`, extraída con `git archive`.
- **Abierto: PR #52**, rama `investigacion/auditoria-tinyai-etapa2`, worktree `neuroyams-etapa2`, «In review». Contiene:
    - Inventario físico (`results/modelos/inventario-modelos/`) y adquisición reproducible (`scripts/vision/adquirir_modelos.py`).
    - Verificación de las 20 referencias (`docs/literature/verificacion-20.md`) y `references.bib`.
    - Auditoría de políticas con el planificador real de TinyEngine (`docs/model-analysis/auditoria-politicas-memoria.md`).
    - Matriz de estado (`docs/model-analysis/estado-modelos.md` y `docs/model-analysis/matriz-estado-modelos.md`).
- Las 20 referencias están en `docs/literature/seleccion-20.{md,csv}` (PR #49). La tabla de 40 no las sustituye.
- **Abierto: PR #53**, apilado sobre #52, rama `investigacion/validacion-rust-tflite` en el mismo worktree `neuroyams-etapa2`:
    - MicroFlow no admite ninguno de los 35 TFLite; `tract-tflite` 0.21.20 no carga ninguno y 0.23.11 solo Nano-U.
    - Nano-U difiere por el **redondeo de la recuantización**: Tract coincide con el redondeo al más cercano del producto real, y TFLite con el camino Q31 de doble redondeo, ambos en 14 400 de 14 400 valores de la primera capa.
    - El crate aislado `firmware/tflite-validacion` se compila con `CARGO_TARGET_DIR=%TEMP%/neuroyams-tflite-target-023`.

## Hallazgos vigentes (etapa 2)

- **TinyEngine:** su «kB» publicado es KiB del total arena + im2col + kernel (`GeneralMemoryScheduler.py:355`). La simulación corregida (`convencion_tinyengine` en `analizar_tflite.py`) reproduce byte a byte su arena en los 17 modelos que planifica. Es una equivalencia entre planificadores, no una medición.
- **Supuestos de TinyEngine:** padding simétrico `k//2` sin leer `paddings`; depthwise in situ sin comprobar otros lectores; `QUANTIZE`, `DEQUANTIZE` y `RESHAPE` omitidos (`SKIP_OPs`).
- **Excepciones en los modelos:** los `PAD` de MicroNets son de canales (antes de `ADD`). MobileNetV2-WV tiene `PAD` asimétricos.
- **Hallazgo de V8 que sigue vigente:** el `Pad` de Tract duplica la copia (PR #45).
- **Experimentos A–E de runtime:** diseñados y **pendientes de aprobación del equipo**; no se modificó ningún runtime.

## Fuentes

- **Modelos:**
    - Descargados en `upstream/mcunet-release/` y `upstream/mlzoo-micronets/`, cada uno con su `procedencia.csv`. ML-zoo se trasladó a `Arm-Examples/ML-zoo`.
    - ONNX de V1, V1-small y V5 en `modelos-generados/tinyissimo/`, fuera de git: TinyissimoYOLO no tiene `LICENSE`.
- **Artículos:**
    - PDF en `literatura/pdf/` (fuera de git) e índices en `literatura/indice/`.
    - MDPI responde 403 a la descarga automatizada: #1, #2, #3, #4, #13 y #19 requieren descarga manual del usuario.
- **Bloqueados:**
    - STResNet/STYOLO: licencia SLA0044.
    - MCUBench: sin fuente oficial; Software Heritage no tiene el origen y Wayback devolvió 502.

## Decisiones vigentes

- Los cambios de runtime van separados de los de arquitectura. No modificar todavía arquitecturas originales.
- No extrapolar tiempos host a MCU. Distinguir memoria teórica, asignaciones reales, memoria del proceso y RAM física del ESP32-S3.
- Logs públicos: sin el `PATH` local (`sanear_logs.py`). Los originales quedan en local y se registran sus SHA-256.
- Identidad Git: no configurada en el equipo. Se usa la noreply de `tinococo` con `git -c user.name=... -c user.email=...` (ver `ENVIRONMENT.md`).
- El historial de sesiones de Codex **no se consultó**; si hace falta, pedir permiso al usuario para un archivo concreto.
- La selección definitiva de arquitectura, dataset y hardware requiere aprobación del equipo.

## Cierre de la sesión del 2026-12-04 (agente de apoyo)

- **Hecho:** recuperación del contexto, auditoría de herramientas (sin instalaciones), inventario de upstream, puntos 1–9 de V8 en host, PR #45, Issues y tablero, MkDocs strict correcto.
- **No hecho:** Fase 3 (otros modelos) más allá del inventario; ramas de Astra en P2; ningún cambio de runtime.
- `firmware/host-smoke/Cargo.lock` sigue sin versionar: es ajeno a este tema y procede del Issue #16.

## Para continuar

Leer `PLAN.md` (prioridad P1) y `git -C RUST-IN-VISUAL-AI-FOR-MICROCONTROLLER log --oneline -3`. Antes de editar un worktree de otro agente, comprobar con `git status` que no tenga cambios recientes.

## Estado al 2026-12-05, cierre (agente de apoyo): bloque aprobado «V8 en profundidad»

- **En `main`:** #52 y #54 (contenido del #53). Ya no se apilan PR: cada uno se abre contra `main`.
- **Abierto: PR #55**, rama `investigacion/v8-ingenieria-inversa-profunda`, worktree `neuroyams-etapa2`, «In review» en el tablero. Contiene:
    - El análisis `docs/model-analysis/tinyissimo-perfil-sin-instrumentar.md` y el diario del 5 de diciembre.
    - Los dos crates `firmware/muestreador-cpu` y `firmware/perfil-tinyissimo`.
    - Seis scripts en `scripts/vision/` y los resultados en `results/runtime/perfil-muestreo/`.
- **Issues:** comentados #12 (metodología), #14, #15 y #18.
- **Dashboard:** latencia, memoria, kernels y ensamblador de las cuatro variantes de TinyissimoYOLO pasan a «parcial» (solo host).
- **Hallazgos (host x86-64, núcleo P; no extrapolar al MCU):**
    - **Coinciden las dos fuentes de muestreo.** `OptMatMul` 50,9 %, `Resize` 15,4 %, `Softmax` 12,4 %, `Pad` 7,0 % (ETW); el muestreador propio difiere como máximo 1,4 puntos.
    - **El perfil instrumentado del PR #45** (medianas: 51,7 / 13,3 / 10,6 / 7,8 / 7,7 / 3,5) infla los operadores con muchos nodos. Las cifras «52,5 / 13,0 / 10,0 / 7,2 / 6,8 / 3,4» de la versión anterior de este archivo no se pudieron reproducir y se sustituyeron por las medianas.
    - **`Resize` y `Softmax`:** iteradores `IxDyn` genéricos, no aritmética. `Pad`: tres escrituras y 37 % de tiempo de kernel por fallos de página. SiLU: copia por `Rc` compartido. `OptMatMulPack`: asignador LFH.
    - **Memoria del host:** el heap de Windows hace `DECOMMIT`/`COMMIT` en cada inferencia. `mimalloc` quita entre el 12 % y el 17 % de la latencia de host.
    - **Núcleos E:** sin afinidad, 7,11 ms frente a 4,80 ms.
- **Ghidra/REA:**
    - `inspect-pe-unwind-ranges` funcionó: los kernels `fma_*` no tienen `.pdata`.
    - Con el heap de Java por defecto de REA (2 GB), Ghidra se quedó sin memoria. Con `GHIDRA_HEADLESS_MAXMEM=8G`, `decompile` funcionó en 9,3 min. Reconstruyó el kernel 16×6 como un intérprete de las 29 operaciones `FusedKerSpec`, con el bucle `AddMatMul` de 12 acumuladores, lo que confirma a Capstone. Ver `results/runtime/perfil-muestreo/v8-r1/ghidra/LEEME.txt`.
    - Ghidra no crea funciones en los kernels sin `.pdata`: usar `decompile` (decompilación al vuelo), no `instructions`. El snapshot `--snapshot %TEMP%/neuroyams-rea/v8-snapshot` puede reutilizarse.
- **No hecho:**
    - Réplicas con el sistema en reposo (hubo carga ajena).
    - Contadores de hardware (no hay acceso).
    - Revisión de `LazyIm2col::panel_bytes` (16 % de `OptMatMul`).
    - Ningún cambio de runtime ni de arquitectura.
- **Siguiente (aprobado por el usuario):** compatibilidad y recuantización de los TFLite (ver `PLAN.md`, P2b). Las propuestas de optimización del PR #55 y los experimentos A–E esperan la aprobación del equipo.
- **Para Astra:**
    - Para perfilar otro ONNX: `NEUROYAMS_AFINIDAD=0xFFF sh scripts/vision/perfilar_modelo.sh <nombre> <onnx> <entrada.f32> results/runtime/perfil-muestreo/<nombre>-r1`, desde una consola de administrador si se quiere ETW (`SIN_ETW=1` si no).
    - Compilar antes los dos crates en sus `CARGO_TARGET_DIR`; ver `ENVIRONMENT.md`.

## Estado al 2026-12-05, noche (agente de apoyo): universo de arquitecturas y etapa «todas las arquitecturas»

- **Órdenes del usuario:**
    - Pausar el intérprete INT8 y la evaluación TFLite.
    - Revisar los 20 papers y definir el universo de arquitecturas.
    - Continuar autónomamente con la ingeniería inversa A–F de todas las arquitecturas identificadas, salvo las variantes de TinyissimoYOLO ya estudiadas.
    - No crear HTML ni dashboards nuevos sin autorización. Usar Markdown, CSV, JSON, SVG y LaTeX.
- **PR #56** (`investigacion/universo-arquitecturas`, «In review», Issue #5 comentado). Contiene:
    - `docs/model-analysis/universo-arquitecturas.md`, `results/modelos/universo-arquitecturas/*.csv` y `scripts/literature/universo_arquitecturas.py`.
    - Clave: 13 papers con arquitecturas visuales. El control MobileNet V1 es el `person_detect` de TFLM (hash verificado) y la base ejecutada de los papers #7, #8, #11 y #20. El #14 no evalúa TinyissimoYOLO V5 ni V8.
    - Faltan EtinyNet (`aztc/EtinyNet`, MXNet, sin licencia), LeNet-5 de Ariel-ML (MLIR) y BU-Net. MCUBench y MCU-MixQ están bloqueados.
- **PR #57** (`investigacion/reconstruccion-arquitecturas`, «In review», Issue #6 comentado). No depende del #56. Contiene:
    - `scripts/vision/reconstruir_arquitectura.py` y `results/modelos/reconstruccion-arquitecturas/`.
    - Configuraciones JSON oficiales de MCUNet en `upstream/mcunet-release/configs`, con SHA-256 en `procedencia.csv`.
    - Clave: 14/14 modelos iguales a la configuración oficial; $P_{TFLite} = P_{PyTorch} - \sum C_{BN}$ exacto; redundancia verificada por firma; `PAD` nulos en MCUNet (27–43); la convolución 1×1 concentra el 76 % de los MAC.
    - Abierto: MicroNet-VWW-2, con Mops +18,6 %, y los canales del decoder de Nano-U frente a su Tabla I.
- **Conflictos previstos:** ninguno entre #55, #56 y #57. #57 toca `estado_modelos.py` lejos de las funciones que cambia #55, y su entrada de navegación está separada de la del #56.
- **`estado_modelos.py`:** ya no escribe el HTML salvo con `--html`.
- **Siguiente:** etapas C y D de los kernels INT8 compartidos: 1×1 (GEMM), depthwise k×k, recuantización Q31 y `ADD` con reescalado. Referencias: TFLM (`upstream/tflite-micro@c30ea54c`) y ESP-NN para Xtensa, con `xtensa-esp32s3-elf-gcc`/`objdump` de `ENVIRONMENT.md`.
- **Actualización (2026-12-05, cierre por límite de uso):**
    - El PR #57 tiene un segundo commit, `3c268e8`: BU-Net con 12 850 472 parámetros, que coinciden con el paper; el decoder de Nano-U resuelto por el preset; y EtinyNet, cuyo checkpoint «imagenet» resulta ser un detector SSD.
    - El subagente de ESP-NN (despacho, desensamblado Xtensa y recuantización) se **detuvo sin terminar**. Sus archivos parciales, si existen (`scripts/vision/despacho_esp_nn.py`, `results/runtime/kernels-esp-nn/`, `docs/model-analysis/kernels-esp-nn.md`), están sin revisar ni commitear en el worktree `neuroyams-etapa2`. Hay que revisarlos o rehacer la tarea antes de usarlos.
    - ESP-NN se clonó en `upstream/esp-nn@9f16d67` (Apache-2.0).
- **Actualización (2026-12-05, continuación tras el límite):**
    - PR #57, nuevos commits:
        - `a4cebf4`: validación manual de MicroNet-VWW-2 con la Figura 6(b) y de Nano-U con `create_nano_u`.
        - `f1918cd`: TinyissimoYOLO original (#14), 18 configuraciones. Parámetros: 14 de 18 exactos; los 4 restantes llevan el mismo desfase de +17 280. MAC coherentes con ciclos × MAC/ciclo.
    - Subagentes en marcha, que escriben sin git en `neuroyams-etapa2`, en la rama del #57:
        1. **Despacho ESP-NN por capa:** `scripts/vision/despacho_esp_nn.py`, `results/runtime/kernels-esp-nn/rutas-*.csv` y `docs/model-analysis/despacho-esp-nn.md`.
        2. **Bucles Xtensa y recuantización:** `results/runtime/kernels-esp-nn/{desensamblado,bucles-internos.csv,recuantizacion-comparacion.csv}`, `scripts/vision/emular_recuantizacion_esp_nn.py` y `docs/model-analysis/kernels-esp-nn.md`.
        3. **Inferencia por parches** (MCUNetV2, contraste con TinyEngine y MbV2 frente a 1372/172 kB): `scripts/vision/{planificar_parches_tinyengine,simular_parches}.py`, `results/runtime/inferencia-parches/` y `docs/model-analysis/inferencia-por-parches.md`.
    - No cambies de rama ese worktree mientras escriban: leen los `capas.csv` del #57.
    - Al terminar, publicar dos PR temáticos contra `main`: kernels ESP-NN (C/D) y parches (E).
- **Actualización (2026-12-05, tarde):**
    - **PR #58** (`investigacion/empaquetado-slbc`, worktree `neuroyams-slbc`), «In review»: condiciones de exactitud de SLBC (MCU-MixQ, #17), crate aislado `firmware/slbc-empaquetado` con 5 de 5 pruebas y tabla de 512 configuraciones.
    - **PR #56:** commit `b7e3cb7`, con el estado analítico de EtinyNet, TinyissimoYOLO original y BU-Net.
    - **Despacho de ESP-NN:** terminado y revisado (citas comprobadas). S7 queda verificado con `upstream/esp-tflite-micro@131773e6`, clonado de forma parcial (solo `kernels/esp_nn`, Apache-2.0). Se publicará junto con el análisis de bucles y recuantización cuando este termine.
- **Coordinación entre agentes (2026-12-06):**
    - 3chan (esta sesión) coordina por canal entre agentes. Instrucciones comunes en `INSTRUCCIONES-AGENTES.md`.
    - 1chan (worktree `CLAUDE1-WORKSPACE`) toma, con autorización del usuario, la etapa E «Arena de TFLM con los scratch de ESP-NN» en la rama `investigacion/arena-tflm-esp-nn`. Lee `neuroyams-etapa2` sin escribir en él.
    - Los subagentes de 3chan para bucles/recuantización y parches están parados a petición del usuario. Su trabajo parcial está en `neuroyams-etapa2`.
- **1chan, etapa E terminada (2026-12-05, hora local):**
    - **PR #59** (`investigacion/arena-tflm-esp-nn`, commit `eb50e46`, worktree `CLAUDE1-WORKSPACE`), «In review» en el project 4. Comentarios en los Issues #15 (actividad) y #6 (defecto).
    - **Método:** se compilan en el host, con clang, los getters de scratch de ESP-NN 1.6.0 y `greedy_memory_planner.cc` original. Los shims están en `scripts/vision/arena_tflm_esp_nn_{scratch.c,planner.cc}`. El greedy en Python coincide con el C++ en 18 modelos × 4 escenarios. Reproducción: `../.tflite-venv/Scripts/python.exe -I scripts/vision/arena_tflm_esp_nn.py` (unos 9 s).
    - **Resultado (simulación en host, no medición):**
        - en 9 modelos el scratch no cambia la arena (pico en un `PAD`);
        - en 9 la fija una depthwise s16, hasta ×2,71 en micronets-vww3 (de 71 680 a 194 032 B) y ×2 en Nano-U;
        - con scratch, el sobrecoste del greedy es 0;
        - la caché de 32 KB o 64 KB no cambia nada.
    - **Pendiente:** corregir el desempate de `arena_greedy` en `analizar_tflite.py` en un PR aparte (+18 912 B en mcunet-in3), medir `arena_used_bytes()` en el ESP32-S3 y estimar la cola persistente.
- **1chan, investigador principal desde el 2026-12-05 (3chan solo supervisa por canal entre agentes):**
    - Los PR #55-#59 están integrados en `main` (`b33e532`).
    - **PR #60** (`investigacion/desempate-planificador-tflm`, commit `ea965c5`), «In review»:
        - `planificador_tflm.py` compartido;
        - `arena_greedy_alineada_B` se conserva como greedy genérico y se añade `arena_tflm_B`, que coincide con el C++ de TFLM en 35/35 modelos;
        - cambian mcunet-in3 (+18 912 B) y micronets-vww3 en sus dos versiones (+512 B);
        - revisión pedida a 3chan.
    - **Siguiente:** PR de kernels ESP-NN (C/D) a partir de los archivos sin commit de `neuroyams-etapa2`, que se copian sin tocar ese worktree. Después, el PR de parches de MCUNetV2 (E).
- **1chan, 2026-12-05 (continuación):**
    - **PR #60:** APROBADO por 3chan.
    - **PR #61** (`investigacion/kernels-esp-nn`, `221768a`), «In review»: despacho, bucles Xtensa y recuantización de ESP-NN.
        - Proceso reproducible byte a byte.
        - **74 canales con escala de peso negativa en mcunet-in3**, que el despacho contaba como anulados; corregido: 2150 canales en 126 capas, todos con salida = zp.
        - Recuantización bit a bit igual a TFLM en los 117 703 canales de los 18 modelos (análisis + emulación).
        - Comparación estática de SLBC con PIE.
        - Revisión pedida a 3chan.
    - **Siguiente:** inferencia por parches de MCUNetV2 desde `neuroyams-etapa2` (`simular_parches.py`, `planificar_parches_tinyengine.py`, `results/runtime/inferencia-parches/`, `inferencia-por-parches.md`). Según 3chan tiene errores: 95/2288 casos frente a TinyEngine y la MbV2 4×4 da 196-309 kB en lugar de 172.
- **1chan, 2026-12-05 (cierre de bloque):**
    - **PR #62** (`investigacion/inferencia-parches`, `32cadd2`), «In review»: inferencia por parches de MCUNetV2.
        - Corte correcto en el paso 15 (el bloque 0 es el stem).
        - MbV2 reproduce 1372/172 kB, el parche de 75² y 130 M MAC (+42 %).
        - Contraste con TinyEngine: de 95 a 2206 de 2288 en bytes vivos, con seis convenciones emuladas.
        - `simulacion.csv.gz` determinista.
        - Revisión pedida a 3chan.
    - **#17 MCU-MixQ:** la API del repositorio anónimo redirige a `github.com/blacknickwield/MCU-MixQ` (`88dfff9d`, sin licencia).
        - `MixQTinyVGG` (CIFAR-10, 32×32) tiene 1 185 482 parámetros y 152,8 M MAC, y **no** coincide con la VGG-Tiny de la Tabla I (584,65 KB de Flash, 51,93 KB de pico, 3,7 M ciclos).
        - MobileNet-Tiny no está en el repositorio.
        - Pendiente de documentar en una rama nueva, con revisión pedida a 3chan.
    - **Esperan veredicto de 3chan:** PR #61, PR #62 y #17.
    - **PR #63** (`investigacion/mcu-mixq-vgg-tiny`, `9e9b4b4`), «In review»: VGG-Tiny del #17 no reproducida y MobileNet-Tiny sin artefacto. La regeneración del universo también pone al día `estado_ingenieria_inversa` (7 filas desfasadas tras el #57).
    - **Siguientes candidatos:**
        - memoria persistente y temporal de TFLM (cola persistente: `TfLiteEvalTensor`, datos por operador, multiplicadores por canal; tablas temporales de `Prepare`);
        - #6 MCUNet+YOLOv2 y #2 MobileNetV1 RGB (sin artefactos: solo cotas desde el texto);
        - MCUNetV2 M4/H7/L (#16, sin artefacto).
    - **Pendiente con el usuario:** etapa F en host (estaba en pausa) y el PDF del paper #1.
- **1chan, 2026-12-06:**
    - 3chan se reinició (peer `aup8on31`): se restableció el contacto y el protocolo de supervisión.
    - **Veredictos de 3chan:**
        - #61: APROBADO; añadida la cita del doble redondeo (`4d4d56a`).
        - #62: CORREGIR una frase; corregida (`d7cac35` y descripción del PR), a la espera de su confirmación.
        - #63: APROBADO; formulación precisada (`82e70d5`).
    - **Worktree auxiliar** `NEUROYAMS-LAB/CLAUDE1-AUX` para las correcciones, mientras el subagente usa `CLAUDE1-WORKSPACE` (rama `investigacion/arena-tflm-persistente`). Retirarlo con `git worktree remove ../CLAUDE1-AUX` cuando ya no haga falta.
    - Memoria persistente y temporal de TFLM: subagente reanudado tras el límite de uso; tiene orden de publicar la rama y abrir el PR.
    - **3chan aprueba #60, #61, #62 y #63.** Ninguno está integrado: integrarlos en `main` requiere la autorización explícita del usuario.
    - Memoria persistente y temporal de TFLM (Issue #15): commit `c14c6d0` en `investigacion/arena-tflm-persistente` (CLAUDE1-WORKSPACE), basada en origin/main. **Sin publicar**: el clasificador de permisos denegó `git push`, así que no hay PR, ni tablero, ni comentario en #15. Resultado: en los 18 modelos, arena mínima estimada = head de la etapa E + cola persistente (7 900-151 000 B; 4,3-46,9 % de la arena; los multiplicadores por canal son el 30-85 % de la cola). Simulación en host, sin medición en el ESP32-S3. Pendiente: autorización del usuario para el push y el PR, revisión de 3chan y medición de `arena_used_bytes()`.
- **1chan, 2026-12-06 (2):**
    - **PR #64** (`investigacion/arena-tflm-persistente`, `c14c6d0`), «In review»: cola persistente y memoria temporal de TFLM. Verificado por reproducción; 3chan lo aprueba como simulación y sus dos comprobaciones ya estaban cubiertas en el documento.
    - **Papeles nuevos, por orden del usuario:** 3chan construye NEUROYAMS LAB (worktree `neuroyams-lab-app`) y ya no supervisa; 1chan hace toda la investigación. Hay que avisar a 3chan por peers antes de usar la placa y al liberarla.
    - **Placa ESP32-S3** en COM12 (USB-Serial-JTAG, MAC `ac:27:6e:aa:e9:1c`, 16 MB de Flash). Lleva `vision_bench.rs` del 29-11: 800/800 PASS y 3071 µs, impreso una sola vez al arrancar. Para ver la salida: `espflash monitor --port COM12` (Ctrl+R reinicia). Se leyó sin flashear.
    - **Herramientas:** ESP-IDF v5.5.4 completo vía EIM en `C:\Espressif\tools` (entorno: `Microsoft.v5.5.4.PowerShell_profile.ps1`), con QEMU 9.2.2, que emula `esp32s3`.
    - **Siguiente propuesto:** firmware ESP-IDF con TFLM y ESP-NN para medir `arena_used_bytes()`, primero en QEMU y después en la placa con la autorización del usuario. Así se refutan o confirman los PR #59 y #64.
- **1chan, 2026-12-06, limpieza de ramas (orden del usuario):**
    - Los PR #60-#64 están integrados en `main` (`3796e61`). La auditoría blob a blob, que tiene en cuenta los squash merges, confirma que el contenido de las 42 ramas remotas no-`main` está en el historial de `main`. Las excepciones:
        - #48, revertido a propósito por #50;
        - `reconstruccion-arquitecturas`, conservada según la combinación a 3 bandas;
        - `empaquetado-slbc`, idéntica salvo CRLF.
    - **Respaldo verificado** en `respaldos-git/2026-12-06/`: bundle `--all` (70 referencias, clon `--mirror` completo), tar de los archivos sin commit de 4 worktrees, `auditoria-ramas.csv`, `ramas-a-borrar.txt` y `SHA256SUMS.txt`.
    - `delete_branch_on_merge=true` activado en GitHub. MkDocs estricto pasa sobre `main`.
    - **Borrado de las 41 ramas remotas: BLOQUEADO por el clasificador de permisos.** Falta que el usuario lo autorice o lo ejecute.
    - **Lagunas fuera de `main`:**
        - `ENVIRONMENT.md`, `HANDOFF.md`, `PLAN.md` e `INSTRUCCIONES-AGENTES.md`, que están en NEUROYAMS-LAB y no en el repositorio;
        - el proyecto completo del firmware Rust `NEUROYAM` (en el repositorio solo están los `.rs`);
        - la rama local `configuracion/enrutamiento-modelos` (configuración `.claude/` y `CLAUDE.md`, sin PR).

## 2026-12-06 — NEUROYAMS LAB (3chan, el agente de apoyo)

- **Encargo del equipo.** 3chan construye la infraestructura experimental; 1chan sigue con la investigación y la ingeniería inversa. Issue #65.
- **Ubicación.** Worktree `neuroyams-lab-app`, rama `infraestructura/neuroyams-lab`. El PR va contra `main` y no se integra.
- **Contenido:**
    - `lab/` (paquete `neuroyams_lab`, pruebas, `instalar.ps1` y `lanzar.ps1`);
    - `firmware/neuroyams-lab-fw/` (crate de protocolo no_std y binario esp-hal);
    - `docs/lab/` (presentación, manual, protocolo v1 y arquitectura).
- **Entorno nuevo.** `NEUROYAMS-LAB\.lab-venv` con Python 3.11.9, PySide6 6.8.3, opencv-python-headless 4.10.0.84, pyserial 3.5, numpy 1.26.4, pyqtgraph 0.13.7 y pytest 8.4.2. El motor TFLite del host usa `.tflite-venv` como ejecutable, sin modificarlo.
- **Verificado:**
    - `pytest` 47/47;
    - `cargo test` del protocolo 7/7;
    - `cargo +esp build --release` compila;
    - MkDocs strict correcto;
    - inspección real de MCUNet VWW con 94 operadores.
- **Pendiente:**
    - flashear `neuroyams-lab-fw` y medir el enlace USB, que requiere la autorización del equipo y que COM12 esté libre (estaba reservado por 1chan);
    - validar los contratos de `lab/modelos/` (1chan);
    - verificar la normalización de entrada de MCUNet VWW y MicroNet VWW-2.
- **Almacén de ejecuciones:** `NEUROYAMS-LAB\lab-ejecuciones\<origen>\<modo>\`, fuera del repositorio.
- **2026-12-06, arena de TFLM con ESP-NN en el ESP32-S3 (investigador, subagente de 1chan; PR #68, Issue #15):** firmware `firmware/tflm-esp-nn-arena/` (ESP-IDF v5.5.4, esp-tflite-micro 131773e6, esp-nn 9f16d67). En la placa de COM12, `arena_used_bytes()` = `requisito_final_B` del PR #64 y el *head* = `arena_greedy_64K_B` del PR #59, al byte, en mcunet-in0, micronets-vww2-oficial y person-detect-tflm. La salida de ESP-NN es idéntica byte a byte a la referencia. QEMU no emula `ee.vldbc.16`. Respaldo `respaldos-firmware/esp32s3-ac276eaae91c-2026-12-06.bin` (SHA-256 b0adebb9…); firmware original restaurado y verificado (`BENCH_TEST=PASS`). COM12 quedó libre a las 08:21. Los clones de build están en `tmp-mcu/` (fuera del repositorio; se pueden borrar). PR sin integrar.
