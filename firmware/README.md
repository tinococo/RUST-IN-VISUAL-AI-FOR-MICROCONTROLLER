# Rust firmware

Store reproducible embedded implementations here after the experimental platform is confirmed.

## Initial bring-up — Issues #9 and #16

The local project NEUROYAM was generated independently of this repository using esp-generate 2.0.0 on Windows PowerShell. Rust code compiled and executed on the ESP32-S3; the PSRAM allocator and a 1 MiB memory test passed on 2026-11-28. See [learning and setup guide](../docs/methodology/rust-esp32-setup.md), [hardware record](../hardware/esp32-s3.md) and [diagnostic results](../results/esp32s3-bringup-2026-11-28.csv).

The complete local firmware tree and Cargo.lock have not yet been imported. The guide records the actual configuration and diagnostic code fragments supplied during the session, not a verified standalone source release. Import the project excluding target/, local credentials and generated build outputs; retain Cargo.lock, rust-toolchain.toml (if present), .cargo configuration, esp-config.toml and source. Then reproduce the build and flash from the repository before closing Issue #16.
