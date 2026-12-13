# Referencia host de conteo de personas en MOT17

Evaluación con los modelos fijados por SHA en `resumen.json`, TFLite 2.15.1 y resolver `BUILTIN_REF`. Usa MOT17 train, variante FRCNN, siete secuencias etiquetadas y 5 316 cuadros. El conjunto es la referencia de conteo en el PC; sus tiempos no representan el ESP32-S3 ni Rust.

## Umbrales de las fuentes

| Modelo | Postproceso y umbral de despliegue | AP50 | MAE de conteo | Media GT/cuadro | Media detectada/cuadro |
|---|---|---:|---:|---:|---:|
| Swift-YOLO 192 | puntuación > 0,25; NMS 0,45 (SSCMA-Micro) | 0,0351 | 18,774 | 21,12 | 2,35 |
| tinyengine detection | MergeNMS; puntuación > 0,3 (MCUNet `eval_det.py`) | 0,1218 | 16,142 | 21,12 | 5,01 |

Con los umbrales de evaluación publicados, Swift-YOLO usa puntuación 0,001/NMS 0,55 y obtiene AP50 0,0503; tinyengine usa MergeNMS 0,01/0,45/top-400/100 y obtiene 0,1909. El script no calcula MAE de conteo para esos umbrales de evaluación.

Los resultados de despliegue muestran subconteo marcado en ambos modelos. En `resumen.json`, `conteo-por-fotograma.csv` y `pruebas-conteo.csv` se conservan las métricas por modelo, secuencia y densidad. No se modificaron los umbrales de despliegue para mejorar la cifra global.

## Barrido separado de umbrales

`pruebas_conteo.py` examina 1 de cada 10 cuadros. Selecciona el umbral que minimiza MAE en MOT17-02/04/05 (249 cuadros de calibración) y lo evalúa en MOT17-09/10/11/13 (284 cuadros de prueba):

| Modelo | Umbral elegido en calibración | MAE calibración | MAE prueba | GT medio prueba | Predicción media prueba |
|---|---:|---:|---:|---:|---:|
| Swift-YOLO 192 | 0,02 | 17,474 | 10,725 | 13,89 | 21,81 |
| tinyengine detection | 0,05 | 6,956 | 11,092 | 13,89 | 24,88 |

Este barrido es un análisis exploratorio con partición por secuencia. No sustituye los umbrales de origen en la tabla de despliegue ni implica que el umbral calibrado deba cambiarse.

## Tiempos y procedencia

La mediana de `Invoke` en PC fue 205,348 ms para Swift-YOLO y 66,441 ms para tinyengine. Se ejecutó `BUILTIN_REF` con un hilo y varios procesos en paralelo; los tiempos son solo una referencia host. Los manifiestos de preprocesado e inferencia externos se conservaron en `datasets/mot17/cache`, fuera del repositorio; el video de evaluación no se copia aquí.

Scripts: `scripts/vision/conteo_personas_host.py`, `scripts/vision/postproceso_detectores.py` y `scripts/vision/pruebas_conteo.py`. La documentación de selección, límites y vínculo con la validación física está en [`docs/model-analysis/detector-personas.md`](../../../../../docs/model-analysis/detector-personas.md).

Reproducción desde la raíz del repositorio:

```powershell
& ..\.tflite-venv\Scripts\python.exe -I scripts/vision/conteo_personas_host.py evaluar `
  --cache ..\datasets\mot17\cache `
  --salida results/fases/fase1/detector-personas/conteo-host-2026-12-12
& ..\.tflite-venv\Scripts\python.exe -I scripts/vision/pruebas_conteo.py `
  ..\datasets\mot17\cache `
  results/fases/fase1/detector-personas/conteo-host-2026-12-12
```
