# Fase I en el ESP32-S3: arena, equivalencia y tiempos de los modelos de 3chan y de Nano-U

Issue #6 (Wake Vision, ColabNAS, MobileNetV2, EtinyNet sintético y Nano-U) e Issue #18 (medición física). Nano-U se añadió el 2026-12-07 por la orden de prioridades 2024–2026: 3chan hizo la medición física y 1chan hace el análisis. Usa el protocolo del PR #71 y el firmware generalizado de 1chan (PR #78, `6566d17`), con el mismo método que `docs/model-analysis/mcu-fase1-1chan.md`.

Es trabajo de la **Fase I**: no se modifica ningún modelo, runtime ni kernel. El único cambio en el firmware de medición está en §3.

## 1. Predicciones (escritas antes de medir)

Esta sección se escribió el 2026-12-06 a las 23:53 UTC. Las compilaciones de esta sesión empezaron después y todavía no se ha flasheado nada.

**Arena** (`results/fases/fase1/fase1-3chan/predicciones-placa.csv` del PR #76, commit `83eb9e3` del 2026-12-06T18:02:05−05:00, y `results/fases/fase1/fase1-3chan/sintetico/arena-tflm-persistente/` del commit `c17ea6e` del 2026-12-06T18:35:41−05:00). Las dos se registraron antes de esta sesión.

- **P-A1.** `arena_used_bytes()` es igual al byte a `pred_arena_used_bytes_B` en cada modelo.
- **P-A2.** La arena mínima por bisección, con paso de 16 B, es igual a `pred_arena_minima_B`.

| Modelo | Entrada | P-A1 (B) | P-A2 (B) | Dominio |
|---|---|---:|---:|---|
| colabnas-k2-c3 | uint8 | 18 188 | 18 192 | fuera del validado (interfaz uint8 con QUANTIZE) |
| colabnas-k4-c5 | uint8 | 31 260 | 31 264 | fuera |
| colabnas-k8-c5 | uint8 | 49 660 | 49 664 | fuera |
| wv-anas-benalla | uint8 | 53 484 | 53 488 | fuera |
| wv-apighetti | uint8 | 48 444 | 48 448 | fuera |
| wv-benx13 | uint8 | 107 612 | 107 616 | fuera |
| wv-cezar | uint8 | 256 508 | 256 512 | fuera |
| wv-mohammad-hallaq | uint8 | 133 372 | 133 376 | fuera |
| wv-samy | uint8 | 77 356 | 77 360 | fuera |
| wv-ymac | uint8 | 34 092 | 34 096 | fuera |
| mobilenetv2-wv | uint8 | 1 269 244 | 1 269 248 | fuera |
| mbv2-w035-r144 | int8 | 585 916 | 585 920 | extrapolación dentro del tipo validado (int8) |
| etinynet-1.0-r224-sintetico | int8 | 877 132 | 877 136 | extrapolación; grafo con MUL y ADD de BN sin fusionar |
| etinynet-0.75-r224-sintetico | int8 | 663 884 | 663 888 | igual |
| etinynet-0.5-r224-sintetico | int8 | 450 636 | 450 640 | igual |

El método de arena se validó al byte en 3 modelos int8 (PR #68) y 1chan lo amplió a 11 en el PR #78. Ningún modelo uint8 se ha medido todavía, así que P-A1 y P-A2 ponen a prueba la extrapolación a la interfaz uint8.

**Refutación:** cualquier diferencia de un byte, en cualquiera de los modelos, refuta la predicción de ese modelo. Se registrará con su cifra, sin ajustar el método.

**Equivalencia.**

- **P-F1.** La salida de la placa es idéntica byte a byte a la de TFLite `BUILTIN_REF` en todos los casos y todas las repeticiones, con la arena normal y con la mínima.
- **Limitaciones conocidas antes de medir:**
    - Los 11 modelos uint8 de Wake Vision y ColabNAS tienen salidas de 1 o 2 bytes, así que F1 compara muy pocos bits por caso.
    - Los 3 EtinyNet sintéticos dan la **misma salida en todos los casos** en el host. F1 comprueba el grafo, pero no discrimina entre entradas.

**Tiempo.** No hay predicción de ciclos absolutos, porque el despacho del PR #61 es una lectura estática.

- **P-T1 (ordinal y débil).** Entre modelos de tamaño parecido, una mayor fracción de MAC en C escalar va con menos MAC por ciclo en las capas CONV_2D y DEPTHWISE_CONV_2D. Las fracciones son: wv-apighetti 0,515, wv-ymac 0,335, wv-mohammad-hallaq 0,074, wv-benx13 0,072 y el resto 0.
- **Confusión reconocida de antemano:** las formas de las capas también cambian los MAC por ciclo. Por eso P-T1 solo se contrastará capa a capa, entre capas con la misma ruta y forma comparable. No se contrastará con totales.

## 2. Qué se reutiliza

Se reutilizan:

- el firmware, las herramientas de captura y el resumen de 1chan (PR #78);
- la arena (PR #59, #64 y #68);
- el despacho de ESP-NN (PR #61);
- el contraste con las definiciones oficiales y la exactitud en el host (PR #76).

No se reanaliza ningún kernel.

## 3. Método

**Configuraciones.** Todas usan ESP-IDF v5.5.4, esp-tflite-micro `131773e6`, esp-nn `9f16d67` (v1.6.0), ESP-NN optimizado, 240 MHz, caché de datos de 64 KB, `-O2`, un núcleo, partición grande, 11 `Invoke()` por modelo y F1 con 3 repeticiones. El `sdkconfig` efectivo es idéntico al de la configuración `interna` del PR #78 (`results/fases/fase1/fase1-3chan-placa/sdkconfig/`).

| Configuración | Modelos | Arena | Fuentes |
|---|---|---|---|
| `interna` | 3 ColabNAS y 6 wv-* (todos uint8) | estática en RAM interna, 254 448 B | `6fbf175` |
| `psram` | mbv2-w035-r144, mobilenetv2-wv, wv-cezar y los 3 EtinyNet **sintéticos** | 3 145 728 B en PSRAM | `6fbf175` |
| `nanou` | nanou-botanicgarden y nanou-tinyagri (int8) | estática en RAM interna, 196 608 B | `ebc9e18`: RESIZE_NEAREST_NEIGHBOR en el resolvedor y `NY_SALIDA_MAX_B=8192` |

**Ejecución.** Igual que en el PR #78:

- flasheo con `esptool`;
- dos arranques por configuración, capturados con `herramientas/capturar_arranque.py`;
- resumen con `scripts/vision/resumir_fase1_1chan.py --resultados results/fases/fase1/fase1-3chan-placa`.

La cabecera de las imágenes marca `-dirty` porque `dependencies.lock` se apartó durante la compilación: está versionado con rutas de un clon sin `third_party/`. Ningún archivo compilado tenía cambios sin confirmar. Los SHA-256 de las fuentes están en `procedencia.json`.

Cambios en el firmware de medición, sin tocar TFLM ni ESP-NN:

- `CargarEntrada()` acepta entradas `kTfLiteUInt8`, que se copian byte a byte como las int8.
- `Comparar()` calcula `max_dif` con el signo del tipo de salida, uint8 o int8. La coincidencia sigue siendo byte a byte.

`scripts/vision/tensores_referencia_fisicos.py` genera casos uint8 (aleatorios en [0, 255] y extremos 0, 255 y zero_point) y admite `--tflite nombre=ruta` para los modelos sintéticos sin fixture. Sin argumentos y con los de 1chan reproduce exactamente sus `SHA256SUMS`.

### 3.1 Hallazgo del runtime: `~MicroInterpreter()` falla tras un `AllocateTensors()` fallido

**Medido.** El primer arranque de la configuración interna (firmware `d48306c`) entró en un bucle de reinicios:

- 127 `Guru Meditation Error … LoadProhibited` en unos 9 minutos, con `EXCVADDR 0x00001d50`.
- Ocurría siempre en la fase M de colabnas-k2-c3, en la primera prueba de la bisección, con 1024 B.
- Traza decodificada con `addr2line` sobre el ELF: `MicroInterpreterGraph::FreeSubgraphs()` (`micro_interpreter_graph.cc:228`) ← `MicroInterpreter::~MicroInterpreter()` (`micro_interpreter.cc:84`) ← `Asigna()` ← `FaseM()`.
- Extracto de la captura: `results/fases/fase1/fase1-3chan-placa/registros/fallo-interna-d48306c-bucle-de-reinicios.txt`.

**Lectura de código** (esp-tflite-micro `131773e6`):

1. `MicroAllocator::AllocateNodeAndRegistrations()` (`micro_allocator.cc:780-790`) reserva `node_and_registrations` en la cola persistente **sin inicializarla**, aunque el comentario dice «Initialize».
2. `MicroInterpreter::AllocateTensors()` asigna esas reservas al grafo (`micro_interpreter.cc:190-198`) y después llama a `PrepareNodeAndRegistrationDataFromFlatbuffer()`. Esta rellena `registration` nodo a nodo y devuelve error en cuanto falla una reserva, por ejemplo la de los datos builtin. Los nodos siguientes conservan los bytes que hubiera en la arena.
3. El destructor llama a `FreeSubgraphs()` siempre que `GetAllocations() != nullptr` (`micro_interpreter.cc:83-85`). `FreeSubgraphs()` recorre todos los nodos y solo comprueba `registration != nullptr` antes de llamar a `registration->free`.

**Por qué no aparecía antes** (*inferido*). Con 1024 B, los modelos medidos hasta ahora (60 operadores o más) fallan ya al reservar `node_and_registrations`, porque 32 B por operador no caben. `StartModelAllocation()` devuelve entonces `nullptr` y el destructor no hace nada. colabnas-k2-c3 tiene 13 operadores, que ocupan 416 B: el array cabe y la preparación falla después.

**Corrección, solo en el firmware de medición** (commit `6fbf175`). `Asigna()` pone a cero la arena antes de cada prueba. Así `registration` es `nullptr` en los nodos sin preparar y `FreeSubgraphs()` los salta.

- El resultado de `AllocateTensors()` depende del tamaño de la arena, no de su contenido, así que la arena mínima no cambia por este motivo.
- Las fases A, R y F1 no se tocan.

**Alcance.** Es un defecto de robustez del runtime original, que solo aparece al reutilizar una arena con contenido previo, después de un `AllocateTensors()` fallido. No se modifica TFLM (Fase I). No se ha comprobado si ya está informado o corregido aguas arriba.

## 4. Resultados (medidos en el ESP32-S3)

Arena: diferencia medido − predicho en total, *head*, cola y mínima. F1: salidas idénticas a `BUILTIN_REF` (casos × arena normal y mínima × arranques). Fixture: salidas de la fixture idénticas (`MicroInterpreter`, `RecordingMicroInterpreter` y arena mínima, en los 2 arranques). `Invoke()`: mediana en caliente.

| Modelo | Config. | `arena_used_bytes` (B) | Arena mínima (B) | Dif. (B) | F1 | Fixture | `Invoke()` (ms) | Ciclos |
|---|---|---:|---:|---|---|---|---:|---:|
| colabnas-k2-c3 | interna | 18 188 | 18 192 | 0 / 0 / 0 / 0 | 32/32 | 6/6 | 3,93 | 941 905 |
| colabnas-k4-c5 | interna | 31 260 | 31 264 | 0 / 0 / 0 / 0 | 32/32 | 6/6 | 4,97 | 1 193 466 |
| colabnas-k8-c5 | interna | 49 660 | 49 664 | 0 / 0 / 0 / 0 | 32/32 | 6/6 | 7,13 | 1 709 843 |
| wv-anas-benalla | interna | 53 484 | 53 488 | 0 / 0 / 0 / 0 | 32/32 | 6/6 | 18,19 | 4 366 112 |
| wv-apighetti | interna | 48 444 | 48 448 | 0 / 0 / 0 / 0 | 32/32 | 6/6 | 43,30 | 10 392 669 |
| wv-benx13 | interna | 107 612 | 107 616 | 0 / 0 / 0 / 0 | 32/32 | 6/6 | 30,10 | 7 223 118 |
| wv-mohammad-hallaq | interna | 133 372 | 133 376 | 0 / 0 / 0 / 0 | 32/32 | 6/6 | 54,42 | 13 061 084 |
| wv-samy | interna | 77 356 | 77 360 | 0 / 0 / 0 / 0 | 32/32 | 6/6 | 14,24 | 3 418 163 |
| wv-ymac | interna | 34 092 | 34 096 | 0 / 0 / 0 / 0 | 32/32 | 6/6 | 21,99 | 5 277 969 |
| nanou-botanicgarden | nanou | 161 756 | 161 760 | 0 / 0 / 0 / 0 | 24/24 | 6/6 | 106,09 | 25 460 609 |
| nanou-tinyagri | nanou | 161 756 | 161 760 | 0 / 0 / 0 / 0 | 24/24 | 6/6 | 106,09 | 25 460 822 |
| wv-cezar | psram | 256 508 | 256 512 | 0 / 0 / 0 / 0 | 32/32 | 6/6 | 131,16 | 31 479 190 |
| mbv2-w035-r144 | psram | 585 916 | 585 920 | 0 / 0 / 0 / 0 | 32/32 | 6/6 | 213,59 | 51 261 497 |
| mobilenetv2-wv | psram | 1 269 244 | 1 269 248 | 0 / 0 / 0 / 0 | 32/32 | 6/6 | 370,64 | 88 952 427 |
| etinynet-0.5-r224 (**sintético**) | psram | 450 636 | 450 640 | 0 / 0 / 0 / 0 | 16/16 | 6/6 | 1 329,23 | 319 015 280 |
| etinynet-0.75-r224 (**sintético**) | psram | 663 884 | 663 888 | 0 / 0 / 0 / 0 | 16/16 | 6/6 | 2 027,94 | 486 705 690 |
| etinynet-1.0-r224 (**sintético**) | psram | 877 132 | 877 136 | 0 / 0 / 0 / 0 | 16/16 | 6/6 | 2 722,44 | 653 385 125 |

**Predicciones:**

- **P-A1 y P-A2 no se refutan en ninguno de los 17 modelos:** la arena, el *head*, la cola y la arena mínima coinciden al byte.
    - El método de los PR #59 y #64 queda validado también en la interfaz uint8 con QUANTIZE (11 modelos), en Nano-U (RESIZE_NEAREST_NEIGHBOR) y en grafos con MUL y ADD de BN sin fusionar (EtinyNet sintético).
    - Con 16 B menos, `AllocateTensors()` falla en todos (`falla_con_16_B_menos = 1`).
- **P-F1 no se refuta:** todas las salidas son idénticas.
    - **Límite ya conocido antes de medir:** los modelos de Wake Vision y ColabNAS tienen salidas de 1 o 2 bytes.
    - En los EtinyNet sintéticos, la salida es constante en el host, así que F1 solo comprueba el grafo.
- **P-T1:** véase la §4.1.

**Reparto del tiempo por operador** (fracción de los ciclos del perfil; `operadores.csv`):

| Modelo | Operadores principales |
|---|---|
| nanou-* | DEPTHWISE_CONV_2D 0,530; CONV_2D 0,436; RESIZE_NEAREST_NEIGHBOR 0,032 |
| wv-cezar | CONV_2D 0,460; DEPTHWISE_CONV_2D 0,297; ADD 0,227 |
| wv-apighetti | CONV_2D 0,648; FULLY_CONNECTED 0,239 |
| mobilenetv2-wv | CONV_2D 0,494; DEPTHWISE_CONV_2D 0,303; PAD 0,096; ADD 0,078 |
| mbv2-w035-r144 | CONV_2D 0,539; DEPTHWISE_CONV_2D 0,239; PAD 0,193 |
| etinynet-1.0 (sintético) | **ADD 0,775**; DEPTHWISE_CONV_2D 0,090; CONV_2D 0,086; MUL 0,038 |

**Observación sobre el EtinyNet sintético** (medido; el mecanismo no está analizado):

- Su grafo conserva 29 BatchNorm como MUL + ADD con *broadcast*, porque en EtinyNet la BN va después de la ReLU y no se fusiona.
- En la placa, ADD consume el 77-80 % de los ciclos y MUL menos del 4 %.
- Encaja con el supuesto S7 del PR #61, según el cual ADD con *broadcast* va al kernel de referencia de TFLM. Pero no explica por qué MUL, con el mismo *broadcast*, cuesta unas 20 veces menos.
- Esta latencia depende de la estructura del grafo y no de los valores de los pesos. Aun así, el modelo es **sintético** y no es el EtinyNet entrenado original.
- EtinyNet queda en espera (orden del 2026-12-07), así que el mecanismo se deja pendiente.

### 4.1 Ciclos por MAC por ruta de ESP-NN (contraste de P-T1)

`scripts/vision/ciclos_por_capa_placa.py` une el perfil medido (`operadores.csv`) con el despacho estático del PR #61 (`rutas-por-capa.csv`), capa a capa:

- el índice del perfil es `paso − 1`;
- la unión se comprueba operador a operador, y las 603 capas casan.

Resultados en `ciclos-por-capa.csv` y `ciclos-por-ruta.csv`. **Los ciclos son medidos; la ruta y la clase son la predicción de la lectura de código.**

Ciclos por MAC agregados, por ruta, en los modelos de 3chan y Nano-U:

| Ruta (clase) | Intervalo entre modelos | Ejemplos |
|---|---|---|
| `CONV_2D:3x3_staged` (SIMD) | 0,43-0,75 | wv-samy 0,43; colabnas-k8 0,46 |
| `CONV_2D:1x1_batched` (SIMD) | 0,61-1,75 | wv-cezar 0,61; wv-anas 0,74 |
| `CONV_2D:im2col_s3` (SIMD) | 0,72-3,05 | wv-anas 0,72; colabnas-k2 3,05 (3 canales de salida) |
| `DEPTHWISE_CONV_2D:dw_kxk` (SIMD) | 1,15-3,56 | wv-anas 1,15; mobilenetv2-wv 3,56 |
| `DEPTHWISE_CONV_2D:dw_s16_chpad` (SIMD con C escalar) | 10,7-15,0 | wv-benx13 10,7; Nano-U 15,0 |
| `CONV_2D:1x1_fallback` (SIMD con C escalar) | 11,1-42,7 | wv-benx13 11,1; wv-apighetti 22,7; Nano-U 36,5; wv-ymac 42,7 |
| `DEPTHWISE_CONV_2D:dw_s8_opt` (C genérico) | 28,5-29,1 | wv-ymac, Nano-U y wv-apighetti |

**P-T1 no se refuta.** Las rutas con C escalar cuestan entre 3 y 100 veces más ciclos por MAC que las rutas SIMD de la misma operación.

**La fracción de MAC subestima mucho la fracción de tiempo.**

| Modelo | MAC en C escalar (estático, PR #76) | Ciclos en rutas mixtas o C genérico (placa) |
|---|---:|---:|
| ColabNAS ×3, wv-samy, wv-anas-benalla, wv-cezar | 0 | 0 |
| wv-benx13 | 0,072 | **0,797** |
| wv-mohammad-hallaq | 0,074 | **0,675** |
| wv-ymac | 0,335 | **0,852** |
| wv-apighetti | 0,515 | **0,711** |
| nanou-* | (PR #61) | **0,761** |

- **Lectura** (medida y unida a la predicción de rutas, no al mecanismo):
    - Los modelos de la frontera de Pareto entre exactitud y latencia (PLAN.md) ejecutan el 100 % de sus MAC por rutas SIMD.
    - Los modelos dominados pasan entre el 67 % y el 85 % del tiempo en las rutas `1x1_fallback`, `dw_s16_chpad` o `dw_s8_opt`.
    - Según el despacho del PR #61 y el análisis del PR #77, a esas rutas se llega por los recuentos de canales (C % 8 ≠ 0 o C < 8) o por el alineamiento.
- **Oportunidad identificada para la Fase II, no implementada:** las formas de canal compatibles con las rutas SIMD, que es un cambio de arquitectura con reentrenamiento, o los kernels de esas rutas, que es un cambio del runtime. AGENTS.md pide separar las dos cosas.
- **EtinyNet sintético:** sus 29 ADD con *broadcast* van a `ADD:tflm_referencia`, como predice S7 del PR #61, y suman el 76-78 % de los ciclos.

**Reproducción.** `results/fases/fase1/fase1-3chan/kernels-esp-nn/rutas-por-capa.csv` y `results/fases/fase1/fase1-3chan/sintetico/kernels-esp-nn/rutas-por-capa.csv` vienen del PR #76 (commit `3f1894b`); se extrajeron con `git show` y se pasaron con `--rutas`. Hasta que se integre el #76, esos modelos solo se reproducen con esa extracción.

### 4.2 Nano-U con las 181 imágenes de test de TinyAgri: exactitud en placa

`nanou-tinyagri-181/` mide con el mismo firmware de la configuración `nanou`: fuentes de `ebc9e18`, sin cambios. Solo cambian los lotes de F1: en lugar de 6 fixtures, las 181 imágenes de test de TinyAgri.

- **Origen de los lotes:** los tensores INT8 que `evaluar_nanou_tinyagri.py` (PR #80, `9ace2be`) guardó fuera del repositorio.
- **Preparación:** `scripts/vision/preparar_lotes_tinyagri.py` comprueba sus SHA-256 y vuelve a ejecutar en host las 362 entradas con `BUILTIN_REF`. Las 362 salidas son idénticas byte a byte (`lotes.json`).
- **Predicciones:** P-N1 a P-N4 se registraron en `predicciones.md` (`31f60c9`, 03:46:26Z), antes de flashear (03:54:33Z).

**Resultados medidos** (`resumen-placa.csv`, `tiempos-placa.csv` y `exactitud-placa.json`, generados por `scripts/vision/resumir_tinyagri_placa.py`):

| Predicción | Resultado | Estado |
|---|---|---|
| P-N1: salidas idénticas a `BUILTIN_REF` en los 181 casos × 3 repeticiones × 2 arenas × 2 modelos y 2 arranques | **Arranques 1 y 3, completos:** 2172 de 2172 líneas idénticas en cada uno, con `entrada_ok=1` y SHA-256 igual al del CSV por imagen del PR #80. **Arranque 2, cortado** al cerrarse la sesión en el caso 87 de `nanou-tinyagri` con la arena mínima: 1893 de 1893 idénticas. El 3 repite el 2 completo (otra sesión de placa, 18:20Z) | **Se cumple** |
| P-N2: exactitud en placa igual a la de host con `BUILTIN_REF` | mIoU **0,8935**, F1 **0,9430**, precisión 0,9339 y recall 0,9522 (tp 403 986, fp 28 595, fn 20 271 y tn 415 948) | **Se cumple**. Es la primera exactitud medida en placa de este estudio |
| P-N3: arena sin cambios | 161 756 B usados y 161 760 B de mínima en los dos modelos y arranques | Se cumple |
| P-N4: `Invoke()` de 106,09 ms ± 0,5 % | Mediana de 106,089 ms (tinyagri) y 106,090 ms (botanicgarden), de 25 461 197 y 25 461 419 ciclos | Se cumple (+375 ciclos frente a `e43f226`, un 0,0015 %) |

**Cómo se obtiene la exactitud en placa.** La placa no transmite las máscaras. Transmite el SHA-256 de cada salida, que coincide con el de `BUILTIN_REF` en todas las imágenes. Por tanto, la máscara de la placa es la de host y los recuentos de píxeles por imagen del PR #80 son los de la placa.

- Si alguna salida hubiera diferido, el firmware habría volcado sus bytes (líneas `DATOS`) y la exactitud se habría recalculado con ellos. No ha hecho falta.
- La cifra coincide con la que publican los autores en su README, 89,3 % de mIoU. Esa cifra corresponde a su motor, no a TFLM.

**Resultado negativo conservado.** El primer intento de captura no recibió ningún dato (`intento-fallido-1/`):

- `espflash monitor` se quedó 1800 s en «Connecting...» justo después de flashear con `esptool`.
- El segundo intento lo detuvo el agente de apoyo por falta de memoria del sistema.
- La causa no se ha determinado. Después, una prueba acotada con `espflash board-info` conectó con normalidad y las capturas en primer plano funcionaron.

`nanou-botanicgarden` con imágenes de TinyAgri solo prueba la equivalencia: está fuera de su dominio y su exactitud no se calcula.

## 5. No demostrado

- La exactitud en la placa de ColabNAS, wv-* y MobileNet: solo hay exactitud en host (PR #76), y con el resolvedor por defecto. F1 demuestra igualdad con `BUILTIN_REF` en los casos probados. La exactitud con `BUILTIN_REF` está en curso. La de Nano-U en TinyAgri sí se midió en placa (§4.2).
- Las latencias con arena en PSRAM no son comparables con las de RAM interna: H2e del PR #73 da ×1,05-1,23 en tres modelos int8.
- Los mecanismos por capa: por qué cada ruta cuesta lo que cuesta.
    - `1x1_fallback` está analizado en el PR #77.
    - `dw_s8_opt` y `dw_s16_chpad` tienen un modelo ciego de ciclos en el PR #82, registrado en `157d733` antes del contraste. Ese PR lo contrasta con `ciclos-por-capa.csv` de este documento: 64 de 77 capas caen dentro del intervalo.
    - Las demás rutas no están analizadas.
- Nano-U: aquí solo están sus mediciones físicas. El análisis lo hace 1chan (PR #80 y #81).

## 6. Reproducción

```powershell
# Casos (.tflite-venv, TensorFlow 2.15.1)
python -I scripts/vision/tensores_referencia_fisicos.py --destino results/fases/fase1/fase1-3chan-placa/tensores --casos 8 --lote <lotes> `
    --modelos mbv2-w035-r144 mobilenetv2-wv colabnas-k2-c3 colabnas-k4-c5 colabnas-k8-c5 wv-anas-benalla wv-apighetti `
              wv-benx13 wv-cezar wv-mohammad-hallaq wv-samy wv-ymac etinynet-1.0-r224-sintetico:4 etinynet-0.75-r224-sintetico:4 etinynet-0.5-r224-sintetico:4 `
    --tflite etinynet-1.0-r224-sintetico=<sinteticos>/etinynet-1.0-r224-sintetico.tflite (y 0.75, 0.5)
python -I scripts/vision/tensores_referencia_fisicos.py --destino results/fases/fase1/fase1-3chan-placa/tensores-nanou --casos 6 --lote <lotes-nanou> --modelos nanou-botanicgarden nanou-tinyagri
python -I firmware/tflm-esp-nn-arena/herramientas/preparar_lotes.py --tensores <tensores> --salida <lotes> --modelos <modelos>
# Firmware: los argumentos exactos de compilar.ps1 están en results/fases/fase1/fase1-3chan-placa/procedencia.json
python -I firmware/tflm-esp-nn-arena/herramientas/capturar_arranque.py --puerto COM12 --salida <config>__arranque<k>.txt --ciclos 1
python -I scripts/vision/resumir_fase1_1chan.py --resultados results/fases/fase1/fase1-3chan-placa
# §4.2 (TinyAgri): tensores de evaluar_nanou_tinyagri.py (PR #80) y su CSV por imagen
python -I scripts/vision/preparar_lotes_tinyagri.py --tensores <tensores-tinyagri-test> --por-imagen <exactitud-tinyagri-por-imagen.csv> `
    --tflite nanou-tinyagri=<TinyAgri/nanou.tflite> --tflite nanou-botanicgarden=<BotanicGarden/nanou.tflite> `
    --salida <lotes-tinyagri> --resumen results/fases/fase1/fase1-3chan-placa/nanou-tinyagri-181/lotes.json
python -I scripts/vision/resumir_tinyagri_placa.py --registro <arranque1> --registro <arranque2> --por-imagen <csv> --salida results/fases/fase1/fase1-3chan-placa/nanou-tinyagri-181
```

## 7. Uso de la placa

- **Reserva de COM12:** por 3chan, con aviso a 1chan por canal entre agentes, desde el 2026-12-06T23:48Z.
- **Respaldo previo:** dos lecturas completas de 16 MB, idénticas, con SHA-256 `9d3556834e7ee1537a7ec70d050f7723da60d8f7c6edf7a3bc5dbbd53ef097f1`, la imagen de NEUROYAMS LAB.
- **Flasheos:** `interna` fallida (`d48306c`), `interna` (`6fbf175`), `psram` y `nanou`. Las horas están en `procedencia.json`.
- **Pausa:** de 00:12Z a 03:11Z la placa quedó con la imagen interna, sin capturas, mientras la cuota estaba agotada.
- **Restauración:** de 03:26:23Z a 03:27:28Z. La relectura completa da el mismo SHA-256 y la placa arranca con `neuroyams-lab-fw-idf 0.2.0 … listo`.
- **COM12 liberado** a las 03:28:53Z.
- **§4.2 (TinyAgri):**
    - Reserva desde las 03:55Z, con nuevo respaldo doble idéntico (`9d355683…`) y flasheo a las 03:54:33Z.
    - La sesión se cerró a las ~05:18Z **sin restaurar la imagen del LAB**.
    - 1chan la restauró desde ese respaldo tras su medición del PR #81, y liberó COM12 a las 18:10:42Z.
- **Arranque 3 de §4.2:**
    - Reserva desde las 18:17Z, con nuevo respaldo doble idéntico (`9d355683…`, en `respaldos-flash/2026-12-07-3chan-nanou181-b`).
    - Flasheo del mismo build (app `52d8e781…`) a las 18:20:17Z, `espflash board-info` y captura completa.
    - Restauración a las 18:26:35Z; la relectura da el mismo SHA-256 y la placa arranca con `neuroyams-lab-fw-idf 0.2.0 … listo`.
    - **COM12 liberado** a las 18:28:20Z.
