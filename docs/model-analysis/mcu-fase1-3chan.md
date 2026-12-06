# Fase I en el ESP32-S3: arena, equivalencia y tiempos de los modelos de 3chan

Issue #6 (Wake Vision, ColabNAS, MobileNetV2 y EtinyNet) e Issue #18 (medición física). Usa el protocolo del PR #71 y el firmware generalizado de 1chan (PR #78, `6566d17`), con el mismo método que `docs/model-analysis/mcu-fase1-1chan.md`.

Es trabajo de la **Fase I**: no se modifica ningún modelo, runtime ni kernel. El único cambio en el firmware de medición está en §3.

## 1. Predicciones (escritas antes de medir)

Esta sección se escribió el 2026-12-06 a las 23:53 UTC. Las compilaciones de esta sesión empezaron después y todavía no se ha flasheado nada.

**Arena** (`results/fase1-3chan/predicciones-placa.csv` del PR #76, commit `83eb9e3` del 2026-12-06T18:02:05−05:00, y `results/fase1-3chan/sintetico/arena-tflm-persistente/` del commit `c17ea6e` del 2026-12-06T18:35:41−05:00). Las dos se registraron antes de esta sesión.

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

*Pendiente de completar tras la medición.*

Cambios en el firmware de medición, sin tocar TFLM ni ESP-NN:

- `CargarEntrada()` acepta entradas `kTfLiteUInt8`, que se copian byte a byte como las int8.
- `Comparar()` calcula `max_dif` con el signo del tipo de salida, uint8 o int8. La coincidencia sigue siendo byte a byte.

`scripts/vision/tensores_referencia_fisicos.py` genera casos uint8 (aleatorios en [0, 255] y extremos 0, 255 y zero_point) y admite `--tflite nombre=ruta` para los modelos sintéticos sin fixture. Sin argumentos y con los de 1chan reproduce exactamente sus `SHA256SUMS`.
