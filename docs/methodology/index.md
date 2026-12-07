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

## Orden de investigación: Fases I a III (orden del usuario del 2026-12-06)

La investigación sigue tres fases en orden. Una fase no empieza hasta que termina la anterior y el equipo la aprueba. El estado y los responsables están en el [plan de actividades](../gestion/PLAN.md).

1. **Fase I: ingeniería inversa completa** de las arquitecturas relevantes de los 20 papers seleccionados (1chan).
    - **Alcance:** reconstrucción arquitectónica, matemática, algorítmica, computacional, de memoria y experimental.
    - **Objeto de estudio:** los modelos originales, sus operadores, kernels, runtimes y ensamblador, y su comportamiento físico en el ESP32-S3.
    - **Sin duplicar:** las operaciones compartidas entre arquitecturas se analizan una sola vez y se reutilizan.
    - **Registro:** cada investigación consta como completa, parcial, pendiente o bloqueada.
    - **Sin optimizar:** en esta fase no se modifica ni se optimiza ninguna arquitectura.
2. **Fase II: implementación y optimización en Rust** (1chan), tras concluir la Fase I y con la aprobación del equipo.
    - Primero se implementa en Rust el equivalente de cada modelo candidato.
    - Después se aplican optimizaciones fundamentadas en los resultados de la Fase I.
    - Las implementaciones originales se conservan como referencia.
3. **Fase III: validación en NEUROYAMS LAB**, el entorno oficial de validación (3chan: infraestructura, integración de motores, compatibilidad y herramientas).
    - **Qué se valida:**
        - la funcionalidad, la compatibilidad y el procesamiento de imágenes;
        - la equivalencia numérica y la exactitud;
        - la latencia, los ciclos del procesador, la memoria y el rendimiento;
        - el consumo energético, solo con instrumentación adecuada.
    - **Condiciones:** las versiones originales y las optimizadas se comparan en las mismas condiciones experimentales.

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
