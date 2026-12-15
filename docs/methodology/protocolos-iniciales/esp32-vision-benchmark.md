# Benchmark inicial ESP32-S3 — Issue #18

> **Protocolo histórico** (noviembre de 2026), anterior a la Fase I. Se conserva como registro; el método final está en [Estado de las Fases II y III](../../fase2/estado-fase2-fase3.md).

Propuesta pendiente de ejecución física. Se añade un binario separado vision_bench, sin modificar vision ni el diagnóstico original. Requiere la configuración y dependencias del firmware local ya utilizado (esp-hal, esp-backtrace, esp-println, esp-bootloader-esp-idf, MicroFlow fijado y nalgebra).

- Mismo modelo INT8 y ocho fixtures ya validados. Comprobar los SHA256 del modelo y fixtures copiados contra el manifest.
- CpuClock::max() solicitado; registrar frecuencia efectiva/configuración si disponible. Sin cámara, WiFi ni PSRAM inicializada por este binario.
- 10 warm-up por fixture y 100 inferencias medidas por fixture: 800 mediciones. Se usa esp_hal::time::Instant (microsegundos) y black_box para dificultar eliminación del cálculo. Construcción del buffer fuera del intervalo, ejecución de predict_quantized (incluye dequantización de salida) dentro. Puede incluir movimientos de datos, barrera de optimización y overhead del temporizador.
- Validación numérica y argmax fuera del intervalo en cada repetición; tolerancia original. No imprimir dentro del intervalo. Medir overhead del temporizador vacío por separado, sin restarlo automáticamente.
- Por fixture se reportan mínimo, media, mediana, p95 por rango más cercano y máximo. Globalmente media, mínimo, máximo y número de PASS. No representa una evaluación de accuracy ni un benchmark estadísticamente independiente de 800 imágenes.
- Guardar salida de espflash (tamaño de imagen de aplicación si aparece), tamaño del ELF como dato distinto, versiones de Cargo/rustc, Cargo.lock, configuración y hashes. No equiparar tamaño ELF con flash usada. Los segmentos del bootloader no miden RAM pico ni stack máximo.

Desde la raíz del repositorio, tras integrar el PR:

~~~powershell
neurorepo
$fw = "D:\investigacion\NEUROYAMS-LAB\NEUROYAM"
Copy-Item firmware/neuroyam-esp32s3/src/bin/vision_bench.rs "$fw\src\bin\"
neuroesp
Get-FileHash generated/model.tflite, generated/fixtures.rs -Algorithm SHA256
cargo build --release --bin vision_bench
Get-Item target/xtensa-esp32s3-none-elf/release/vision_bench | Select-Object Name,Length
cargo run --release --bin vision_bench -- --port COM12
~~~

Confirmar puerto y comparar hashes antes de flashear. Flashear sustituye la aplicación activa, no sus fuentes. Salir del monitor con Ctrl+C si corresponde.

Pendientes independientes: medición de stack/heap pico mediante instrumentación validada, energía mediante medición de potencia integrada en el tiempo, baseline C++ TFLM con mismas condiciones, evaluación de validation completa (PR #31). No atribuir diferencias al lenguaje sin controlar los kernels y compiladores. No se ha ejecutado este benchmark ni validado la compilación en Xtensa desde el chat.

API de tiempo: https://docs.espressif.com/projects/rust/esp-hal/main/esp32s3/src/esp_hal/time.rs.html
