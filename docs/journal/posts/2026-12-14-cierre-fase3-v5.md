---
date: 2026-12-14
---

# Cierre de la Fase III: Rust por delante de C++ en los tres modelos

**Objetivo.** Lograr que el motor Rust optimizado también supere a TFLM + ESP-NN en WV-Anas-Benalla, sin perder la equivalencia bit a bit, y cerrar la Fase III en NEUROYAMS LAB.

<!-- more -->

**Ejecución.** Se hicieron tres iteraciones más del optimizado (v3 a v5) sobre la recuantización y las convoluciones por canal y 1×1 (PR #107). Cada versión pasó la autoprueba PIE en la placa (12 000 casos, 0 fallos) y el arnés de la Fase III. El build B3-v5 quedó como nueva imagen de referencia del LAB (`82436cf0…8939`) tras repetir la validación del LAB (PR #111). La expo de detección (PR #109) muestra la velocidad real medida en el chip (PR #112).

**Resultado [M-placa, dos arranques].**

| Modelo | TFLM + ESP-NN | Rust v5 | v5 / TFLM |
|---|---|---|---|
| colabnas-k2-c3 | 3,96 ms | 3,72 ms | 0,941 |
| wv-anas-benalla | 18,40 ms | 17,83 ms | 0,969 |
| wv-benx13 | 30,16 ms | 12,20 ms | 0,405 |

Las salidas fueron idénticas en las 532 entradas por modelo y en los dos arranques. Con la v2, WV-Anas-Benalla era un 61 % más lento.

**Validación del LAB con B3-v5:** 3 modelos × 3 motores con SHA y semántica correctos, F4 576/576 idénticas y reconexión 3/3.

**Artículo.** Se actualizó con la v5 y con las observaciones de la revisión del entregable 2 + 3. Las figuras se regeneran con `results/graficas-matlab/graficas_neuroyams_en.m`. El alcance del artículo termina en la clasificación con Wake Vision; la detección y el conteo de personas no forman parte de él.

**Límites.** No se midió la energía, por falta de instrumentación. La exactitud del conjunto de prueba completo es la de la Fase I. La dispersión de WV-Benx13 (4,15 %) depende de la entrada.

**Evidencia.**

- `results/fases/fase3/2026-12-14-v5/`
- `results/laboratorio/neuroyams-lab/2026-12-14-validacion-lab-b3v5/`
- `results/laboratorio/neuroyams-lab/2026-12-14-video-camara-lenta/`
- `docs/fase2/estado-fase2-fase3.md` §7.5-§10
