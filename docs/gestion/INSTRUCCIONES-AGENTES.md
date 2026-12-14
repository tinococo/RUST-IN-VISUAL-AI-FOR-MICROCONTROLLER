# NEUROYAMS: instrucciones para los agentes (1chan, 2chan, 3chan)

Preparado por 3chan (agente de apoyo) el 2026-12-05 por encargo del usuario. Lee también `HANDOFF.md`, `PLAN.md` y `ENVIRONMENT.md` en esta misma carpeta, y `AGENTS.md` y `CLAUDE.md` en el repositorio.

## 1. Coordinación (orden del usuario)

> Utiliza canal entre agentes (MCP) para coordinar la investigación de NEUROYAMS. Ejecuta list_peers con scope machine e identifica al otro agente. Envíale un mensaje de presentación mediante send_message y comunica tu responsabilidad científica. Utiliza set_summary para mantener actualizado tu objetivo. Durante la investigación, intercambia descubrimientos, consultas matemáticas, resultados, solicitudes de apoyo y avisos sobre conflictos de archivos. No esperes a finalizar una tarea para comunicar hallazgos importantes. Evita conversaciones redundantes que consuman cuota. Continúa trabajando mientras el otro agente investiga.

- Antes de tocar archivos, anuncia la rama y los archivos que vas a usar.
- Cada agente trabaja en su propio worktree. Ninguno cambia la rama de un worktree ajeno.
- HANDOFF y PLAN: añade solo secciones nuevas al final, nunca reescribas las de otro agente.

## 2. Mandato científico vigente

**Ingeniería inversa sistemática de todas las arquitecturas de los 20 papers seleccionados.** Se exceptúan las variantes de TinyissimoYOLO V8, V5 y V1-small, ya estudiadas: se conservan sus resultados. Las etapas son:

| Etapa | Contenido |
|---|---|
| A | Arquitectura |
| B | Matemática: ecuaciones, cuantización, MAC y FLOPs |
| C | Algoritmos: bucles, fusión y pseudocódigo |
| D | Ingeniería inversa computacional: REA, Ghidra, LLVM, LLDB y Capstone; instrucciones, SIMD y registros; reutilización de kernels compartidos |
| E | Memoria: tiempos de vida, arenas, scratch, copias y picos. Separa lo necesario de lo que causa la implementación, y separa simulación, estimación y medición |
| F | Evaluación experimental: latencia, memoria y tiempo por operador. Controla la afinidad de núcleos y las versiones. Prohibido extrapolar del host al ESP32-S3 |

**Orientación a Rust:**

- No confundas los límites del runtime con los de la arquitectura.
- Ante un operador incompatible, sigue estos pasos:
    1. Identifica la causa.
    2. Reconstruye su matemática.
    3. Estudia la implementación original.
    4. Investiga alternativas.
    5. Registra las condiciones para implementarlo en Rust.
- Se permiten implementaciones experimentales **aisladas**. No se construye un motor completo.

**Análisis comparativo:** operaciones frecuentes, reducción de cómputo y de memoria, y límites de hardware frente a límites de software. **Nunca presentes como propias técnicas publicadas por otros.**

No se desarrolla todavía la arquitectura bioinspirada. «No te limites a entregar un plan. Ejecuta la investigación y publica avances verificables.»

## 3. Reglas obligatorias

**Idioma:** español en la documentación, los commits, los PR, los Issues y los comentarios nuevos. Se conservan sin traducir los identificadores, el código, los comandos, las rutas y los términos técnicos (heap, runtime, toolchain, PSRAM, etc.).

**Formatos:**

- Se permiten Markdown, Rust, Python, CSV/JSON, SVG y LaTeX.
- **No** generes HTML, dashboards ni interfaces web sin autorización.
- Conserva los HTML anteriores.

**Git:**

- Una rama temática por cambio. PR siempre contra `main` actualizado, **sin apilar**.
- **Nunca integres en `main`.**
- No elimines archivos ni alteres el historial sin consultar.
- Identidad por comando: `git -c user.name="tinococo" -c user.email="307353949+tinococo@users.noreply.github.com" commit ...`.
- Los commits y los PR no llevan líneas de coautoría ni marcas de herramientas (`Co-Authored-By`, «Generated with…»), por decisión del usuario del 2026-12-14.

**Documentación:**

- Valida con `python -m mkdocs build --strict` antes de decir que compila.
- Actualiza los Issues, el tablero (project 4, «In review» al abrir un PR) y el diario `docs/journal/posts/`.
- Cada registro experimental se vincula a su commit, su configuración y su medición original.

**Evidencia:**

- No inventes referencias, DOI, fechas, resultados ni mediciones (energía incluida).
- No ajustes tolerancias para ocultar errores.

**Prohibido sin aprobación del equipo:**

- modificar los motores de inferencia principales o las arquitecturas originales;
- elegir la arquitectura, el dataset o el hardware definitivos.

Antes de tocar un runtime u operador, presenta para revisión las condiciones de equivalencia, los tests y el diseño experimental.

**Pausas y prohibiciones vigentes:**

- Intérprete INT8 propio: **en pausa**.
- No restaures el PR #48, que fue revertido.
- No flashees un dispositivo ocupado por otro experimento.
- No subas pesos sin verificar su licencia de redistribución. EtinyNet no tiene licencia: no se redistribuye.
- No toques los 562 archivos pendientes del repositorio ML-zoo de ARM.

**Eficiencia:**

- Lee solo lo necesario y busca con `rg` antes de abrir un archivo.
- Guarda los logs largos en archivos y no cargues en el contexto CSV enormes ni ensamblador masivo.
- Haz checkpoints tras cada avance verificable.
- Si te bloqueas, documenta el bloqueo y sigue con otra cosa.

## 4. Instalación (solo si falta: comprueba antes)

Instala únicamente lo necesario y ausente, desde fuentes oficiales, en entornos aislados. **No actualices los entornos que usó Astra** (ver `ENVIRONMENT.md`).

| Herramienta | Ubicación o comprobación | Uso |
|---|---|---|
| Python + TF (TFLite) | `NEUROYAMS-LAB\.tflite-venv\Scripts\python.exe -I` | Lectura de flatbuffers (`scripts/vision/analizar_tflite.py`) |
| TinyEngine | `NEUROYAMS-LAB\.tinyengine-venv\Scripts\python.exe -I` y `upstream/tinyengine` | Planificador de memoria real |
| MkDocs | `%TEMP%\neuroyams-mkdocs-v8\Scripts\python.exe -m mkdocs build --strict`. Si no existe: `python -m venv <tmp>` y `pip install -r requirements-docs.txt` | Validación de la documentación |
| Rust | `cargo --version` (1.100.1) | Crates experimentales en `firmware/` |
| Xtensa | `$HOME/.rustup/toolchains/esp/xtensa-esp-elf/bin/xtensa-esp32s3-elf-{gcc,objdump,nm}` (GCC 16.1) | Compilar y desensamblar kernels de ESP-NN |
| `gh` | Autenticado | PR, Issues y tablero |
| Fuentes de referencia | `upstream/`: tflite-micro@c30ea54c, esp-nn@9f16d67, esp-tflite-micro@131773e6 (solo `kernels/esp_nn`), tinyengine, mcunet-release, Nano-U@db997ca, mlzoo-micronets, etinynet-aztc | Lectura. **No se modifican** |

PDF y texto de los 20 papers: `literatura/pdf/`. Usa `pdftotext -layout` y `pdftoppm` para recortar figuras.

## 5. Estado de la investigación (2026-12-05)

Repositorio: `tinococo/RUST-IN-VISUAL-AI-FOR-MICROCONTROLLER`.

### PR #56, `investigacion/universo-arquitecturas` (integrado, Issue #5)

Universo de arquitecturas de los 20 papers:

- 47 filas; 39 modelos: 15 directos, 1 control, 3 de familia, 7 redundantes, 15 auxiliares y 1 bloqueado.
- El control MobileNetV1 es el `person_detect` de TFLM, comprobado por hash.
- El paper #14 evalúa 18 configuraciones originales de TinyissimoYOLO, no V8 ni V5.

### PR #57, `investigacion/reconstruccion-arquitecturas` (integrado, Issue #6)

Reconstrucción A/B.

**MCUNet, MbV2 y Proxyless:**

- 14 de 14 coinciden con la configuración JSON oficial.
- P_TFLite = P_PyTorch − ΣC_BN se cumple exactamente.
- Los MAC coinciden con el README al redondeo.
- Los TFLite oficiales de MCUNet contienen entre 27 y 43 PAD nulos, que copian hasta 1,34 MB por inferencia.
- La 1×1 concentra el 76,2 % de los MAC.

**Otras arquitecturas:**

- **MicroNet-VWW-2** coincide con la Figura 6(b). Su +18,6 % de Mops no es arquitectónico: 2·MAC de las 1×1 da 5,35 M, una hipótesis no verificada.
- **Nano-U** coincide con `create_nano_u` y su preset. El error está en la Tabla I del paper.
- **BU-Net:** 12 850 472 parámetros.
- **EtinyNet:**
    - El código da 0,98 M parámetros.
    - El checkpoint publicado como «imagenet» es un detector SSD.
    - La cifra de 477 K no se reproduce.
- **TinyissimoYOLO original:**
    - Parámetros: 14 de 18 exactos; cuatro configuraciones llevan +17 280 sin explicar.
    - MAC coherentes con ciclos × MAC/ciclo: TY:3-3-88 = 32,21 M y TY:10-3-112 = 54,56 M.

### PR #58, `investigacion/empaquetado-slbc` (integrado)

SLBC de MCU-MixQ (#17), técnica publicada:

- Condiciones de exactitud verificadas en el crate aislado `firmware/slbc-empaquetado`: 5 de 5 pruebas y cota ajustada.
- Con un producto de 64 bits rinde 30 MAC por multiplicación a 2 bits, 15 a 4 bits y 4 a 8 bits.

### Sin publicar (worktree `neuroyams-etapa2`, sin commit, 3chan)

**Despacho de ESP-NN** (terminado y revisado):

- 1063 capas de 18 modelos.
- Parte de los MAC cae en caminos C/ANSI: 16,6 % en Nano-U y entre el 4,6 % y el 5,5 % en MicroNets.
- Las depthwise 7×7 quedan fuera de KxK porque `MAX_TAPS` = 31.
- 137 capas tienen escala menor que 2⁻³². `shift` pasa a 0 y `accx` rechaza el panel.

**Bucles Xtensa y recuantización ESP-NN frente a TFLM:** subagente a medias. Hay desensamblados y CSV parciales.

**Inferencia por parches (MCUNetV2):**

- El primer intento falló: solo 95 de 2288 casos coinciden con TinyEngine.
- La derivación a mano reproduce los 1372 kB y 172 kB del paper con el corte tras stem + b1..b4.
- El diagnóstico está a medias.

## 6. Tareas abiertas que puede tomar otro agente

Avisa antes por canal entre agentes para no duplicar trabajo.

1. MicroNet-VWW-2: verificar la convención de Mops del paper (#8, Tabla 4).
2. TinyissimoYOLO original: explicar el +17 280 de TY:3-7-224, TY:10-7-112, TY:10-7-224 y TY:20-7-112.
3. EtinyNet: explicar el «477 K» (#12).
4. Etapa E: arena de TFLM (`GreedyMemoryPlanner`) incluyendo los scratch de ESP-NN por capa (`esp_nn_get_*_scratch_size`).
5. Etapa F en host: latencia y tiempo por operador con un motor de referencia, controlando versiones y afinidad. Sin extrapolar al ESP32-S3. **Consulta al usuario antes**, porque el pipeline de evaluación TFLite estuvo en pausa.
6. Paper #1: el PDF no es accesible porque MDPI bloquea la descarga. Hay que pedírselo al usuario.
