# RUST-IN-VISUAL-AI-FOR-MICROCONTROLLER — NEUROYAMS

Repositorio de investigación y desarrollo de Visual AI para microcontroladores. Aquí se conservan la documentación, el código del firmware y del LAB, las herramientas reproducibles y la evidencia experimental.

## Estado (2026-12-14)

Las **Fases I, II y III están cerradas** para los tres modelos del artículo: ColabNAS-k2-c3, WV-Anas-Benalla y WV-Benx13. El motor Rust optimizado v5 reproduce bit a bit la inferencia INT8 de TFLM + ESP-NN en el ESP32-S3 y es más rápido en los tres modelos:

| Modelo | Diferencia de tiempo frente a TFLM + ESP-NN |
|---|---|
| ColabNAS-k2-c3 | −5,9 % |
| WV-Anas-Benalla | −3,1 % |
| WV-Benx13 | −59,5 % |

Detalle en [Estado de las Fases II y III](docs/fase2/estado-fase2-fase3.md) y en el [diario](docs/journal/posts/2026-12-14-cierre-fase3-v5.md). El artículo final está en [`paper/latex/main.pdf`](paper/latex/main.pdf).

## Empieza aquí

- [Documentación del proyecto](docs/index.md): mapa de la investigación y enlaces por tema.
- [Plan de actividades](docs/gestion/PLAN.md): estado y orden de trabajo acordado.
- [NEUROYAMS LAB](docs/lab/index.md): propósito, instalación y manual de la herramienta.
- [Hardware ESP32-S3](docs/hardware.md): plataforma y procedimientos documentados.
- [Índice de resultados](docs/results.md): hallazgos y acceso a los registros originales.
- [Guía de resultados](results/README.md): cómo están agrupados los archivos y dónde guardar evidencia nueva.

## Mapa del repositorio

| Ruta | Contenido |
|---|---|
| `docs/` | Documentación publicada con MkDocs; `docs/index.md` es la entrada. |
| `firmware/` | Firmware, integración y pruebas de host. |
| `lab/` | Aplicación NEUROYAMS LAB, datos propios, pruebas y herramientas. |
| `scripts/` | Scripts de investigación, validación y análisis. |
| `datasets/` | Selección, uso, procedencia y licencias; consulta `datasets/uso.md`. Los datos brutos quedan fuera del repositorio. |
| `models/` | Catálogo y referencias de modelos. |
| `experiments/` | Protocolos y registros de actividades experimentales. |
| `results/` | Evidencia original, tablas y artefactos derivados, organizados por tema o experimento. |
| `hardware/` | Notas de la plataforma física. |
| `paper/`, `references.bib` | Artículo final (PDF y fuente LaTeX) y bibliografía. |
| `templates/` | Plantillas para protocolos, resultados, análisis y decisiones. |

La documentación explica e interpreta la evidencia; los archivos de `results/` conservan los registros y artefactos de los que parte esa interpretación. Consulta `AGENTS.md` antes de cambiar metodología, datos o resultados.
