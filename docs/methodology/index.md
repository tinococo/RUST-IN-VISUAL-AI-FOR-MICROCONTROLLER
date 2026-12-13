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

## Orden de investigación: Fases I a III

La investigación sigue tres fases en orden. Una fase no empieza hasta que termina la anterior y el equipo la aprueba. El estado al 2026-12-12 y los responsables están en el [plan de actividades](../gestion/PLAN.md) y en el [estado de las Fases II y III](../fase2/estado-fase2-fase3.md).

| Fase | Contenido | Estado al 2026-12-12 | Resultados |
|---|---|---|---|
| I. Ingeniería inversa | Arquitecturas de los 20 papers: arquitectura, matemática, operadores, kernels, runtime, memoria, cuantización y medición física en el ESP32-S3 | **Cerrada.** Matriz comparativa y propuesta de tres modelos (PR #83) | [Matriz comparativa](../model-analysis/fase1-matriz-comparativa.md) y `results/fases/fase1/` |
| II. Implementación en Rust | Versión **equivalente** (bit a bit igual a TFLite) y **optimizada** de tres clasificadores de persona: colabnas-k2-c3, wv-anas-benalla y wv-benx13 | **Completada** (PR #88): equivalencia verificada en el PC y en la placa; optimizada en su versión v2 | [Estado de II y III](../fase2/estado-fase2-fase3.md) y `results/fases/fase2/` |
| III. Validación en NEUROYAMS LAB | Comparación en la placa de C/C++ (TFLM + ESP-NN), Rust equivalente y Rust optimizado; carrera en vivo en la aplicación | **Completada** para los tres clasificadores (PR #88). Aplicación rediseñada (PR #89) | `results/fases/fase3/` y `results/laboratorio/neuroyams-lab/` |
| Ampliación: contar personas | Detectores para contar personas en video (Swift-YOLO 192 y tinyengine-detection) | **Fase I de selección y medición en host y placa.** Fases II y III pendientes | [Detector para contar personas](../model-analysis/detector-personas.md) |

Los roles se repartieron así:

- **1chan:** Fases I, II y III de los modelos del proyecto, y el análisis de los detectores.
- **3chan:** infraestructura de NEUROYAMS LAB, exactitud sobre Wake Vision, familias de ColabNAS y Wake Vision, y medición de Nano-U en la placa.

Las gráficas de los resultados están en [`results/graficas-matlab/`](../../results/graficas-matlab/), con el script que las genera. Cada figura se rehace a partir de los CSV de `results/`.

**Origen de los datos.** Los clasificadores se evalúan con imágenes de Wake Vision (500 en la placa y 55 762 en el PC). La carrera en el laboratorio usa las imágenes de prueba de TFLM. El conteo de personas usa videos de MOT17. Todavía no hay resultados con las capturas de nuestra propia cámara ni con el video del puente: están pendientes.

**Comparación con YOLO.** Solo hay medición propia de Swift-YOLO 192 (una familia YOLO), comparado con tinyengine-detection, en conteo y tiempo. Otros YOLO (ESP-DL yolo11n, YOLO-Fastest, PicoDet) tienen cifras publicadas por terceros, que se citan como tales y no se comparan en igualdad de condiciones. TinyissimoYOLO no tiene pesos entrenados y solo se analizó en el PC.

**Tres implementaciones, siempre distinguidas:**

| Implementación | Qué es | Papel |
| --- | --- | --- |
| Original en C/C++ | El modelo y el runtime publicados (por ejemplo, TFLM con ESP-NN) | Referencia; no se modifica |
| Equivalente en Rust | La misma arquitectura y los mismos pesos, con la misma aritmética | Mide el efecto del lenguaje y del runtime, con la equivalencia numérica verificada |
| Optimizada en Rust | La equivalente más las optimizaciones fundamentadas en la Fase I | Mide el efecto de cada optimización, una cada vez y frente a la equivalente |

**No se presupone la superioridad de Rust.** Una diferencia entre la versión original y la optimizada mezcla el lenguaje, el runtime y las optimizaciones. Solo se atribuye a uno de esos factores cuando la comparación lo aísla. Toda la evidencia, el código, la metodología y los resultados se conservan en GitHub.

## Documentación técnica

- [De Python a Rust: entrenamiento, compilación e inferencia TinyML](python-to-rust-inference.md).

## Diseño para arquitecturas modernas — Issues #12, #18 y #38

Comparación factorial propuesta, cuando los motores sean compatibles: A, arquitectura original en C++; B, original en Rust; C, arquitectura modificada en C++; D, modificada en Rust. Con el orden de Fases I a III: A es la implementación original, B la equivalente en Rust y D la optimizada en Rust, que solo se construye en la Fase II. Si C no es viable, documentar la limitación y no atribuir la mejora aislada al lenguaje. Reentrenar o ajustar pesos cuando la modificación estructural lo requiera; mantener dataset, splits y procedimiento comparables.

El laboratorio virtual reproducirá videos cortos con captura simulada de 160×120, 320×240, 640×480, 1280×720 y 1600×1200, compresión e iluminación controladas, etiquetas independientes y tensores idénticos en los motores para cada configuración. Evaluar resolución neuronal nativa por separado mediante variantes compatibles o inferencia por regiones. Reportar latencia de decodificación, preprocesamiento, inferencia y extremo a extremo, p50/p95/p99, throughput, memoria y métricas de tarea (F1 para clasificación binaria, mAP para detección, mIoU para segmentación cuando correspondan). No mezclar tareas ni métricas. Registrar versiones, hashes, calentamiento, repeticiones y exportar CSV/JSON. Excluir interfaz gráfica de la región cronometrada. Validar numéricamente los operadores y medir ESP32-S3 por separado; los tiempos host no representan el MCU.
