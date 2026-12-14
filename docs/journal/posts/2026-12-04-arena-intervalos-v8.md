---
date: 2026-12-04
---

# Arena estática por intervalos para TinyissimoYOLO V8

**Objetivo.** Calcular cuánta memoria de activaciones necesita una arena estática que ejecute en serie el ONNX materializado de V8 (Issue #15). Codex (Astra) diseñó el simulador, su verificador y las pruebas. El agente de apoyo repitió las pruebas y la simulación, y publicó el trabajo el 4 de diciembre de 2026. Detalle en [Simulación de arena por intervalos](../../model-analysis/simulacion-arena-intervalos.md).

<!-- more -->

**Resultados (simulación, no medición).** Sin reutilización, la arena necesita 5 527 024 B. Con primer hueco en orden cronológico, 983 040 B. Con greedy por tamaño y con CP-SAT, 786 432 B, que es la cota de volumen: optimalidad certificada dentro del modelo de planificación (alineación de 16 B, ejecución serial, salidas independientes).

**Reproducción verificada.** Con el entorno `%TEMP%\neuroyams-arena-py311` (OR-Tools 9.14.6206), `test_simular_arena.py` pasó 4 de 4 pruebas. Además, `simular_arena.py` regeneró `resumen.csv` y `offsets.csv` idénticos byte a byte.

**Relación con el runtime medido.** La simulación parte del ONNX materializado. Tract ejecuta otro grafo: reutiliza el búfer de la SiLU y materializa `Pad` con una copia temporal, y el pico medido del heap durante la inferencia es de 822 004 B (rama `investigacion/tinyissimo-v8-runtime-medido`). Para un backend concreto, la arena debe recalcularse sobre su plan optimizado y los contratos de sus kernels.
