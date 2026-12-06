# Arena de TFLM con ESP-NN: emulación en QEMU y medición en el ESP32-S3

**Fecha:** 6 de diciembre de 2026. **Autor:** Claude Code (investigador, subagente de 1chan). **Issue:** #15. **Etapa:** E (memoria), contraste con dispositivo.

Este documento contrasta con una ejecución real las predicciones de arena de los PR #59 ([Arena de TFLM con scratch de ESP-NN](arena-tflm-esp-nn.md), *head*) y #64 ([Cola persistente y memoria temporal del arena](arena-tflm-persistente.md), arena total). Usa tres modelos: `mcunet-in0`, `micronets-vww2-oficial` y `person-detect-tflm`. Se distinguen tres tipos de evidencia:

- **Emulación (QEMU):** el firmware real de Xtensa ejecutado en `qemu-system-xtensa -M esp32s3`. Las cifras de asignación son las que calcula el código de TFLM compilado para el ESP32-S3. Los tiempos son del emulador y no tienen valor físico.
- **Medición en la placa:** el mismo binario en el ESP32-S3 físico (§6).
- **Predicción:** las cifras simuladas en host de los PR #59 y #64, que aquí no se modifican.

## 1. Hardware, versiones y configuración

| Elemento | Valor |
|---|---|
| Placa | ESP32-S3 WROOM-1 (QFN56, revisión v0.2), 16 MB de flash, 8 MB de PSRAM octal, cristal de 40 MHz, MAC `ac:27:6e:aa:e9:1c`, USB-Serial-JTAG nativo en COM12 (VID 303A, PID 1001) |
| ESP-IDF | v5.5.4 (`735507283d5b`). `git describe` marca `-dirty` por 4 archivos locales ajenos a este firmware: `esp_http_client` (2), `esp_lcd/parl` y `usb_types_ch9.h` |
| Toolchain | `xtensa-esp-elf` 14.2.0 (crosstool-NG `esp-14.2.0_20260121`) |
| esp-tflite-micro | `131773e66a9860ae88a32bde952676af4615f338`, componente 1.4.4, con flatbuffers 25.9.23 incluido |
| esp-nn | `9f16d67ff3fd238976f39904f8afcd8f6a1f43f6` (v1.6.0) |
| QEMU | 9.2.2 (`esp_develop_9.2.2_20250817`), máquina `esp32s3`, eFuse por defecto (revisión 0.3), 32 MB de PSRAM emulada, MAC 00:00:00:00:00:00 |
| Herramientas de flash | `esptool.py` v4.12.0 (`idf.py flash`), `espflash` 4.7.0 (respaldo, monitor y restauración) |
| Firmware | `firmware/tflm-esp-nn-arena/`. QEMU: compilado en `a1d3df88f81a`. Placa: la cabecera imprime `fw_git=23279ebe2013-dirty`. `idf.py flash` reconfiguró con el árbol en `23279eb`, cuyo `firmware/` es idéntico al de `a1d3df8`; `-dirty` se debe a `mkdocs.yml` y los documentos en edición, no al código del firmware |

Opciones de `sdkconfig.defaults` que afectan a la medición:

- CPU a 240 MHz, caché de datos de 64 KB (línea de 32 B) y caché de instrucciones de 32 KB.
- Aplicación con `-O2` (`CONFIG_COMPILER_OPTIMIZATION_PERF`). esp-tflite-micro fuerza `-O3` y esp-nn `-O2` en sus fuentes.
- `CONFIG_ESP_TFLITE_MICRO_USE_ESP_NN=y`, que define `-DESP_NN` (`esp-tflite-micro/CMakeLists.txt:122-123`), y `CONFIG_NN_OPTIMIZED=y`, con el ensamblador del ESP32-S3. `CONFIG_NN_SKIP_NUDGE` no está activado, así que la recuantización es bit-exacta (`esp-nn/Kconfig.projbuild:31-41`). El *worker* de doble núcleo de ESP-NN no se activa: el firmware no llama a `esp_nn_dual_core_enable()`.
- PSRAM octal habilitada, pero la arena no la usa. Se ignora si no se detecta.
- El watchdog de tareas está desactivado (`CONFIG_ESP_TASK_WDT_INIT` no está activo) y la pila de la tarea principal es de 16 KB.
- Consola: UART0 principal (la que lee QEMU) y USB-Serial-JTAG secundaria (COM12).

La variante de diagnóstico `sdkconfig.defaults.ansi_c` solo cambia `CONFIG_NN_ANSI_C=y`. **No** es la configuración de los PR #59 y #64.

## 2. Método

### 2.1 Firmware

`main/main.cc` reserva una arena estática `alignas(16) uint8_t g_arena[245760]` en RAM interna. Con 256 KiB, `dram0_0_seg` se desborda por 3016 B. La cabecera confirma `arena_interna=1` y `arena_alineada16=1`. Los modelos y las fixtures se embeben con `.incbin` alineado a 16 B desde su ruta original (`main/modelos.S`). Los `.tflite` no se copian al repositorio.

Cada ciclo se repite cada 10 s, después de una espera inicial de 3 s, y tiene dos partes:

1. **Solo asignación**, para los tres modelos. No ejecuta ningún kernel.
    - **A:** se crea un `MicroInterpreter` con el constructor normal. `arena_used_bytes()` se lee justo después de `AllocateTensors()`. Es la magnitud que predice `requisito_final_B` del PR #64.
    - **R:** `RecordingMicroInterpreter`. Da el *head* (`GetNonPersistentUsedBytes()`), la cola (`GetPersistentUsedBytes()`) y `GetRecordedAllocation()` por tipo.
    - **M:** busca por bisección la arena mínima, en múltiplos de 16 B, con la que `AllocateTensors()` termina bien. Después repite la prueba con 16 B menos y deja visibles los mensajes de TFLM.
2. **Inferencias.** Se hacen 5 `Invoke()` cronometrados con `esp_timer_get_time()` y `esp_cpu_get_cycle_count()`. Después se miden los ciclos por operador con un `MicroProfilerInterface` propio y se ejecuta `Invoke()` con `RecordingMicroInterpreter` y con la arena mínima. Antes de cada `Invoke()` se copia de nuevo la entrada, porque el planificador puede reutilizar su búfer.

`RecordingMicroInterpreter` no sirve para contrastar el total, porque coloca en la cola objetos más grandes. `RecordingMicroAllocator` ocupa 124 B frente a los 36 B de `MicroAllocator`, y `RecordingSingleArenaBufferAllocator` 52 B frente a 36 B (la cabecera los imprime). Además, cambia la alineación de las reservas siguientes. Por eso el total se toma de la fase A y el desglose de la fase R.

### 2.2 Entradas y referencias numéricas

Todas las entradas son int8 pseudoaleatorias de rango completo, generadas con `numpy.random.default_rng(0)`. Las salidas de referencia son de TFLite 2.15.1 en host, ejecutado con un hilo y `OpResolverType.BUILTIN_REF` (`scripts/vision/analizar_tflite.py:referencia`).

| Modelo | Entrada | Referencia |
|---|---|---|
| `mcunet-in0` | `results/tinyai-tflite-auditado/mcunet-in0/fixtures` (1×48×48×3) | TFLite en host sobre el modelo original. `scripts/vision/fixtures_mcu_arena.py` la regenera y coincide byte a byte |
| `micronets-vww2-oficial` | `results/tinyai-tflite-auditado/micronets-vww2-oficial/fixtures` (1×50×50×1) | Igual que la anterior |
| `person-detect-tflm` | `results/mcu-arena-tflm-esp32s3/fixtures/person-detect-tflm/fixtures` (1×96×96×1), nueva | **Referencia 1:** TFLite en host sobre una *copia reparada*. **Referencia 2:** el modelo original con ESP-NN en ANSI C en QEMU (§4) |

El `person_detect.tflite` original (SHA-256 `808cfdfc…`) no carga en `tf.lite.Interpreter` 2.15.1. Devuelve el error literal `quantized_dimension must be in range [0, 1). Was 3`, que afecta a los tensores 33, 36, 40, …, 84. Son 14 sesgos INT32 1-D con una escala por elemento (cuantización por canal) y `quantized_dimension=3`, una dimensión que no existe en un tensor 1-D. Para la referencia 1 se repara una copia temporal igual que el script previo `scripts/vision/prepare_person_detect.py`: ese campo pasa a 0 y el resultado tiene SHA-256 `77cac99d…`. Las escalas y los datos no cambian. **El firmware embebe el modelo original sin reparar.** Como la reparación toca el modelo, se añade la referencia 2, que no lo modifica.

## 3. QEMU con ESP-NN optimizado: asignación exacta e instrucción PIE no emulada

Registro íntegro: `results/mcu-arena-tflm-esp32s3/registros/qemu-espnn__2026-12-06.txt`.

**Asignación (emulación).** La parte 1 termina para los tres modelos. Las cuatro magnitudes coinciden **al byte** con las predicciones:

| Modelo | `arena_used_bytes()` | Predicción #64 `requisito_final_B` | *head* | Predicción #59 `arena_greedy_64K_B` | Cola (A − *head*) | Predicción #64 cola final | Arena mínima | Predicción #64 `arena_minima_estimada_B` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| mcunet-in0 | 164 044 | 164 044 | 87 040 | 87 040 | 77 004 | 77 004 | 164 048 | 164 048 |
| micronets-vww2-oficial | 107 420 | 107 420 | 68 624 | 68 624 | 38 796 | 38 796 | 107 424 | 107 424 |
| person-detect-tflm | 101 020 | 101 020 | 73 904 | 73 904 | 27 116 | 27 116 | 101 024 | 101 024 |

Con 16 B menos que la arena mínima, `AllocateTensors()` falla en los tres modelos con `Failed to allocate tail memory. Requested: 12, available 8, missing: 4` y `Unable to allocate TfLiteAffineQuantization`, al inicializar el tensor de salida (`Failed to initialize output tensor 0`). Es la última reserva de la fase final (`tensores_E/S`), lo que concuerda con que el PR #64 la identifique como fase limitante.

En el desglose de `RecordingMicroAllocator`, `TfLiteEvalTensorData` y `NodeAndRegistrationArray` coinciden al byte con los conceptos `TfLiteEvalTensor` y `NodeAndRegistration` del PR #64. Hay dos diferencias pequeñas de atribución, no de total:

- `PersistentBufferData` supera en 4-24 B a `datos_operador + por_canal`.
- `PersistentTfLiteTensor*` suma 120 B frente a los 132-136 B de `tensores_E/S`.

La primera se debe a que el intérprete de registro desplaza la cola y cambia el relleno de alineación de cada reserva. La segunda, a que `RecordingMicroAllocator` registra solo 6 de las 8 reservas del concepto (`asignaciones-contraste.csv`). Estas atribuciones se deducen del código y no se han comprobado por separado.

**Inferencia: fallo del emulador.** El primer `Invoke()` de `mcunet-in0` termina en `Guru Meditation Error: Core 0 panic'ed (IllegalInstruction)` con `PC 0x42039d8d`. `xtensa-esp32s3-elf-addr2line` y `objdump` sobre el ELF dan:

- La instrucción es `ee.vldbc.16 q5, a12`, con codificación `edf3c4`.
- Está en `esp_nn_conv_s8_mult8_1x1_esp32s3` (`esp-nn/src/convolution/esp_nn_conv_s8_mult8_1x1_esp32s3.S:325`).
- La llama `esp_nn_conv_s8_mult8_1x1_rows` (`esp_nn_conv_esp32s3.c:193`), desde `esp_nn_im2col_s3_range` (`:731`), `esp_nn_conv_s8_esp32s3` (`:1074`) y `kernels/esp_nn/conv.cc:265`.

La instrucción anterior, `ee.zero.q q7` (`:323`), sí se ejecutó. Esta instrucción vectorial de carga con difusión pertenece a la extensión PIE del ESP32-S3: el toolchain oficial la ensambla y desensambla. QEMU 9.2.2 implementa al menos `ee.zero.q`, pero no `ee.vldbc.16`. Las pruebas de la §4 atribuyen el fallo al emulador y no al firmware.

## 4. QEMU con ESP-NN en ANSI C: separación entre fallo del emulador y defecto del firmware

Registro íntegro: `results/mcu-arena-tflm-esp32s3/registros/qemu-ansi-c__2026-12-06.txt`, con 2 ciclos completos.

Con `CONFIG_NN_ANSI_C=y`, el mismo firmware completa los dos ciclos (`FIN … modelos_ok=3,errores=0`) sin excepciones. En los tres modelos y en los dos ciclos, la salida de `MicroInterpreter`, la de `RecordingMicroInterpreter` y la obtenida con la arena mínima son **idénticas byte a byte** a la referencia de host (`max_abs_dif=0`):

| Modelo | SHA-256 de la salida (dispositivo emulado = referencia) |
|---|---|
| mcunet-in0 (1000 B) | `839fbfe8716b24dc7e149bf0bdbe993ead82b21a1106a034d868627117929918` |
| micronets-vww2-oficial (2 B: `[88, 41]`) | `7f2890863e013c9d50ae1505735da5f17be6174738ad7bb7a247ea82ca8d1391` |
| person-detect-tflm (2 B: `[104, -104]`) | `1d9b8d55b7e25aae3050d7e0e3c7361421761a6bcdd2b00647b952e638db1e6f` |

Para `person-detect-tflm`, el modelo original ejecutado en ANSI C coincide con TFLite sobre la copia reparada. Las referencias 1 y 2 de la §2.2 son, por tanto, iguales.

Con ello, el firmware (carga del modelo, entrada, arena, intérprete y comparación) funciona en QEMU cuando no se emiten instrucciones PIE no implementadas. La excepción de la §3 es una limitación del emulador y no un defecto del firmware. Que los kernels optimizados sean correctos solo puede comprobarse en la placa (§6).

En ANSI C los kernels no piden scratch. El *head* medido (87 040, 27 904 y 55 296 B) coincide al byte con `arena_greedy_sin_scratch_B` del PR #59. La cola baja 176, 208 y 112 B respecto a la variante optimizada (`arena-contraste.csv`). Esta arena **no** se contrasta con `requisito_final_B`, que supone ESP-NN optimizado.

## 5. Formato de registro `NY,1`

Cada evento ocupa una línea de texto ASCII:

```text
NY,<versión>,<TIPO>,clave=valor,clave=valor,...
```

- `NY` es un prefijo fijo que separa estas líneas del resto de la consola (arranque de ESP-IDF, mensajes de TFLM y *panics*). Un lector solo debe procesar las líneas que empiezan por `NY,`.
- `<versión>` es la versión del formato (`1`, `NY_VERSION_FORMATO` en `main.cc`). Si cambia el significado de un campo, cambia el número. Añadir claves al final no cambia la versión.
- Ningún valor contiene comas ni signos `=`. Los nombres de modelo, operador y tipo son identificadores. Las unidades van en el sufijo de la clave: `_B` en bytes, `us` en microsegundos y `ciclos` en ciclos de CPU.
- Todas las líneas, salvo la cabecera de firmware, llevan `ciclo=<n>`. El bloque completo se repite en cada ciclo, así que una captura que empiece a mitad sigue teniendo bloques completos.

| TIPO | Cuándo | Claves |
|---|---|---|
| `CABECERA` | Al inicio de cada ciclo, 6 líneas con `seccion=` (7 desde el commit `69b3f73`) | `firmware`: `fw_git`, `fw_commit`, `idf`, `compilador`. `dependencias`: `esp_tflite_micro`, `esp_nn`, `use_esp_nn`, `nn_optimizations` (1 optimizado, 0 ANSI C), `nn_skip_nudge`. `chip`: `modelo_chip`, `revision`, `nucleos`, `mac`, `flash_B`, `psram_B`. `sdkconfig`: `cpu_mhz`, `cache_datos_B`, `cache_instr_B`, `spiram`, `optimizacion`, `freertos_hz`. `arena`: `arena_B`, `arena_dir`, `arena_interna`, `arena_alineada16`, `libre_interna_B`, `libre_psram_B`. `sizeof`: tamaños de las clases del allocator y colas por defecto. `condiciones` (desde `69b3f73`): `variante`, `nucleo`, `arena_ubicacion`, `esp_nn_doble_nucleo`, `flash_mhz`, `temp_c_inicio`, `uptime_us`, `reset_reason` (`esp_reset_reason()`), `invocaciones`, `f1`, `f1_reps`, `f1_ciclos` |
| `MODELO` | Una vez por modelo y ciclo | `modelo`, `bytes`, `sha256` (del `.tflite` embebido, calculado en el dispositivo), `dir`, `alineado16`, `version_esquema`, `entrada_B`, `salida_ref_B` |
| `ARENA` | Fases A y R | `modelo`, `interprete` (`MicroInterpreter` o `RecordingMicroInterpreter`), `arena_B` (reservada), `arena_used_bytes`. Solo en R: `head_B`, `cola_B`, `registro_solicitados_B`, `registro_usados_B`, `registro_asignaciones` |
| `ASIGNACION` | Fase R, 7 líneas | `modelo`, `tipo` (`RecordedAllocationType` sin la `k`), `solicitados_B`, `usados_B`, `cuenta` |
| `MINIMA_MOTIVO` | Fase M, antes de reproducir el fallo con 16 B menos | `modelo`, `arena_B`. Las líneas siguientes que no empiezan por `NY` son los mensajes de TFLM |
| `MINIMA` | Fase M | `modelo`, `arena_minima_B`, `paso_B`, `pruebas`, `limite_inferior_falla`, `falla_con_16_B_menos`, `arena_used_bytes` (con la arena mínima) |
| `FIN_ASIGNACION` | Fin de la parte 1 | — |
| `SALIDA` | Primera inferencia de A y de R | `modelo`, `interprete`, `bytes`, `coincidencias`, `max_abs_dif`, `identica` (0/1), `sha256_disp`, `sha256_ref` |
| `DATOS` | Después de `SALIDA` de A, y en F1 solo si un caso difiere | `modelo`, `caso` (solo en F1), `offset`, `bytes` (≤128), `hex`: salida int8 cruda del dispositivo |
| `TIEMPO` | Fase A | `modelo`, `invocaciones`, `us_min`, `us_mediana`, `us_max`, `ciclos_min`, `ciclos_mediana`, `ciclos_max`, `salidas_identicas_entre_invocaciones`. Desde `69b3f73`: `invocacion_fria_ciclos` (invocación 0), `invocacion_mas_lenta` (índice), `ciclos_por_invocacion` (lista separada por `/`) |
| `OP` | Fase P, una por operador | `modelo`, `indice`, `op`, `ciclos`. Hasta `3d304df`, `ciclos` era la única invocación medida (en frío). Desde `69b3f73`, la fase P hace `NY_INVOCACIONES` invocaciones y `ciclos` es la **mediana en caliente** (invocaciones 1..N−1), con `ciclos_min`, `ciclos_max`, `invocaciones` y `ciclos_fria` (invocación 0) |
| `OP_TOTAL` | Fase P | `modelo`, `operadores`, `ciclos` (suma de `ciclos` de `OP`). Desde `69b3f73`: `ciclos_fria` e `invocaciones` |
| `CASO` | F1, una por caso, arena y repetición | `modelo`, `caso`, `orden`, `arena` (`normal`/`minima`), `rep`, `entrada_ok` (SHA-256 de la entrada cargada = `sha256_entrada` de `casos.csv`), `bytes`, `coincidencias`, `max_abs_dif`, `identica`, `sha256_disp`, `sha256_ref` |
| `LOTE` | F1, al terminar los casos de un modelo y una arena | `modelo`, `arena`, `arena_B`, `casos`, `reps`, `validos`, `identicos` (casos válidos idénticos en todas las repeticiones), `max_abs_dif_max`, `sha256_lote_salidas_disp` (SHA-256 de las salidas concatenadas de la repetición 0; debe ser el `sha256_lote_salidas` del protocolo) |
| `MINIMA_INVOKE` | `Invoke()` con la arena mínima | `modelo`, `arena_B`, `invoke_ok`, `identica`, `sha256_disp` |
| `ERROR` | Cualquier fallo de una fase | `modelo`, `etapa` (p. ej., `A_AllocateTensors`), `detalle` |
| `FIN` | Fin del ciclo | `modelos_ok`, `errores`, `duracion_us`, `libre_interna_min_B`. Desde `69b3f73`: `f1_ok` (1, 0, o −1 si F1 no se ejecutó en ese ciclo) y `temp_c_fin` |

Los tipos `CASO` y `LOTE`, y las claves añadidas al final de otros tipos, no cambian la versión del formato (los lectores ignoran los tipos y las claves que no conocen). La única excepción de significado es `OP.ciclos`, que pasa de una invocación a una mediana: el lector debe distinguirlo por la presencia de `invocaciones` en la misma línea.

`scripts/vision/contrastar_mcu_arena.py` es el lector de referencia del PR #68 y `scripts/vision/resumir_f1_f2.py` el de F1 y F2. Lee los archivos `results/mcu-arena-tflm-esp32s3/registros/<entorno>__<fecha>.txt` y genera los CSV. Para incorporar el formato a NEUROYAMS LAB basta con filtrar las líneas `^NY,1,` y separar los pares `clave=valor`.

## 6. Medición en el ESP32-S3

Registros íntegros:

- `registros/placa-espnn__2026-12-06-reinicio-espflash-monitor.txt`: `espflash monitor --non-interactive`, que reinicia el chip, durante 45 s. Contiene el arranque y los ciclos 1-3.
- `registros/placa-espnn__2026-12-06-pyserial-sin-reinicio.txt`: `herramientas/capturar_serie.py`, con `dtr=False` y `rts=False` antes de `open()` y sin reinicio. Contiene los ciclos 4-6. La primera línea está cortada, porque el USB-Serial-JTAG descarta lo que se escribe mientras no hay ningún host leyendo, así que el ciclo 4 está incompleto. Los ciclos 5 y 6 tienen sus 272 líneas `NY`, igual que los ciclos 1 y 2.

El pulso de RTS de `capturar_serie.py --reinicio` no produjo salida con el firmware original (0 bytes en 25 s). Para capturar un arranque se usó `espflash monitor`, que aplica su propia secuencia de reinicio del USB-Serial-JTAG.

### 6.1 Respaldo (fase B)

`espflash read-flash 0 0x1000000 <archivo> --port COM12` se ejecutó dos veces (08:12-08:13 y 08:14, hora −05:00). Las dos imágenes de 16 777 216 B tienen el mismo SHA-256, `b0adebb99cea4ca817e64f3a50a437e3e1e11542e1d894af94ee7ad430847eee`, y `cmp` no encuentra diferencias. El respaldo se guarda fuera del repositorio, en `respaldos-firmware/esp32s3-ac276eaae91c-2026-12-06.bin`, al lado de `NEUROYAMS-LAB/`. Su tabla de particiones es `nvs` (0x9000), `phy_init` (0xf000) y `factory` (0x10000, 16 000 KB). Justo antes de flashear, el firmware original imprimió `BENCH_TOTAL,n=800,…,pass=800` y `BENCH_TEST=PASS` (`registros/firmware-original/antes-de-flashear__2026-12-06.txt`).

Un `espflash monitor --port COM12` abierto desde una terminal del usuario ocupó el puerto hasta las 08:12 (`Access is denied` en el primer intento). No se cerró desde aquí: se esperó a que el usuario lo cerrara.

### 6.2 Arena medida (fase C)

En los 6 ciclos, en 3 modelos, `arena_used_bytes()`, el *head*, la cola y la arena mínima son idénticos a los de QEMU y **coinciden al byte con las predicciones** (`arena-contraste.csv`, `dif_*_B = 0`):

| Modelo | `arena_used_bytes()` medido | #64 `requisito_final_B` | *head* medido | #59 `arena_greedy_64K_B` | Arena mínima medida | #64 `arena_minima_estimada_B` |
|---|---:|---:|---:|---:|---:|---:|
| mcunet-in0 | 164 044 | 164 044 | 87 040 | 87 040 | 164 048 | 164 048 |
| micronets-vww2-oficial | 107 420 | 107 420 | 68 624 | 68 624 | 107 424 | 107 424 |
| person-detect-tflm | 101 020 | 101 020 | 73 904 | 73 904 | 101 024 | 101 024 |

**La predicción refutable del PR #64 (`arena_used_bytes()` tras `AllocateTensors()` = `requisito_final_B`) no se refuta en ninguno de los tres modelos.** Tampoco el *head* del PR #59 en la variante de 64 KB de caché, que es la configurada. La arena mínima es `arena_used_bytes()` redondeada a 16 B, y con 16 B menos falla la última reserva persistente (§3).

### 6.3 Equivalencia numérica

En todos los ciclos completos, con `MicroInterpreter`, `RecordingMicroInterpreter` y la arena mínima, la salida int8 de ESP-NN optimizado en el ESP32-S3 es **idéntica byte a byte** a la referencia (`equivalencia.csv`, `max_abs_dif=0`). Los SHA-256 son los de la tabla de la §4. Las 5 invocaciones de cada ciclo dan la misma salida (`salidas_identicas_entre_invocaciones=1`). Referencias usadas:

- `mcunet-in0` y `micronets-vww2-oficial`: TFLite 2.15.1 en host sobre el modelo original.
- `person-detect-tflm`: TFLite en host sobre la copia reparada. Coincide con el modelo original ejecutado en ANSI C en QEMU (§4).

### 6.4 Tiempo y ciclos (medición en la placa)

Son 5 `Invoke()` por ciclo con la arena de 240 KiB en SRAM interna, la CPU a 240 MHz y un solo núcleo. Los valores son idénticos en los 6 ciclos, con una dispersión de ±1 µs en la mediana (`tiempos.csv`):

| Modelo | Mediana (µs) | Mín.-máx. (µs) | Ciclos (mediana) | Reparto de ciclos por operador (`operadores.csv`) |
|---|---:|---:|---:|---|
| mcunet-in0 | 54 309 | 54 295-54 831 | 13 034 090 | CONV_2D 74,8 %, DEPTHWISE_CONV_2D 20,5 %, ADD 2,5 %, PAD 2,0 % |
| micronets-vww2-oficial | 52 940 | 52 937-53 427 | 12 705 409 | CONV_2D 77,3 %, DEPTHWISE_CONV_2D 18,2 %, ADD 2,9 %, PAD 1,5 % |
| person-detect-tflm | 34 860 | 34 855-35 406 | 8 366 229 | CONV_2D 53,6 %, DEPTHWISE_CONV_2D 44,8 %, SOFTMAX 1,3 % |

El cociente entre ciclos y µs es 240,0 en los tres modelos. En cada ciclo, la invocación más lenta tarda unos 0,5 ms más que la mediana. El firmware no registra cuál de las cinco es, así que no se atribuye a ninguna causa. Los tiempos de QEMU de `registros/qemu-ansi-c__…` no son comparables con estos.

### 6.5 Restauración (fase D)

`espflash write-bin 0x0 esp32s3-ac276eaae91c-2026-12-06.bin --port COM12` (08:19) terminó bien. Una tercera lectura completa de la flash dio el mismo SHA-256 `b0adebb9…`, idéntica byte a byte al respaldo. Después de reiniciar, el firmware original volvió a imprimir `BENCH_TOTAL,n=800,min_us=3071,mean_us=3071.105,max_us=3090,pass=800` y `BENCH_TEST=PASS` (`registros/firmware-original/despues-de-restaurar__2026-12-06.txt`). COM12 dejó de usarse a las 08:21 (−05:00). Los registros de las operaciones de flash están en `registros/operaciones-flash/`.


## 7. Limitaciones

- QEMU 9.2.2 no implementa `ee.vldbc.16`. En QEMU solo se valida la asignación con ESP-NN optimizado; la inferencia optimizada se validó en la placa (§6). No se ha hecho un inventario de todas las instrucciones PIE que el emulador no implementa: solo se documenta la primera que se encontró.
- Las inferencias son de una sola entrada pseudoaleatoria por modelo. La equivalencia byte a byte no demuestra que ESP-NN sea bit-exacto con cualquier entrada.
- La referencia 1 de `person-detect-tflm` usa una copia reparada del modelo. Se mantiene porque coincide con la referencia 2, que no modifica nada.
- La arena mínima se busca en pasos de 16 B y supone que el éxito de `AllocateTensors()` es monótono en el tamaño. Las pruebas en el límite (`falla_con_16_B_menos=1`) lo confirman localmente, no globalmente.
- La medición cubre tres modelos, un solo subgrafo, planificador greedy, sin plan offline y con ESP-NN de un núcleo. No se extrapola a los otros 15 modelos de los PR #59 y #64.
- Fuera de la arena quedan, sin medir aquí, el objeto `MicroInterpreter` (128 B), el *resolver*, la pila y el heap de ESP-IDF.
- En Windows, el `qemu-system-xtensa.exe` de EIM necesita `libiconv-2.dll`, que no incluye (sin ella termina con `0xC0000135`). Se usó la de Git para Windows 2.53.0 (`mingw64/bin`, SHA-256 `ff31fa81…`), añadida al `PATH` solo del proceso de QEMU.

## 8. Reproducción

```powershell
# Fixtures (una vez; requiere .tflite-venv con TensorFlow 2.15.1)
python -I scripts/vision/fixtures_mcu_arena.py
# Firmware
$env:NY_ESP_TFLITE_MICRO_DIR = "<esp-tflite-micro en 131773e6>"; $env:NY_ESP_NN_DIR = "<esp-nn en 9f16d67>"
firmware/tflm-esp-nn-arena/herramientas/compilar.ps1 -Variante espnn -Build <dir>/b-espnn
firmware/tflm-esp-nn-arena/herramientas/compilar.ps1 -Variante ansi_c -Build <dir>/b-ansi
python firmware/tflm-esp-nn-arena/herramientas/qemu_ejecutar.py --build <dir>/b-espnn --salida qemu-espnn.txt --ciclos 1 --ruta-dll "<dir con libiconv-2.dll>"
python firmware/tflm-esp-nn-arena/herramientas/qemu_ejecutar.py --build <dir>/b-ansi --salida qemu-ansi.txt --ciclos 2 --ruta-dll "<…>"
# Contraste
python scripts/vision/contrastar_mcu_arena.py
```

Archivos de resultados en `results/mcu-arena-tflm-esp32s3/`: `registros/`, `arena-contraste.csv`, `asignaciones-contraste.csv`, `equivalencia.csv`, `tiempos.csv`, `operadores.csv`, `fixtures/`, `sdkconfig-efectivo-{espnn,ansi}.txt` y `procedencia.json`. El respaldo de la flash no se publica: solo se registran su tamaño y su SHA-256.

## 9. F1 y F2 (protocolo del PR #71)

**Fecha:** 6 de diciembre de 2026, de 12:36 a 13:50 (−05:00). **Issue:** #18. Es una medición en la placa de COM12, con el protocolo de `docs/model-analysis/protocolo-experimentos-fisicos.md` de la rama `investigacion/protocolo-experimentos-fisicos` (`6363783`, PR #71). Ese documento está en otra rama y por eso no se enlaza aquí.

### 9.1 Firmware y lotes

Cambios respecto al PR #68, commits `69b3f73` y `cb2f3d0`:

- Los lotes de los 32 casos por modelo se embeben con `.incbin` (`NY_LOTES_DIR`). `herramientas/preparar_lotes.py` los prepara fuera del repositorio a partir de `results/protocolo-experimentos-fisicos/tensores` de `6363783`, extraído con `git archive`. Antes comprueba `SHA256SUMS`, el SHA-256 de cada caso contra `casos.csv` y el de cada lote contra `procedencia.json`. Los tres lotes coinciden: `34515e14…`, `ec2b5308…` y `c29e5a25…` en las entradas, y `cd41b413…`, `2973b536…` y `05315a65…` en las salidas.
- F1 recorre los casos con las mismas `CargarEntrada()` y `Comparar()`, primero con la arena normal (245 760 B) y después con la mínima de la fase M. El dispositivo calcula el SHA-256 de la entrada cargada y lo compara con el de `casos.csv`. Los registros son `CASO` y `LOTE`, y `DATOS` solo aparece si hay discrepancia (§5).
- F2: `NY_INVOCACIONES` es configurable. La fase P perfila todas las invocaciones y da la mediana, el mínimo y el máximo en caliente, con la invocación en frío aparte. La fase A ya no imprime dentro del bucle. Se añade `CABECERA seccion=condiciones`.
- Con 11 invocaciones, la tabla estática de ciclos por operador desbordaba `dram0_0_seg` por 2488 B. `cb2f3d0` la pasa al heap interno.

Imágenes medidas (SHA-256 del `.bin`; `sdkconfig` efectivo en `f1/sdkconfig/` y `f2/sdkconfig/`):

| Imagen | Commit (`fw_git`) | Cambio respecto a la base | `NY_INVOCACIONES` | `NY_F1_REPS` | SHA-256 del `.bin` | Bytes |
|---|---|---|---:|---:|---|---:|
| F1 | `69b3f73b8600` | — | 3 | 3 | `f675d70c…c778` | 2 649 008 |
| F2 base | `cb2f3d0b1ed8` | — | 11 | 3 | `da4f8b79…7fcb` | 2 649 168 |
| F2 sin ESP-NN | `cb2f3d0b1ed8` | `CONFIG_ESP_TFLITE_MICRO_USE_ESP_NN` no activo | 11 | 1 | `c9dc98da…a595` | 2 576 064 |
| F2 caché de 32 KB | `cb2f3d0b1ed8` | `CONFIG_ESP32S3_DATA_CACHE_32KB=y` | 11 | 3 | `bf09514f…0803` | 2 649 200 |
| F2 CPU a 160 MHz | `cb2f3d0b1ed8-dirty` | `CONFIG_ESP_DEFAULT_CPU_FREQ_MHZ_160=y` | 11 | 3 | `1641e130…72e8` | 2 649 168 |

El `-dirty` de la imagen de 160 MHz se debe a la documentación y los resultados que estaba editando. `git diff cb2f3d0 -- firmware` está vacío. Los diffs entre los `sdkconfig` efectivos muestran que cada variante cambia **solo** su factor.

**Reinicios.** `espflash monitor --non-interactive` reinicia el chip al abrir el puerto. Cada archivo `…__arranque<k>.txt` es un arranque distinto, y se identifica por `CABECERA ciclo=1` y por `uptime_us` (≈3,14 s en el ciclo 1). Son reinicios del chip por el USB-Serial-JTAG, **no** apagados y encendidos: `reset_reason=1` es el valor que devuelve `esp_reset_reason()` y no se ha comprobado a qué causa física corresponde.

### 9.2 F1: bit-exactitud con 96 casos

Registros: `f1/registros/base-f1__arranque{1,2}.txt`. Resumen: `f1/casos.csv` y `f1/resumen.csv`.

Configuración base: ESP-NN optimizado, 240 MHz y 64 KB de caché de datos. Son 2 arranques, en cada uno 3 `Invoke()` por caso con la arena normal y otros 3 con la mínima: 12 salidas por caso y 1152 en total.

| Modelo | Casos idénticos (arena normal) | Casos idénticos (arena mínima) | Salidas idénticas | `entrada_ok` | `max_abs_dif` | SHA-256 del lote de salidas del dispositivo |
|---|---:|---:|---:|---:|---:|---|
| mcunet-in0 | 32/32 | 32/32 | 384/384 | 384/384 | 0 | `cd41b413…a6a501` = referencia |
| micronets-vww2-oficial | 32/32 | 32/32 | 384/384 | 384/384 | 0 | `2973b536…1da4d8` = referencia |
| person-detect-tflm | 32/32 | 32/32 | 384/384 | 384/384 | 0 | `05315a65…782297` = referencia |

**Se acepta H1:** 96/96 casos idénticos, con `max_abs_dif=0` en las 6 repeticiones y con las dos arenas. No hubo ninguna línea `DATOS` de F1. F1 se repitió además en cada arranque de F2 (§9.3, columna F1), siempre con el mismo resultado. Alcance, según el protocolo: con 0 fallos en las 48 entradas aleatorias de rango completo, la cota superior al 95 % de la probabilidad de fallo por entrada uniforme es de ≈ 6 % (regla del tres). **No demuestra la bit-exactitud con cualquier entrada.**

### 9.3 F2: tiempo por operador con un factor cada vez

Registros: `f2/registros/<n>-<configuración>__arranque<k>.txt`. Resumen: `f2/resumen.csv`, `f2/tiempos.csv`, `f2/operadores.csv`, `f2/ratio-por-operador.csv` y `f2/f1/`.

Orden de la sesión, de 12:45 a 13:35: base al inicio, sin ESP-NN, caché de datos de 32 KB, CPU a 160 MHz y base al final. Se usaron 11 `Invoke()` por modelo y ciclo en la fase A (tiempo total) y otras 11 en la fase P (perfil por operador), con la entrada `a00`. Las configuraciones, salvo la que no usa ESP-NN, tienen 3 arranques de 3 a 5 ciclos. F1 se repite en el ciclo 1 de cada arranque. Todo es medición en la placa.

| Configuración | Modelo | Ciclos de CPU (mediana en caliente) | µs (mediana) | Cociente frente a la base inicial | Invocación 0 más lenta | Arena: `arena_used_bytes()` / *head* / mínima (B) | F1 (casos × arenas × arranques) |
|---|---|---:|---:|---:|---|---|---|
| Base (inicio) | mcunet-in0 | 13 033 032 | 54 306 | 1 | 9/9 | 164 044 / 87 040 / 164 048 | 192/192 |
| | micronets-vww2-oficial | 12 702 417 | 52 928 | 1 | 9/9 | 107 420 / 68 624 / 107 424 | 192/192 |
| | person-detect-tflm | 8 345 484 | 34 773 | 1 | 9/9 | 101 020 / 73 904 / 101 024 | 192/192 |
| Sin ESP-NN | mcunet-in0 | 708 727 922 | 2 953 034 | 54,38 | 1/1 | 163 868 / 87 040 / 163 872 | 64/64 |
| | micronets-vww2-oficial | 350 406 989 | 1 460 030 | 27,59 | 1/1 | 66 476 / 27 904 / 66 480 | 64/64 |
| | person-detect-tflm | 771 028 226 | 3 212 619 | 92,39 | 1/1 | 82 300 / 55 296 / 82 304 | 64/64 |
| Caché de datos de 32 KB | mcunet-in0 | 13 097 142 | 54 572 | 1,0049 | 9/9 | igual que la base | 192/192 |
| | micronets-vww2-oficial | 12 708 303 | 52 952 | 1,0005 | 9/9 | igual que la base | 192/192 |
| | person-detect-tflm | 8 361 777 | 34 842 | 1,0020 | 9/9 | igual que la base | 192/192 |
| CPU a 160 MHz | mcunet-in0 | 10 894 905 | 68 094 | 0,8359 | 13/13 | igual que la base | 192/192 |
| | micronets-vww2-oficial | 12 440 105 | 77 752 | 0,9793 | 13/13 | igual que la base | 192/192 |
| | person-detect-tflm | 7 769 097 | 48 558 | 0,9309 | 13/13 | igual que la base | 192/192 |
| Base (final) | los tres | 13 033 032 / 12 702 417 / 8 345 490 | 54 305 / 52 928 / 34 774 | 1,0000 | 9/9 | igual que la base | 192/192 |

**Resultados por hipótesis:**

- **Deriva.** La base final repite la inicial: ciclos por operador idénticos en todos los operadores que suman más del 1 % (cociente 1,0000) y ciclos totales iguales hasta en 6 ciclos de CPU. La temperatura del sensor interno estuvo entre 37,5 y 43,5 °C en F2 (y entre 35,5 y 40,5 °C en F1).
- **H2a, dispersión: se acepta.** En la base, el coeficiente de variación de la mediana por operador entre ciclos y arranques es como máximo del 0,033 % en los operadores que suman más del 1 % de los ciclos. El rango relativo entre invocaciones en caliente dentro de un ciclo es como máximo del 0,22 %. Ambos quedan por debajo del 1 %. El firmware no imprime cada invocación por operador, solo la mediana, el mínimo y el máximo, así que el coeficiente entre invocaciones individuales no se calculó; el rango lo acota.
- **H2a, caché fría: se acepta.** La invocación 0 es la más lenta en 9/9 ciclos por modelo en la base y en todas las demás configuraciones. En la base supera a la mediana en caliente en un 0,97 %, 0,95 % y 1,80 %. Esto confirma la hipótesis de la §3.3 del protocolo: la fase P del PR #68, de una sola invocación, medía en frío.
- **H2b, frecuencia: se rechaza H0 en todos los operadores que suman más del 1 % de los ciclos.** Ninguno tiene |r − 1| < 2·CV, con r = ciclos(240 MHz)/ciclos(160 MHz). A 240 MHz cada operador gasta **más** ciclos: r va de 1,004 a 1,41 (mediana 1,155) en mcunet-in0, de 1,0005 a 1,044 en micronets-vww2-oficial y de 1,0 a 1,32 en person-detect-tflm. Los cocientes mayores son los de las últimas CONV_2D de mcunet-in0 (índices 97 y 99, con r ≈ 1,40-1,41) y de person-detect-tflm (24 y 26, con r ≈ 1,27-1,32). Esto es coherente con H1, una latencia fija en ns de la memoria externa, pero no la demuestra: no se midió dónde está cada acceso. En tiempo real, pasar de 160 a 240 MHz (×1,5) acelera `Invoke()` ×1,254, ×1,469 y ×1,396.
- **H2c, caché de datos de 32 KB.** Los ciclos totales suben un 0,49 %, un 0,05 % y un 0,20 %, y ningún operador relevante cambia más del 1,9 % (CONV_2D 97 de mcunet-in0: +1,88 %). La arena coincide al byte con la predicción de la §3.1 del protocolo (*head* de 32 KB = 87 040, 68 624 y 73 904 B), y F1 da 192/192.
- **H2g, sin ESP-NN, con los kernels de referencia de TFLM.** `Invoke()` es entre 27,6 y 92,4 veces más lento. El *head* coincide al byte con `arena_greedy_sin_scratch_B` del PR #59 (87 040, 27 904 y 55 296 B), igual que la variante ANSI C en QEMU. Para la arena total no había predicción publicada: es de 163 868, 66 476 y 82 300 B. En micronets-vww2-oficial son 16 B menos que en ANSI C en QEMU (66 492 B), una diferencia sin explicar. F1 da 64/64 con una repetición por caso. **Hallazgo medido, causa no investigada:** el SOFTMAX de 2 elementos de person-detect-tflm cuesta 85 470 ciclos con ESP-NN y 3 668 con TFLM, 23 veces menos.

**Desviaciones del protocolo:**

- Sin ESP-NN, cada ciclo con F1 dura 681 s. Por eso se midió **un solo arranque**, con `NY_F1_REPS=1`. Durante el ciclo 2 de ese arranque, a las 13:15, `espflash monitor` terminó con `The device does not recognize the command. (os error 22)`. La captura siguiente sin reinicio muestra el firmware de nuevo en `ciclo=1`: **el chip se reinició por una causa no identificada**, sin `Guru Meditation` en lo capturado. Su `reset_reason` se perdió, y la captura parcial se conserva en `…__arranque2-reinicio-inesperado-captura-parcial.txt`. Solo cuenta el ciclo 1 completo.
- No se midieron H2d (núcleo 1), H2e (arena en PSRAM), H2f (ANSI C en la placa) ni H2h (doble núcleo), ni F3.
- Un único `uptime_us` de ≈3,14 s por arranque y `reset_reason=1` en todos ellos identifican los arranques. No son apagados y encendidos.

### 9.4 Respaldo y restauración

- **Antes de empezar,** la placa tenía el firmware de NEUROYAMS LAB de 3chan, que al arrancar imprimía `neuroyams-lab-fw-idf 0.2.0 8b4072f5eced-dirty listo`. Se leyeron los 16 MB dos veces (12:37-12:39) a `respaldos-firmware/esp32s3-ac276eaae91c-2026-12-06-lab-fw.bin`, fuera del repositorio, y las dos lecturas dieron el mismo SHA-256, `9d3556834e7ee1537a7ec70d050f7723da60d8f7c6edf7a3bc5dbbd53ef097f1`.
- **Al terminar,** a las 13:36, se ejecutó `espflash write-bin 0x0` con ese respaldo. La relectura completa dio el mismo SHA-256 y es idéntica byte a byte. Tras el reinicio, la placa vuelve a imprimir `neuroyams-lab-fw-idf 0.2.0 8b4072f5eced-dirty listo` (`f2/registros/firmware-lab-3chan/`).
- COM12 se usó de 12:36 a 13:38 (−05:00).

### 9.5 No demostrado

- La bit-exactitud con entradas distintas de los 96 casos: la cota al 95 % es de ≈6 % por entrada uniforme.
- H2d, H2e, H2f, H2h y F3.
- La causa del reinicio inesperado sin ESP-NN.
- La causa de que el SOFTMAX de ESP-NN sea más lento.
- La causa física de la diferencia de ciclos entre 160 y 240 MHz.
- La diferencia de 16 B de arena entre sin ESP-NN y ANSI C en micronets-vww2-oficial.
- Más de un arranque sin ESP-NN.

