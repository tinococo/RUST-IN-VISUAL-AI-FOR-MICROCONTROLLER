# Un fotograma en cámara lenta: C++ frente a Rust v5 (2026-12-14)

Archivo: `fotograma-camara-lenta-cpp-vs-rust.mp4`, de 35 s, 1920×1080 y 30 fps, en H.264.

Muestra WV-Anas-Benalla procesando `person.bmp` (TFLM, Apache 2.0) en dos carriles, C++ (TFLM + ESP-NN) y Rust optimizado v5, en cámara lenta ×1000. Para cada paso enseña la operación, la forma de salida, sus ciclos y un mosaico de la activación.

| | C++ | Rust v5 |
|---|---|---|
| Suma de los pasos medidos | 20,16 ms | 19,17 ms |
| Convoluciones | 11,36 ms | 9,92 ms |
| Convoluciones por canal | 8,10 ms | 9,01 ms |
| Resto | 0,71 ms | 0,25 ms |
| Salida | persona 92,2 % | persona 92,2 % (idéntica) |

- **Tiempos:** ciclos por paso medidos en la placa (`results/fases/fase3/2026-12-14-v5-arranque1/por_paso.csv`, pasada de inspección).
- **Activaciones:** calculadas en el PC con TFLite `BUILTIN_REF`, que coincide con la placa bit a bit.
- La suma de pasos incluye el coste de la inspección. La latencia de referencia es la mediana sin inspección de la Fase III: 18,40 frente a 17,83 ms.

Se regenera con `scripts/vision/video_camara_lenta/`.
