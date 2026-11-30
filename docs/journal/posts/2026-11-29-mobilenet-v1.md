---
date: 2026-11-29
---

# Análisis inicial de MobileNet V1

El operador descargó el candidato de presencia de personas y ejecutó TensorFlow Lite Analyzer. Se derivaron 210706 parámetros y 7157888 MACs nominales de convolución a partir de los 31 operadores; se estimaron 36864 B de activación individual máxima y 55296 B para el par entrada/salida máximo. Véase [análisis de MobileNet V1](../../model-analysis/mobilenet-v1.md).

<!-- more -->

Faltan verificar hash local, cuantización, licencia y procedencia de pesos, compatibilidad y memoria real. No se seleccionó definitivamente el modelo ni se ejecutó en Rust o ESP32. Refs #6, #8, #14.
