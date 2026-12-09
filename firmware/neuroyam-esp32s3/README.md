# NEUROYAM: firmware Rust del ESP32-S3 (esp-hal + MicroFlow)

Proyecto Rust `no_std` para el ESP32-S3 (módulo WROOM-1 octal PSRAM) importado desde el proyecto local `NEUROYAM`, generado con `esp-generate` 2.0.0 (Issues #9 y #16). El proyecto se importó con el árbol completo para que pueda compilarse desde `main`. El contenido es el del proyecto local, salvo lo indicado en «Qué se excluyó».

## Binarios

| Binario | Fuente | Qué hace |
| --- | --- | --- |
| `NEUROYAM` | `src/bin/main.rs` | Diagnóstico inicial: heap interno, PSRAM, prueba de memoria de 1 MiB y bucle «Hello world!». |
| `vision` | `src/bin/vision.rs` | Humo del control lineal de BloodMNIST: 8 fixtures, imprime `SMOKE_TEST=PASS/FAIL`. |
| `vision_bench` | `src/bin/vision_bench.rs` | Benchmark del mismo modelo: imprime `BENCH,...` y `BENCH_TEST=PASS` (ver `results/laboratorio/neuroyams-lab/2026-11-29-vision-control/esp32s3-vision-benchmark-2026-11-29.txt`). Es el firmware que tenía la placa al 2026-12-06. |

`src/vision_smoke.rs` carga `generated/model.tflite` con la macro `#[model]` de MicroFlow (`microflow-rs`, fijado por `rev` en `Cargo.toml`) y compara con la referencia INT8 de TFLite.

## Entradas generadas (`generated/`)

| Archivo | SHA-256 | Origen |
| --- | --- | --- |
| `model.tflite` | `a9788feec94bdfa20e23594b0ba30b36cec35d7607b9e6a6b2dde4793c1d1003` | Clasificador lineal INT8 entrenado por el proyecto sobre BloodMNIST (TensorFlow 2.15.1, seed 42, 10 épocas). No es un modelo de terceros. |
| `fixtures.rs` | `fb6ffe798ed647e2430b46ef00535fff4b89ccbec506c62a8c2db08bae22f2c2` | Ocho imágenes de validation de BloodMNIST cuantizadas más su salida INT8 de referencia. |
| `manifest.json` | `e5a1e29b7fcfd114b880ca8e08f3ddc28d4f5e9608aa068b20b35d0cd943413c` | Procedencia: URL, hashes del dataset, versiones, seed e índices de calibración. |

Licencia y procedencia: el dataset BloodMNIST (MedMNIST v2, Zenodo `10519652`) es CC BY 4.0; hay que citar MedMNIST y Acevedo et al. Las ocho imágenes de `fixtures.rs` y los pesos derivados se redistribuyen con esa atribución. `build.rs` solo configura el linker y no lee datos ni rutas externas. La cabecera de `fixtures.rs` dice «no subir imágenes ni pesos sin autorización»; el equipo autorizó esta publicación (orden del investigador principal el 2026-12-06) y el archivo se conserva byte a byte para no alterar su hash.

Regeneración: `scripts/vision/prepare_baseline.py` produce el mismo tipo de artefactos (descarga el dataset con verificación MD5). No se ha comprobado que reproduzca byte a byte estos hashes; por eso se publican los artefactos originales.

## Compilar

Requiere el toolchain `esp` (espup; `rust-toolchain.toml` lo selecciona), y acceso a la red para el `git` de `microflow-rs` la primera vez.

```bash
cd firmware/neuroyam-esp32s3
export CARGO_TARGET_DIR="$TEMP/neuroyam-target"   # fuera del repositorio
cargo build --release --locked --bin vision_bench
```

Versiones usadas en la verificación (2026-12-06): `rustc 1.97.0-nightly (8ea53bcd7 2026-07-08)`, `cargo 1.97.0-nightly (c980f4866 2026-06-30)`, `espflash 4.7.0`. El ELF queda en `$CARGO_TARGET_DIR/xtensa-esp32s3-none-elf/release/vision_bench`. Aparece una advertencia del linker por un segmento LOAD con permisos RWX (ya registrada, sin resolver).

## Flashear y monitorizar

**Coordina antes el uso del puerto COM12 (placa compartida): no flashees sin avisar al responsable de la placa.**

```bash
espflash flash --chip esp32s3 --port COM12 "$CARGO_TARGET_DIR/xtensa-esp32s3-none-elf/release/vision_bench"
espflash monitor --port COM12        # Ctrl+R reinicia la placa; Ctrl+C sale
```

`cargo run --release --bin vision_bench` hace lo mismo mediante el `runner` de `.cargo/config.toml` (sin `--port`; elige el puerto interactivamente).

## Qué se excluyó

- `target/` y `.git/` del proyecto local (artefactos de compilación e historial vacío sin commits).
- `.vscode/` (ajustes del editor; no contenían credenciales, pero ya está en el `.gitignore` del proyecto).

No se encontraron rutas personales, correos ni tokens en los archivos importados (`build.rs`, `.cargo/*`, `AGENTS.md`, `.github/`). El `AGENTS.md` interno es el generado por `esp-generate` (en inglés, sin cambios); las reglas del repositorio están en el `AGENTS.md` de la raíz.

`.github/workflows/rust_ci.yml` es el CI generado; al estar en un subdirectorio, GitHub no lo ejecuta (solo lee `.github/` de la raíz). Se conserva como referencia.

## Reproducibilidad frente a la placa

Ver la entrada del diario `docs/journal/posts/2026-12-06-firmware-neuroyam.md`: la imagen de la aplicación de `vision_bench` compilada desde esta copia coincide con la región de la aplicación del respaldo de la placa excepto 71 bytes (fecha y hora de compilación del descriptor de la aplicación, hash SHA-256 del ELF y checksum/hash final de la imagen).
