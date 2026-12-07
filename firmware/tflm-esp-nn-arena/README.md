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

Los modelos `.tflite` **no** están en el repositorio. `ny_modelos.S`, generado por `main/CMakeLists.txt` en el directorio de build, los embebe con `.incbin` desde su ruta. Por defecto se usa `<padre del repositorio>/upstream/...` y `.../RUST-IN-VISUAL-AI-FOR-MICROCONTROLLER/.vision-data/person_detect.tflite`. Se pueden cambiar con `NY_LAB_DIR`, `NY_MODELO_MCUNET_IN0`, `NY_MODELO_MICRONETS_VWW2` y `NY_MODELO_PERSON_DETECT`, o sustituir la lista completa con `NY_MODELOS` (véase abajo). Las fixtures sí están en `results/`.

## Parámetros de build (lista de modelos, arena y partición)

Añadidos en la Fase I de 1chan (Issue #18, [`docs/model-analysis/mcu-fase1-1chan.md`](../../docs/model-analysis/mcu-fase1-1chan.md)). Sin ellos, el firmware es el del PR #68: los tres modelos, arena estática de 245 760 B en RAM interna y aplicación de 3 MB.

| Parámetro (`compilar.ps1`) | Variable de CMake | Por defecto | Efecto |
|---|---|---|---|
| `-Modelos <lista.csv>` | `NY_MODELOS` (también de entorno) | los 3 modelos del PR #68 | Lista de modelos embebidos (véase abajo). |
| `-ArenaBytes <B>` | `NY_ARENA_BYTES` | 245 760 | Tamaño de la arena. En RAM interna el máximo que enlaza ronda los 259 KB (256 KiB desbordan `dram0_0_seg` por 3016 B). |
| `-ArenaPsram` | `NY_ARENA_PSRAM=1` | 0 | Arena en PSRAM con `heap_caps_aligned_alloc(16, NY_ARENA_BYTES, MALLOC_CAP_SPIRAM \| MALLOC_CAP_8BIT)` en `app_main()`. Mismo diseño, nombres y CABECERA (`arena_ubicacion`, `arena_interna`) que el PR #73 de 3chan. **Los tiempos no son comparables con los de RAM interna.** |
| `-MaxOps <n>` | `NY_MAX_OPS` | 128 | Operadores del perfil por operador (fase P). Hace falta 256 para modelos con más de 128 operadores. |
| `-ParticionGrande` | `sdkconfig.defaults.particion_grande` | no | Usa `partitions-grande.csv` (aplicación de `0xFF0000` B) cuando los modelos y lotes no caben en 3 MB. |

**Lista de modelos.** CSV con cabecera `nombre,modelo,entrada,salida,lote`. Las rutas pueden ser absolutas, relativas a la raíz del repositorio o con los prefijos `lab:` (`NY_LAB_DIR`, por defecto el padre del repositorio) y `lotes:` (variable de entorno `NY_LOTES_DIR`, que fija `-Lotes`). `entrada` y `salida` son la fixture de la fase A; `lote`, si no está vacío, es el directorio con `<nombre>_entradas.bin`, `<nombre>_salidas.bin` y `<nombre>_casos.txt` (`herramientas/preparar_lotes.py --modelos ...`), y activa F1 para ese modelo. CMake genera en el directorio de build `ny_modelos.S` (los `.incbin`, alineados a 16 B, en el mismo orden que el antiguo `main/modelos.S`) y `ny_modelos.inc` (la tabla `kModelos`). Los `.tflite` nunca se copian al repositorio. Ejemplos en `listas/`:

```powershell
.\herramientas\compilar.ps1 -Variante espnn -Build <dir>-int -Lotes <lotes> -Invocaciones 11 `
    -Modelos firmware/tflm-esp-nn-arena/listas/fase1-1chan-interna.csv -ArenaBytes 256000 -MaxOps 256 -ParticionGrande
.\herramientas\compilar.ps1 -Variante espnn -Build <dir>-psram -Lotes <lotes> -Invocaciones 11 `
    -Modelos firmware/tflm-esp-nn-arena/listas/fase1-1chan-psram.csv -ArenaBytes 3145728 -ArenaPsram -MaxOps 256 -ParticionGrande
```

El *resolver* registra además `MUL` y `TRANSPOSE` (14 operadores), que usa `tinyengine-mcunetv2-large`; `CargarEntrada()` admite entradas float32 además de int8 (copia de bytes). En salidas float32, `max_abs_dif` es la diferencia entre bytes y solo `identica`/`coincidencias` son interpretables.

`herramientas/capturar_arranque.py` captura un arranque completo con `espflash monitor --non-interactive` (que reinicia el chip) hasta N líneas `FIN`.

## Ejecutar en QEMU

```powershell
python .\herramientas\qemu_ejecutar.py --build <dir>\b-espnn --salida qemu.txt --ciclos 1 --ruta-dll "C:\Program Files\Git\mingw64\bin"
```

`--ruta-dll` hace falta en Windows: el `qemu-system-xtensa.exe` de EIM importa `libiconv-2.dll` y no la incluye.

## Archivos

- `sdkconfig.defaults`: 16 MB de flash, CPU a 240 MHz, caché de datos de 64 KB, PSRAM octal (sin usar por la arena), `-O2`, ESP-NN optimizado y bit-exacto, consola UART0 y USB-Serial-JTAG secundaria.
- `sdkconfig.defaults.ansi_c`: ESP-NN en ANSI C. Solo sirve para separar en QEMU un fallo del emulador de un defecto del firmware. **No** es la configuración de los PR #59 y #64.
- `partitions.csv`: aplicación de 3 MB (los modelos ocupan unos 1,58 MB).
- `partitions-grande.csv` y `sdkconfig.defaults.particion_grande`: aplicación de `0xFF0000` B (Fase I de 1chan).
- `listas/`: listas de modelos de la Fase I de 1chan (RAM interna y PSRAM).
