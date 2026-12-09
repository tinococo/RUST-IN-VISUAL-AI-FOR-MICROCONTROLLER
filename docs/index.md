# NEUROYAMS

NEUROYAMS investiga arquitecturas de inteligencia visual para microcontroladores y compara sus implementaciones con protocolos reproducibles. El repositorio reúne análisis científicos, firmware, herramientas y evidencia de laboratorio.

## Elige por dónde empezar

| Si quieres… | Empieza en… |
|---|---|
| Conocer el estado y el orden de la investigación | [Plan de actividades](gestion/PLAN.md) |
| Usar el laboratorio de escritorio | [NEUROYAMS LAB](lab/index.md) y su [manual](lab/manual.md) |
| Preparar o recuperar la plataforma física | [Hardware](hardware.md) y [configuración del ESP32-S3](methodology/rust-esp32-setup.md) |
| Revisar candidatos y análisis de modelos | [Análisis de modelos](model-analysis/index.md) y [literatura](literature/index.md) |
| Entender protocolos y criterios experimentales | [Metodología](methodology/index.md) |
| Consultar hallazgos y evidencia original | [Resultados](results.md) |
| Consultar datasets y modelos | [Datasets](datasets.md) y [análisis de modelos](model-analysis/index.md) |

## Organización

- `docs/` contiene documentación explicativa y la navegación del sitio.
- `firmware/`, `lab/` y `scripts/` contienen el código ejecutable y las herramientas.
- `experiments/` describe protocolos y actividades; `results/` conserva la evidencia correspondiente.
- `datasets/` y `models/` documentan procedencia, selección y disponibilidad.
- `templates/` ayuda a registrar decisiones, protocolos y resultados con un formato común.

El README del repositorio ofrece el mapa general y los directorios `experiments/`, `datasets/` y `models/` conservan sus protocolos y catálogos complementarios. El [diario](journal/index.md) mantiene la secuencia cronológica; para el estado vigente, consulta el plan de actividades.
