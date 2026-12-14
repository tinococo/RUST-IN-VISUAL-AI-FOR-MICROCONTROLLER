---
date: 2026-12-06
---

# Fase I en el ESP32-S3: arena, F1 y F2 base de 11 modelos de 1chan

**Objetivo.** Medir en la placa COM12 los 11 modelos de las familias de 1chan que faltaban (mcunet-in1 a in4, mcunet-vww0/1/2-oficial, micronets-vww3/4-oficial, proxyless-w03-r176 y tinyengine-mcunetv2-large): arena frente a los PR #59 y #64, equivalencia byte a byte con TFLite (F1) y tiempos con perfil por operador (F2 base), según el protocolo del PR #71. Lo ejecutó el agente de apoyo (investigador de 1chan) el 6 de diciembre de 2026, con la placa reservada por 1chan y confirmada por 3chan (Issue #18). Detalle en [Fase I en ESP32-S3 de 11 modelos](../../model-analysis/mcu-fase1-1chan.md).

<!-- more -->

**Resultado.** Las 44 predicciones de arena (total, *head*, cola y mínima) se cumplen al byte. F1 es idéntico en todos los casos, con la arena normal y la mínima, en dos arranques (32/32 por modelo int8; 4/4 en tinyengine-mcunetv2-large, que solo tiene un caso). `Invoke()` va de 40,43 ms (mcunet-vww0-oficial, RAM interna) a 1 227,84 ms (tinyengine-mcunetv2-large, arena en PSRAM). Los tiempos con la arena en PSRAM no son comparables con los de RAM interna.

**Archivos.** `firmware/tflm-esp-nn-arena/` (lista de modelos como parámetro de build `NY_MODELOS`, `NY_ARENA_PSRAM` con el diseño del PR #73, `NY_MAX_OPS`, partición grande, `listas/`, `herramientas/capturar_arranque.py`, README); `scripts/vision/tensores_referencia_fisicos.py` (`--modelos`, `--casos`, `--destino`); `herramientas/preparar_lotes.py` (`--modelos`); `scripts/vision/resumir_fase1_1chan.py`; `results/fases/fase1/mcu-fase1-1chan/`; `docs/model-analysis/mcu-fase1-1chan.md`; `mkdocs.yml`.

**Pasos.**

1. Respaldo de la flash: dos lecturas de 16 MB con `espflash read-flash` (17:51-17:54, −05:00), ambas con SHA-256 `9d355683…`, el de la imagen del firmware de NEUROYAMS LAB.
2. Generalización del generador de casos. Sin argumentos reproduce el `SHA256SUMS` del PR #71. Se generaron 8 casos por modelo int8 y 1 para el modelo float32 (4,68 MB en total).
3. Generalización del firmware. Con la lista por defecto, los datos embebidos son idénticos byte a byte a los del build F1 del PR #68.
4. Predicciones fijadas en un commit propio antes de flashear.
5. Dos configuraciones (arena interna de 254 448 B y arena en PSRAM de 3 145 728 B), dos arranques cada una.
6. Restauración (18:23) y relectura idéntica. COM12 se liberó a las 18:24:41 (−05:00), 23:24:41 UTC.

**Errores y soluciones.**

- El clon `upstream/esp-tflite-micro` no tiene `third_party/`. Se usó el clon del mismo commit (131773e6) con el que se compilaron los PR #68 y #71, y se borró el `dependencies.lock` generado con la ruta errónea.
- La arena interna de 256 000 B desbordó `dram0_0_seg` por 1536 B. Se usaron 254 448 B, con 1648 B de margen sobre la mayor arena prevista.
- Para integrarse con el PR #73, la opción de PSRAM se rehízo con sus mismos nombres y su formato de CABECERA, a petición del coordinador.

**Limitaciones.** tinyengine-mcunetv2-large tiene un solo caso de F1. No hay imágenes naturales. No se compara PSRAM con RAM interna en un mismo modelo. No se ha verificado qué función de ESP-NN ejecutan MUL, MEAN, QUANTIZE, FULLY_CONNECTED y TRANSPOSE.

**Próximos pasos.** Revisión mutua por 3chan. 3chan puede reutilizar el firmware generalizado con sus listas de modelos. Pendiente medir un mismo modelo con la arena en RAM interna y en PSRAM para separar el efecto de la PSRAM.
