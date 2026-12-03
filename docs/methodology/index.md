# Metodología experimental

Flujo propuesto: definir la tarea y el split del dataset; elegir baselines comparables; fijar el preprocesamiento, los pesos del modelo y la precisión numérica cuando corresponda; implementar y validar la inferencia; ejecutar benchmarks bajo condiciones registradas; reportar la incertidumbre y las limitaciones.

| Métrica | Unidad / definición |
| --- | --- |
| Latencia | ms por inferencia; reportar por separado la captura y el preprocesamiento |
| Memoria máxima | bytes; separar RAM interna y externa cuando corresponda |
| Tamaño del modelo | bytes de pesos serializados y metadatos |
| Rendimiento en la tarea | métrica específica de la tarea sobre el mismo test set reservado |
| Energía | joules por inferencia, únicamente con un sistema de medición validado |

Registra la revisión de la placa, clock, compilador, dependencias, flags de optimización, ejecuciones de warm-up, tamaño de muestra y repetibilidad. Los cambios de modelo, runtime o precisión deben identificarse como posibles factores de confusión; no debe atribuirse únicamente al lenguaje el efecto de cambios combinados.

## Documentación técnica

- [De Python a Rust: entrenamiento, compilación e inferencia TinyML](python-to-rust-inference.md).

## Diseño para arquitecturas modernas — Issues #12, #18 y #38

Comparación factorial propuesta, cuando los motores sean compatibles: A, arquitectura original en C++; B, original en Rust; C, arquitectura modificada en C++; D, modificada en Rust. Si C no es viable, documentar la limitación y no atribuir la mejora aislada al lenguaje. Reentrenar o ajustar pesos cuando la modificación estructural lo requiera; mantener dataset, splits y procedimiento comparables.

El laboratorio virtual reproducirá videos cortos con captura simulada de 160×120, 320×240, 640×480, 1280×720 y 1600×1200, compresión e iluminación controladas, etiquetas independientes y tensores idénticos en los motores para cada configuración. Evaluar resolución neuronal nativa por separado mediante variantes compatibles o inferencia por regiones. Reportar latencia de decodificación, preprocesamiento, inferencia y extremo a extremo, p50/p95/p99, throughput, memoria y métricas de tarea (F1 para clasificación binaria, mAP para detección, mIoU para segmentación cuando correspondan). No mezclar tareas ni métricas. Registrar versiones, hashes, calentamiento, repeticiones y exportar CSV/JSON. Excluir interfaz gráfica de la región cronometrada. Validar numéricamente los operadores y medir ESP32-S3 por separado; los tiempos host no representan el MCU.
