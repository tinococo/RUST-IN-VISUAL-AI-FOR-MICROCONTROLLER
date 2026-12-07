# Nano-U: el motor Rust de los autores frente a TFLM + ESP-NN (Fase I)

**Fecha:** 7 de diciembre de 2026. **Autor:** Claude Code (1chan). **Issue:** #6. **Prioridad:** A (orden del usuario del 2026-12-07). **Etapa:** Fase I, ingeniería inversa.

**Solo Fase I.** No se optimiza ni se modifica el motor, el firmware ni el modelo de los autores. Todo se compila y se ejecuta tal cual, fuera del repositorio. Las oportunidades que aparecen se **identifican**, no se implementan. No se presupone la superioridad de Rust: aquí se mide, en host y en emulador, y se registra una predicción para medir en la placa.

**Pregunta.** ¿De dónde salen los 581 ms que declaran los autores con su motor Rust, frente a los 106,09 ms de TFLM + ESP-NN en nuestra placa? Y, aparte: ¿cuánto cuesta por salida el `MAX_POOL_2D` de ESP-NN?

## Tipos de evidencia

| Etiqueta | Qué significa aquí |
|---|---|
| **código** | Lectura del código fuente en el commit indicado, con archivo:línea |
| **host** | El motor sin modificar, compilado para x86_64 y ejecutado sobre las 181 entradas de TinyAgri |
| **estático** | Desensamblado del ELF para ESP32-S3 (instrucciones contadas, no ejecutadas) |
| **emulador** | QEMU de Espressif con el contador de depuración ICOUNT de Xtensa: instrucciones ejecutadas, **no ciclos** |
| **placa** | Medición en el ESP32-S3. Aquí solo se **reutilizan** las de TFLM + ESP-NN (3chan, PR #79). Del motor de los autores no hay ninguna |
| **predicción** | Registrada en el commit `43164ae`, antes de medir en la placa |

## Qué se reutiliza y qué es nuevo

Se reutiliza, sin repetirlo:

- PR #80 (`fase1-nanou.md`, sin integrar): la arquitectura de Nano-U, la exactitud en TinyAgri con `BUILTIN_REF`, el origen del doble redondeo, la diferencia entre `BUILTIN_REF` y el resolvedor por defecto, las 181 entradas INT8 de TinyAgri y sus salidas de referencia.
- PR #79 (3chan, `e43f226` y `56868ce`, sin integrar): la latencia de TFLM + ESP-NN (106,09 ms, 25,46 M ciclos) y los ciclos por capa y por ruta de ESP-NN.
- PR #61 (despacho de ESP-NN por capa) y PR #77 (`1x1_fallback`): las rutas de ESP-NN que se nombran en la §5.

Es nuevo en este documento:

- La identidad, la licencia y la historia de la cifra de 581 ms (§1).
- La ingeniería inversa del motor de los autores (§2) y su equivalencia numérica en host (§3).
- La compilación para ESP32-S3, el desensamblado y el recuento de instrucciones por paso en emulador (§4 y §5).
- La predicción refutable (§6) y el coste por salida del `MAX_POOL_2D` de ESP-NN (§7).

## 1. El motor de los autores y la cifra de 581 ms

**Repositorio y commit (código).** Es `federico-pizz/microflow-rs`, un fork de MicroFlow (Matteo Carnelos). `firmware/Cargo.toml:62` de Nano-U `db997ca` lo pide en la rama `buffer-reuse` con la característica `buffer-reuse`. `firmware/Cargo.lock:987-1001` fija el commit `a46830818fff04dbf2f13a566fda254301aeccb2` (25 de junio de 2026), tanto para `microflow` como para `microflow-macros`. Se clonó en `<LAB>/upstream/microflow-rs-nanou` con ese commit y no se ha tocado.

**Licencia (código).** `MIT OR Apache-2.0`: `Cargo.toml` del fork, más `LICENSE-MIT` y `LICENSE-APACHE`. Nano-U también es `MIT OR Apache-2.0` (`LICENSE`).

**Historia de la cifra (código, historial de Git de Nano-U).**

- Los 581 ms aparecen por primera vez en `b9a25d8` (28 de junio de 2026), el commit que adopta la rama `buffer-reuse`. Eso concuerda con el commit fijado.
- El README de `db997ca` los da en «Hardware Efficiency (ESP32-S3-CAM)» (`README.md:62`). Distingue la cifra del artículo (arXiv:2605.10210, 845 ms) de la del repositorio (581 ms) y atribuye el cambio al *buffer reuse* del motor (`README.md:108` y `:116`).
- `firmware/README.md:52` muestra una línea `FRAME:7 infer=581ms` del binario `online` (cámara en vivo).

**Condiciones declaradas y no declaradas.**

| Aspecto | Valor | Fuente |
|---|---|---|
| Placa | ESP32-S3-CAM de Goouuu, módulo N16R8 (PSRAM octal de 8 MB) | `firmware/README.md:45`; `.cargo/config.toml` (`ESP_HAL_CONFIG_PSRAM_MODE = "octal"`) |
| Reloj | `CpuClock::max()` = 240 MHz en ESP32-S3 | `src/bin/analysis.rs:25`; `esp-hal-1.0.0/src/clock/mod.rs:150-160` |
| Perfil | `release`: `opt-level = 3`, `lto = "fat"`, `codegen-units = 1`, `panic = "abort"` | `firmware/Cargo.toml:78-85` |
| Toolchain | canal `esp` | `firmware/rust-toolchain.toml` (no fija versión) |
| Pesos | Constantes del código generado: inmediatos en las instrucciones o `.rodata`, ambos en flash | §2.4 (estático) |
| Activaciones | Dos búferes en la pila de la SRAM interna; la entrada en `.bss` | `analysis.rs:20`; §2.4 |
| Qué mide | `Instant` alrededor de `predict_quantized`: copia de la entrada, los 35 pasos y descuantización a f32. Excluye el preprocesado | `analysis.rs:69-74` y `online.rs:93-95` |
| Flash | **No declarado.** Con `espflash flash` sin opciones (el *runner* de `.cargo/config.toml`), la cabecera queda en DIO a 40 MHz (estático, `espflash save-image`) | §6 |
| Binario, iteración y estadístico de los 581 ms | **No declarados** | — |

El firmware de TFLM del PR #79 usa en cambio flash QIO a 80 MHz, I-cache de 32 KB y D-cache de 64 KB (`sdkconfig.h` del build `b-nanou`). La comparación 581 frente a 106 ms no controla, por tanto, ni el binario ni la flash.

## 2. Ingeniería inversa del motor

### 2.1 Del .tflite al código

- **Macro de procedimiento (código).** `#[model("…tflite")]` (`microflow-macros/src/lib.rs:49`) lee el flatbuffer en compilación y genera `predict`, `predict_quantized` y `predict_inner` (`lib.rs:113-496`). No hay intérprete ni tabla de operadores en la placa.
- **Ping-pong (código).** Con `buffer-reuse`, si el grafo es una cadena lineal de CONV_2D, DEPTHWISE_CONV_2D, MAX_POOL_2D y RESIZE_NEAREST_NEIGHBOR (`lib.rs:358-443`), `build_pingpong_body` (`lib.rs:506-635`) crea:
    - un `enum Buf` con una variante por forma de tensor;
    - una función `#[inline(never)] step_k` por operador (`lib.rs:574`);
    - dos búferes `buf_a` y `buf_b` que se alternan (`lib.rs:626`).
- **Nano-U es elegible.** Sus 35 operadores son de esos cuatro tipos y no tiene LOGISTIC final. La expansión generada (`target/microflow-expansion.rs`, que la macro escribe en `lib.rs:493`) es idéntica en host y en el ESP32-S3 salvo el nombre del `struct`.
- **Constantes (código).** Los pesos son `const` del código generado. Multiplicadores, desplazamientos, sesgos y sumas de pesos se calculan en compilación (`microflow-macros/src/ops/conv_2d.rs:96-140`).

### 2.2 Operadores

- **CONV_2D y DEPTHWISE_CONV_2D (código: `src/ops/conv_2d.rs:90-190` y `src/ops/depthwise_conv_2d.rs:88-179`).**
    - Por cada píxel de salida extraen una vista K×K×C con máscara de padding (`Tensor4D::view`, `src/tensor.rs:180-228`). Fuera de la imagen ponen ceros.
    - Acumulan en i32 `Σ v·w`, restan los términos de los puntos cero y suman el sesgo entero.
    - Recuantizan con `multiply_by_quantized_multiplier` y saturan.
    - Aplican la activación fusionada: RELU en las 28 primeras convoluciones y ninguna en la última (expansión).
    - La depthwise solo admite `depth_multiplier = 1`.
- **MAX_POOL_2D (`src/ops/max_pool_2d.rs:72-118`).** Toma el máximo en i32 sobre la vista con máscara y recuantiza en f32: `requantize(c0·x + c1)`, con `c0 = s_in/s_out` y `c1 = zp_out − s_in·zp_in/s_out`.
- **RESIZE_NEAREST_NEIGHBOR (`src/ops/resize_nearest_neighbor.rs:62-111`).** Calcula el índice como TFLite y aplica `roundf(c0·p + c1)` por elemento. Nano-U usa `half_pixel_centers = true` y `align_corners = false` (expansión).
- **Activación final.** No hay operador. La última CONV_2D 1x1 no tiene activación, y `predict_quantized` devuelve la salida descuantizada a f32 (`lib.rs:482-485`). El umbral lo aplica el código de la aplicación.

### 2.3 Semántica de cuantización (código + host)

| Punto | Motor de los autores | TFLM (`c30ea54c`) | ¿Igual? |
|---|---|---|---|
| Multiplicador por canal | `s_in·s_w/s_out` en f64 y `quantize_multiplier` con frexp y redondeo a la mitad alejándose de cero (`microflow-macros/src/quantize.rs:26-52`) | Igual, en double (`kernel_util.cc:413-418`, `quantization_util.cc:54-80`) | Sí |
| Recuantización | `SaturatingRoundingDoublingHighMul` + `RoundingDivideByPOT`: doble redondeo (`src/quantize.rs:68-100`) | La rama por defecto (sin `TFLITE_SINGLE_ROUNDING`) de `common.cc:80-87` | Sí, bit a bit |
| Sesgo | Recalculado: `round((b − zp_b)·s_b/(s_in·s_w))` en f64 | El int32 del modelo | En Nano-U, 0 sesgos distintos en 29 capas (`constantes-microflow-nanou.csv`) |
| Padding SAME | Ceros con máscara y corrección algebraica de los puntos cero | Salta los puntos fuera de la imagen | Equivalente si no hay desbordamiento de i32 |
| MAX_POOL y RESIZE | Recuantización en f32 | Copia del valor (exige escalas iguales) | En Nano-U, `c0 = 1` y `c1 = 0` en los 6 operadores: identidad |

**Resultado en host.** El motor sin modificar, compilado para x86_64, da en las 181 imágenes de TinyAgri **181 de 181 salidas idénticas a `BUILTIN_REF`**: 0 valores distintos de 868 800 (`equivalencia-microflow-tinyagri.json`). Frente al resolvedor por defecto de TFLite difieren las 181 salidas: 363 411 valores, hasta 24 cuantos y 1682 píxeles de máscara. El motor de los autores sigue, pues, la misma aritmética que la placa (PR #80, §4). Hay una diferencia con el MicroFlow original, que el proyecto descartó porque no soporta Nano-U (validación en Rust): este fork sí lo ejecuta, y de forma bit-exacta.

### 2.4 Memoria, SIMD y código emitido (estático, ELF `analysis` para `xtensa-esp32s3-none-elf`)

- **Pesos.**
    - En los pasos con un tipo único, LLVM pliega los pesos como inmediatos (`movi` + `mull`) dentro de `step_k`. Ejemplo: `desensamblados/step_2-conv1x1-3a4.txt`.
    - Cuando dos pasos comparten tipo (por ejemplo, las DW de 60x80x4 de los pasos 3 y 33), el cálculo por canal queda en un cierre fuera de línea que lee los pesos de `.rodata`. Ambos casos están en flash.
- **Activaciones.** `buf_a` y `buf_b` viven en la pila, en la SRAM interna. `sizeof(Buf)` = 38 412 B: la variante mayor (60x80x8) más la etiqueta.
- **Copias de búferes a cero.** Cada paso empieza con `*dst = zero_buf_k` (`lib.rs:580`):
    - el paso 1 lo emite como `memset`;
    - los otros 34, como `memcpy` de **38 412 B desde `.rodata` en flash** (fuentes `0x3C00_xxxx`, 9 bloques distintos, 356 KB de `.rodata`);
    - en total, **1 306 008 B leídos de flash por inferencia**, a través de la caché, aunque el paso sobrescribe la salida.
- **Coma flotante dentro del bucle.** En los 8 cierres compartidos hay un `call` a `__divsf3`.
    - En el cierre DW 60x80x4 (`desensamblados/cierre-dw-60x80x4-divsf3.txt`) está dentro del bucle de canal, sin rama previa. Calcula `quantize(6., escala, zp)`: es `relu6_max` (`src/ops/depthwise_conv_2d.rs:123`) y se evalúa por cada elemento de salida aunque la activación sea RELU y no se use.
    - `__divsf3` de la ROM son 30 instrucciones con FPU (`esp32s3_rev0_rom.elf`, `0x40056124`).
    - En los otros 7 cierres no se ha trazado la posición de la llamada. Si es la misma, son 147 200 llamadas por inferencia (≈ 4,7 M instrucciones). Esto es una **inferencia**, no una medición.
- **SIMD.** 0 instrucciones `ee.*` (PIE) en `step_k`, cierres y `view`. El motor es Rust escalar: MAC con `sext` + `mull` de 32 bits, y la recuantización emula el producto de 64 bits con `mull`/`mulsh` y comprobaciones de acarreo.
- **Pila (emulador).** El ELF imprime `STACK_PEAK:151196` (con imágenes) o `150156` (sin imágenes), de `STACK_TOTAL:317520`. El README declara un pico de RAM de 281 KB. No se ha reconciliado: el README no define cómo se obtiene esa cifra.

## 3. Ejecución en host

Se ejecuta sin modificar nada. `scripts/vision/equivalencia_microflow_nanou.py` genera fuera del repositorio un crate consumidor que aplica `#[microflow::model]` como `analysis.rs:17` y llama a `predict_quantized`. La salida f32 se reconvierte a INT8 de forma exacta. Resultado en la §2.3.

## 4. Compilación para ESP32-S3

- **Toolchain y copia.** Se usó la toolchain `esp` ya instalada (rustc 1.97.0-nightly). No se instaló nada. La copia de `firmware/` se obtuvo con `git archive db997ca` y se compiló con `cargo build --release --locked --bin analysis` (Cargo.lock sin cambios).
- **Archivo generado.** El `build.rs` de los autores exige `nanou_quant_params.json`, que no está versionado. Se generó con `scripts/vision/quant_params_nanou_autores.py`, que reproduce el diccionario de `nanou.quantize.extract_quant_params` (`src/nanou/quantize.py:70-118`).
- **Resultado: compila tal cual.** Dos ELF:
    - sin imágenes, `ab9c34a2…`;
    - con las 181 imágenes de TinyAgri empaquetadas por el `build.rs` de los autores, `e77fa8a0…`: es el objeto de la predicción.
- **Avisos.** El único aviso es el del enlazador sobre un segmento RWX.

**QEMU.** La imagen fusionada (`espflash save-image --merge`) arranca en `qemu-system-xtensa` (esp_develop_9.2.2) y entra en la primera inferencia. Sin intervención acaba en `_DoubleExceptionVector`: `EPC1` apunta a la primera instrucción `wfr` (FPU) de un cierre. Con `CPENABLE = 1` puesto desde gdb en `main` (estado del emulador, no del binario) termina:

- `Inference done in 95 ms` en tiempo virtual (1 ns por instrucción con `-icount shift=0`);
- 95,33 M instrucciones según ICOUNT.

## 5. Instrucciones por paso frente a ciclos de ESP-NN (emulador + placa reutilizada)

`scripts/vision/perfil_icount_qemu_nanou.sh` lee el registro de depuración ICOUNT de Xtensa en la entrada de cada `step_k`. CCOUNT y el SYSTIMER no sirven: gdb los lee congelados.

**Validación cruzada.** Para `step_2` el emulador da 961 281 instrucciones, es decir, 200,3 por píxel. El desensamblado da 201 por píxel.

**Dependencia del dato.** La imagen 0 y la entrada a cero difieren en un 0,03 % en total y en un 0,53 % como máximo por paso.

Totales (imagen 0, `instrucciones-por-paso-imagen-0.json`):

| Familia | Instrucciones (emulador) | Fracción | Ciclos TFLM + ESP-NN (placa, PR #79) |
|---|---|---|---|
| DEPTHWISE_CONV_2D (14) | 71,6 M | 75,1 % | 13,47 M |
| CONV_2D (15) | 20,6 M | 21,6 % | 11,09 M |
| RESIZE_NEAREST_NEIGHBOR (3) | 2,70 M | 2,8 % | 0,81 M |
| MAX_POOL_2D (3) | 0,43 M | 0,45 % | 0,054 M |
| **Total `predict_quantized`** | **95,33 M** | | **25,43 M** (suma por operador) |

Lectura por capa (`instrucciones-por-paso-imagen-0.csv`, columna `instr_motor_por_ciclo_esp_nn`):

- **Pasos 2, 7 y 35** (CONV 1x1 con C_in de 3 o 4, ruta `1x1_fallback` de ESP-NN, 35-43 ciclos/MAC): el motor ejecuta **0,39-0,54 instrucciones por cada ciclo de ESP-NN**, 14,6-19,5 instrucciones/MAC. Son pasos con tipo único: pesos plegados y todo en línea. Con un CPI < 1,8, el motor sería más rápido que ESP-NN en ellas (no medido en placa).
- **Pasos 4 y 34** (CONV 1x1 4→4, cierre compartido): 43,7 instrucciones/MAC, 1,25 veces los ciclos de ESP-NN.
- **DEPTHWISE con cierres compartidos:**
    - 15x20x16: 99,7 instrucciones/MAC, unas 40 veces los ciclos de `dw_kxk`;
    - 30x40x8: 68,4 instrucciones/MAC, unas 11,6 veces los de `dw_s16_3x3`.
- **Paso 1** (DW 60x80x3 en línea): 41,8 instrucciones/MAC frente a 28,5 ciclos/MAC de `dw_s8_opt`.

**Atribución de los 581 frente a 106 ms (hipótesis; ninguna medida en placa):**

- **H1 (volumen de instrucciones).** El motor ejecuta 95,3 M instrucciones. TFLM + ESP-NN gasta 25,4 M ciclos. Las depthwise explican el 75 % de las instrucciones. Causas visibles en el código emitido:
    - la vista K×K×C se construye por píxel con copias y máscaras (en `step_13` hay 18 sitios de llamada a `memcpy` y 9 a `memset` de 16 B, estático);
    - la recuantización emula el producto de 64 bits;
    - el `__divsf3` por elemento de la §2.4.
- **H2 (memoria).** Hay 1,306 MB de copias de búferes a cero desde flash por inferencia. Con la flash a DIO y 40 MHz (≈ 8-10 MB/s a través de la caché) serían unos 100-160 ms. Con QIO a 80 MHz, unos 35-55 ms.
- **H3 (condiciones).** La flash, la caché y el binario no son los de F2. Afectan sobre todo a H2.

## 6. Predicción refutable (commit `43164ae`, antes de medir)

El archivo es `results/fase1-nanou-motor-autores/prediccion-placa.json`. El objeto es el ELF `e77fa8a0…` (binario `analysis` de los autores con las 181 imágenes), en nuestro N16R8 a 240 MHz. Se toma la mediana de las iteraciones 2 a 50 de «Inference done in X ms». Configuraciones:

- **A:** `espflash flash` sin opciones;
- **B:** `--flash-mode qio --flash-freq 80mhz`, como la flash de F2 en el PR #79.

| Id | Predicción | Se refuta si |
|---|---|---|
| P1 | X_A ∈ [523, 639] ms | fuera del intervalo |
| P2 | X_A − X_B ∈ [60, 140] ms (H2) | fuera; Δ < 20 ms refutaría H2 |
| P3 | (máx − mín)/mediana ≤ 2 % en cada configuración | > 2 % |
| P4 | STACK_PEAK = 151 196 B ± 1 KB | alguna iteración fuera |
| P5 | X_B ≥ 380 ms: ≥ 3,5 veces TFLM + ESP-NN aun con la misma flash | X_B < 380 ms |
| P6 (derivada) | CPI efectivo en B = X_B·240e6/95,33e6 ∈ [0,95; 1,55] | fuera |

La atribución por paso de la §5 **no** se puede verificar con este protocolo: el binario solo cronometra la inferencia completa. Verificarla exigiría tiempos por paso en la placa, por ejemplo CCOUNT leído por USB-JTAG en la entrada de cada `step_k`. El protocolo para 3chan está en el JSON: reserva de COM12, respaldo y restauración de la flash, dos arranques por configuración, y corte antes del bucle de potencia.

## 7. `MAX_POOL_2D` de ESP-NN: coste por salida (estático + placa reutilizada)

**Objeto analizado.** Es el objeto enlazado en el firmware medido (`tmp-mcu/fase1-3chan/b-nanou`, app `b6aaea62…`, la del PR #79):

- código: `esp_nn_max_pool_s8_esp32s3.c` y `.S` de ESP-NN `9f16d67`;
- objetos extraídos de su `libesp-nn.a`;
- desensamblado del ELF en `desensamblados/esp-nn-max-pool-s8-esp32s3.txt`.

**Funcionamiento (código).**

- La parte en C recorta las ventanas. En una banda de filas sin recorte vertical, `_rows` llama a la hoja `_run` una vez por fila (`esp_nn_max_pool_s8_esp32s3.c:138-205`).
- Las tres capas de Nano-U son VALID, sin padding: una banda por capa.
- La hoja usa PIE (`ee.vldbc.32`, `ee.vld.l/h.64`, `ee.vmax.s8`, `ee.vmin.s8`) con bucles `loopnez` sin coste de salto.

| Paso | Forma | Ruta de la hoja | Instr./píxel (estático) | Instr. de la hoja + llamadas | Ciclos (placa, mediana) | Ciclos/píxel | Ciclos/elemento |
|---|---|---|---|---|---|---|---|
| 5 | 60x80x4 → 30x40x4, 2x2 | `.Lk2c4` | 18 | ≈ 22 740 | 30 654 | 25,5 | 6,39 |
| 10 | 30x40x8 → 15x20x8, 2x2 | genérica `.Lc8` | 35 | ≈ 11 055 | 18 854 | 62,8 | 7,86 |
| 15 | 15x20x16 → 5x10x16, 3x2 | genérica de 128 bits | 40 | ≈ 2 185 | 4 577 | 91,5 | 5,72 |

**Contraste con el 0,21 % medido.**

- La suma medida es de 54 085 ciclos: el **0,212 % de los 25,46 M** de `Invoke()`, como en el perfil `56868ce`.
- La hoja explica unas 36 000 instrucciones (≈ 66 %). El resto (≈ 18 000 ciclos en 3 llamadas) son paradas de carga-uso y de lazo y el coste fijo de cada operador: `Eval` de TFLM, envoltorio en C y despacho. El operador más barato medido en la placa, un QUANTIZE, cuesta 446 ciclos.
- El reparto entre paradas y coste fijo no se puede separar con 3 puntos y rutas distintas. Se deja abierto.
- **Conclusión:** en TFLM + ESP-NN, MAX_POOL es irrelevante por construcción: 2,5-7,9 ciclos por elemento con SIMD.
- **Comparación con el motor de los autores:** MAX_POOL ejecuta 425 881 instrucciones (0,45 %), de 41 a 151 por elemento, incluida la copia de 38 KB de cada paso.

## 8. Limitaciones y qué NO está demostrado

- **Ninguna latencia del motor de los autores se ha medido en la placa.** Los 581 ms siguen siendo una cifra declarada, en condiciones no controladas. Lo nuevo es la predicción registrada.
- Las instrucciones de QEMU no son ciclos. El emulador no modela la caché, la flash, las paradas de la tubería ni la latencia de la FPU. Las fracciones por familia suponen un CPI uniforme.
- La intervención de `CPENABLE` en QEMU es necesaria para que la inferencia termine. No se ha investigado por qué esp-hal no la activa en el emulador; en la placa, según los autores, funciona.
- No se ha comprobado que la cabecera DIO a 40 MHz sea la que usaron los autores: el *runner* no fija opciones y no se conoce su versión de espflash.
- La posición del `__divsf3` solo se ha trazado en un cierre (§2.4).
- La equivalencia bit a bit es en host (x86_64). En la placa se espera lo mismo porque el camino es entero y las partes en f32 son identidades, pero `analysis` no imprime la salida. `single_inference` permitiría comprobarlo.
- El pico de RAM de 281 KB del README no se ha reconciliado con los 151 KB de pila medidos en el emulador.

## 9. Siguiente paso

1. 1chan pide a 3chan la reserva de COM12 para ejecutar el protocolo del JSON (configuraciones A y B) y contrastar P1-P6.
2. Si P2 se confirma, la comparación controlada de la Fase II debe fijar la flash (QIO a 80 MHz) en ambos motores. Las copias de búferes a cero son entonces un coste del motor de los autores, no de Rust.
3. Opcional: tiempos por paso en la placa con CCOUNT por USB-JTAG, para refutar o confirmar la atribución de la §5.

## Archivos

- **Scripts:** `scripts/vision/quant_params_nanou_autores.py`, `equivalencia_microflow_nanou.py`, `semantica_microflow_nanou.py`, `perfil_icount_qemu_nanou.sh` y `atribuir_motor_autores_nanou.py`.
- **Resultados:** `results/fase1-nanou-motor-autores/`. Contiene la predicción, la equivalencia, las constantes, las instrucciones por paso (entrada a cero e imagen 0), el MAX_POOL, los desensamblados recortados y `procedencia.json`.
