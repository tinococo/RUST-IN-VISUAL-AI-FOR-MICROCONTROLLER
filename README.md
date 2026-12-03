# RUST-IN-VISUAL-AI-FOR-MICROCONTROLLER — NEUROYAMS

## Enfoque de investigación

Investigamos arquitecturas modernas de inteligencia artificial visual (Visual AI / TinyAI) diseñadas para microcontroladores. Buscamos estudiar su estructura matemática, reproducir sus implementaciones originales y diseñar modificaciones de arquitectura y algoritmos de inferencia en Rust que reduzcan latencia, memoria y coste computacional sin degradar injustificadamente el rendimiento visual.

Nuestra plataforma experimental inicial es el ESP32-S3 con 16 MB de flash y 8 MiB de PSRAM. Priorizamos las arquitecturas recientes de nuestra literatura (2024–2026), especialmente Nano-U, TinyissimoYOLO, los detectores de MCUBench y los modelos de Wake Vision. La selección definitiva de variantes requiere verificar fuentes, licencias, pesos, operadores, memoria y revisión del equipo.

Rust es una herramienta de implementación y optimización, no una garantía automática de mejora. Distinguimos cambios de arquitectura (capas, canales, conexiones, cuantización, resolución; pueden exigir reentrenamiento) de cambios del motor (kernels, buffers, planificación de memoria, paralelización y procesamiento por regiones).

## Evaluaciones

Comparamos el modelo original en C++ y Rust y, cuando sea viable, la arquitectura modificada en ambos motores. Medimos latencia, throughput, memoria máxima, tamaño de modelo/binario y calidad de reconocimiento, detección o segmentación con métricas específicas de cada tarea. La energía se mide únicamente con instrumentación adecuada.

El laboratorio virtual (Issue #38) utilizará imágenes y videos cortos, cámara virtual, resoluciones de captura bajas, medias y altas, compresión controlada y comparación de motores nativos. Distinguimos resolución de captura de resolución real de entrada neuronal; aceptar una imagen grande mediante resize no demuestra inferencia nativa de alta resolución. Las mediciones host no sustituyen las mediciones físicas del ESP32-S3.


La dirección posterior es explorar algoritmos visuales bioinspirados en la retina y el procesamiento cerebral temprano. EEG o respuestas oculares son posibilidades exploratorias, no requisitos ni resultados demostrados.

[Selección de modelos](docs/model-analysis/selection.md) · [Metodología](docs/methodology/index.md) · [Diario](docs/journal/index.md)
