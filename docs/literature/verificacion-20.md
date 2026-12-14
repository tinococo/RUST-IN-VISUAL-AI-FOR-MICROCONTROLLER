# Verificación de las 20 referencias seleccionadas

**Fecha:** 4 de diciembre de 2026. **Autor:** el agente de apoyo. **Issue:** #13. **Selección original:** [seleccion-20.md](seleccion-20.md) (PR #49), que se conserva sin cambios.

## Método

1. **Metadatos.** `scripts/literature/verificar_seleccion.py` consulta para cada referencia la fuente oficial:
    - Crossref (`api.crossref.org/works/<doi>`) para los DOI editoriales.
    - La API de arXiv para los preprints, con la versión vigente y las fechas de la v1 y de la última versión.
    - Las etiquetas `citation_*` de las páginas oficiales de NeurIPS y MLSys, que no tienen DOI.

    La respuesta cruda de cada fuente se guarda en `results/referencias/bibliografia-verificacion/crudo/`.

2. **BibTeX.** `scripts/literature/generar_bib.py` escribe `references.bib` **solo con los metadatos oficiales**, nunca con la cita del entregable. Se completa por petición explícita del equipo y queda sujeto a revisión en el PR.
3. **Textos completos.** `scripts/literature/obtener_textos.py` descarga los de acceso abierto, que se guardan fuera del repositorio. `scripts/literature/relacionar_literatura.py` extrae con `pdftotext` (Poppler) las menciones de hardware, memoria, cuantización, kernels, inferencia y benchmarking, cada una con su página, en `evidencia-por-dimension.csv`. Se descarta la bibliografía de cada artículo para no contar menciones de otros trabajos.

## Resultado de la verificación

Las 20 referencias existen. Título y autores coinciden con la fuente oficial; la #18 coincide en su v1, porque las versiones posteriores cambian el título.

| N.º | Clave BibTeX | Fuente oficial | Versión o fecha oficial | Discrepancias | Texto completo |
|---|---|---|---|---|---|
| 1 | `beltranescobar2024a` | Crossref | 2024-10-24 | ninguna | no accesible: acceso abierto en MDPI; descarga automatizada rechazada (HTTP 403) |
| 2 | `chang2025design` | Crossref | 2025-3-7 | ninguna | no accesible: acceso abierto en MDPI; descarga automatizada rechazada (HTTP 403) |
| 3 | `heydari2025tiny` | Crossref | 2025-5-19 | ninguna | no accesible: acceso abierto en MDPI; descarga automatizada rechazada (HTTP 403) |
| 4 | `immonen2022tiny` | Crossref | 2022-11-10 | ninguna | no accesible: acceso abierto (Hindawi/Wiley); enlace PDF de Crossref falla |
| 5 | `thapa2026embedded` | arXiv API | v2, 2026-04-28 (v1); última 2026-05-18 | existe v2 | oficial |
| 6 | `lin2020mcunet` | citation_* de la página oficial | 2020 | ninguna | oficial |
| 7 | `carnelos2025microflow` | Crossref | 2025-3 | ninguna | preprint de arXiv (puede diferir) |
| 8 | `banbury2021micronets` | citation_* de la página oficial | 2021-03-15 | ninguna | oficial |
| 9 | `sharma2024rust` | Crossref | 2024-12-2 | ninguna | preprint de arXiv (puede diferir) |
| 10 | `huang2025arielml` | arXiv API | v2, 2025-12-10 (v1); última 2026-05-27 | versión citada v1, vigente v2 | oficial |
| 11 | `david2021tensorflow` | citation_* de la página oficial | 2021-03-15 | ninguna | oficial |
| 12 | `xu2023an` | Crossref | 2023-7 | ninguna | preprint de arXiv (puede diferir) |
| 13 | `dashdamirli2025analyzing` | Crossref | 2025-8-26 | ninguna | no accesible: sin enlace PDF abierto |
| 14 | `moosmann2024flexible` | Crossref | 2024 | ninguna | preprint de arXiv (puede diferir) |
| 15 | `sah2024mcubench` | arXiv API | v1, 2024-09-27 (v1); última 2024-09-27 | ninguna | oficial |
| 16 | `lin2021memoryefficient` | citation_* de la página oficial | 2021-12-06 | ninguna | oficial |
| 17 | `gong2026mcumixq` | Crossref | 2026-5-31 | ninguna | preprint de arXiv (puede diferir) |
| 18 | `banbury2024wake` | arXiv API | v6, 2024-05-01 (v1); última 2026-04-30 | título; versión citada v1, vigente v6 | oficial |
| 19 | `plauska2022performance` | Crossref | 2022-12-28 | año (2023 frente a 2022-12-28) | no accesible: acceso abierto en MDPI; descarga automatizada rechazada (HTTP 403) |
| 20 | `pizzolato2026nanou` | arXiv API | v2, 2026-05-11 (v1); última 2026-07-03 | existe v2 | oficial |

**Discrepancias que conviene corregir en la cita del entregable:**

- **#18:** la versión vigente de Wake Vision es la v6 (30-04-2026) y se titula «Wake Vision: A Tailored Dataset and Benchmark Suite for TinyML Computer Vision Applications». El entregable cita la v1, cuyo título se comprobó en `arxiv.org/abs/2405.00892v1`.
- **#10:** se cita la v1 y existe una v2 (27-05-2026).
- **#5:** la fecha citada (18-05-2026) es la de la v2; la v1 es del 28-04-2026.
- **#20:** existe una v2 (03-07-2026).
- **#19:** Crossref da como fecha la publicación en línea (28-12-2022), en el volumen 12, número 1, de 2023.
- **#17:** el entregable cita el art. 41; Crossref no publica número de artículo y da las páginas 1-20.

## Relación con la investigación

Las páginas citadas proceden del texto completo. Solo se afirma lo que aparece en la sección, tabla o figura indicada. Las celdas «por leer» señalan dónde está la evidencia, no su contenido.

| N.º | Uso en NEUROYAMS | Evidencia localizada | Hardware experimental mencionado |
|---|---|---|---|
| 6 MCUNet | Familia MCUNet; TinyEngine como referencia de planificación y kernels (Issues #14 y #15) | §3.1 TinyNAS (p. 3); Tabla 2 sobre el co-diseño TinyEngine + TinyNAS (p. 7); Tabla 5 de detección en VOC con 512 kB (p. 8); **Figura 6 (pp. 5-6): depthwise in situ, de 2N a N+1**; Figura 4: im2col especializado, fusión de operadores, desenrollado de bucles y tiling; ecuaciones (1) y (2) (p. 5) | STM32F746, STM32H743, STM32F412 y STM32F765 (Cortex-M7 y M4) |
| 16 MCUNetV2 | Inferencia por parches (punto 11) | §2, cuello de botella de memoria (p. 3); §3.1, inferencia por parches (p. 3); §3.2, redistribución del campo receptivo (p. 4); §3.3, búsqueda conjunta (p. 5); Tabla 1, reducción de 8× en MobileNetV2 (p. 4); Tabla 5, comparación con otros métodos de ahorro (p. 9) | STM32F412, STM32H743 y STM32F746; Raspberry Pi 4 (p. 1) |
| 11 TFLM | Planificador de memoria y arena (Issue #15) | **§4.4.2 Memory Planner: first-fit decreasing por tamaño (pp. 7-8)**; Figura 2, módulos (p. 5); Tablas 1 y 2 de rendimiento por plataforma (pp. 9-10) | Apollo3 (Cortex-M4) y ESP32 (Xtensa) |
| 7 MicroFlow | Motor Rust candidato para la validación TFLite (punto 9) | §3.3 compilador y §3.4 runtime (pp. 6-8); **§4 gestión de memoria: propiedad y asignación estática (pp. 9-10)**; ecuaciones (1)-(14) de los operadores cuantizados con zero point y escala por canal (pp. 11-14); Tabla 2 de operadores admitidos (p. 12); Tabla 6 de comparación con TFLM (p. 21) | **ESP32** y nRF52840 (pp. 16-19), Arduino Uno y Nano 33 |
| 8 MicroNets | Familia MicroNets; modelo de latencia por operaciones | Ecuación (1) (p. 6); §5.2 DNAS (p. 7); Tabla 4 de resultados (p. 15); cuantización de 4 y 8 bits (pp. 7-10) | STM32F746ZG, STM32F446RE y STM32F767ZI |
| 14 TinyissimoYOLO | Familia TinyissimoYOLO; cuantización INT8 de V1 y V5 (punto 7) | Tablas 1 y 2 de entrenamiento en PascalVOC (p. 5); QAT y PTQ (pp. 1 y 4). **Preprint arXiv:2307.05999v2** | GAP9, MAX78000, Apollo4b, STM32L4R9 (Cortex-M4 y M7, RISC-V) |
| 15 MCUBench | Protocolo de benchmarking (Issue #18); sin modelos disponibles | §3.1 benchmarking de hardware (p. 4); Tabla 1, espacio de arquitecturas (p. 3); Tabla 2, MCU (p. 4); Tablas 3-5, fronteras de Pareto (pp. 6-9); INT8 por tensor (p. 4) | Cinco placas STM32 en la p. 4: L4R9I, F469I, F769I, H573I y H747I |
| 18 Wake Vision | Dataset y benchmark (familia 4); procedencia del model zoo | §3 dataset (p. 4); §4 benchmark de grano fino (p. 9); §5.2 cuantización y §5.3 escala de grises (p. 13); Tablas 2, 5 y 6 | No menciona MCU concretos |
| 20 Nano-U | Familia Nano-U (última en profundidad) | §B, pipeline de optimización (p. 3); ecuaciones (1)-(3) (p. 3); Tablas I-IV; Tabla III, potencia media por placa (p. 6); QAT, PTQ y zero point (pp. 4-5) | **ESP32-S3** (pp. 1, 2, 4 y 6), con PSRAM (pp. 4 y 6), y GAP9 |
| 17 MCU-MixQ | Precisión mixta y empaquetado SIMD (Issue #15) | Ecuaciones (1)-(10) (pp. 3-5); Tabla I de rendimiento extremo a extremo (p. 8); SIMD (pp. 1-4). **Preprint arXiv:2407.18267v1** | STM32F746 (Cortex-M7) |
| 10 Ariel-ML | Paralelización en Rust en MCU multinúcleo (hipótesis futura para el ESP32-S3 de doble núcleo) | Tablas 1-3: tiempo, RAM y Flash con LeNet5 cuantizada (p. 5) | ESP32, RP2040, nRF52840 y RISC-V |
| 5 Rust o C (Ariel OS) | Comparación Rust/C de firmware (Issues #12 y #18) | Tabla I y §B «Towards Smaller Memory Footprints» (p. 5) | STM32U585 (Cortex-M33) y STM32F401RE |
| 9 Rust embebido | Riesgos de Rust embebido e interoperabilidad con C (Issue #17) | Tabla 7, modos de interoperabilidad (p. 9); Tablas 2-6 de análisis de crates y herramientas SAST (pp. 6-8). **Preprint ampliado arXiv:2311.05063v2** (título distinto) | Menciones de RISC-V, Xtensa, Cortex-M4 y nRF52840 |
| 12 Xu et al. | Sistema TinyML visual de muy bajo consumo; referencia de im2col y depthwise | Ecuación (1) (p. 2); Tablas I-IV (pp. 3-5). **Preprint arXiv:2207.04663v2** | STM32F746, STM32L4R9 y STM32H743 |
| 1, 2, 3, 4, 13 y 19 | Revisiones, ESP32 y comparaciones de lenguajes | **Por leer:** texto completo no accesible de forma automatizada (MDPI responde 403; el enlace de Hindawi falla; IEEE PCI es de pago) | — |

**Observaciones verificadas en los textos leídos:**

- Solo Nano-U [20] evalúa en ESP32-S3.
- MicroFlow [7] y TFLM [11] evalúan en ESP32, no S3.
- Ninguno de los artículos leídos permite extrapolar sus tiempos al ESP32-S3 sin medir.
- La referencia #2 («Design and Implementation of ESP32-Based Edge Computing for Object Detection») es prioritaria para conseguir a mano, por su relación directa con el hardware del proyecto.

## Qué es aporte propio y qué no

Están publicadas por otros autores, con sus referencias:

- El planificador first-fit decreasing [11].
- La depthwise in situ y la fusión de padding de TinyEngine [6] (y su código).
- La inferencia por parches [16].
- La precisión mixta con SIMD [17].
- La asignación estática con propiedad en Rust [7].

NEUROYAMS no las presenta como propias. Los posibles aportes se discutirán cuando existan mediciones propias (Issue #15).

## Pendiente

- Leer los textos de #1, #2, #3, #4, #13 y #19 (descarga manual autorizada).
- Completar la lectura detallada de cada sección señalada a medida que se estudie su familia.
