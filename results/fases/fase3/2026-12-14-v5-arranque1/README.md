# Rust optimizado v5: Rust es más rápido que C++ en los tres modelos del artículo

Medido el 2026-12-14 en COM12 (`ac:27:6e:aa:e9:1c`).

- **Firmware:** B3 compilado desde el commit `e8a84f0` de la rama `optimizacion/recuantizacion-v3`. La identidad dice `e8a84f08cd86-dirty` porque al compilar había cambios sin confirmar en `lab/` (la pestaña del LAB); el firmware no los usa y su código es el del commit.
- **Arnés:** `scripts/fase2/arnes_fase3.py`, con los motores `tflm-esp-nn` y `rust-optimizado`. Arranque 1 en esta carpeta; arranque 2, tras reiniciar la placa con el watchdog, en `2026-12-14-v5-arranque2`.

## Equivalencia

- **Arnés:** en los tres modelos y los dos arranques, los dos motores dieron 32/32 salidas sintéticas y 500/500 de Wake Vision **idénticas bit a bit** a BUILTIN_REF. El top-1 no cambia.
- **Autoprueba en la placa** con los kernels finales: 12 000 casos aleatorios (v1 y v2: `conv_accx`, que incluye el 1×1 nuevo, y `dw_anillo`) y 0 fallos.
  - Huellas V1: `7520727d 52d50354 814d9b82 02727bd1`.
  - Huellas V2: `ca309321 8dabf951 1ab4e135 9f1805f2`.
  - Son las mismas que en el host y en las sesiones de la v3 y la v4.
  - Las rutas que ejercita: activaciones plenas, con ReLU y arbitrarias; entradas desalineadas; 1 a 128 canales; núcleos 1×1, 3×3 y 5×5; pasos 1 y 2.
- **Perfil por etapas** (`perfil_dw_etapas.csv`): antes de medir, la salida del kernel coincide con la referencia en las tres capas (`igual_referencia=1`).

## Latencia (`ciclos_motor`, mediana de las 500 imágenes)

| Modelo | C++ (TFLM + ESP-NN) | Rust v2 | Rust v4 | **Rust v5** | v5 / C++ |
|---|---:|---:|---:|---:|---:|
| colabnas-k2-c3 | 0,950 M | 0,923 M | 0,883 M | **0,894 M** | **0,94** |
| wv-anas-benalla | 4,416 M | 7,09 M | 6,55 M | **4,278 M** | **0,97** |
| wv-benx13 | 7,238 M | 4,07 M | 3,76 M | **2,928 M** | **0,40** |

En el arranque 2 las medianas difieren menos de 0,01 % (por ejemplo, wv-anas-benalla da 4,416655 M en C++ y 4,278047 M en Rust).

En wv-anas-benalla, según `por_paso.csv` (que incluye el coste del perfilador):

| | C++ | Rust v4 | Rust v5 |
|---|---:|---:|---:|
| CONV_2D | 2,726 M | 3,20 M | **2,380 M** |
| DEPTHWISE_CONV_2D | 1,943 M | 3,58 M | **2,162 M** |

## Cómo se llegó (wv-anas-benalla, ciclos en el arnés)

| Paso | Rust | Cambio |
|---|---:|---|
| v4 | 6,55 M | punto de partida |
| DEPTHWISE v5 + 1×1 por canal de salida, sin tubería | 5,33 M | |
| 1×1 en tubería | 4,99 M | la MAC de una posición se intercala con la recuantización de la anterior |
| 1×1 alineada | 4,84 M | `vmulas.accx.ld.ip` con cin múltiplo de 16 |
| MAC de la DEPTHWISE desenrollada y copia de columnas con PIE | 4,62 M | |
| 1×1 por parejas (cin = 24) | 4,32 M | |
| Umbral de parejas (≥ 32 posiciones) | **4,28 M** | |

Las medidas intermedias están fuera del repositorio, en `D:\nyb\arnes-v5*` y `D:\nyb\arnes-intermedios`.

## Qué cambió en la v5

### DEPTHWISE (`dw_anillo.rs`)

- **Copia de filas.** El relleno se escribe una sola vez; cada fila copia solo los canales reales de las columnas interiores.
  - La copia va en `asm!`: bloques PIE de 128 bits o `loopgtz`. Antes era el `memcpy` de la ROM.
  - Con 16 < C < 32 se copian columnas enteras de 32 bytes: los bytes de relleno de canal tienen peso 0 y la recuantización no los lee.
- **Recuantización desde los volcados de QACC.**
  - Un solo `asm!` con los 16 canales desenrollados extrae cada carril de 20 bits y lo recuantiza: dos píxeles intercalados, `clamps 7`.
  - Lo genera `scripts/fase2/generar_fusion_dw.py`, que antes comprueba la extracción en Python con 20 000 volcados.
- **MAC 5×5 y 3×3 desenrollada.** Lo genera `scripts/fase2/generar_mac_dw.py`, que simula el orden de las tomas.
  - Los pesos alternan q1/q2 y la entrada q0/q3.
  - La dirección de cada fila se calcula una fila antes.

### CONV 1×1 (`conv1x1.rs`, generado por `scripts/fase2/generar_conv1x1.py`)

- **Por canal de salida, como el 1×1 ACCX de ESP-NN.** Pesos en q0..q5 y parámetros en registros; después se recorren las posiciones.
- **En tubería.** La MAC de una posición se intercala con la recuantización de la anterior.
- **Tres formas de leer la entrada:**
  - con cin múltiplo de 16 y la entrada alineada, un `ee.vmulas.s8.accx.ld.ip` por vector;
  - con cin = 16m + 8, parejas de posiciones (2m + 1 vectores alineados; la B con los pesos desplazados 8 bytes);
  - en otro caso, ventanas no alineadas.

## Perfil por etapas de la DEPTHWISE (ciclos por salida, kernel aislado)

| Capa | Total v4 | **Total v5** | Copia de filas | MAC + volcado | Desempaquetado + recuantización |
|---|---:|---:|---:|---:|---:|
| p2, 25×25×24, paso 1 | 55,0 | **29,6** | 1,4 | 8,1 | 20,1 |
| p6, 25×25×24, paso 2 | 80,4 | **33,2** | 4,9 | 8,5 | 20,1 |
| p8, 13×13×48, paso 1 | 44,7 | **27,4** | 1,5 | 6,3 | 19,8 |

## Lo que queda

- Las DEPTHWISE de Rust siguen un 11 % por encima de las de C++ (2,16 M frente a 1,94 M en `por_paso.csv`).
- Algunas 1×1 pequeñas o con cin = 48 también siguen por encima.
- La ventaja de Rust en wv-anas-benalla viene de la primera CONV 5×5, de las 1×1 de 24 canales y de SOFTMAX.

## Placa

- Antes de flashear, la flash completa era B3-v2 (SHA-256 `e27b6bd2…32fb5c`).
- Al terminar se restauró B3-v2, la relectura completa dio el mismo SHA-256 y la placa responde con B3-v2.
- Los registros, las autopruebas y las sesiones del arnés (2 × 34 MB) están en `respaldos-flash/2026-12-14-v5/`.

## En NEUROYAMS LAB

La pestaña **«Evolución de Rust»** incluye ya la v5 y su perfil por etapas. Captura: `captura-lab-evolucion-rust.png`.
