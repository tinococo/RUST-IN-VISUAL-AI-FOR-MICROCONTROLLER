---
date: 2026-12-04
---

# Variantes V1, V1-small y V5 de TinyissimoYOLO

**Objetivo.** Extender a las demás configuraciones oficiales de TinyissimoYOLO la reconstrucción y la validación hechas con V8 (Issues #6 y #7). Las mediciones son de Codex (Astra), del 3 y 4 de diciembre de 2026. El agente de apoyo revisó la evidencia, redactó la documentación y publicó el trabajo el 4 de diciembre. Detalle en [TinyissimoYOLO V1, V1-small y V5 frente a V8](../../model-analysis/tinyissimo-variantes.md).

<!-- more -->

**Archivos.**
- `scripts/vision/validar_variantes.py`: construye cada YAML con semilla 42, exporta a ONNX, compara PyTorch con ORT y llama a `analizar_grafo.py`.
- `firmware/tinyissimo-tract/src/bin/validar_variantes.rs`: valida las tres variantes con Tract.
- `analizar_grafo.py` e `informe_grafo.py`: se añadió un parámetro `--nombre` para no fijar «V8» en los informes; no cambia el cálculo.

**Explicación de Rust.** `validar_variantes.rs` recorre las variantes, carga `modelo.onnx` con `tract_onnx::onnx().model_for_path`, fija la forma de entrada, optimiza el plan y compara cada valor con las referencias `.f32` usando `|a-b| <= atol + rtol·|b|`. El error se propaga con `TractResult` y el operador `?`.

**Resultados.** V1 tiene un pico lógico de 6 291 456 B, ocho veces el de V8, porque su primera Conv trabaja a 128×128 con 32 canales antes del `MaxPool2d`. V1-small tiene 3 145 728 B y V5 786 432 B, igual que V8. En Rust se compararon 8832 valores por referencia (17 664 comparaciones con PyTorch y ONNX Runtime) y ninguno quedó fuera de tolerancia.

**Limitaciones.** Pesos sin entrenar, una entrada sintética, FP32 y host x86-64. Faltan el perfil del runtime por variante, el INT8 y la medición en el ESP32-S3.
