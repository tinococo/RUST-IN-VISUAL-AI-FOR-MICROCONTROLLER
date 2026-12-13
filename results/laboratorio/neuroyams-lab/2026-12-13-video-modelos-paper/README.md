# Presencia de personas en video con los modelos del artículo

Los 620 cuadros del video del puente pasaron por ColabNAS-k2-c3, WV-Anas-Benalla y WV-Benx13 en la ESP32-S3. Cada modelo se ejecutó con los tres motores del firmware LAB B3-v2: TFLM con ESP-NN, Rust equivalente y Rust optimizado v2. Cada cuadro completo se preprocesó con el contrato del modelo. La redimensión es bilineal, como en `tf.image.resize`, a 50×50 o 48×48. Los modelos son clasificadores; no localizan ni cuentan personas. El conteo con estos modelos está en `../2026-12-13-conteo-modelos-paper`.

## Equivalencia

Hubo 5 580 inferencias: 620 cuadros, 3 modelos y 3 motores. Todas las salidas cuantizadas coincidieron byte a byte con TFLite `BUILTIN_REF` en el PC. Las salidas Rust también coincidieron con las de TFLM en la placa. La decisión persona o no persona fue idéntica entre motores en todos los cuadros.

| Modelo | Cuadros con persona | Iguales al host | Iguales a TFLM |
|---|---:|---:|---:|
| ColabNAS-k2-c3 | 595/620 | 1 860/1 860 | 1 860/1 860 |
| WV-Anas-Benalla | 607/620 | 1 860/1 860 | 1 860/1 860 |
| WV-Benx13 | 620/620 | 1 860/1 860 | 1 860/1 860 |

Hay personas visibles en los 620 cuadros, pero el video no tiene etiquetas verificadas. Por eso no se reporta una exactitud. Los 25 y 13 cuadros sin persona de ColabNAS y WV-Anas-Benalla son errores de los modelos sobre esta escena.

## Latencia de Invoke

La placa midió la latencia con CCOUNT a 240 MHz. La tabla da la mediana de los 620 cuadros. El cociente ρ es la latencia del motor dividida entre la de TFLM.

| Modelo | TFLM + ESP-NN | Rust equivalente | Rust optimizado v2 | ρ equivalente | ρ v2 |
|---|---:|---:|---:|---:|---:|
| ColabNAS-k2-c3 | 4,58 ms | 54,35 ms | 4,01 ms | 11,88 | 0,88 |
| WV-Anas-Benalla | 20,15 ms | 915,68 ms | 30,82 ms | 45,45 | 1,53 |
| WV-Benx13 | 31,70 ms | 353,48 ms | 18,65 ms | 11,15 | 0,59 |

La Tabla I del artículo se midió con el firmware de medición, no con el firmware LAB. Comparada con ella:

- Rust equivalente difiere menos de 0,5 %: 54,12, 914,61 y 352,59 ms en el artículo.
- TFLM queda entre 5 % y 16 % por encima: 3,94, 18,38 y 30,13 ms en el artículo.
- Rust v2 queda entre 4 % y 10 % por encima: 3,85, 29,53 y 16,95 ms en el artículo.

No se ha medido el origen de esa diferencia en el firmware LAB. Las conclusiones sobre ρ no cambian: v2 es más rápido que TFLM en ColabNAS y WV-Benx13, y más lento en WV-Anas-Benalla.

## Procedencia

- Firmware `neuroyams-lab-fw-idf` 0.2.0, commit `8c9bdd79bcd2` (imagen B3-v2 ya instalada; no se escribió la flash).
- SHA-256 del video y de los tres modelos: `resumen.json`.
- Cuadro por cuadro, con la salida cuantizada, la decisión, la probabilidad y el Invoke: `cuadros.csv`.

## Reproducción

Desde `lab/`, con la placa en B3-v2:

```powershell
..\..\.lab-venv\Scripts\python.exe herramientas\medir_video_modelos_paper.py --puerto COM12 `
  --video "<video del puente>.mp4" --salida ..\results\laboratorio\neuroyams-lab\2026-12-13-video-modelos-paper
```
