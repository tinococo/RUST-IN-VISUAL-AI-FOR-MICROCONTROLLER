---
date: 2026-12-02
---

# TinyissimoYOLO V8: primera validación host de ONNX

El operador descargó ETH-PBL/TinyissimoYOLO, commit 19bea4bd1ea1e2c29a6ee6b14bd7494ce8c6ba25, e identificó cuatro variantes YAML sin encontrar pesos preentrenados en la búsqueda local. Se seleccionó provisionalmente V8 y se pospuso Nano-U para el final por decisión del usuario. Se construyó el modelo con pesos sin entrenar; se registraron 839392 parámetros, 839388 entrenables y 44901120 MACs de Conv2d para entrada RGB 128×128.

<!-- more -->

El primer resumen falló por Model.info(imgsz=128), argumento no soportado en esta versión. Se recomendó quitarlo. La exportación inicial falló por ModuleNotFoundError: cpuinfo; tras recomendar py-cpuinfo, el operador reportó exportación exitosa. ONNX contiene 313 nodos, ocupa 3394104 bytes y tiene SHA256 a88d3385d5e586d44664db1119e30bf776b8fae41067dd67ee7d448c65c7311e. Una entrada sintética común produjo error máximo 7.6293945e-06 y medio 3.9749942e-08 entre PyTorch y ONNX Runtime; ONNX_VALIDATION=PASS. La salida tiene forma [1,24,336]. No hay todavía inferencia Rust, benchmark, entrenamiento, mAP, cuantización ni ejecución física de este modelo.

Consulta el [análisis de arquitectura](../../model-analysis/tinyissimoyolo-v8.md). Pendientes: hashes de fixtures, versiones exactas, licencia, reproducción host en Rust, entrenamiento y evaluación en ESP32-S3. Refs #6, #7, #14, #17, #18 y #38. El registro corresponde a evidencia aportada por el operador, no a una ejecución independiente del asistente.
