---
date: 2026-11-29
---

# Preparación del primer pipeline de visión

Se registró el anexo de siete datasets indicado por el usuario (D1–D7), y se preparó un control lineal INT8 de BloodMNIST para comprobar el flujo de entrenamiento, conversión, referencia numérica TFLite e inferencia con MicroFlow. Se añadió código host y una plantilla de integración para el firmware local del ESP32-S3, sin cámara.

<!-- more -->

La elección de BloodMNIST para el primer smoke test es provisional. Wake Vision y Visual Wake Words corresponden a la siguiente tarea de visión general; COCO/PASCAL VOC quedan para detección y segmentación. Se evitó confundir datasets derivados con evaluaciones independientes. No se realizaron entrenamiento, descarga, compilación ni medición en placa en esta actividad. Refs #5, #8, #11, #12, #14, #16, #17, #18.
