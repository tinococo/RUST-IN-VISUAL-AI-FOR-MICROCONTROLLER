# Ingeniería inversa de modelos TinyAI en TFLite

Fecha real: 4 de diciembre de 2026 (Claude Code). Este análisis reconstruye **35 modelos TFLite publicados** con pesos entrenados: ColabNAS, los modelos del benchmark Wake Vision, MicroNets, MCUNet (VWW e ImageNet), MCUNetV2, el detector de TinyEngine y Nano-U. Se usa una herramienta determinista, `scripts/vision/analizar_tflite.py`, que lee el flatbuffer y obtiene:

- operadores en orden de ejecución, con kernel, stride, padding y activación fusionada;
- tensores, vidas y memoria lógica por paso;
- MAC nominales, parámetros y pesos.

Además, ejecuta el intérprete de TFLite con kernels de referencia (`BUILTIN_REF`) y comprueba que su plan coincide operador por operador con el flatbuffer. También guarda una entrada fija y la salida de referencia, que servirán para validar runtimes en Rust. La evidencia está en `results/tinyai-tflite/` (un directorio por modelo, `comparacion.csv`, `procedencia.csv` y `ejecucion.txt`).

Las cifras de memoria son **teóricas**: ejecución serial, salidas independientes, sin scratch de kernels ni metadatos del runtime. No miden la RAM física de ningún MCU. No se modificó ninguna arquitectura.

## Validación de la herramienta

Los MAC calculados reproducen, con tres cifras significativas, la tabla oficial de `mit-han-lab/mcunet@9c164f8` en los 8 modelos MCUNet:

| Modelo | MAC propios | MAC publicados |
|---|---:|---:|
| vww0 / vww1 / vww2 | 5 958 400 / 11 578 816 / 55 771 280 | 6,0M / 11,6M / 55,8M |
| in0 / in1 / in2 / in3 / in4 | 6 364 224 / 12 790 096 / 67 287 200 / 81 785 520 / 125 874 400 | 6,4M / 12,8M / 67,3M / 81,8M / 125,9M |

Los parámetros quedan entre un 0,5 % y un 1,7 % por debajo de los publicados (por ejemplo, 363 858 frente a 0,37M en vww0). Las cifras publicadas están redondeadas a 0,01M, lo que en vww0 ya equivale a ±1,4 %. La herramienta cuenta pesos y sesgos INT8/INT32 del grafo ya plegado. No se ha averiguado qué incluye la cifra publicada. Las versiones oficiales y las reentrenadas en Wake Vision de MCUNet y MicroNets tienen MAC y parámetros idénticos, es decir, la misma arquitectura.

## Fuentes, licencias y bloqueos

| Familia | Fuente | Licencia | Estado |
|---|---|---|---|
| ColabNAS, Wake Vision, MicroNets-WV, MCUNet-WV, MobileNetV2-WV | `harvard-edge/Wake_Vision@bab1ce4` (`model_zoo`) | Apache-2.0 | analizado |
| MCUNet ImageNet y VWW, MobileNetV2-w0.35, ProxylessNAS-w0.3 | descarga oficial `hanlab18.mit.edu/.../mcunet/release` (URL de `mcunet@9c164f8`) | MIT | descargado y analizado |
| MicroNets VWW originales | `ARM-software/ML-zoo@fec0bb5`, objetos LFS | Apache-2.0 | descargado y analizado |
| MCUNetV2 y detector | `mit-han-lab/tinyengine@47bb283` (`assets`) | MIT | analizado |
| Nano-U | `federico-pizz/Nano-U@db997ca` | MIT o Apache-2.0 | analizado |
| STResNet y STYOLO (arXiv:2601.05364) | ST model zoo, trasladado a ST Edge AI Model Explorer | SLA0044 | **bloqueado**: la cláusula 4 exige ejecutarlo «solely and exclusively» en dispositivos fabricados por o para STMicroelectronics, lo que excluye el host x86 y el ESP32-S3. Solo cabe un análisis arquitectónico a partir del artículo |
| MCUBench (arXiv:2409.18866) | `Deeplite/deeplite-torch-zoo` | — | **no disponible**: el repositorio ya no existe y no hay paquete en PyPI ni modelos en Hugging Face. Solo evidencia bibliográfica |

Los SHA-256 de cada archivo están en `results/tinyai-tflite/procedencia.csv`. TinyissimoYOLO (`ETH-PBL/TinyissimoYOLO`) no tiene archivo de licencia en la raíz, así que hay que aclarar su licencia antes de redistribuir pesos o derivados.

## Resultados por modelo

| Modelo | Entrada | MAC | Parámetros | Pico capa a capa (B) | Operador del pico | PAD fusionado + DW in situ (B) |

|---|---|---:|---:|---:|---|---:|

| colabnas-k2-c3 | 50×50×3 UINT8 | 226 736 | 884 | 15 000 | QUANTIZE | 15 000 |

| colabnas-k4-c5 | 50×50×3 UINT8 | 656 697 | 8 577 | 17 500 | CONV_2D | 17 500 |

| colabnas-k8-c5 | 50×50×3 UINT8 | 2 086 329 | 33 437 | 27 500 | CONV_2D | 27 500 |

| wv-ymac | 50×50×3 UINT8 | 382 611 | 8 213 | 27 500 | CONV_2D | 27 500 |

| wv-apighetti | 50×50×3 UINT8 | 628 109 | 276 087 | 45 000 | MAX_POOL_2D | 45 000 |

| wv-anas-benalla | 50×50×3 UINT8 | 4 882 640 | 48 626 | 30 000 | DEPTHWISE_CONV_2D | 30 000 |

| wv-benx13 | 48×48×3 UINT8 | 1 674 512 | 39 018 | 45 072 | PAD | 27 648 |

| wv-samy | 80×80×3 UINT8 | 5 588 880 | 25 098 | 70 400 | CONV_2D | 70 400 |

| wv-mohammad-hallaq | 80×80×3 UINT8 | 3 818 358 | 50 128 | 102 400 | DEPTHWISE_CONV_2D | 76 800 |

| wv-cezar | 50×50×3 UINT8 | 20 220 128 | 22 722 | 240 000 | CONV_2D | 240 000 |

| micronets-vww2-oficial | 50×50×1 INT8 | 3 143 416 | 89 302 | 27 904 | DEPTHWISE_CONV_2D | 25 688 |

| micronets-vww3-oficial | 128×128×1 INT8 | 22 565 040 | 266 829 | 71 680 | DEPTHWISE_CONV_2D | 61 440 |

| micronets-vww4-oficial | 128×128×1 INT8 | 18 828 800 | 233 948 | 57 344 | DEPTHWISE_CONV_2D | 49 152 |

| mcunet-vww0-oficial | 64×64×3 INT8 | 5 958 400 | 363 858 | 111 360 | PAD | 57 344 |

| mcunet-vww1-oficial | 80×80×3 INT8 | 11 578 816 | 426 634 | 161 472 | PAD | 89 600 |

| mcunet-vww2-oficial | 144×144×3 INT8 | 55 771 280 | 630 146 | 298 752 | PAD | 165 888 |

| mcunet-in0 | 48×48×3 INT8 | 6 364 224 | 743 008 | 87 040 | PAD | 46 080 |

| mcunet-in1 | 96×96×3 INT8 | 12 790 096 | 630 224 | 153 728 | PAD | 92 160 |

| mcunet-in2 | 160×160×3 INT8 | 67 287 200 | 721 648 | 382 336 | PAD | 204 800 |

| mcunet-in3 | 176×176×3 INT8 | 81 785 520 | 729 720 | 397 920 | PAD | 247 808 |

| mcunet-in4 | 160×160×3 INT8 | 125 874 400 | 1 721 936 | 662 208 | PAD | 409 600 |

| mbv2-w035-r144 | 144×144×3 INT8 | 23 499 152 | 744 072 | 511 680 | PAD | 290 304 |

| proxyless-w03-r176 | 176×176×3 INT8 | 38 282 216 | 748 480 | 388 992 | PAD | 247 808 |

| mobilenetv2-wv | 224×224×3 UINT8 | 35 923 872 | 235 346 | 1 215 024 | PAD | 702 464 |

| tinyengine-mcunetv2-large | 224×224×3 FLOAT32 | 216 815 264 | 1 799 208 | 2 451 840 | PAD | 1 404 928 |

| tinyengine-detection | 128×160×3 FLOAT32 | 18 296 320 | 163 494 | 337 024 | PAD | 307 200 |

| nanou-botanicgarden | 60×80×3 INT8 | 2 399 200 | 3 351 | 76 800 | DEPTHWISE_CONV_2D | 57 600 |

Tabla generada desde los `resumen.json` (ver `results/tinyai-tflite/comparacion.csv` para los 35 modelos, incluidas las copias reentrenadas en Wake Vision).

`colabnas-k4-c5` es el ColabNAS k=4 indicado en la Fase 3. Tiene seis Conv 3×3 con ReLU (4, 8, 12, 15, 17 y 19 canales), cada una seguida de MaxPool 2×2, más `MEAN`, dos `FULLY_CONNECTED` y `SOFTMAX` (`colabnas-k4-c5/operadores.csv`). Su pico lógico es de 17 500 B (entrada de 7 500 B más la salida de la primera Conv) y su arena greedy, de 17 504 B.

## Hallazgo 1: el PAD materializado domina el pico de MCUNet

En las 8 MCUNet, MobileNetV2, ProxylessNAS, MCUNetV2 y el detector de TinyEngine, el pico capa a capa cae en un **`PAD` explícito**. El exportador materializa una copia con relleno antes de una depthwise con padding VALID, y en ese paso coexisten el tensor sin relleno y el tensor con relleno. Es el mismo patrón que se midió en el runtime Tract con TinyissimoYOLO V8: allí la copia de `Pad` fija el pico del heap.

La herramienta simula dos políticas atribuidas a los motores generadores de código: **PAD fusionado** (padding implícito en el consumidor) y **depthwise in situ** (más un temporal de un canal). Al compararlas con la memoria pico que publica TinyEngine para STM32H743 (`publicado_tinyengine.csv`, README de `tinyengine@47bb283`):

| Modelo | Capa a capa (kB) | TFLM publicado (kB) | PAD + DW simulado (kB) | TinyEngine publicado (kB) | Simulado / publicado |
|---|---:|---:|---:|---:|---:|
| mcunet-vww0 | 111,4 | 163 | 57,3 | 59 | 0,972 |
| mcunet-vww1 | 161,5 | 220 | 89,6 | 92 | 0,974 |
| mcunet-vww2 | 298,8 | 385 | 165,9 | 174 | 0,953 |
| mcunet-in0 | 87,0 | 161 | 46,1 | 49 | 0,940 |
| mcunet-in1 | 153,7 | 219 | 92,2 | 96 | 0,960 |
| mcunet-in2 | 382,3 | 460 | 204,8 | 215 | 0,953 |
| mcunet-in3 | 397,9 | 493 | 247,8 | 260 | 0,953 |
| mcunet-in4 | 662,2 | OOM | 409,6 | 416 | 0,985 |
| proxyless-w0.3-r176 | 389,0 | 453 | 247,8 | 259 | 0,957 |

En los 9 modelos, la simulación queda entre un 1,5 % y un 6 % por debajo del valor medido por los autores de TinyEngine. Encaja con que esas dos políticas expliquen la mayor parte de la reducción, y el resto se atribuiría a buffers no modelados. **No es una prueba**: la unidad kB del README es ambigua (1000 o 1024 B) y la medición publicada incluye componentes que esta simulación no ve. En cambio, el pico capa a capa queda siempre por debajo del valor publicado para TFLite Micro, que añade buffers persistentes y metadatos.

## Hallazgo 2: el cuello de botella depende de la familia

- **ColabNAS y modelos de Wake Vision de 50×50:** el pico está en la entrada o en la primera Conv, y ninguna de las dos políticas lo reduce. En ColabNAS k=2, el `QUANTIZE` de entrada (uint8 → int8) duplica la imagen y fija el pico.
- **MicroNets, Nano-U y wv-mohammad-hallaq:** el pico cae en una depthwise. El modo in situ lo reduce entre un 7,9 % y un 25 % (por ejemplo, de 76 800 B a 57 600 B en Nano-U). En wv-anas-benalla el modo in situ elimina el pico de la depthwise del paso 3, pero la Conv del paso 4 alcanza los mismos 30 000 B, así que el máximo no cambia.
- **MobileNetV2 de 224×224 y MCUNetV2-large capa a capa:** superan 1,2 MB y 2,4 MB. MCUNetV2 está concebida para inferencia por parches; ese calendario no se ha simulado.

## Interpretación para el ESP32-S3 (hipótesis, sin medir)

Con los 512 KiB (524 288 B) de SRAM interna de la hoja de datos, el pico lógico capa a capa de todos los modelos queda por debajo de ese límite, antes de añadir runtime, stack y scratch, excepto mcunet-in4, MobileNetV2-WV y MCUNetV2-large. mbv2-w0.35, con 511 680 B, queda justo en el límite. Los valores de TFLM publicados son entre 1,16 y 1,85 veces el pico lógico de los mismos modelos. Hay que medirlo en el dispositivo con TFLite Micro + ESP-NN y con un runtime Rust antes de seleccionar modelos, y esa selección corresponde al equipo.

## Reproducción

```powershell
pwsh -File results/tinyai-tflite/ejecutar.ps1          # 35 modelos, ../.tflite-venv (TF 2.15.1)
python results/tinyai-tflite/contrastar_tinyengine.py   # contraste_tinyengine.csv
python -m mkdocs build --strict
```

Para cada modelo se generan `operadores.csv`, `tensores.csv` (formato compatible con `simular_arena.py`), `memoria.csv`, `resumen.json` y `fixtures/` (entrada, salida de referencia y formato).

## Pendiente

1. Validación numérica en Rust de los modelos INT8 con las fixtures (tract-tflite o MicroFlow).
2. Perfil temporal y de memoria del runtime.
3. Ensayo real de PAD fusionado y depthwise in situ.
4. Simulación por parches de MCUNetV2.
5. Análisis arquitectónico de STYOLO a partir del artículo.
6. Mediciones en el ESP32-S3.
