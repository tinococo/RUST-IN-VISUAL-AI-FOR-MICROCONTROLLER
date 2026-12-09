# Firmware experimental de NEUROYAMS LAB (ESP32-S3 N16R8)

Lado dispositivo del protocolo USB v1 de NEUROYAMS LAB (`docs/lab/protocolo-usb.md`) sobre el USB-Serial-JTAG nativo del ESP32-S3. Su comportamiento de referencia es el simulador `lab/neuroyams_lab/simulador.py`. Hay dos firmwares, y los dos comparten el núcleo Rust `nucleo/`:

- **`dispositivo/`, `neuroyams-lab-fw` (esp-hal, Rust puro):** motores de diagnóstico `identidad` y `estadisticas`.
- **`idf/`, `neuroyams-lab-fw-idf` (ESP-IDF v5.5.4):** añade el motor neuronal `tflm-esp-nn` (TFLite Micro + ESP-NN) con `mcunet-in0`, `micronets-vww2-oficial` y `person-detect-tflm`. Reutiliza las dependencias, los operadores, la arena y el `sdkconfig` validados por 1chan (PR #68).

**Estado (2026-12-06):** los dos están validados en la placa, con mediciones en `docs/lab/tflm-esp32s3.md` y `results/laboratorio/neuroyams-lab/2026-12-06-tflm-esp32s3/`.

## Estructura

| Directorio | Contenido |
|---|---|
| `protocolo/` | Crate `neuroyams-lab-protocolo` (`no_std` + `alloc`): CRC-32, `codificar`, `Emisor` y `Decodificador` incremental con resincronización. Compila en host y en Xtensa. |
| `nucleo/` | Crate `neuroyams-lab-nucleo` (`no_std` + `alloc`, sin hardware): trait `Plataforma`; `Sesion<P>` (despacho de mensajes, JSON y tensores, con `MAX_TENSORES_RETENIDOS` = 4); trait `Motor` y motores de diagnóstico. La feature `psram-esp-alloc` reserva los tensores en la PSRAM de esp-alloc. Tiene pruebas de host. |
| `dispositivo/` | Binario `neuroyams-lab-fw` para `xtensa-esp32s3-none-elf`. `hw.rs` implementa `Plataforma` con esp-hal (`PlataformaEspHal`); `bin/main.rs` contiene el arranque, los heaps y el bucle `sesion.paso()`. Tiene su propio `.cargo/config.toml` y `rust-toolchain.toml` (canal `esp`). |
| `idf/` | Proyecto ESP-IDF `neuroyams_lab_fw_idf`. `main/plataforma.c`: driver USB, heap, reloj y la tabla C `NyPlataformaC`. `main/ny_tflm.cc`: `MicroInterpreter`, perfilador y modelos `.incbin`. `nucleo-ffi/`: el núcleo como biblioteca estática (`ny_nucleo_ejecutar`) y `MotorTflm` en Rust. `herramientas/compilar.ps1`: compilación completa. |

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

Firmware ESP-IDF (PowerShell; ESP-IDF v5.5.4 en `C:\Espressif` y clones de esp-tflite-micro `131773e` y esp-nn `9f16d67` en `<NEUROYAMS-LAB>\tmp-mcu`, o en `NY_ESP_TFLITE_MICRO_DIR` y `NY_ESP_NN_DIR`):

```powershell
cd firmware/neuroyams-lab-fw/idf
.\herramientas\compilar.ps1 -Build D:\ruta\corta\b-idf
```

Los modelos se toman por defecto de `<NEUROYAMS-LAB>\upstream\...` y de `.vision-data\person_detect.tflite` (ver `main/CMakeLists.txt`). Al arrancar, el firmware calcula su SHA-256 y lo publica en `IDENTIDAD.modelos`.

## Probar en host

```bash
cd firmware/neuroyams-lab-fw/protocolo && cargo test
cd ../nucleo && cargo test      # sesión completa con una plataforma y un motor falsos
```

Sin la configuración de Xtensa. Las pruebas de `nucleo/` comprueban: `IDENTIDAD` con plataforma, componentes y modelos; el ACK de `CONFIGURAR` con el modelo preparado; los errores de modelo desconocido y de entrada incompatible; la supresión de `LOG` y del perfil en `benchmark`; y el límite de tensores retenidos. Las de `protocolo/` comprueban: `crc32("123456789") == 0xCBF43926`; igualdad byte a byte de `codificar` con cada `trama_hex` de `lab/pruebas/fixtures/tramas-v1.json`; decodificación de esos vectores; resincronización con texto intercalado y CRC corrupto alimentando el flujo en trozos; timeout de trama incompleta; y límite de `MAX_CARGA`. Solo la capa de hardware (`dispositivo/src/hw.rs`, `idf/main/*.c|cc`) queda sin pruebas de host.

## Flashear

> **Advertencia:** flashear requiere la **autorización del usuario** y que la placa **no esté reservada por otro experimento**. No ejecutes `espflash` ni abras el puerto serie (`COM12`) sin comprobarlo.

Con la placa libre y autorizada:

- **esp-hal:** `cargo +esp run --release` dentro de `dispositivo/`. Usa `espflash flash --monitor --chip esp32s3`, definido en `.cargo/config.toml`.
- **ESP-IDF:** `python -m esptool --chip esp32s3 -p COM12 -b 460800 --before default_reset --after hard_reset write_flash "@flash_args"` desde el directorio de compilación.

Antes de flashear, haz un respaldo de la Flash completa (`espflash read-flash 0 0x1000000`) y comprueba su SHA-256. El cliente de `lab/` debe abrir el puerto con `dtr=False` y `rts=False`. Un reinicio por RTS **no** retira el puerto USB: el cliente lo detecta porque cambia la `sesion` de las tramas.

## Divergencias respecto al simulador

- Límite de 512 repeticiones por `INFERIR` (`ERROR repeticiones_excesivas`), para que `RESULTADO` quepa en `MAX_CARGA`; si aun así no cupiera, `ERROR carga_demasiado_grande`.
- `destino` del tensor de salida: `"psram"` (el simulador usa `"auto"`).
- `TELEMETRIA` incluye `"sintetico": false`, como el simulador incluye `true`.
- Errores nuevos: `memoria_insuficiente` si la PSRAM no basta.
- `ciclos` es la diferencia de CCOUNT de 32 bits: válida para repeticiones de menos de ~17 s a 240 MHz. `sram_minima` es el mínimo en los puntos de muestreo (cada iteración del bucle y cada mensaje), no un mínimo continuo.
- Si el host no lee, el envío se abandona tras 100 ms sin avance y la trama queda truncada (el decodificador del host resincroniza).
