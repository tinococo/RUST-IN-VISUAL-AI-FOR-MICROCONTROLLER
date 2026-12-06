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
| `CABECERA` | Al inicio de cada ciclo, 6 líneas con `seccion=` | `firmware`: `fw_git`, `fw_commit`, `idf`, `compilador`. `dependencias`: `esp_tflite_micro`, `esp_nn`, `use_esp_nn`, `nn_optimizations` (1 optimizado, 0 ANSI C), `nn_skip_nudge`. `chip`: `modelo_chip`, `revision`, `nucleos`, `mac`, `flash_B`, `psram_B`. `sdkconfig`: `cpu_mhz`, `cache_datos_B`, `cache_instr_B`, `spiram`, `optimizacion`, `freertos_hz`. `arena`: `arena_B`, `arena_dir`, `arena_interna`, `arena_alineada16`, `libre_interna_B`, `libre_psram_B`. `sizeof`: tamaños de las clases del allocator y colas por defecto |
| `MODELO` | Una vez por modelo y ciclo | `modelo`, `bytes`, `sha256` (del `.tflite` embebido, calculado en el dispositivo), `dir`, `alineado16`, `version_esquema`, `entrada_B`, `salida_ref_B` |
| `ARENA` | Fases A y R | `modelo`, `interprete` (`MicroInterpreter` o `RecordingMicroInterpreter`), `arena_B` (reservada), `arena_used_bytes`. Solo en R: `head_B`, `cola_B`, `registro_solicitados_B`, `registro_usados_B`, `registro_asignaciones` |
| `ASIGNACION` | Fase R, 7 líneas | `modelo`, `tipo` (`RecordedAllocationType` sin la `k`), `solicitados_B`, `usados_B`, `cuenta` |
| `MINIMA_MOTIVO` | Fase M, antes de reproducir el fallo con 16 B menos | `modelo`, `arena_B`. Las líneas siguientes que no empiezan por `NY` son los mensajes de TFLM |
| `MINIMA` | Fase M | `modelo`, `arena_minima_B`, `paso_B`, `pruebas`, `limite_inferior_falla`, `falla_con_16_B_menos`, `arena_used_bytes` (con la arena mínima) |
| `FIN_ASIGNACION` | Fin de la parte 1 | — |
| `SALIDA` | Primera inferencia de A y de R | `modelo`, `interprete`, `bytes`, `coincidencias`, `max_abs_dif`, `identica` (0/1), `sha256_disp`, `sha256_ref` |
| `DATOS` | Después de `SALIDA` de A | `modelo`, `offset`, `bytes` (≤128), `hex`: salida int8 cruda del dispositivo |
| `TIEMPO` | Fase A | `modelo`, `invocaciones`, `us_min`, `us_mediana`, `us_max`, `ciclos_min`, `ciclos_mediana`, `ciclos_max`, `salidas_identicas_entre_invocaciones` |
| `OP` | Fase P, una por operador | `modelo`, `indice`, `op`, `ciclos` |
| `OP_TOTAL` | Fase P | `modelo`, `operadores`, `ciclos` |
| `MINIMA_INVOKE` | `Invoke()` con la arena mínima | `modelo`, `arena_B`, `invoke_ok`, `identica`, `sha256_disp` |
| `ERROR` | Cualquier fallo de una fase | `modelo`, `etapa` (p. ej., `A_AllocateTensors`), `detalle` |
| `FIN` | Fin del ciclo | `modelos_ok`, `errores`, `duracion_us`, `libre_interna_min_B` |

`scripts/vision/contrastar_mcu_arena.py` es el lector de referencia. Lee los archivos `results/mcu-arena-tflm-esp32s3/registros/<entorno>__<fecha>.txt` y genera los CSV. Para incorporar el formato a NEUROYAMS LAB basta con filtrar las líneas `^NY,1,` y separar los pares `clave=valor`.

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
