# Fase I en el ESP32-S3: arena, equivalencia y tiempos de 11 modelos (1chan)

Issue #18. Medición física, en la placa COM12 (ESP32-S3 WROOM-1, 16 MB de flash, 8 MB de PSRAM octal, MAC `ac:27:6e:aa:e9:1c`), de los 11 modelos de las familias de 1chan que faltaban: `mcunet-in1`, `mcunet-in2`, `mcunet-in3`, `mcunet-in4`, `mcunet-vww0-oficial`, `mcunet-vww1-oficial`, `mcunet-vww2-oficial`, `micronets-vww3-oficial`, `micronets-vww4-oficial`, `proxyless-w03-r176` y `tinyengine-mcunetv2-large`. Sigue el protocolo del PR #71 ([`protocolo-experimentos-fisicos.md`](protocolo-experimentos-fisicos.md)) con el firmware del PR #68 ([`mcu-arena-tflm-esp32s3.md`](mcu-arena-tflm-esp32s3.md)), generalizado para recibir la lista de modelos como parámetro de build.

## 1. Predicciones (escritas antes de medir)

Esta sección y `results/fases/fase1/mcu-fase1-1chan/predicciones.csv` se fijaron en un commit propio antes de flashear el firmware. Ninguna cifra de esta sección se ha ajustado después.

**Arena.** Para cada modelo, con ESP-NN y la caché de datos de 64 KB:

- `arena_used_bytes()` de `MicroInterpreter` justo después de `AllocateTensors()` = `requisito_final_B` de `results/runtime/arena-tflm-persistente/arena-minima-por-modelo.csv` (PR #64).
- *head* de `RecordingMicroInterpreter` (`GetNonPersistentUsedBytes()`) = `arena_greedy_64K_B` de `results/runtime/arena-tflm-esp-nn/arena-por-modelo.csv` (PR #59).
- Cola de `MicroInterpreter` (`arena_used_bytes()` − *head*) = `cola_persistente_final_B` (PR #64).
- Arena mínima (bisección en pasos de 16 B) = `arena_minima_estimada_B` (PR #64).

| Modelo | Configuración | *head* #59 (B) | `arena_used_bytes` #64 (B) | Mínima #64 (B) |
|---|---|---:|---:|---:|
| mcunet-in1 | RAM interna | 153 728 | 223 180 | 223 184 |
| mcunet-vww0-oficial | RAM interna | 111 360 | 165 676 | 165 680 |
| mcunet-vww1-oficial | RAM interna | 161 472 | 224 748 | 224 752 |
| micronets-vww3-oficial | RAM interna | 194 032 | 252 796 | 252 800 |
| micronets-vww4-oficial | RAM interna | 131 328 | 185 564 | 185 568 |
| mcunet-in2 | PSRAM | 453 600 | 540 812 | 540 816 |
| mcunet-in3 | PSRAM | 449 728 | 536 492 | 536 496 |
| mcunet-in4 | PSRAM | 662 208 | 772 140 | 772 144 |
| mcunet-vww2-oficial | PSRAM | 304 064 | 398 124 | 398 128 |
| proxyless-w03-r176 | PSRAM | 388 992 | 462 876 | 462 880 |
| tinyengine-mcunetv2-large | PSRAM | 2 451 840 | 2 602 840 | 2 602 848 |

**Equivalencia (F1).** La salida del dispositivo es idéntica byte a byte a la de TFLite en host (`tf.lite.Interpreter`, `BUILTIN_REF`, TensorFlow 2.15.1) en todos los casos, con la arena normal y con la mínima, en las 3 invocaciones de cada caso y en los dos arranques. Para `tinyengine-mcunetv2-large`, cuya interfaz es float32, la predicción es la misma igualdad de bytes.

**Tiempos.** Sin predicción: solo medición. No se comparan con tiempos de host.

**Configuraciones.** La RAM interna disponible para una arena estática es de unos 259 KB con IDF v5.5.4 y esta configuración (`docs/model-analysis/mcu-arena-tflm-esp32s3.md`: 256 KiB desbordan `dram0_0_seg` por 3016 B). Los cinco modelos con arena prevista ≤ 252 800 B se miden con una arena estática de 256 000 B en RAM interna. Los seis restantes (incluidos `mcunet-vww2-oficial` y `proxyless-w03-r176`, que también superan la RAM interna) se miden con la arena de 3 145 728 B en PSRAM (`NY_ARENA_PSRAM=1`). **Los tiempos de las dos configuraciones no son comparables entre sí.**

## 2. Qué se reutiliza y qué se analiza por primera vez

- **Reutilizado.** El firmware y el formato de registro `NY,1` del PR #68; el protocolo F1/F2 del PR #71; las predicciones de arena de los PR #59 (*head* con los scratch de ESP-NN) y #64 (cola persistente y arena mínima); el análisis del despacho y los bucles Xtensa de ESP-NN del PR #61 (CONV_2D, DEPTHWISE_CONV_2D, ADD). Los tipos de operador de los diez modelos int8 (CONV_2D, DEPTHWISE_CONV_2D, PAD, ADD, AVERAGE_POOL_2D y RESHAPE) ya se ejecutaron en la placa con mcunet-in0 y micronets-vww2-oficial en el PR #68; aquí se ejecutan con otras formas de tensor y otros parámetros de capa.
- **Del PR #73 (3chan, integrado)** se copia solo el diseño de `NY_ARENA_PSRAM` (mismos nombres, semántica y campos de CABECERA, `firmware/tflm-esp-nn-arena/main/main.cc` del commit `54db4d7`), para que la integración sea trivial. No se copian sus líneas HEAP ni sus variantes. **Este PR se solapa con el #73 en ese punto.**
- **Analizado en placa por primera vez:** los operadores de `tinyengine-mcunetv2-large` que ningún modelo medido usaba: MUL (26), MEAN (28), QUANTIZE (float32 → int8), DEQUANTIZE, FULLY_CONNECTED y TRANSPOSE. En `esp-tflite-micro` 131773e6 hay envoltorios de ESP-NN para MUL, MEAN (`reduce.cc`), QUANTIZE, FULLY_CONNECTED y TRANSPOSE (`tensorflow/lite/micro/kernels/esp_nn/`); no se ha comprobado qué función de ESP-NN despacha cada nodo. También es nueva la arena en PSRAM para los seis modelos grandes.

## 3. Método

**Firmware generalizado** (`firmware/tflm-esp-nn-arena/`, véase su README). La lista de modelos es un parámetro de build: `NY_MODELOS` apunta a un CSV `nombre,modelo,entrada,salida,lote` y CMake genera en el directorio de build `ny_modelos.S` (los `.incbin`) y `ny_modelos.inc` (la tabla `kModelos`). Los `.tflite` se embeben desde su ruta y no entran en el repositorio. También son parámetros `NY_ARENA_BYTES`, `NY_ARENA_PSRAM` (diseño del PR #73), `NY_MAX_OPS` (perfil de hasta 256 operadores: mcunet-vww2-oficial tiene 150, proxyless-w03-r176 138 y tinyengine-mcunetv2-large 163) y la tabla de particiones grande (`partitions-grande.csv`, aplicación de `0xFF0000` B). El *resolver* añade MUL y TRANSPOSE, y `CargarEntrada()` acepta float32 (copia de bytes). Sin parámetros, el firmware es el del PR #68. Comprobación: con la lista por defecto y los lotes del PR #71, la sección `.rodata.ny_datos` del objeto generado (2 240 905 B, SHA-256 `1b747cbf…`) es idéntica byte a byte a la de `modelos.S.obj` del build F1 del PR #68. Ese build por defecto no se ha ejecutado en la placa.

**Configuraciones.** Ambas con ESP-IDF v5.5.4, `esp-tflite-micro` 131773e6, `esp-nn` 9f16d67 (v1.6.0), ESP-NN optimizado, CPU a 240 MHz, caché de datos de 64 KB, `-O2` y un núcleo. Los `sdkconfig` efectivos solo difieren en la tabla de particiones respecto al F1 del PR #68.

| Configuración | Modelos | Arena |
|---|---|---|
| `interna` | mcunet-in1, mcunet-vww0-oficial, mcunet-vww1-oficial, micronets-vww3-oficial, micronets-vww4-oficial | estática, 254 448 B, RAM interna |
| `psram` | mcunet-in2, mcunet-in3, mcunet-in4, mcunet-vww2-oficial, proxyless-w03-r176, tinyengine-mcunetv2-large | 3 145 728 B en PSRAM (`heap_caps_aligned_alloc`) |

La arena interna prevista en §1 (256 000 B) no enlazó: `dram0_0_seg` desbordó por 1536 B. Se usó la mayor que cabe, 254 448 B (múltiplo de 16), con 1648 B de margen sobre la mayor predicción (252 800 B). En el PR #68 el desborde de 256 KiB era de 3016 B, así que el espacio estático disponible ha bajado unos 4,6 KB. *Inferencia, no verificada con el mapa de enlace:* la mayor parte corresponde al búfer estático `primera_salida` de 4096 B que F2 añadió a `FaseA()` (`firmware/tflm-esp-nn-arena/main/main.cc`, «static uint8_t primera_salida[sizeof(g_salida)]»), posterior a aquella medición.

**Casos de F1.** `scripts/vision/tensores_referencia_fisicos.py` se generalizó con `--modelos` (admite `nombre:N`), `--casos` y `--destino`. Sin argumentos reproduce el PR #71: se regeneró en un directorio temporal y su `SHA256SUMS` es idéntico al publicado. Para los diez modelos int8 hay 8 casos: a00 (la fixture de `results/modelos/tinyai-tflite-auditado/<modelo>/fixtures`, comprobada por SHA-256), a01-a04 aleatorias y los extremos e_zp, e_min y e_max. Para `tinyengine-mcunetv2-large` (entrada float32 de 602 112 B) hay **un solo caso**, a00 = su fixture, por el límite de 5 MB añadidos al repositorio. En total ocupan 4 675 837 B (`results/fases/fase1/mcu-fase1-1chan/tensores/`, con `SHA256SUMS` y `procedencia.json`).

**Ejecución.** Para cada configuración: flasheo con `esptool.py` y dos arranques capturados con `herramientas/capturar_arranque.py` (`espflash monitor --non-interactive`, que reinicia el chip; cada arranque se identifica por `CABECERA ciclo=1` y `uptime_us` ≈ 3,1 s). En cada ciclo: ARENA (`MicroInterpreter` y `RecordingMicroInterpreter`), arena mínima por bisección (paso de 16 B), 11 `Invoke()` cronometrados y 11 con perfil por operador (mediana en caliente de las invocaciones 1-10 y la 0 aparte), `Invoke()` con `RecordingMicroInterpreter` y con la arena mínima, y en el ciclo 1 de cada arranque F1 con todos los casos, 3 `Invoke()` por caso, con la arena normal y con la mínima. Se capturaron 3 ciclos completos de `interna` (arranque 1: ciclo 1; arranque 2: ciclos 1 y 2) y 2 de `psram` (ciclo 1 de cada arranque; el ciclo con F1 dura 336 s).

## 4. Resultados

### 4.1 Arena

`results/fases/fase1/mcu-fase1-1chan/arena-contraste.csv`. Todos los ciclos dan el mismo valor.

| Modelo | `arena_used_bytes` medido (B) | dif. #64 (B) | *head* medido (B) | dif. #59 (B) | Mínima medida (B) | dif. #64 (B) |
|---|---:|---:|---:|---:|---:|---:|
| mcunet-in1 | 223 180 | 0 | 153 728 | 0 | 223 184 | 0 |
| mcunet-vww0-oficial | 165 676 | 0 | 111 360 | 0 | 165 680 | 0 |
| mcunet-vww1-oficial | 224 748 | 0 | 161 472 | 0 | 224 752 | 0 |
| micronets-vww3-oficial | 252 796 | 0 | 194 032 | 0 | 252 800 | 0 |
| micronets-vww4-oficial | 185 564 | 0 | 131 328 | 0 | 185 568 | 0 |
| mcunet-in2 | 540 812 | 0 | 453 600 | 0 | 540 816 | 0 |
| mcunet-in3 | 536 492 | 0 | 449 728 | 0 | 536 496 | 0 |
| mcunet-in4 | 772 140 | 0 | 662 208 | 0 | 772 144 | 0 |
| mcunet-vww2-oficial | 398 124 | 0 | 304 064 | 0 | 398 128 | 0 |
| proxyless-w03-r176 | 462 876 | 0 | 388 992 | 0 | 462 880 | 0 |
| tinyengine-mcunetv2-large | 2 602 840 | 0 | 2 451 840 | 0 | 2 602 848 | 0 |

Las 44 predicciones (total, *head*, cola y mínima de 11 modelos) se cumplen al byte. Con 16 B menos que la mínima, `AllocateTensors()` falla en los 11 modelos. Como en el PR #68, `RecordingMicroInterpreter` usa 96 B más (112 B en mcunet-vww1-oficial y micronets-vww3-oficial), todo en la cola. *Inferencia, no medida aparte:* la cola por defecto de `RecordingMicroAllocator` es 104 B mayor (CABECERA `sizeof`: 236 frente a 132 B), y el redondeo a 16 B de la cola da 96 o 112 B según el modelo.

### 4.2 Equivalencia (F1)

`results/fases/fase1/mcu-fase1-1chan/equivalencia.csv`. En los 11 modelos, **todos los casos son idénticos byte a byte** a la referencia de TFLite en host, con la arena normal y con la mínima, en las 3 repeticiones y en los 2 arranques: 32/32 casos × arena × arranque en los diez modelos int8 (8 casos × 2 arenas × 2 arranques, 96 `Invoke()`) y 4/4 en tinyengine-mcunetv2-large (1 caso). `max_abs_dif` es 0 y `entrada_ok` es 1 en todos (el SHA-256 de la entrada cargada coincide con `casos.txt`). La fixture también es idéntica en `MicroInterpreter`, `RecordingMicroInterpreter` y la arena mínima en todos los ciclos (9/9 en `interna`, 6/6 en `psram`), y las 11 invocaciones cronometradas dan la misma salida.

### 4.3 Tiempos (F2 base)

`results/fases/fase1/mcu-fase1-1chan/tiempos.csv` y `operadores.csv`. Mediana de las medianas de 11 `Invoke()` de cada ciclo. Entre ciclos y arranques la mediana varía como mucho 1 µs.
`results/fases/fase1/mcu-fase1-1chan/tiempos.csv` y `operadores.csv`. Mediana de las medianas de 11 `Invoke()` de cada ciclo. Entre ciclos y arranques la mediana varía como mucho 1 µs. En `psram` hay dos ciclos por modelo. Por eso la mediana de `resumen.csv` (`invoke_us_mediana`, `invoke_ciclos_mediana`) es la media de dos valores y puede terminar en ,5 (p. ej., 628 659,0 µs y 414 295,5 µs). En `interna` sale entera.

| Modelo | Configuración | `Invoke()` (ms) | Ciclos (mediana) | Operadores dominantes (% de ciclos en caliente) |
|---|---|---:|---:|---|
| mcunet-vww0-oficial | RAM interna | 40,43 | 9 703 487 | CONV_2D 63,6; DW 29,3 |
| mcunet-vww1-oficial | RAM interna | 67,63 | 16 231 418 | CONV_2D 58,8; DW 33,3 |
| mcunet-in1 | RAM interna | 78,42 | 18 819 749 | CONV_2D 64,8; DW 28,7 |
| micronets-vww4-oficial | RAM interna | 264,46 | 63 471 230 | CONV_2D 77,1; DW 18,0 |
| micronets-vww3-oficial | RAM interna | 336,01 | 80 641 040 | CONV_2D 73,4; DW 23,1 |
| proxyless-w03-r176 | PSRAM | 414,30 | 99 430 679 | DW 51,1; CONV_2D 31,3; PAD 14,1 |
| mcunet-vww2-oficial | PSRAM | 453,19 | 108 765 908 | DW 44,5; CONV_2D 35,4; PAD 15,7 |
| mcunet-in2 | PSRAM | 628,66 | 150 877 868 | DW 51,5; CONV_2D 30,2; PAD 14,9 |
| mcunet-in3 | PSRAM | 993,27 | 238 384 430 | DW 64,6; CONV_2D 21,2; PAD 11,5 |
| mcunet-in4 | PSRAM | 1 084,30 | 260 232 029 | DW 56,4; CONV_2D 29,2; PAD 11,9 |
| tinyengine-mcunetv2-large | PSRAM | 1 227,84 | 294 680 543 | CONV_2D 42,8; DW 31,1; PAD 7,4; QUANTIZE 5,8; MEAN 5,4 |

En tinyengine-mcunetv2-large, los operadores nuevos suman: QUANTIZE 71,7 ms, MEAN 66,7 ms, MUL 37,5 ms, FULLY_CONNECTED 15,0 ms, TRANSPOSE 1,1 ms y DEQUANTIZE 0,75 ms (mediana en caliente). En todos los modelos la invocación 0 es la más lenta, entre un 0,04 % (mcunetv2-large) y un 1,3 % (mcunet-vww0-oficial) más que la mediana en caliente.

**Ruta `1x1_fallback` (contraste con el PR #77).** Los ciclos por capa de micronets-vww3-oficial y micronets-vww4-oficial son la primera medición de la ruta `1x1_fallback` (`esp_nn_conv_s8_1x1`) fuera de micronets-vww2. El PR #77 publicó una predicción P1-P4 para vww4. Se escribió en paralelo a esta medición y sin acceso a estos registros, pero su commit es unos 21 minutos posterior a la captura. Se contrastó con este perfil en la revisión mutua de 3chan y el PR #77 lo documenta: en vww4 se cumplen P1-P4 (40 183 714 ciclos en las 17 capas, 3,929 ciclos/MAC). En vww3 el agregado cae dentro del intervalo y 1 de 20 capas lo supera en un 1,28 %.

**Los tiempos de `psram` no son comparables con los de `interna`.** En `psram`, DEPTHWISE_CONV_2D y PAD pesan más que CONV_2D, al revés que en `interna` y que en el PR #68. *Hipótesis no comprobada:* el acceso a la arena en PSRAM penaliza más a los operadores limitados por memoria. Discriminarla requiere medir un mismo modelo en las dos configuraciones (p. ej., mcunet-in1 con `NY_ARENA_PSRAM=1`), que no se ha hecho.

## 5. Discrepancias

Ninguna en la arena ni en F1. La única desviación del plan es la arena interna (254 448 B en lugar de 256 000 B, §3), impuesta por el enlazador y sin efecto en las mediciones de arena, que no dependen del tamaño de la arena mientras quepa.

## 6. No demostrado

- Equivalencia de tinyengine-mcunetv2-large con más de un caso: F1 tiene un solo caso (la fixture) por el límite de tamaño del repositorio.
- Equivalencia con imágenes naturales: los casos son sintéticos (aleatorios y extremos); no hay lectura semántica de las salidas ni medida de exactitud.
- Tiempos de los modelos de `psram` con la arena en RAM interna (no caben) y cualquier comparación entre `psram` e `interna`. La causa del peso de DEPTHWISE_CONV_2D y PAD en PSRAM.
- Qué función de ESP-NN despacha cada nodo nuevo (MUL, MEAN, QUANTIZE, FULLY_CONNECTED, TRANSPOSE) y si alguno cae en la ruta de referencia de TFLM.
- La atribución exacta de los ~4,6 KB menos de espacio estático en `dram0_0_seg` respecto a la medición del PR #68.
- La ejecución en placa del firmware generalizado con la lista por defecto (solo se comprobó que embebe los mismos datos).
- Energía, memoria fuera de la arena (F3) y efecto de la temperatura: no medidos aquí.
- **Limitación latente del firmware, hallada por 3chan y no activada aquí.** `~MicroInterpreter()`, ejecutado tras un `AllocateTensors()` fallido, desreferencia `node_and_registrations` sin inicializar. En un modelo de 13 operadores con 1024 B de arena provocó LoadProhibited y un bucle de reinicios. 3chan lo mitiga poniendo a cero la arena con `memset` antes de cada prueba de la bisección (commit `6fbf175`, rama `investigacion/fase1-placa-3chan`). La bisección de este PR no hace `memset`. En los 11 modelos no se activó: los cuatro registros brutos no tienen ninguna línea `NY,1,ERROR` ni ninguna excepción (`Guru Meditation`, `LoadProhibited`, `rst:`); la condición exacta que lo dispara no se ha caracterizado aquí.

## 7. Reproducción

```powershell
# Casos de referencia (.tflite-venv, TensorFlow 2.15.1)
python -I scripts/vision/tensores_referencia_fisicos.py --destino results/fases/fase1/mcu-fase1-1chan/tensores --casos 8 --lote <lotes> `
    --modelos mcunet-in1 mcunet-in2 mcunet-in3 mcunet-in4 mcunet-vww0-oficial mcunet-vww1-oficial mcunet-vww2-oficial `
              micronets-vww3-oficial micronets-vww4-oficial proxyless-w03-r176 tinyengine-mcunetv2-large:1
python -I firmware/tflm-esp-nn-arena/herramientas/preparar_lotes.py --tensores results/fases/fase1/mcu-fase1-1chan/tensores --salida <lotes> --modelos <los 11>
# Firmware (véase firmware/tflm-esp-nn-arena/README.md)
firmware/tflm-esp-nn-arena/herramientas/compilar.ps1 -Variante espnn -Build <dir>/b-int -Lotes <lotes> -Invocaciones 11 `
    -Modelos firmware/tflm-esp-nn-arena/listas/fase1-1chan-interna.csv -ArenaBytes 254448 -MaxOps 256 -ParticionGrande
firmware/tflm-esp-nn-arena/herramientas/compilar.ps1 -Variante espnn -Build <dir>/b-psram -Lotes <lotes> -Invocaciones 11 `
    -Modelos firmware/tflm-esp-nn-arena/listas/fase1-1chan-psram.csv -ArenaBytes 3145728 -ArenaPsram -MaxOps 256 -ParticionGrande
python -I firmware/tflm-esp-nn-arena/herramientas/capturar_arranque.py --puerto COM12 --salida <config>__arranque<k>.txt --ciclos 1
# Resumen
python -I scripts/vision/resumir_fase1_1chan.py
```

## 8. Uso de la placa

COM12 reservado por 1chan (confirmado por 3chan). Respaldo previo: dos lecturas completas de 16 MB (17:51-17:54, −05:00) con SHA-256 `9d3556834e7ee1537a7ec70d050f7723da60d8f7c6edf7a3bc5dbbd53ef097f1`, el de la imagen del firmware de NEUROYAMS LAB (`neuroyams-lab-fw-idf 0.2.0`). Flasheo `interna` a las 18:04 y `psram` a las 18:08. Restauración con `espflash write-bin 0x0` a las 18:23. La relectura completa da el mismo SHA-256 y es idéntica byte a byte, y la placa vuelve a imprimir `neuroyams-lab-fw-idf 0.2.0 8b4072f5eced-dirty listo`. **COM12 se liberó a las 18:24:41 (−05:00), 23:24:41 UTC.** El respaldo no se publica; los registros de las operaciones están en `results/fases/fase1/mcu-fase1-1chan/registros/operaciones-flash/`.

Archivos: `results/fases/fase1/mcu-fase1-1chan/` (`predicciones.csv`, `arena-contraste.csv`, `equivalencia.csv`, `tiempos.csv`, `operadores.csv`, `resumen.csv`, `registros/`, `sdkconfig/`, `tensores/` y `procedencia.json`).
