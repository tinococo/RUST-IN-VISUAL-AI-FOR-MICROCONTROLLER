# Inteligencia artificial visual en microcontroladores

**Estado de investigación:** análisis y reproducción de arquitecturas modernas; controles preliminares ejecutados, optimizaciones de modelos recientes aún no demostradas.

NEUROYAMS estudia arquitecturas modernas de Visual AI para microcontroladores y desarrolla modificaciones estructurales y algorítmicas implementadas en Rust. Priorizamos modelos recientes de nuestra bibliografía (2024–2026) y evaluamos su rendimiento frente a C++ en condiciones controladas, distinguiendo el efecto de la arquitectura del efecto del motor de inferencia.

La plataforma inicial es ESP32-S3 (16 MB flash, 8 MiB PSRAM). Ya se ejecutó un control lineal INT8 en hardware y se registró una discrepancia numérica de MobileNet V1 en Windows; ambos son controles, no objetivos principales. El laboratorio virtual del Issue #38 permitirá analizar imágenes y videos a distintas resoluciones, calidad de reconocimiento, latencia y memoria antes de contrastar con el hardware físico.

## Explora la investigación

- [Diario de investigación](journal/index.md): registro cronológico de actividades y decisiones.
- [Literatura](literature/index.md): fuentes científicas y evidencia.
- [Análisis de modelos](model-analysis/index.md): arquitecturas candidatas y requisitos computacionales.
- [Selección preliminar](model-analysis/selection.md): prioridades y controles.
- [Comparaciones](comparisons/index.md): criterios de selección y evidencia comparable.
- [Metodología](methodology/index.md): diseño experimental y reproducibilidad.
- [Hardware](hardware.md) y [datasets](datasets.md): recursos experimentales.
- [Resultados](results.md): hallazgos medidos.

Una posible dirección futura es el procesamiento visual inspirado en la biología. No es un resultado demostrado de este estudio.
