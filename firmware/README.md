# Firmware en Rust

Almacena aquí las implementaciones embebidas reproducibles después de confirmar la plataforma experimental.

## Puesta en marcha inicial — Issues #9 y #16

El proyecto local NEUROYAM se generó independientemente de este repositorio mediante esp-generate 2.0.0 en Windows PowerShell. El código Rust compiló y se ejecutó en el ESP32-S3; el allocator de PSRAM y una prueba de memoria de 1 MiB fueron exitosos el 2026-11-28. Consulta la [guía de aprendizaje y configuración](../docs/methodology/rust-esp32-setup.md), el [registro de hardware](../docs/hardware.md) y los [resultados del diagnóstico](../results/laboratorio/neuroyams-lab/2026-11-28-bringup/esp32s3-bringup-2026-11-28.csv).

El árbol completo del proyecto local (código, `Cargo.lock`, `rust-toolchain.toml`, configuración `.cargo`, `esp-config.toml` y las entradas generadas) está importado en [`neuroyam-esp32s3/`](neuroyam-esp32s3/README.md), con instrucciones de compilación, flash y monitorización. La compilación `release` de los tres binarios se reprodujo desde esa copia el 2026-12-06 (ver el [diario](../docs/journal/posts/2026-12-06-firmware-neuroyam.md)). El flash desde el repositorio no se ha repetido en la placa: queda pendiente antes de cerrar el Issue #16. La antigua carpeta `esp32-integration/` se eliminó el 2026-12-14: su `vision.rs` era el mismo que `neuroyam-esp32s3/src/bin/vision.rs`, salvo una línea de comentario.
