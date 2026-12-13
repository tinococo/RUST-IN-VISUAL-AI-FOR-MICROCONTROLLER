# Conteo de personas con el motor Rust en la ESP32-S3

Un mismo firmware detector incluye tres motores: TFLM con ESP-NN (C++), Rust equivalente y Rust optimizado. La pestaña «Conteo de personas» procesó los fotogramas 0, 310 y 610 del video del puente con cada motor y cada detector, en modo de envío reducido.

## Equivalencia

En los 12 pares Rust frente a TFLM, coincidieron estos cuatro elementos:

- el CRC32 de la entrada del modelo;
- los SHA-256 de todos los tensores de salida;
- el número de personas;
- las coordenadas y puntuaciones de todas las cajas.

Los 12 pares corresponden a 2 detectores, 3 cuadros y 2 variantes Rust. El motor Rust ejecuta la inferencia y el postprocesado, que incluye NMS y la conversión de cajas. El preprocesado en placa sigue siendo el de C, compartido por los tres motores.

| Detector | Personas en los cuadros 0, 310 y 610 | Pares idénticos a TFLM |
|---|---:|---:|
| Swift-YOLO 192 | 1, 1, 3 | 6/6 |
| tinyengine detection | 5, 3, 9 | 6/6 |

## Rendimiento

Valores medianos de los tres cuadros:

| Detector | Motor | Inferencia | Cociente Rust / TFLM | Arena |
|---|---|---:|---:|---:|
| Swift-YOLO 192 | TFLM + ESP-NN | 441,888 ms | 1,00 | 455 964 B |
| Swift-YOLO 192 | Rust equivalente | 13 799,249 ms | 31,23 | 301 120 B |
| Swift-YOLO 192 | Rust optimizado | 11 995,348 ms | 27,15 | 301 120 B |
| tinyengine detection | TFLM + ESP-NN | 154,844 ms | 1,00 | 380 504 B |
| tinyengine detection | Rust equivalente | 3 635,677 ms | 23,48 | 337 024 B |
| tinyengine detection | Rust optimizado | 2 452,127 ms | 15,84 | 337 024 B |

La arena de TFLM es la que reporta `arena_used_bytes()`. La de Rust es la que calculó el generador para los tensores intermedios. Las dos arenas residen en PSRAM. El postprocesado Rust tardó 0,82 ms en Swift-YOLO y 34,08 ms en tinyengine; los de C tardaron 0,87 ms y 34,45 ms.

«Rust equivalente» usa los kernels de referencia de `neuroyams-kernels`. «Rust optimizado» solo cambia las convoluciones 1×1 por un bucle en orden de memoria. Todavía no usa los kernels PIE de la fase II. Estos cocientes no son comparables con los de los motores optimizados v1 y v2 del artículo.

## Procedencia

- Placa ESP32-S3 en COM12, con número de serie USB `AC:27:6E:AA:E9:1C`.
- Modelos:
  - Swift-YOLO, SHA-256 `4bb86d233a2e5765e138972c2698cce46c27be0c076c94c81799ffb5f373b108`;
  - tinyengine, SHA-256 `ae2bf7c4d5a68def47db4c8181c051ad30d1d97ec7573555fd753faebe38ef53`.
- Grafos Rust generados con `scripts/fase2/generar_detectores.py` desde los mismos `.tflite`. En el host, `firmware/neuroyams-det-rust` reprodujo bit a bit, en las dos variantes, las salidas de TFLite 2.15.1 `BUILTIN_REF` en 4 entradas aleatorias por modelo (`generar_casos.py` y `tests/referencia.rs`).
- Biblioteca `libneuroyams_det_rust.a` compilada con `cargo +esp xtensa`, SHA-256 `4b7925d3e5ac974901cd3148c31280ca2d9280ed07ad759750ef2815da1b6610`.
- Firmware `D:\nyb\detrust4\tflm_esp_nn_arena.bin`, SHA-256 `ab51e4829d6325417a6054e6b1ebc85c600a501a1a03a80ac87917944214209d`. Se compiló con `compilar.ps1 -DetectorUsb -ArenaBytes 1048576 -ArenaPsram -SalidaMaxBytes 16384 -ParticionGrande -DetectorRustLib …`, ESP-IDF 5.5.4, esp-tflite-micro `131773e6` y esp-nn `9f16d67f`.
- Antes de la prueba, la flash completa coincidía con B3-v2. Después se restauró y se verificó con SHA-256 `E27B6BD24290B574B41281218479B3A5E9E13B5F1E80B63AB0EB0CA83532FB5C`. La evidencia está en `D:\investigacion\NEUROYAMS-LAB\tmp-det-medicion\gui-20261213-002614`.
- `comparacion-motores.csv` contiene una fila por motor, detector y cuadro. `resumen-motores.json` contiene las medianas y la lista de discrepancias, que está vacía.

## Reproducción

Desde la raíz de este worktree, con la placa conectada:

```powershell
.\scripts\vision\medir_conteo_placa.ps1 -Build D:\nyb\detrust4 `
  -Motores tflm-esp-nn,rust-equivalente,rust-optimizado -Envios reducido -SinContinuo -TimeoutGuiS 900 `
  -Resultados .\results\laboratorio\neuroyams-lab\2026-12-13-conteo-rust
& ..\.lab-venv\Scripts\python.exe .\scripts\vision\comparar_motores_conteo.py `
  .\results\laboratorio\neuroyams-lab\2026-12-13-conteo-rust
```

Todavía no se procesó con Rust la secuencia continua de 620 cuadros. Con el motor equivalente, la secuencia de Swift-YOLO tardaría unas 2,4 horas.
