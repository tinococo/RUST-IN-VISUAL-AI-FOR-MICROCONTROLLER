# Comparación final de motores

Resultado final de la investigación: **TFLM + ESP-NN (C/C++)** frente al **motor AOT en Rust optimizado v5**, con los mismos tres modelos INT8, los mismos pesos y las mismas entradas, en el ESP32-S3 a 240 MHz (firmware B3-v5, 2026-12-14). Todas las cifras están medidas en la placa.

## Latencia

Mediana de `ciclos_motor` (la invocación `Invoke()` medida por el dispositivo, sin la primera invocación fría), arranque 1. El arranque 2 reproduce las medianas con menos de un 0,01 % de diferencia.

| Modelo | TFLM + ESP-NN | Rust v5 | Rust v5 / TFLM | Diferencia |
|---|---:|---:|---:|---:|
| ColabNAS-k2-c3 | 949 553 ciclos (3,96 ms) | 893 717 ciclos (3,72 ms) | 0,941 | **−5,9 %** |
| WV-Anas-Benalla | 4 416 062 ciclos (18,40 ms) | 4 278 105 ciclos (17,83 ms) | 0,969 | **−3,1 %** |
| WV-Benx13 | 7 237 841 ciclos (30,16 ms) | 2 928 173 ciclos (12,20 ms) | 0,405 | **−59,5 %** |

La traducción directa a Rust, sin instrucciones vectoriales PIE («Rust equivalente»), era entre 12 y 50 veces más lenta que TFLM. La ventaja de la v5 viene de reescribir los kernels de convolución y de recuantización con PIE.

## Memoria

| Modelo | Arena TFLM | Arena Rust v5 | Diferencia | Pila TFLM | Pila Rust v5 |
|---|---:|---:|---:|---:|---:|
| ColabNAS-k2-c3 | 18 188 B | 15 008 B | −17,5 % | 2 544 B | 760 B |
| WV-Anas-Benalla | 53 484 B | 34 672 B | −35,2 % | 3 072 B | 2 848 B |
| WV-Benx13 | 107 612 B | 29 536 B | −72,6 % | 2 832 B | 2 664 B |

Rust necesita menos arena porque el plan de memoria se calcula en compilación (AOT) y no hay intérprete. A cambio ocupa más flash: unos 150-180 KB más por motor, y la v5 añade 13,6 KB a la v2.

## Equivalencia y exactitud

Las salidas de los dos motores son **idénticas bit a bit** a la referencia `BUILTIN_REF` de TFLite en 32 entradas sintéticas y 500 imágenes de Wake Vision por modelo y arranque. Por eso la exactitud top-1 es la misma en ambos motores:

| Modelo | Top-1 (500 imágenes) | IC de Wilson 95 % |
|---|---:|---|
| ColabNAS-k2-c3 | 71,80 % | 67,70–75,57 % |
| WV-Anas-Benalla | 83,40 % | 79,89–86,40 % |
| WV-Benx13 | 82,00 % | 78,39–85,12 % |

## Límites

- Es un resultado por modelo y por ruta de kernel, no una superioridad general de Rust.
- No se midió energía: no hay instrumentación.
- La dispersión de WV-Benx13 (4,15 %) depende de la entrada; su causa no se comprobó.

## Fuentes

- [Estado de las Fases II y III](../fase2/estado-fase2-fase3.md), §7.5 y §8.
- [Informe consolidado de los dos arranques](https://github.com/tinococo/RUST-IN-VISUAL-AI-FOR-MICROCONTROLLER/blob/main/results/fases/fase3/2026-12-14-v5/informe.md) y [memoria medida](https://github.com/tinococo/RUST-IN-VISUAL-AI-FOR-MICROCONTROLLER/blob/main/results/fases/fase3/2026-12-14-v5-arranque1/memoria.csv).
- [Validación de B3-v5 en NEUROYAMS LAB](../lab/validacion-lab-b3v5.md).
- La comparación de modelos de la literatura (Fase I) está en la [matriz comparativa de cierre](../model-analysis/fase1-matriz-comparativa.md).
