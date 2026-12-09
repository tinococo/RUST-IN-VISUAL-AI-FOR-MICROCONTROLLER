---
date: 2026-11-29
---

# Primer benchmark de inferencia en ESP32-S3

El operador ejecutó el binario vision_bench del PR #33. Se resolvió antes un bloqueo de git pull causado por la modificación local de Cargo.toml: se guardaron cambios con git stash y se actualizó main. La compilación release con debuginfo terminó en 21.08 s; espflash confirmó la escritura de la aplicación. Se reportaron advertencias de nombre de crate y segmento LOAD RWX; no se resolvieron ni impidieron la ejecución. Revisar layout del linker antes de interpretar RWX como propiedad de seguridad del dispositivo.

<!-- more -->

Resultados: 800 inferencias medidas (100 por cada uno de ocho fixtures), 80 warm-up, 800 PASS. Latencia media 3071.1038 µs, mínimo 3071 µs, máximo 3090 µs; mediana 3071 µs y p95 3072 µs para cada fixture. Overhead promedio del temporizador vacío 0.72 µs, no restado. Tamaño de aplicación reportado por espflash: 115344 bytes de 16384000 disponibles en la partición (0.70%). No confundir con tamaño de pesos, ELF ni RAM pico. La capacidad recíproca ideal es aproximadamente 325.6 inferencias/s sin captura ni preprocesamiento, no un FPS medido. El intervalo incluye predict_quantized y dequantización, excluye construcción del buffer, comparación e impresión. CpuClock::max() solicitado; no se confirmó frecuencia efectiva. Los 40 MHz reportados son del cristal, no de CPU.

El modelo de control lineal de BloodMNIST tiene 18824 parámetros y 18816 MACs teóricos; MicroFlow genera Rust desde TFLite. No es un LLM ni una arquitectura TinyML publicada seleccionada definitivamente. 800 PASS son concordancia de ocho entradas repetidas, no 800 imágenes ni accuracy. No hay comparación de rendimiento con C++ ni mediciones de RAM pico/energía. Pendientes: hashes del firmware local, Cargo.lock, toolchain efectivo, evaluación ampliada PR #31, selección de arquitecturas, benchmark comparable e instrumentación. Evidencia: results/laboratorio/neuroyams-lab/2026-11-29-vision-control/esp32s3-vision-benchmark-2026-11-29.txt. Refs #17, #18.
