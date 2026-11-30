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
