---
date: 2026-12-05
---

# Universo de arquitecturas visuales de los 20 papers

**Objetivo.** El equipo pausó el intérprete INT8 y pidió revisar los 20 papers seleccionados para delimitar el universo de arquitecturas visuales antes de seguir con la ingeniería inversa (Issues #4, #5 y #6). Detalle en [Universo de arquitecturas de los 20 papers](../../model-analysis/universo-arquitecturas.md).

<!-- more -->

## Qué se hizo

- Se leyeron los textos completos de 17 papers: 14 en PDF, el #2 y el #3 en XML de Europe PMC (CC BY) y el #4 en el autoarchivo de JYX.
- El #1 sigue inaccesible: MDPI responde HTTP 403. Del #13 y el #19 solo hay resumen, y ninguno de los dos menciona redes neuronales.
- Cada arquitectura se registró con su tabla o sección de origen y su rol: propuesta, base ejecutada o referencia citada.
- Se cruzaron con los 39 modelos del inventario y con `estado-modelos.csv`.

## Resultados

- **Arquitecturas visuales:** 13 papers proponen o ejecutan arquitecturas visuales; el #3 y el #4 son revisiones; el #5, el #9, el #13 y el #19 no tienen redes neuronales.
- **Clasificación de los 39 modelos:**
    - 15 directos.
    - 3 de la misma familia.
    - 7 redundantes: reentrenamientos con Wake Vision y una reexportación.
    - 15 auxiliares: ColabNAS, la comunidad de Wake Vision, el detector de TinyEngine, TinyissimoYOLO V8, V5 y V1-small, y STYOLO.
    - 1 bloqueado.
- **El control MobileNet V1 es el `person_detect.tflite` de TFLM.** Tiene el mismo SHA-256 y el `git hash-object` (8159d01e…) que `mobilenet-v1.md` tenía pendiente. Es la base ejecutada de MicroFlow, MicroNets, TFLM y Nano-U.
- **El paper de TinyissimoYOLO (#14) no evalúa V5 ni V8**, sino las configuraciones TY originales, que no tienen pesos publicados. El trabajo sobre V8 sigue siendo útil como metodología, pero no replica el paper.
- **Arquitecturas que faltan con material público:** EtinyNet, con pesos MXNet en `aztc/EtinyNet` (sin licencia); LeNet-5 de Ariel-ML, como MLIR; y el profesor BU-Net de Nano-U, solo como código.
- **Bloqueadas:** la familia YOLO de MCUBench, porque `deeplite-torch-zoo` ya no existe en GitHub ni en PyPI, y los modelos de MCU-MixQ, cuyo repositorio es anónimo.

## Evidencia

- `results/modelos/universo-arquitecturas/arquitecturas-por-paper.csv` (47 filas).
- `results/modelos/universo-arquitecturas/clasificacion-modelos-locales.csv` (42 artefactos).
- `scripts/literature/universo_arquitecturas.py`, que regenera los CSV y la tabla.

## Limitaciones

- La extracción se hizo con `pdftotext`. Las tablas desalineadas solo se citan cuando el texto confirma las cifras.
- Que `mobilenetv2-wv` sea la variante 0,25× se infiere por parámetros y MAC; el zoo no lo declara.

## Próximo paso

Ingeniería inversa de las arquitecturas directas con artefacto entrenado: MCUNet, MicroNet-VWW, MobileNetV2 y ProxylessNAS escaladas, y Nano-U. No se repiten las variantes de TinyissimoYOLO ya estudiadas.
