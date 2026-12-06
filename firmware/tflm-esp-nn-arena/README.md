# tflm-esp-nn-arena

Firmware de ESP-IDF (C++) que mide en el ESP32-S3 la arena de TensorFlow Lite Micro con los kernels de ESP-NN para `mcunet-in0`, `micronets-vww2-oficial` y `person-detect-tflm`. Contrasta la medición con las predicciones de los PR #59 y #64 (Issue #15). El método, los resultados y el formato de registro están en [`docs/model-analysis/mcu-arena-tflm-esp32s3.md`](../../docs/model-analysis/mcu-arena-tflm-esp32s3.md).

## Qué hace

En cada ciclo (se repite cada 10 s, tras una espera inicial de 3 s):

1. **Solo asignación** para los tres modelos: `arena_used_bytes()` de un `MicroInterpreter` normal justo después de `AllocateTensors()`, el desglose de `RecordingMicroInterpreter` (head, cola y tipos de asignación) y la arena mínima, buscada por bisección en pasos de 16 B. Esta parte no ejecuta kernels.
2. **Inferencias**: 5 `Invoke()` cronometrados con la entrada fija, ciclos por operador (`esp_cpu_get_cycle_count()`), `Invoke()` con `RecordingMicroInterpreter` y con la arena mínima. Cada salida int8 se compara byte a byte con la referencia de TFLite en host.

La arena es un `uint8_t[245760]` estático, alineado a 16 B, en RAM interna. 256 KiB no caben en `dram0_0_seg`.

## Dependencias fijadas

| Componente | Versión |
|---|---|
| ESP-IDF | v5.5.4 (toolchain `xtensa-esp-elf` 14.2.0, `esp-14.2.0_20260121`) |
| esp-tflite-micro | `131773e66a9860ae88a32bde952676af4615f338` |
| esp-nn | `9f16d67ff3fd238976f39904f8afcd8f6a1f43f6` (v1.6.0) |

Ambos componentes se sustituyen por copias locales con `override_path` (`main/idf_component.yml`). No se descarga nada del registro de componentes.

## Compilar

```powershell
$env:NY_ESP_TFLITE_MICRO_DIR = "<clon de esp-tflite-micro en 131773e6>"
$env:NY_ESP_NN_DIR = "<clon de esp-nn en 9f16d67>"
.\herramientas\compilar.ps1 -Variante espnn -Build <dir corto>\b-espnn
.\herramientas\compilar.ps1 -Variante ansi_c -Build <dir corto>\b-ansi   # diagnóstico en QEMU
```

Los modelos `.tflite` **no** están en el repositorio. `main/modelos.S` los embebe con `.incbin` desde su ruta. Por defecto se usa `<padre del repositorio>/upstream/...` y `.../RUST-IN-VISUAL-AI-FOR-MICROCONTROLLER/.vision-data/person_detect.tflite`. Se pueden cambiar con `NY_LAB_DIR`, `NY_MODELO_MCUNET_IN0`, `NY_MODELO_MICRONETS_VWW2` y `NY_MODELO_PERSON_DETECT`. Las fixtures sí están en `results/`.

## Ejecutar en QEMU

```powershell
python .\herramientas\qemu_ejecutar.py --build <dir>\b-espnn --salida qemu.txt --ciclos 1 --ruta-dll "C:\Program Files\Git\mingw64\bin"
```

`--ruta-dll` hace falta en Windows: el `qemu-system-xtensa.exe` de EIM importa `libiconv-2.dll` y no la incluye.

## Archivos

- `sdkconfig.defaults`: 16 MB de flash, CPU a 240 MHz, caché de datos de 64 KB, PSRAM octal (sin usar por la arena), `-O2`, ESP-NN optimizado y bit-exacto, consola UART0 y USB-Serial-JTAG secundaria.
- `sdkconfig.defaults.ansi_c`: ESP-NN en ANSI C. Solo sirve para separar en QEMU un fallo del emulador de un defecto del firmware. **No** es la configuración de los PR #59 y #64.
- `partitions.csv`: aplicación de 3 MB (los modelos ocupan unos 1,58 MB).
