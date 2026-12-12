# Fuentes bibliográficas y bases de datos usadas

Registro de las fuentes consultadas para verificar referencias, buscar literatura y localizar textos. Cada fuente indica para qué se usó, cuántas referencias verificó y qué limitaciones tiene. Las cifras son de los documentos del repositorio al 2026-12-12.

## Resumen

| Fuente | Tipo | Uso en el proyecto | Referencias verificadas |
|---|---|---|---|
| **Crossref** (`api.crossref.org`) | Registro de DOI | Metadatos oficiales de los DOI editoriales | **11 de 20** |
| **arXiv** (API `export.arxiv.org`) | Repositorio de preprints | Versión vigente, fechas de la v1 y de la última versión | **5 de 20** |
| **Páginas oficiales NeurIPS y MLSys** | Actas de conferencia | Etiquetas `citation_*` de la página oficial (no tienen DOI) | **4 de 20** |
| **Semantic Scholar** (Academic Graph API) | Buscador de literatura | Monitor bibliográfico diario (`scripts/literature/monitor.py`) | No aplica: es de búsqueda, no de verificación |
| **MDPI y Hindawi/Wiley** (editoriales) | Acceso abierto | Textos completos para extraer menciones de hardware (solo si la descarga automática lo permite) | No aplica |
| **OpenAlex** | Índice bibliográfico | Consultas puntuales de metadatos | No aplica |

**Total verificado:** 20 de 20 referencias de la selección del equipo (`seleccion-20.md`). Ninguna está sin verificar.

## Cómo se usó cada fuente

### Crossref (11 referencias)
- Se consulta `api.crossref.org/works/<doi>` para cada DOI editorial.
- Las respuestas crudas se guardan en `results/referencias/bibliografia-verificacion/crudo/`.
- Limitación: algunos preprints tienen DOI de Crossref, pero su versión puede diferir del preprint en arXiv. Se marcan en la verificación.

### arXiv (5 referencias)
- Se consulta la API de arXiv para los identificadores con URL de arXiv.
- Da la versión vigente y las fechas de la primera y de la última versión, que se usan en el BibTeX.

### Páginas oficiales de NeurIPS y MLSys (4 referencias)
- Estas actas no tienen DOI. Se toman las etiquetas `citation_*` de la página oficial.

### Semantic Scholar (monitor diario)
- `scripts/literature/monitor.py` busca cada día papers de TinyML, visión, Rust, ESP32 y cuantización de microcontroladores (`config.json`, cinco consultas, máximo cinco papers por ejecución).
- Envía los candidatos a un canal privado del equipo. **No añade referencias automáticamente** a `references.bib`.
- Requiere una clave de API, guardada como secreto de GitHub y nunca en el repositorio.

### Editoriales con acceso abierto (textos completos)
- `scripts/literature/obtener_textos.py` descarga los textos de acceso abierto, que **se guardan fuera del repositorio**.
- Limitación: MDPI rechazó la descarga automatizada (HTTP 403) en varias referencias. Esas referencias no tienen texto completo analizado.
- `scripts/literature/relacionar_literatura.py` extrae con Poppler (`pdftotext`) las menciones de hardware, memoria, cuantización y kernels, cada una con su página.

### OpenAlex
- Se usó para consultas puntuales de metadatos. No es fuente de verificación oficial.

## Reglas que se aplican

- El BibTeX (`references.bib`) se escribe **solo con metadatos oficiales**, nunca con la cita del entregable del equipo.
- Los datasets no se agregan a la bibliografía como si fueran papers independientes (ver `datasets/selection.md`).
- Las cifras de la literatura se citan como tales; no se presentan como resultados propios.

## Lo que falta

- Textos completos de las referencias bloqueadas por MDPI: se piden al usuario o se obtienen por otra vía autorizada.
- La auditoría de los metadatos del entregable original sigue en el Issue #13.

Ver también: [selección de las 20 referencias](seleccion-20.md), [verificación](verificacion-20.md) y [monitor bibliográfico](bibliography-monitor.md).
