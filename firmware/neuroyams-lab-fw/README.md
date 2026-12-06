# Firmware experimental de NEUROYAMS LAB (ESP32-S3 N16R8)

Firmware en Rust (`esp-hal`, `no_std`) que implementa el lado dispositivo del protocolo USB v1 de NEUROYAMS LAB (`docs/lab/protocolo-usb.md`) sobre el USB-Serial-JTAG nativo del ESP32-S3. Su comportamiento de referencia es el simulador `lab/neuroyams_lab/simulador.py`.

**Estado:** compila y pasa las pruebas de host. **No se ha flasheado ni ejecutado en la placa**: no existe todavía ninguna medición de este firmware.

## Estructura

| Directorio | Contenido |
|---|---|
| `protocolo/` | Crate `neuroyams-lab-protocolo` (`no_std` + `alloc`): CRC-32, `codificar`, `Emisor` y `Decodificador` incremental con resincronización. Compila en host y en Xtensa. |
| `dispositivo/` | Binario `neuroyams-lab-fw` para `xtensa-esp32s3-none-elf`. Tiene su propio `.cargo/config.toml` y `rust-toolchain.toml` (canal `esp`). Depende de `protocolo` por ruta. |

Módulos de `dispositivo/src`: `bin/main.rs` (arranque, heaps y bucle), `hw.rs` (USB-Serial-JTAG, relojes, memoria), `sesion.rs` (despacho de mensajes y JSON) y `motor.rs` (trait `Motor` y motores de diagnóstico).

## Qué hace

- Al arrancar imprime una sola línea de texto, `neuroyams-lab-fw <versión> <commit> listo`. Después todo aviso va como mensaje `LOG` del protocolo (suprimidos en modo `benchmark`).
- Heap interno de 73 744 B y heap externo en la PSRAM (`esp_alloc::psram_allocator!`). Los tensores se reservan solo en PSRAM (`max_tensor_bytes` = 4 MiB).
- Motores de diagnóstico, no neuronales: `identidad` y `estadisticas`. El trait `Motor` permite añadir motores neuronales (por ejemplo TFLM + ESP-NN por FFI, una vez validados por 1chan) sin cambiar el protocolo; véase el comentario de `motor.rs`. No hay intérprete INT8.
- `IDENTIDAD`: `commit` lo inyecta `build.rs` (`-sucio` si hay cambios sin confirmar); `revision` y `psram_bytes` se leen en ejecución; `flash_bytes` va a `null` porque esp-hal no lo expone. Nada se presenta como medición sin serlo.
- `RESULTADO`: `ciclos` con el contador CCOUNT de Xtensa y `tiempo_us` con el temporizador del sistema, ambos alrededor de cada repetición del motor; `memoria` con los libres de esp-alloc por región; `arena_bytes`, `scratch_bytes`, `persistente_bytes` y `por_operador` a `null`.
- Nunca activa la bandera `SIMULADO`; envía `"origen": "esp32s3"` y `"sintetico": false`.

## Compilar

```bash
cd firmware/neuroyams-lab-fw/dispositivo
cargo +esp build --release
xtensa-esp32s3-elf-size target/xtensa-esp32s3-none-elf/release/neuroyams-lab-fw
```

Requiere el toolchain `esp` (espup) y el GCC de Xtensa en el `PATH` (en Windows, `~/.rustup/toolchains/esp/xtensa-esp-elf/bin`). Para fijar el commit a mano: variable de entorno `NEUROYAMS_COMMIT`.

## Probar en host

```bash
cd firmware/neuroyams-lab-fw/protocolo
cargo test
```

Sin la configuración de Xtensa. Las pruebas comprueban: `crc32("123456789") == 0xCBF43926`; igualdad byte a byte de `codificar` con cada `trama_hex` de `lab/pruebas/fixtures/tramas-v1.json`; decodificación de esos vectores; resincronización con texto intercalado y CRC corrupto alimentando el flujo en trozos; timeout de trama incompleta; y límite de `MAX_CARGA`. Los motores y el despacho (`dispositivo/`) dependen de esp-hal y no tienen pruebas de host.

## Flashear

> **Advertencia:** flashear requiere la **autorización del usuario** y que la placa **no esté reservada por otro experimento**. No ejecutes `espflash` ni abras el puerto serie (`COM12`) sin comprobarlo.

Con la placa libre y autorizada: `cargo +esp run --release` dentro de `dispositivo/` (usa `espflash flash --monitor --chip esp32s3`, definido en `.cargo/config.toml`). El cliente de `lab/` debe abrir el puerto con `dtr=False` y `rts=False`.

## Divergencias respecto al simulador

- Límite de 512 repeticiones por `INFERIR` (`ERROR repeticiones_excesivas`), para que `RESULTADO` quepa en `MAX_CARGA`; si aun así no cupiera, `ERROR carga_demasiado_grande`.
- `destino` del tensor de salida: `"psram"` (el simulador usa `"auto"`).
- `TELEMETRIA` incluye `"sintetico": false`, como el simulador incluye `true`.
- Errores nuevos: `memoria_insuficiente` si la PSRAM no basta.
- `ciclos` es la diferencia de CCOUNT de 32 bits: válida para repeticiones de menos de ~17 s a 240 MHz. `sram_minima` es el mínimo en los puntos de muestreo (cada iteración del bucle y cada mensaje), no un mínimo continuo.
- Si el host no lee, el envío se abandona tras 100 ms sin avance y la trama queda truncada (el decodificador del host resincroniza).
