---
date: 2026-11-29
---

# Primera inferencia visual validada en Windows

Se resolvió E0433 añadiendo nalgebra 0.32 como dependencia directa sin default features, con macros. El operador ejecutó cargo +stable run --release y obtuvo ocho PASS frente a TFLite BUILTIN_REF. El tiempo de 2.59 s corresponde a compilación. Se migró el trabajo a D:\investigacion\NEUROYAMS-LAB y se comprobó git fsck en ambos proyectos.

<!-- more -->

Se documentó la [conversión de Python a Rust](../../methodology/python-to-rust-inference.md), incluyendo el funcionamiento de la macro, la precomputación y sus límites. Se conserva el log de inferencia en results/laboratorio/neuroyams-lab/2026-11-29-vision-control/host-smoke-2026-11-29.txt. La concordancia numérica no equivale a accuracy: las muestras 5 y 6 predicen clase 3 en ambos motores. Las etiquetas se infieren del script y faltan confirmar en el manifest. Faltan recuperar hashes, configuración efectiva y Cargo.lock. El ESP32-S3 aún no ejecuta este modelo. Refs #12, #14, #16, #17, #18.
