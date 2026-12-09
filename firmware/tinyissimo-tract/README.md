# TinyissimoYOLO V8 — validación y benchmark host

Este proyecto es un ejecutable nativo de Windows para inferencia FP32 mediante tract-onnx; **no es firmware para ESP32-S3**. El código reproduce los bloques entregados al operador en el chat. Las mediciones del operador fueron exitosas, pero esta copia del repositorio no se ha compilado de forma independiente. Cargo.toml reconstruido con la versión solicitada 0.21.18 y edition 2024 (valor por defecto esperado de cargo new); falta cotejarlo con el Cargo.toml y Cargo.lock locales. No se publican pesos, tensores o archivos de dependencias no recibidos.

## Preparación y reproducción (PowerShell)

El upstream es ETH-PBL/TinyissimoYOLO, commit 19bea4bd1ea1e2c29a6ee6b14bd7494ce8c6ba25. La sesión usó el entorno Python del upstream; comprobar versiones efectivas con pip freeze. El script scripts/vision/prepare_tinyissimoyolo.py, ejecutado desde la raíz de ese upstream, reproduce el procedimiento de exportación con pesos aleatorios. Requiere torch, numpy, onnx, onnxruntime, py-cpuinfo y las dependencias de Ultralytics. No sustituir el ONNX original si se busca reproducir exactamente las mediciones.

Desde la raíz de NEUROYAMS:

~~~powershell
$src = "D:\investigacion\NEUROYAMS-LAB\upstream\TinyissimoYOLO"
Set-Location firmware/tinyissimo-tract
New-Item -ItemType Directory -Force models,fixtures
Copy-Item "$src\tinyissimo-v8.onnx" models/
Copy-Item "$src\neuroyams-fixtures\input.f32" fixtures/
Copy-Item "$src\neuroyams-fixtures\reference_onnx.f32" fixtures/
Copy-Item "$src\neuroyams-fixtures\reference_pytorch.f32" fixtures/
Get-FileHash models/tinyissimo-v8.onnx -Algorithm SHA256
Get-FileHash fixtures/*.f32 -Algorithm SHA256
cargo +stable run --release --bin tinyissimo-tract
cargo +stable run --release --bin benchmark
$py = "$src\.venv\Scripts\python.exe"
& $py benchmark_onnx.py
& $py compare_benchmarks.py
~~~

SHA256 del ONNX esperado: a88d3385d5e586d44664db1119e30bf776b8fae41067dd67ee7d448c65c7311e. Los hashes de fixtures aún no están registrados. El primer binario compara los 8064 valores de salida con ambas referencias, usando atol=1e-4 y rtol=1e-3. El benchmark realiza 30 warm-up y 300 mediciones por motor, excluye carga del modelo y copia previa del tensor Rust; ONNX Runtime se ejecuta a través de Python con un hilo intra/inter-op solicitado. Se excluye video, preprocesamiento y NMS. No está confirmada la configuración efectiva de hilos de Tract ni la afinidad de CPU.

Los CSV individuales se generan localmente. Para preservar los datos originales, copiar los CSV de la ejecución del operador a results/ en una actividad posterior, sin regenerarlos y presentarlos como los originales. Conservar Cargo.lock del experimento original. El resumen y transcripción ya están en results/. No se ha realizado entrenamiento, cuantización ni benchmark de MCU.

## Serie de escalabilidad

Con el mismo entorno y desde este directorio, ejecutar `& $py prepare_scaling.py`, `cargo +stable run --release --bin scaling` y `& $py compare_scaling.py`. Se generan modelos y fixtures locales en scaling/ para 96, 128, 192 y 256. Conservar los originales antes de regenerar. La ruta upstream está fijada al entorno Windows del operador. Los resultados agregados de esta serie están en results/modelos/ingenieria-tinyissimo-v8/benchmark-2026-12-02/tinyissimoyolo-v8-scaling-summary.csv; no se han recibido los CSV individuales ni los hashes de los cuatro ONNX. Los scripts reproducen los bloques del chat, no una copia verificada del disco local.
