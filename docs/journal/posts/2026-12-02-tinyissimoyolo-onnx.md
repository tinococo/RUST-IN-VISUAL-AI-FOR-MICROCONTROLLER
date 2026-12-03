---
date: 2026-12-02
---

# TinyissimoYOLO V8: primera validación host de ONNX

El operador descargó ETH-PBL/TinyissimoYOLO, commit 19bea4bd1ea1e2c29a6ee6b14bd7494ce8c6ba25, e identificó cuatro variantes YAML sin encontrar pesos preentrenados en la búsqueda local. Se seleccionó provisionalmente V8 y se pospuso Nano-U para el final por decisión del usuario. Se construyó el modelo con pesos sin entrenar; se registraron 839392 parámetros, 839388 entrenables y 44901120 MACs de Conv2d para entrada RGB 128×128.

<!-- more -->

El primer resumen falló por Model.info(imgsz=128), argumento no soportado en esta versión. Se recomendó quitarlo. La exportación inicial falló por ModuleNotFoundError: cpuinfo; tras recomendar py-cpuinfo, el operador reportó exportación exitosa. ONNX contiene 313 nodos, ocupa 3394104 bytes y tiene SHA256 a88d3385d5e586d44664db1119e30bf776b8fae41067dd67ee7d448c65c7311e. Una entrada sintética común produjo error máximo 7.6293945e-06 y medio 3.9749942e-08 entre PyTorch y ONNX Runtime; ONNX_VALIDATION=PASS. La salida tiene forma [1,24,336]. En esa primera etapa todavía no se había realizado inferencia Rust, benchmark, entrenamiento, mAP, cuantización ni ejecución física de este modelo.

Consulta el [análisis de arquitectura](../../model-analysis/tinyissimoyolo-v8.md). En ese momento quedaban pendientes hashes de fixtures, versiones exactas, licencia, reproducción host en Rust, entrenamiento y evaluación en ESP32-S3. Refs #6, #7, #14, #17, #18 y #38. El registro corresponde a evidencia aportada por el operador, no a una ejecución independiente del asistente.

## Continuación: validación Rust y benchmark host

En la continuación de la sesión, el operador ejecutó tract-onnx y obtuvo RUST_VALIDATION=PASS. Las 8064 salidas coincidieron dentro de atol=1e-4 y rtol=1e-3 con ambas referencias. Carga y optimización: 109.1819 ms; primera inferencia: 5.2950 ms. Error máximo Rust/ONNX Runtime 7.6293945312e-6 y Rust/PyTorch 3.9715814637e-8.

El benchmark de 30 calentamientos y 300 mediciones programadas por motor reportó una media de 4.517012333333334 ms para Tract y 1.326358 ms para ONNX Runtime vía Python. Speedup Rust: 0.2936361254123946. ONNX Runtime fue aproximadamente 3.41 veces más rápido en esta configuración. Se registraron mínimo, máximo, desviación poblacional, percentiles y recíproco de latencia en results/. Se incorporó el código Rust y los scripts Python proporcionados en el chat, sin afirmar identidad con los archivos locales ni compilación independiente. No se publican pesos ni tensores. Pendientes: CSV individuales, Cargo.lock original, hashes de fixtures, versiones y configuración efectiva de hilos, comparación C++ nativa, entrenamiento, INT8, videos y ESP32-S3. No es evidencia de detección real ni de rendimiento embebido. Refs #6, #14, #17, #18, #38.

## Continuación: escalabilidad espacial

El operador remitió una serie de benchmarks FP32 para entradas de 96, 128, 192 y 256 píxeles de lado. Medias Rust/ONNX (ms): 2.471875/0.876040, 4.290218/1.393112, 9.019166/2.945932 y 15.897503/4.800248. Se guardaron los resúmenes completos y reconstruyeron scripts de exportación, validación y benchmark. Se conservan separados del primer benchmark; faltan hashes, logs de validación y CSV individuales de la serie. El coste crece aproximadamente con el área; no se ha identificado el operador responsable de las diferencias. Próximo paso: profiling y optimización controlada. No hay todavía pesos entrenados, video ni medición física de TinyissimoYOLO.
