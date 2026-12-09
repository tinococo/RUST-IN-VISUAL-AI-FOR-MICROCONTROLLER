---
date: 2026-12-06
---

# Firmware Rust del ESP32-S3 publicado y compilable desde main

Se importó el proyecto local NEUROYAM a `firmware/neuroyam-esp32s3/` (Issues #9 y #16) y se comprobó que compila desde esa copia del repositorio.

<!-- more -->

## Qué se hizo

- Importación del árbol completo: `Cargo.toml`, `Cargo.lock`, `rust-toolchain.toml`, `.cargo/config.toml`, `.cargo/esp-config.toml`, `build.rs`, `src/` (tres binarios: `NEUROYAM`, `vision`, `vision_bench`) y `generated/` (modelo, fixtures y manifest). Se excluyeron `target/`, `.git/` y `.vscode/`. No se hallaron rutas personales, correos ni tokens.
- `generated/` contiene el clasificador lineal INT8 de BloodMNIST entrenado por el proyecto y ocho imágenes de validation del dataset (CC BY 4.0, atribución en el README del proyecto). Los SHA-256 coinciden con `results/laboratorio/neuroyams-lab/2026-11-29-vision-control/host-manifest-2026-11-29.md`. `build.rs` solo configura el linker.
- Compilación: `cargo build --release --locked --bins` con `CARGO_TARGET_DIR` fuera del repositorio, toolchain `esp` (`rustc 1.97.0-nightly (8ea53bcd7 2026-07-08)`, `cargo 1.97.0-nightly`, `espflash 4.7.0`). Resultado: éxito en 1 min 14 s, sin modificar `Cargo.lock`; solo advertencias del linker (segmento LOAD con RWX).
- No se tocó la placa ni COM12.

## Comparación con el respaldo de la placa

Se generó la imagen con `espflash save-image --chip esp32s3 --flash-size 16mb` (115 344 bytes, igual que los 115 344 bytes reportados en el benchmark del 2026-11-29) y se comparó con la partición `factory` (offset 0x10000) del respaldo `esp32s3-ac276eaae91c-2026-12-06.bin` (tabla de particiones leída en 0x8000). Tras la imagen, el respaldo contiene solo 0xFF.

Difieren 71 bytes en tres zonas: 0x70-0x89 (hora y fecha de compilación del descriptor de la aplicación: el respaldo dice 2026-11-29 04:19:00; la compilación nueva, 2026-12-06), 0xB0-0xCF (SHA-256 del ELF del descriptor) y 0x1C26F-0x1C28F (checksum y SHA-256 finales de la imagen, que dependen de los bytes anteriores). El resto de los 115 273 bytes es idéntico, es decir, el código y los datos coinciden.

## Limitaciones

No demostrado: que el SHA-256 del ELF difiera solo por la fecha y no por otro factor (no se analizó el ELF original, que no se conserva); reproducibilidad bit a bit con otra fecha o ruta de compilación; que `scripts/vision/prepare_baseline.py` regenere `generated/` con los mismos hashes; ejecución en la placa de la imagen compilada desde el repositorio (no se flasheó). El CI interno (`.github/workflows`) no se ejecuta por estar en un subdirectorio.
