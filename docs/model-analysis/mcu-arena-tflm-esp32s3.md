# Arena de TFLM con ESP-NN: emulación en QEMU y medición en el ESP32-S3

**Fecha:** 6 de diciembre de 2026. **Autor:** el agente de apoyo (investigador, subagente de 1chan). **Issue:** #15. **Etapa:** E (memoria), contraste con dispositivo.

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
| `mcunet-in0` | `results/modelos/tinyai-tflite-auditado/mcunet-in0/fixtures` (1×48×48×3) | TFLite en host sobre el modelo original. `scripts/vision/fixtures_mcu_arena.py` la regenera y coincide byte a byte |
| `micronets-vww2-oficial` | `results/modelos/tinyai-tflite-auditado/micronets-vww2-oficial/fixtures` (1×50×50×1) | Igual que la anterior |
| `person-detect-tflm` | `results/runtime/mcu-arena-tflm-esp32s3/fixtures/person-detect-tflm/fixtures` (1×96×96×1), nueva | **Referencia 1:** TFLite en host sobre una *copia reparada*. **Referencia 2:** el modelo original con ESP-NN en ANSI C en QEMU (§4) |

El `person_detect.tflite` original (SHA-256 `808cfdfc…`) no carga en `tf.lite.Interpreter` 2.15.1. Devuelve el error literal `quantized_dimension must be in range [0, 1). Was 3`, que afecta a los tensores 33, 36, 40, …, 84. Son 14 sesgos INT32 1-D con una escala por elemento (cuantización por canal) y `quantized_dimension=3`, una dimensión que no existe en un tensor 1-D. Para la referencia 1 se repara una copia temporal igual que el script previo `scripts/vision/prepare_person_detect.py`: ese campo pasa a 0 y el resultado tiene SHA-256 `77cac99d…`. Las escalas y los datos no cambian. **El firmware embebe el modelo original sin reparar.** Como la reparación toca el modelo, se añade la referencia 2, que no lo modifica.

## 3. QEMU con ESP-NN optimizado: asignación exacta e instrucción PIE no emulada

Registro íntegro: `results/runtime/mcu-arena-tflm-esp32s3/registros/qemu-espnn__2026-12-06.txt`.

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

Registro íntegro: `results/runtime/mcu-arena-tflm-esp32s3/registros/qemu-ansi-c__2026-12-06.txt`, con 2 ciclos completos.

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

`scripts/vision/contrastar_mcu_arena.py` es el lector de referencia del PR #68 y `scripts/vision/resumir_f1_f2.py` el de F1 y F2. Lee los archivos `results/runtime/mcu-arena-tflm-esp32s3/registros/<entorno>__<fecha>.txt` y genera los CSV. Para incorporar el formato a NEUROYAMS LAB basta con filtrar las líneas `^NY,1,` y separar los pares `clave=valor`.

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

Archivos de resultados en `results/runtime/mcu-arena-tflm-esp32s3/`: `registros/`, `arena-contraste.csv`, `asignaciones-contraste.csv`, `equivalencia.csv`, `tiempos.csv`, `operadores.csv`, `fixtures/`, `sdkconfig-efectivo-{espnn,ansi}.txt` y `procedencia.json`. El respaldo de la flash no se publica: solo se registran su tamaño y su SHA-256.

## 9. F1 y F2 (protocolo del PR #71)

**Fecha:** 6 de diciembre de 2026, de 12:36 a 13:50 (−05:00). **Issue:** #18. Es una medición en la placa de COM12, con el protocolo de `docs/model-analysis/protocolo-experimentos-fisicos.md` de la rama `investigacion/protocolo-experimentos-fisicos` (`6363783`, PR #71). Ese documento está en otra rama y por eso no se enlaza aquí.

### 9.1 Firmware y lotes

Cambios respecto al PR #68, commits `69b3f73` y `cb2f3d0`:

- Los lotes de los 32 casos por modelo se embeben con `.incbin` (`NY_LOTES_DIR`). `herramientas/preparar_lotes.py` los prepara fuera del repositorio a partir de `results/protocolos/protocolo-experimentos-fisicos/tensores` de `6363783`, extraído con `git archive`. Antes comprueba `SHA256SUMS`, el SHA-256 de cada caso contra `casos.csv` y el de cada lote contra `procedencia.json`. Los tres lotes coinciden: `34515e14…`, `ec2b5308…` y `c29e5a25…` en las entradas, y `cd41b413…`, `2973b536…` y `05315a65…` en las salidas.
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

La §10 resuelve o acota varios de estos puntos. Lo escrito arriba se conserva tal como lo dejó 1chan.

## 10. Continuación de F2 y F3 (3chan)

**Fecha:** 6 de diciembre de 2026, de 15:57 a 16:41 (−05:00), más una captura larga sin ESP-NN de 16:43 a 17:04 (§10.7). **Issue:** #18. **Quién y por qué:** 1chan se quedó sin cuota, y el usuario pidió a 3chan que continuara sus pruebas pendientes de la §9.5. Se sigue el mismo protocolo (`6363783`, PR #71) y no se modifica ningún resultado de la §9. Todo lo que sigue es medición en la placa de COM12, salvo lo que se indica como lectura de código.

### 10.1 Firmware, imágenes y capturas

Commits nuevos en esta rama:

- `b18f3af`: variante `cpu1` (H2d), con `sdkconfig.defaults.cpu1`.
- `da1040b`: `herramientas/capturar_serie.py`.
    - Tras el pulso de RTS se reasigna DTR, como hace esptool, porque usbser.sys de Windows solo envía `SET_CONTROL_LINE_STATE` cuando cambia DTR (causa documentada en el PR #67).
    - Anota las desconexiones y reconexiones del puerto con la hora UTC del host.
- `54db4d7`: puntos 4 y 5 de la sección 5 del protocolo, como opciones de compilación que no cambian la lógica de medición ni de comparación.
    - `NY_ARENA_PSRAM=1` (`-ArenaPsram`): arena con `heap_caps_aligned_alloc(16, NY_ARENA_BYTES, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT)`.
    - `NY_ESPNN_DOBLE_NUCLEO=1` (`-DobleNucleo`): `esp_nn_dual_core_enable()` al inicio de `app_main()`.
    - La `CABECERA seccion=condiciones` informa la ubicación real de la arena y si existe el *worker* (`esp_nn_dual_core_active()`).
    - Bloque F3: líneas `NY,1,HEAP` con el formato de la sección 4.3 del protocolo, en la fase A de inferencias (`antes`, `tras_constructor`, `tras_allocate` y `tras_invoke`).
    - `scripts/vision/resumir_f3.py`.

Imágenes medidas (SHA-256 del `.bin`; `sdkconfig` efectivo en `f2/sdkconfig/`):

| Configuración | Commit (`fw_git`) | Cambio respecto a la base | `NY_F1_REPS` | SHA-256 del `.bin` | Bytes |
|---|---|---|---:|---|---:|
| `6-base-s2` y `12-base-fin-s2` | `cb2f3d0b1ed8` | — (el binario de la base de 1chan) | 3 | `da4f8b79…7fcb` | 2 649 168 |
| `7-cpu1` | `b18f3afb6d3b` | `CONFIG_ESP_MAIN_TASK_AFFINITY_CPU1=y` | 3 | `7790f290…b7bf` | 2 649 168 |
| `8-ansi-c` | `da1040b82acb` | `CONFIG_NN_ANSI_C=y` | 1 | `0ce8810b…326a` | 2 588 304 |
| `9-base-f3` | `54db4d7dd4cc` | bloque F3 | 3 | `9a2be1a9…7f5c` | 2 649 648 |
| `10-psram` | `54db4d7dd4cc` | bloque F3 y `NY_ARENA_PSRAM=1` | 3 | `21232b0b…d14f` | 2 649 776 |
| `11-doble-nucleo` | `54db4d7dd4cc` | bloque F3 y `NY_ESPNN_DOBLE_NUCLEO=1` | 3 | `19f26cbe…3e0d` | 2 650 208 |

- **`main/` es el mismo** en `cb2f3d0`, `b18f3af` y `da1040b`: `git diff cb2f3d0 da1040b -- firmware/tflm-esp-nn-arena/main` está vacío.
- **Cada variante cambia solo su factor** (`f2/sdkconfig/diferencias-sesion2.txt`). En ANSI C también desaparecen las opciones de doble núcleo de ESP-NN, que dependen de `CONFIG_NN_OPTIMIZED`. Las tres imágenes F3 tienen el `sdkconfig` de la base.
- **ANSI C con `NY_F1_REPS=1`**, como 1chan sin ESP-NN, porque no se conocía su duración. Un arranque preliminar de 2 ciclos (`f2/registros/preliminar/`) duró 146 s, y después se midieron los 3 arranques de 3 ciclos del protocolo.
- **Captura:** `herramientas/capturar_serie.py --reinicio --ciclos 3`, mediante `sesion2.sh`, el equivalente de `sesion.sh` de 1chan, fuera del repositorio. Las configuraciones de la §10.3 tienen 3 arranques de 3 ciclos, con F1 en el ciclo 1. La captura larga sin ESP-NN de la §10.7 es un solo arranque de 4 ciclos. Ninguna captura registró desconexiones, líneas `ERROR` ni `Guru Meditation`.
- **Reinicios:** cada arranque empieza con un pulso de RTS. La aplicación informa `reset_reason=11` (`ESP_RST_USB`) y un `uptime_us` de entre 3,12 y 3,15 s en el ciclo 1, y la ROM imprime `rst:0x15 (USB_UART_CHIP_RESET)`. Con `espflash monitor`, 1chan obtuvo `reset_reason=1` (`ESP_RST_POWERON`). Las dos vías reinician el chip por el USB-Serial-JTAG; ninguna es un apagado y encendido.

### 10.2 Controles: deriva y efecto de cambiar solo el binario

Resumen: `f2/sesion2-modelos.csv` y `f2/sesion2-operadores.csv` (`scripts/vision/resumir_sesion2.py`).

- **Reproducibilidad entre sesiones.** `6-base-s2` es el mismo binario que la base de 1chan, medido unas tres horas después. Repite sus medianas **exactamente**: 13 033 032, 12 702 417 y 8 345 484 ciclos.
- **Deriva dentro de la sesión.** `12-base-fin-s2` frente a `6-base-s2`: cociente de 1,000000 en los tres modelos y de 1,0000 en todos los operadores que suman más del 1 % de los ciclos.
- **Efecto de cambiar solo el binario.** `9-base-f3` añade el bloque F3 **fuera** del bucle de medición. Aun así, los ciclos totales cambian un −0,005 %, un +0,009 % y un −0,027 %, y los de los operadores relevantes entre −1,0 % y +0,9 %. Probablemente es un efecto de la disposición del código y de los datos en la caché, pero no se ha demostrado.

    Es la **magnitud observada de un cambio de binario en una sola comparación**: ≈ 0,03 % en el total y ±1 % por operador. No es un umbral estadístico. Un efecto de ese orden no se puede atribuir al factor estudiado (revisión de 1chan en el PR #73).

Por eso cada factor se compara con un control del mismo código: `7-cpu1` y `8-ansi-c` con `6-base-s2`, y `10-psram` y `11-doble-nucleo` con `9-base-f3`.

### 10.3 Resultados por hipótesis

La temperatura del sensor interno estuvo entre 37,5 y 42,5 °C. La invocación 0 fue la más lenta en 9/9 ciclos en todas las configuraciones y modelos, lo que confirma de nuevo H2a (caché fría).

| Configuración | Modelo | Ciclos (mediana en caliente) | µs (mediana) | Cociente frente a su control | Arena: `arena_used_bytes()` / *head* / mínima (B) | F1 (casos × arenas × arranques) |
|---|---|---:|---:|---:|---|---|
| `7-cpu1` (H2d) | mcunet-in0 | 13 031 283 | 54 298 | 0,99987 | igual que la base | 192/192 |
| | micronets-vww2-oficial | 12 700 626 | 52 920 | 0,99986 | igual que la base | 192/192 |
| | person-detect-tflm | 8 344 320 | 34 769 | 0,99986 | igual que la base | 192/192 |
| `8-ansi-c` (H2f) | mcunet-in0 | 101 935 226 | 424 731 | 7,8213 | 163 868 / 87 040 / 163 872 | 192/192 |
| | micronets-vww2-oficial | 57 203 069 | 238 347 | 4,5033 | 66 492 / 27 904 / 66 496 | 192/192 |
| | person-detect-tflm | 105 755 305 | 440 647 | 12,6722 | 82 300 / 55 296 / 82 304 | 192/192 |
| `10-psram` (H2e) | mcunet-in0 | 16 035 201 | 66 814 | 1,2304 | igual que la base | 192/192 |
| | micronets-vww2-oficial | 13 386 620 | 55 778 | 1,0538 | igual que la base | 192/192 |
| | person-detect-tflm | 9 218 205 | 38 410 | 1,1049 | igual que la base | 192/192 |
| `11-doble-nucleo` (H2h) | mcunet-in0 | 11 859 984 | 49 418 | 0,9100 | igual que la base | 192/192 |
| | micronets-vww2-oficial | 12 276 837 | 51 155 | 0,9664 | igual que la base | 192/192 |
| | person-detect-tflm | 6 806 799 | 28 362 | 0,8159 | igual que la base | 192/192 |

La arena de la base es 164 044 / 87 040 / 164 048 B en mcunet-in0, 107 420 / 68 624 / 107 424 B en micronets-vww2-oficial y 101 020 / 73 904 / 101 024 B en person-detect-tflm. Los cocientes por operador de esta tabla salen de `f2/sesion2-operadores.csv`, con los operadores que suman al menos el 1 % de los ciclos del control.

- **H2d, núcleo 1: no se detecta ningún efecto.** La `CABECERA` confirma `nucleo=1`. Los ciclos totales bajan un 0,014 % y ningún operador relevante cambia más del 0,23 %. Las dos cifras no se distinguen de la variación por cambio de binario de la §10.2 (≈ 0,03 % en el total y ±1 % por operador), y el cambio de `sdkconfig` también cambia el binario.
- **H2f, ANSI C en la placa: se acepta la predicción del *head*.** El *head* es igual al byte a `arena_greedy_sin_scratch_B` del PR #59: 87 040, 27 904 y 55 296 B. `Invoke()` es 7,8, 4,5 y 12,7 veces más lento que con ESP-NN optimizado. Sin ESP-NN (§9.3) era 54,4, 27,6 y 92,4 veces más lento, así que los kernels ANSI C de ESP-NN son entre 6,1 y 7,3 veces más rápidos que los de referencia de TFLM. F1: 192/192. Para la arena total no había predicción. Mide 163 868, 66 492 y 82 300 B, iguales al byte que en QEMU con ANSI C.
- **H2e, arena en PSRAM: se acepta la predicción de la arena.** La `CABECERA` confirma `arena_ubicacion=psram`, `arena_interna=0` y la dirección `0x3c2909b0`, en la PSRAM mapeada por la caché. La arena es igual al byte que la base, que era la predicción de la §3.1 del protocolo. Los tiempos no tenían predicción:
    - `Invoke()` es un 23,0 %, un 5,4 % y un 10,5 % más lento.
    - Los operadores más penalizados son DEPTHWISE_CONV_2D: ×2,37 en el índice 49 de mcunet-in0, ×1,56 en el 25 de person-detect-tflm y ×1,27 en el 5 de micronets-vww2-oficial.
    - Los menos penalizados son sobre todo CONV_2D, con cocientes entre ×1,003 y ×1,04.
    - F1: 192/192.
- **H2h, ESP-NN de doble núcleo.** La `CABECERA` confirma `esp_nn_doble_nucleo=1`. La arena es igual que la base y F1 da 192/192, coherente con que esp-nn promete salidas idénticas a las de un núcleo (`esp_nn_multicore.h`). No se comprobó «rutas iguales (146/146)», porque el firmware no registra la ruta de cada capa. Los tiempos no tenían predicción:
    - `Invoke()` es entre 1,035 y 1,226 veces más rápido.
    - Por operador, el efecto cambia de signo. Las primeras capas, de mayor tamaño espacial, se aceleran hasta 1,86 veces: ×0,544 en la CONV_2D 7 de mcunet-in0 y ×0,538 en la CONV_2D 4 de person-detect-tflm.
    - Algunas CONV_2D finales se **ralentizan** hasta un 9 %: ×1,089 en la 97 de mcunet-in0 y ×1,094 en la 20 de person-detect-tflm. Son las mismas que en la §10.6 leen más bytes de pesos por ciclo.
    - **Factor de confusión** (señalado por 1chan en la revisión del PR #73): en esta configuración el scratch del *worker* quedó en PSRAM (§10.4). Los tiempos de H2h miden, por tanto, el doble núcleo **con** el scratch del *worker* en PSRAM. La ralentización de las CONV_2D finales podría deberse a eso y no al reparto entre núcleos.
    - El experimento limpio queda propuesto para 1chan (Fase I): doble núcleo con la arena mínima (164 048 B en mcunet-in0), que libera ≈ 80 KB internos, frente a su control.

### 10.4 F3: memoria fuera de la arena

Registros: líneas `HEAP` de `f2/registros/{9-base-f3,10-psram,11-doble-nucleo}__arranque*.txt`. Resumen: `f3/heap.csv`, `f3/diferencias.csv` y `f3/doble_nucleo.csv`.

- **H3a: se acepta.** En `9-base-f3`, el heap libre interno y en PSRAM no cambia en ninguna etapa: la diferencia es de 0 B en los 27 grupos (3 arranques × 3 ciclos × 3 modelos). Las etapas son: construir el `MicroInterpreter`, `AllocateTensors()` y 11 `Invoke()`. Con la arena en PSRAM ocurre lo mismo.
- **Reservas del propio firmware.** Entre la fase A de mcunet-in0 y la de micronets-vww2-oficial del ciclo 1, el heap interno baja 5 636 B una sola vez. Es la tabla de ciclos por operador de la fase P, `g_op_ciclos`, reservada en la primera llamada: 4 × 128 × 11 = 5 632 B más 4 B de cabecera del heap. No es TFLM.
- **H2h: memoria del *worker* fuera de la arena,** igual en los 3 arranques.
    - `esp_nn_dual_core_enable()` reserva 4 632 B de heap interno. Según `sdkconfig`, la pila del *worker* es de 4 096 B, y el resto es coherente con su TCB y sus semáforos (`esp_nn_multicore.c:105-140`).
    - Durante la **primera** fase A de mcunet-in0 (ciclo 1), entre `tras_allocate` y `tras_invoke`, se reservan además **37 060 B en PSRAM**; el heap interno no cambia. Es coherente con `esp_nn_dual_core_scratch()` (`esp_nn_multicore.c:249-271`): hace crecer bajo demanda el scratch del *worker*, primero en RAM interna con `MALLOC_CAP_SIMD` y, si falla, en PSRAM.
    - Justo antes, en `tras_allocate`, quedaban **61 719 B libres de heap interno**, más que los 37 060 B pedidos. Por tanto, la caída a PSRAM no se explica por el heap libre total. Lo probable es que ningún bloque interno contiguo con esas capacidades llegara a 37 KB, porque la RAM interna está repartida en varias regiones, pero `HEAP` no registra el mayor bloque libre (`heap_caps_get_largest_free_block()`).
    - Durante esa misma `Invoke()`, el mínimo histórico del heap interno baja de 61 499 a 51 727 B: hay 9 772 B de reservas internas transitorias. No se comprobó con un trazado del heap qué reservas son.
    - En total son ≈ 41,7 KB fuera de la arena, que ninguna predicción de arena incluye.
- **H3b, pila (exploratorio).** La marca de agua mínima de la tarea principal es de 12 160 B libres de 16 384 en `9-base-f3`, 12 172 en `10-psram` y 12 168 en `11-doble-nucleo`: se usan ≈ 4,2 KB como máximo. Es la marca de toda la vida de la tarea, que incluye `printf` y F1, no solo los kernels.
- **H3c, arena por configuración: se acepta en H2c (§9.3), H2e y H2f.** Coincide al byte con las predicciones (*head* y arena total de H2e; *head* de H2f).
- **H3d, memoria estática.** `esp_idf_size` sobre el `.map` de cada imagen (`f3/tamano.csv` y `f3/tamano/`). No se usó `idf.py size`, porque recompilaría con el código actual. Antes se comprobó que cada `.bin` del build era el flasheado.

| Imagen | DRAM `.data` | DRAM `.bss` | IRAM `.text` | D/IRAM libre | Flash `.text` | Flash `.rodata` |
|---|---:|---:|---:|---:|---:|---:|
| Base (`1-`, `5-`, `6-`, `12-`; y `4-cpu160` y `7-cpu1`, idénticas) | 13 128 | 260 712 | 57 955 | 8 937 | 270 732 | 2 305 924 |
| Sin ESP-NN (`2-`) | 13 112 | 260 384 | 57 871 | 9 365 | 198 076 | 2 305 580 |
| Caché de datos de 32 KB (`3-`) | 13 128 | 260 712 | 57 955 | 8 937 | 270 724 | 2 305 956 |
| ANSI C (`8-`) | 13 112 | 260 384 | 57 871 | 9 365 | 210 316 | 2 305 580 |
| Base con F3 (`9-`) | 13 128 | 260 712 | 58 015 | 8 877 | 270 952 | 2 306 116 |
| Arena en PSRAM (`10-`) | 13 128 | 14 944 | 58 015 | 254 645 | 271 048 | 2 306 148 |
| Doble núcleo (`11-`) | 13 128 | 260 720 | 58 155 | 8 729 | 271 304 | 2 306 196 |

La arena estática ocupa 245 760 B de `.bss`. Con la arena en PSRAM, la RAM interna libre pasa de 8 937 a 254 645 B.

### 10.5 Causa del SOFTMAX lento con ESP-NN (lectura de código y medición)

**Hallazgo de la §9.3:** el SOFTMAX de 2 elementos de person-detect-tflm (índice 30) costaba 85 470 ciclos con ESP-NN y 3 668 sin él.

**Lectura de código** (esp-nn `9f16d67`, v1.6.0):

- `esp_nn_softmax_s8_esp32s3()` (`src/softmax/esp_nn_softmax_s8_esp32s3.c:93-110`) construye **en cada llamada** dos tablas de 256 entradas. Para ello evalúa `esp_nn_exp_on_negative_values()` 256 veces, **sea cuál sea el ancho** de la fila. Después solo indexa las tablas.
- El scratch que pide es fijo: 2 × 256 × 4 + 16 = 2 064 B (`src/convolution/esp_nn_scratch_sizes_esp32s3.c:41-47`).
- La versión ANSI C (`src/softmax/esp_nn_softmax_ansi.c:51-86`) evalúa la exponencial dos veces por elemento: 4 veces con ancho 2.
- La tabla compensa cuando la entrada tiene más de 128 elementos en total (2 × elementos > 256 evaluaciones). En person-detect-tflm tiene 2 (`salida_ref_B=2`).

**Predicción, escrita antes de medir H2f:** con ANSI C, el SOFTMAX debe costar mucho menos de 85 470 ciclos, del orden de los 3 668 de TFLM.

**Medición:** 3 322 ciclos en 9/9 ciclos (cociente 0,0389 frente a ESP-NN optimizado). **Se acepta.**

**Conclusión:** la causa identificada es la construcción de las tablas de 256 entradas en cada llamada. Es coherente con el código y con la medición, pero no se aisló con un *microbenchmark*. Repartidos entre las 256 evaluaciones, son como máximo ≈ 334 ciclos por entrada. Es el único SOFTMAX de los tres modelos y supone un 1,0 % de los ciclos de person-detect-tflm. Es el comportamiento de esp-nn tal como se publica y no se ha modificado.

### 10.6 Diferencia de ciclos entre 160 y 240 MHz (H2b): relación con los pesos leídos de flash

`scripts/vision/frecuencia_vs_pesos.py` cruza, para cada operador, el cociente r = ciclos(240 MHz)/ciclos(160 MHz) medido por 1chan (§9.3) con los bytes de pesos constantes que lee, leídos del `.tflite`. Mide la intensidad de lectura de flash en bytes por cada 1000 ciclos. La arena está en RAM interna y los modelos en flash (`.rodata`). Resultado en `f2/frecuencia-vs-pesos.csv`.

| Modelo | Operadores (≥ 1 % de los ciclos) | Spearman (bytes de pesos por kciclo, r) |
|---|---:|---:|
| mcunet-in0 | 29 | 0,983 |
| micronets-vww2-oficial | 21 | 0,753 |
| person-detect-tflm | 26 | 0,933 |

**Robustez** (revisión de 1chan en el PR #73; `f2/frecuencia-vs-pesos-robustez.csv`). La medida principal, pesos/c240, comparte c240 con r = c240/c160, lo que induce una correlación espuria **negativa**. Por eso la ρ positiva es conservadora. Se repitió con otras variables:

| Modelo | pesos/c240 | pesos absolutos | pesos/c160 | solo CONV_2D 1×1 (pesos/c240) |
|---|---:|---:|---:|---:|
| mcunet-in0 | 0,983 | 0,949 | 0,987 | 0,986 (n = 19) |
| micronets-vww2-oficial | 0,753 | 0,459 | 0,755 | 0,784 (n = 13) |
| person-detect-tflm | 0,933 | 0,936 | 0,943 | 0,901 (n = 13) |

- **pesos/c160** comparte c160 con el denominador de r, lo que induce un sesgo **positivo**. Se informa, pero no cuenta como apoyo.
- **Pesos absolutos**, que no comparten ningún término con r, mantienen la relación en mcunet-in0 y person-detect-tflm. Es más débil en micronets-vww2-oficial, cuyos pesos son pequeños.
- **Solo dentro de las CONV_2D 1×1** se controla en parte el tipo de operador.
- **No se dan p-valores:** los operadores de un mismo modelo no son independientes.

Los operadores con r ≈ 1,40 leen unos 100 B de pesos por cada 1000 ciclos: las CONV_2D 99, 97 y 90 de mcunet-in0. La 99 lee 196 000 B, más que los 64 KB de la caché de datos. Los que leen menos de 3 B por cada 1000 ciclos tienen r ≈ 1,00.

Esto es coherente con H1, una latencia fija en ns de la flash que, a 240 MHz, cuesta más ciclos, pero **no la demuestra**. Es una correlación sin contadores de fallos de caché. Además, los operadores con más pesos son también las CONV_2D finales, de menor tamaño espacial, un factor de confusión no controlado.

### 10.7 Reinicio inesperado sin ESP-NN

Se repitió la configuración sin ESP-NN (`13-sin-espnn-s2`), con el mismo binario que usó 1chan (`c9dc98da…`, `NY_F1_REPS=1`), en un arranque de 4 ciclos. La captura usó `capturar_serie.py`, que no vuelve a tocar DTR ni RTS después del pulso inicial y anota cualquier desconexión del puerto. Duró 1 259 s, de 16:43 a 17:04, y cubre por completo el ciclo 2, en el que se reinició el chip en la captura de 1chan.

- **No hubo reinicio ni desconexión.** El `uptime_us` de la `CABECERA` crece de forma continua: 3,1, 686,3, 877,6 y 1 069,0 s en los ciclos 1 a 4. `reset_reason=11` solo aparece tras el pulso inicial, y no hay `Guru Meditation` ni líneas `ERROR`.
- **Mediciones idénticas a las de 1chan** en los 4 ciclos: 708 727 922, 350 406 989 y 771 028 226 ciclos. Arena: 163 868, 66 476 y 82 300 B. F1: 64/64 por modelo.
- **Diferencia con la captura de 1chan:** él usó `espflash monitor`, que terminó con `The device does not recognize the command. (os error 22)`; aquí se usó `capturar_serie.py`.

**Causa sin identificar.** El reinicio no se reprodujo en 21 minutos, pero un solo arranque sin el fallo no demuestra que `espflash monitor` lo provocara. Para atribuirlo harían falta varias repeticiones con cada herramienta de captura.

### 10.8 Respaldo y restauración

- **Antes:** a las 15:57 se leyeron los 16 MB a `respaldos-flash/2026-12-06-3chan-f2f3/flash-antes.bin`, fuera del repositorio. El SHA-256 es `9d3556834e7ee1537a7ec70d050f7723da60d8f7c6edf7a3bc5dbbd53ef097f1`, el mismo de la §9.4: la imagen del laboratorio de 3chan.
- **Al terminar la sesión:** a las 16:38 se ejecutó `espflash write-bin 0x0` con ese respaldo. La relectura completa es idéntica byte a byte, y tras el reinicio la placa imprime `neuroyams-lab-fw-idf 0.2.0 8b4072f5eced-dirty listo`.
- **Tras la captura sin ESP-NN:** a las 17:04 se restauró otra vez el mismo respaldo. La relectura (`flash-despues2.bin`) es idéntica byte a byte, y la placa vuelve a imprimir `neuroyams-lab-fw-idf 0.2.0 8b4072f5eced-dirty listo`. COM12 se usó de 15:57 a 17:07 (−05:00).
- Registros en `f2/registros/operaciones-flash/` (`sesion2-*`, `<n>-<config>__flasheo.txt`, `sesion2.log`) y `f2/registros/firmware-lab-3chan/`.

### 10.9 No demostrado

- El mecanismo físico de H2b. La correlación con los pesos no sustituye a contadores de fallos de caché.
- La causa de que la arena en PSRAM penalice más las DEPTHWISE_CONV_2D y de que el doble núcleo ralentice las CONV_2D finales.
- Qué reserva exacta son los 37 060 B en PSRAM con doble núcleo, y por qué no fueron a RAM interna con 61 719 B libres: falta el mayor bloque libre.
- El efecto del doble núcleo sin el factor de confusión del scratch en PSRAM. El experimento con la arena mínima queda propuesto para 1chan (Fase I).
- «Rutas iguales (146/146)» en H2h: el firmware no registra la ruta de cada capa.
- El origen de la diferencia de ciclos al cambiar solo el binario, que se atribuye a la disposición en caché sin demostrarlo.
- La causa exacta de los 16 B de arena entre ANSI C y TFLM en micronets-vww2-oficial. Ahora se sabe que vienen de los kernels y no del emulador.
- La causa del reinicio inesperado sin ESP-NN. No se reprodujo en un arranque de 1 259 s con una captura que no toca DTR ni RTS.

## 11. H2h controlado: doble núcleo con el scratch del *worker* en RAM interna

Esta sección se escribió **antes de medir**: commit `dde216a`, 2026-12-07T00:08:14Z.

**Estado: EN ESPERA, sin medir** (orden de prioridades del usuario del 2026-12-07). H2h es un experimento sobre controles (MCUNet, MicroNets y person_detect), y la orden pide cerrar solo los experimentos físicos en ejecución; este no había empezado en la placa. El cambio del firmware de medición (línea `HEAP` ampliada, `NY_ESPNN_SCRATCH_PRE`, `NY_ESPNN_SCRATCH_PSRAM` y opciones de `compilar.ps1`) queda confirmado en la rama, sin flashear ni medir. No se ha verificado que compile en todas las configuraciones.

Es la repetición controlada de H2h que el usuario pidió a 1chan (AGENTS.md, «Trabajo inmediato»). La lleva a cabo 3chan porque 1chan está sin cuota. El mecanismo sale de la lectura de código y de los registros de la §10.4, sin mediciones nuevas.

### 11.1 Mecanismo (lectura de código; lo inferido va marcado)

#### 11.1.1 Qué reserva cada byte

| Reserva | Código | Capabilities | Tamaño | Dónde acabó (PR #73) |
|---|---|---|---|---|
| Semáforo binario `s_done` y mutex `s_claim` | `esp-nn/src/common/esp_nn_multicore.c:105-106` (`xSemaphoreCreate*` → heap por defecto) | `malloc` de FreeRTOS (pequeño, < `ALWAYSINTERNAL`) | Unos 80-90 B cada uno [inferido] | Interna |
| Pila del *worker* | `esp_nn_multicore.c:130-132`: `heap_caps_malloc_prefer(4096, 2 o 1, INTERNAL\|SIMD\|8BIT, SPIRAM\|8BIT)` | Primero interna con `MALLOC_CAP_SIMD`; PSRAM solo si `FREERTOS_TASK_CREATE_ALLOW_EXT_MEM` (`:53-57`) | `CONFIG_NN_DUAL_CORE_WORKER_STACK_SIZE` = 4 096 B (`sdkconfig`), fijo | Interna |
| TCB del *worker* | `esp_nn_multicore.c:134`: `heap_caps_malloc(sizeof(StaticTask_t), INTERNAL\|8BIT)`; se crea con `xTaskCreateStaticPinnedToCore` (`:136-138`) | Interna | `sizeof(StaticTask_t)`, fijo | Interna |
| **Scratch del *worker*** | `esp_nn_multicore.c:249-271` (`esp_nn_dual_core_scratch`): `heap_caps_aligned_alloc(16, size, INTERNAL\|8BIT\|SIMD)` y, si devuelve NULL, `heap_caps_aligned_alloc(16, size, SPIRAM\|8BIT\|SIMD)` | Explícitas: **no pasa por `malloc`** | Depende de la capa. Crece bajo demanda, nunca decrece, y la reserva nueva se hace **antes** de liberar la anterior (`:259-268`) | **PSRAM** |

- **Los 4 632 B internos de `esp_nn_dual_core_enable()`** [medido: `antes_doble_nucleo` 66 835 → `tras_doble_nucleo` 62 203]. Son la pila (4 096 + 4 B de cabecera), el TCB y los dos semáforos, más sus cabeceras [inferido; no se desglosaron].
- **Quién pide el scratch.** En el ESP32-S3 lo piden los kernels partidos:
    - `esp_nn_conv_esp32s3.c:801`, `:952` y `:1003`;
    - `esp_nn_conv_s8_3x3_opt_esp32s3.c:240`;
    - `esp_nn_depthwise_conv_s8_esp32s3.c:881` (con un tope de 24 KB);
    - `esp_nn_depthwise_conv_s8_kxk_esp32s3.c:1080`.

    Cada uno pide su propio tamaño, que sale de las formas de la capa. Si recibe NULL, se queda en un solo núcleo.
- **Los 37 060 B en PSRAM** son, con toda probabilidad, el scratch después de crecer [inferido; encaja con el código y con que la reserva aparece solo durante la primera `Invoke()`].
    - En PSRAM, `MALLOC_CAP_SIMD` fuerza que la alineación sea la línea de caché externa (32 B) y redondea el tamaño a esa alineación: `esp_mm/heap_align_hw.c:25`, `:52-84` y `esp_mm/esp_cache_msync.c:279-292`.
    - 37 060 − 4 B de cabecera = 37 056 = 1 158 × 32. **La petición máxima de los tres modelos estaría entre 37 025 y 37 056 B** [inferido]. La cabecera de 4 B es la misma que se midió con `g_op_ciclos` (§10.4 del documento).
    - Después no hubo más crecimiento en ningún modelo, fase ni ciclo [medido]. La caída de 32 772 B en PSRAM entre el ciclo 1 y el 2 es `g_lote_disp` de F1 (`main.cc:726`, 32 768 B en `SPIRAM`), no ESP-NN.
- **Los 9 772 B transitorios de `minima_interna_B`** solo aparecen con el doble núcleo: en `9-base-f3`, `minima_interna_B` no baja durante `Invoke()` [medido]. Encajan con un scratch que creció primero dentro de la RAM interna y se liberó al saltar a PSRAM, porque el bloque nuevo se reserva antes de liberar el viejo (`:259-268`) [inferido].

#### 11.1.2 Por qué va a PSRAM con 61 719 B internos libres

**`sdkconfig` de `b-f3-dual`** [código]:

- `CONFIG_SPIRAM_USE_MALLOC=y`;
- `CONFIG_SPIRAM_USE_CAPS_ALLOC` sin definir: es la alternativa de la misma `choice`, en `esp_psram/Kconfig.spiram.common:73-78`;
- `CONFIG_SPIRAM_MALLOC_ALWAYSINTERNAL=16384`;
- `CONFIG_SPIRAM_MALLOC_RESERVE_INTERNAL=32768`.

1. **`ALWAYSINTERNAL` no interviene.** El umbral solo actúa en `heap_caps_malloc_default()`, es decir, en `malloc()` (`heap/heap_caps.c:107-133`; se activa en `esp_psram.c:135`).

    El scratch usa `heap_caps_aligned_alloc` con capabilities explícitas. En `heap_caps_base.c:140-147`, un heap solo es candidato si `(get_all_caps(heap) & caps) == caps`. Cambiar `ALWAYSINTERNAL` no movería el scratch [código].
2. **No toda la RAM «interna» admite `MALLOC_CAP_SIMD`.** `heap_caps_get_free_size(MALLOC_CAP_INTERNAL)`, que es la cifra de la línea `HEAP`, suma todos los heaps con `INTERNAL` (`heap_caps.c:73-76` y `:280-287`). El scratch exige además `SIMD`. Esta es la clave [código]:

    | Heap (arranque de `11-doble-nucleo`, registro:65-74) | Tamaño bruto | Capabilities | ¿Admite el scratch? |
    |---|---:|---|---|
    | H1 `RAM` 0x3FCD95C0 (desde `_heap_start`, tras `.bss` con la arena de 245 760 B) | 65 872 B | `DIRAM`: `INTERNAL\|DMA\|…\|SIMD` (`memory_layout.c:62`) | Sí |
    | H2 `RAM` 0x3FCE9710 (pila de la ROM, recuperada; `memory_layout.c:82`, `:95`) | 22 308 B | `DIRAM`, con `SIMD` | Sí |
    | H3 `RTCRAM` 0x600FE000 | 8 168 B | `RTCRAM`, `INTERNAL`, **sin `SIMD`** (`memory_layout.c:49`, `:66`) | No |
    | H4 reserva DMA/interna de 32 KB (`app_startup.c:174-176` → `esp_psram.c:551-577`) | 32 768 B | `{0, DMA\|INTERNAL, 8BIT\|32BIT}` (`esp_psram.c:569`), **sin `SIMD`** | No |

    H4 se recorta del mayor bloque `DMA|INTERNAL`, que es H1 (`esp_psram.c:560-564`). Así, 32 KB de la RAM apta para SIMD se convierten en un heap que el scratch no puede usar. `malloc()` tampoco consume H3 ni H4 mientras H1 y H2 tengan sitio: en ellos, `DEFAULT|INTERNAL` solo aparece en las prioridades 1 y 2. Por eso siguen casi enteros en la cifra «libre interna».
3. **Estimación** [inferido]. En `tras_allocate`, el heap apto para SIMD tendría libres unos 61 719 − (≈31-32,7 K de H4) − (≈7-8,1 K de H3) ≈ **21-24 KB**, repartidos entre H1 y H2.

    El total ya es menor que los ≈37 056 B pedidos. Además, mientras crece, el bloque viejo, de ≤ 9,7 KB, sigue reservado. **La causa no es principalmente la fragmentación, sino la capacidad apta para SIMD:** los 32 KB de `RESERVE_INTERNAL` y la RTCRAM cuentan como «internos» pero no admiten el scratch, y la arena estática de 245 760 B deja a H1 con solo ≈ 64 KB brutos.
4. **El campo propuesto, `heap_caps_get_largest_free_block(MALLOC_CAP_INTERNAL)`, no basta para discriminar.** Puede devolver el bloque de H4, de unos 32 KB, que es inútil para el scratch. Hay que registrar también `heap_caps_get_largest_free_block(MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT | MALLOC_CAP_SIMD)` y el libre con esas mismas capabilities, que es lo que comprueba `esp_nn_multicore.c:257-258`.

### 11.2 Configuraciones

Todas usan el mismo `sdkconfig` del PR #73 (`sdkconfig.defaults`, variante `espnn`), `NY_ARENA_BYTES=165888`, `NY_INVOCACIONES=11`, 3 arranques × 3 ciclos y F1 en el ciclo 1. El scratch se reserva una sola vez antes del ciclo 1, con `S_pre = 40 960 B` (≥ 37 056, con margen), para que ningún kernel lo haga crecer durante las medidas.

| ID | Macros | Propósito |
|---|---|---|
| **C0** | `NY_ESPNN_DOBLE_NUCLEO=0` | Control de un núcleo con la arena reducida |
| **T1** | `NY_ESPNN_DOBLE_NUCLEO=1`, `NY_ESPNN_SCRATCH_PRE=40960`, `NY_ESPNN_SCRATCH_PSRAM=0` | Doble núcleo con el scratch en RAM interna |
| **T2** | `NY_ESPNN_DOBLE_NUCLEO=1`, `NY_ESPNN_SCRATCH_PRE=40960`, `NY_ESPNN_SCRATCH_PSRAM=1` | Doble núcleo con el scratch en PSRAM, forzado con un lastre interno que se libera después |
| M0 (diagnóstico, 1 arranque, 1 ciclo; sin tiempos) | Arena de 245 760 B, `NY_ESPNN_DOBLE_NUCLEO=1` y la línea `HEAP` nueva | Prueba directa del mecanismo en el estado del PR #73 |

Contrastes:

- **T1/C0** = efecto del doble núcleo.
- **T2/T1** = efecto del scratch en PSRAM.
- **T2/C0** debe reproducir `11-doble-nucleo`/`9-base-f3`.
- **C0/`9-base-f3`** = efecto de reducir la arena con un solo núcleo, que debe ser del orden del cambio de binario de la §10.2.

Orden recomendado en la placa: C0, T1, T2, T1, C0 para controlar la deriva, o al menos C0 al principio y al final, como en la sesión 2.

*Alternativa, si los efectos por operador resultan menores del ±2 %:* un solo binario que rota C0, T1 y T2 por ciclo, con `esp_nn_dual_core_disable()` y `esp_nn_dual_core_enable()` (`esp_nn_multicore.h:54-61`). Elimina el efecto de cambiar de binario, pero ese camino de código no está probado.

### 11.3 Predicciones refutables

- **P0 (M0, mecanismo).** En `tras_allocate` del ciclo 1 de mcunet-in0:
    - `libre_simd_interna_B` ≈ 21-24 KB y `mayor_bloque_simd_interna_B` < 37 056.
    - `libre_interna_B − libre_simd_interna_B` ≈ 38-41 KB (H3 + H4).
    - `tras_invoke` informa `scratch_worker=psram`.
    - **Se refuta** si `mayor_bloque_simd_interna_B` ≥ 46 828 (37 056 + 9 772) y el scratch acaba aun así en PSRAM. Eso indicaría otra causa: una reserva durante la `Invoke()`, la alineación o un orden de búsqueda distinto.
- **P1 (T1).** En `tras_scratch`:
    - `scratch_worker=interna`, Δ`libre_interna_B` = −40 964 ± 16 y Δ`libre_psram_B` = 0.
    - `mayor_bloque_simd_interna_B` es ≥ 40 976 en `antes_scratch`.
    - **Se refuta** si va a PSRAM con la arena reducida.
- **P2 (T2).** En `tras_scratch`:
    - `scratch_worker=psram`, Δ`libre_psram_B` = −40 964 ± 32 y Δ`libre_interna_B` = 0 ± 16, porque el lastre ya se ha liberado.
- **P3 (validez de T1 y T2).** En todas las fases A, todos los modelos y todos los ciclos:
    - Δ`libre_interna_B` = Δ`libre_psram_B` = 0 entre `antes` y `tras_invoke`, y `minima_interna_B` no baja durante `Invoke()`: desaparecen los 9 772 B transitorios.
    - Si falla, alguna capa pide más de 40 960 B: la serie no es válida y hay que subir `S_pre`.
- **P4 (arena, control).** En C0, T1 y T2:
    - `arena_used_bytes`, el *head* y la arena mínima son iguales al byte que con 245 760 B (164 044 / 87 040 / 164 048 en mcunet-in0, etc.). La fase R no da `ERROR`.
    - F1 da 192/192 y T1 y T2 dan salidas idénticas a C0.
- **P5 (réplica).** T2/C0 en ciclos totales reproduce 0,9100, 0,9664 y 0,8159 con una diferencia de ±1 %.
- **P6 (hipótesis enfrentadas sobre las CONV_2D finales lentas,** ×1,089 en la 97 de mcunet-in0 y ×1,094 en la 20 de person-detect-tflm**).**
    - **H-psram (el scratch en PSRAM las ralentiza):** T1/C0 ≤ 1,01 y T2/T1 ≈ 1,08-1,09 en esos operadores.
    - **H-reparto (el reparto entre núcleos las ralentiza, p. ej., por el ancho de banda de los pesos en flash, §10.6):** T1/C0 ≈ 1,08-1,09 y T2/T1 ≈ 1,00 ± 0,01.
    - Un resultado intermedio indica que actúan los dos factores.
- **P7 (dirección).** T2/T1 ≥ 1,00 en el total de los tres modelos: el scratch en RAM interna no debería ser más lento. No hay predicción de magnitud.
- **Criterio de ruido:** como en la §10.2, ≈ 0,03 % en el total y ±1 % por operador entre binarios distintos. No es un umbral estadístico.
