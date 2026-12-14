---
date: 2026-12-09
---

# Selección rápida de un detector para contar personas

**Objetivo.** El usuario amplió el alcance para contar personas, y los clasificadores binarios de las Fases II y III no pueden contar. Se buscan detectores con pesos entrenados, licencia utilizable y ejecución en el ESP32-S3, comparables en C/C++ y en Rust. Es una Fase I de selección, no una implementación. Lo hizo el agente de apoyo (1chan) el 9 de diciembre de 2026, sin placa ni COM12. Detalle en [Detector para contar personas](../../model-analysis/detector-personas.md).

<!-- more -->

**Hecho.**

- Se revisaron 9 candidatos con su fuente fijada (commit o URL oficial): `results/fases/fase1/detector-personas/candidatos.csv`.
- **Descargas** de fuentes oficiales, fuera del repositorio:
    - Swift-YOLO persona 192 y Nano 192 en INT8 (Seeed SSCMA), en `upstream/sscma-person-swift-yolo/`. Los md5 coinciden con los del JSON del zoo.
    - El `.espdl` de `pedestrian_detect` de `espressif/esp-dl@28b6fa8`, en `upstream/esp-dl-pedestrian-detect/`.
- **Script nuevo:** `scripts/vision/leer_espdl.py`. Lee un `.espdl` (FlatBuffer «EDL2») con el esquema público, sin código generado. El de peatones tiene 114 nodos, 0,327 M de parámetros y 67,7 M de MAC de Conv, con entrada de 224×224 en NHWC.
- **Scripts existentes** (`analizar_tflite.py`, `despacho_esp_nn.py` y `arena_tflm_esp_nn.py` con `--tflite`) sobre Swift-YOLO, Swift-YOLO Nano y `tinyengine-detection`:
    - Swift-YOLO: 89,0 M de MAC, con el 99,7 % en rutas SIMD. Arena con scratch de 411 712 B.
    - `tinyengine-detection`: 18,3 M de MAC, 100 % SIMD. Arena de 337 024 B.
    - Las dos arenas superan los 254 448 B internos del firmware del PR #78, así que irían en PSRAM.

**Comandos** (en `.tflite-venv`):

```bash
python -I scripts/vision/analizar_tflite.py --salida results/fases/fase1/detector-personas/estructura nombre=ruta ...
python -I scripts/vision/despacho_esp_nn.py --salida results/fases/fase1/detector-personas/despacho --tflite nombre=ruta ...
python -I scripts/vision/arena_tflm_esp_nn.py --salida results/fases/fase1/detector-personas/arena --tflite nombre=ruta ...
python -I scripts/vision/leer_espdl.py upstream/esp-dl-pedestrian-detect/pedestrian_detect_pico_s8_v1.espdl --salida results/fases/fase1/detector-personas/espdl-pedestrian
```

**Recomendación** (pendiente de aprobación):

1. Swift-YOLO persona 192 como principal.
2. `tinyengine-detection` como detector ligero.
3. ESP-DL `pedestrian_detect` como referencia del fabricante en C++, que no es objetivo de Rust.

**Resultados negativos.**

- TinyissimoYOLO no tiene pesos entrenados en el repositorio.
- Los YOLO de 80 clases de ESP-DL tardan entre 1 y 2,3 s y sus pesos son AGPL-3.0.
- Los pesos de FOMO solo se obtienen con cuenta.
- No se encontró ningún detector de personas para MCU de 2024-2026 que publique pesos y licencia.

**Limitaciones.**

- Nada se midió en la placa.
- Las latencias son publicadas por terceros, con otros runtimes y arneses de medida.
- La licencia del dataset de Swift-YOLO (Roboflow `ssperson`) no se pudo verificar.

**Siguiente paso.** Si se aprueba: inventario, F1/F2 en la placa con la arena en PSRAM, y mAP50 y MAE del conteo en MOT17 y COCO en el host.
