# Firmware en Rust

Almacena aquí las implementaciones embebidas reproducibles después de confirmar la plataforma experimental.

## Puesta en marcha inicial — Issues #9 y #16

El proyecto local NEUROYAM se generó independientemente de este repositorio mediante esp-generate 2.0.0 en Windows PowerShell. El código Rust compiló y se ejecutó en el ESP32-S3; el allocator de PSRAM y una prueba de memoria de 1 MiB fueron exitosos el 2026-11-28. Consulta la [guía de aprendizaje y configuración](../docs/methodology/rust-esp32-setup.md), el [registro de hardware](../hardware/esp32-s3.md) y los [resultados del diagnóstico](../results/esp32s3-bringup-2026-11-28.csv).

Todavía no se han importado el árbol completo del firmware local ni Cargo.lock. La guía registra la configuración real y los fragmentos de código de diagnóstico proporcionados durante la sesión, no una versión autónoma y verificada del código fuente. Importa el proyecto excluyendo target/, credenciales locales y archivos generados por el build; conserva Cargo.lock, rust-toolchain.toml (si existe), la configuración .cargo, esp-config.toml y el código fuente. Después reproduce el build y el flash desde el repositorio antes de cerrar el Issue #16.
