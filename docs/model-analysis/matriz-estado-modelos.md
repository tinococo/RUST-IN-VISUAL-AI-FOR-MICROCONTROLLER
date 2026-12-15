# Matriz de estado por modelo

Generada por `scripts/vision/estado_modelos.py` a partir de `results/modelos/inventario-modelos/estado-modelos.csv`. Corresponde al inventario de la Fase I; no recoge los resultados finales de los motores, que están en [Estado de las Fases II y III](../fase2/estado-fase2-fase3.md).

**Leyenda:** ✅ validado · 🟡 parcial · ⚪ pendiente · ⛔ bloqueado · — no aplicable. La evidencia de cada celda está en la sección de cada familia.

## Matriz

| Modelo | Familia | Interfaz | Archivo físico | Pesos entrenados | Arquitectura | Matemática | Grafo | Memoria simulada | Validación Rust | Latencia | Memoria real | Kernels | Ensamblador | Exactitud | ESP32-S3 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `colabnas-k2-c3` | ColabNAS | UINT8 | ✅ | ✅ | 🟡 | 🟡 | 🟡 | 🟡 | ⛔ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ |
| `colabnas-k4-c5` | ColabNAS | UINT8 | ✅ | ✅ | 🟡 | 🟡 | 🟡 | 🟡 | ⛔ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ |
| `colabnas-k8-c5` | ColabNAS | UINT8 | ✅ | ✅ | 🟡 | 🟡 | 🟡 | 🟡 | ⛔ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ |
| `mcubench` | MCUBench (benchmark) | — | ⛔ | ⛔ | ⛔ | 🟡 | ⛔ | ⛔ | ⛔ | ⛔ | ⛔ | ⛔ | ⛔ | ⛔ | ⛔ |
| `mcunet-10fps-vww` | MCUNet | UINT8 | ✅ | ✅ | ✅ | 🟡 | 🟡 | 🟡 | ⛔ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ |
| `mcunet-5fps-vww` | MCUNet | UINT8 | ✅ | ✅ | ✅ | 🟡 | 🟡 | 🟡 | ⛔ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ |
| `mcunet-320kb-1mb-vww` | MCUNet | UINT8 | ✅ | ✅ | ✅ | 🟡 | 🟡 | 🟡 | ⛔ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ |
| `tinyengine-vww` | MCUNet | FLOAT32 | ✅ | ✅ | ✅ | 🟡 | 🟡 | ✅ | ⛔ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ |
| `tinyengine-detection` | MCUNet | FLOAT32 | ✅ | ✅ | 🟡 | 🟡 | 🟡 | ✅ | ⛔ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ |
| `mcunet-in0` | MCUNet | INT8 | ✅ | ✅ | ✅ | ✅ | 🟡 | ✅ | ⛔ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ |
| `mcunet-in1` | MCUNet | INT8 | ✅ | ✅ | ✅ | ✅ | 🟡 | ✅ | ⛔ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ |
| `mcunet-in2` | MCUNet | INT8 | ✅ | ✅ | ✅ | ✅ | 🟡 | ✅ | ⛔ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ |
| `mcunet-in3` | MCUNet | INT8 | ✅ | ✅ | ✅ | ✅ | 🟡 | ✅ | ⛔ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ |
| `mcunet-in4` | MCUNet | INT8 | ✅ | ✅ | ✅ | ✅ | 🟡 | ✅ | ⛔ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ |
| `mcunet-vww0-oficial` | MCUNet | INT8 | ✅ | ✅ | ✅ | ✅ | 🟡 | ✅ | ⛔ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ |
| `mcunet-vww1-oficial` | MCUNet | INT8 | ✅ | ✅ | ✅ | ✅ | 🟡 | ✅ | ⛔ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ |
| `mcunet-vww2-oficial` | MCUNet | INT8 | ✅ | ✅ | ✅ | ✅ | 🟡 | ✅ | ⛔ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ |
| `tinyengine-mcunetv2-large` | MCUNetV2 | FLOAT32 | ✅ | ✅ | 🟡 | 🟡 | 🟡 | ✅ | ⛔ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ |
| `micronets-vww2-50` | MicroNets | UINT8 | ✅ | ✅ | ✅ | 🟡 | 🟡 | 🟡 | ⛔ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ |
| `micronets-vww3-128` | MicroNets | UINT8 | ✅ | ✅ | 🟡 | 🟡 | 🟡 | 🟡 | ⛔ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ |
| `micronets-vww4-128` | MicroNets | UINT8 | ✅ | ✅ | 🟡 | 🟡 | 🟡 | 🟡 | ⛔ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ |
| `micronets-vww2-oficial` | MicroNets | INT8 | ✅ | ✅ | ✅ | 🟡 | 🟡 | 🟡 | ⛔ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ |
| `micronets-vww3-oficial` | MicroNets | INT8 | ✅ | ✅ | 🟡 | 🟡 | 🟡 | 🟡 | ⛔ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ |
| `micronets-vww4-oficial` | MicroNets | INT8 | ✅ | ✅ | 🟡 | ✅ | 🟡 | 🟡 | ⛔ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ |
| `mobilenetv2-wv` | MobileNetV2 | UINT8 | ✅ | ✅ | 🟡 | 🟡 | 🟡 | 🟡 | ⛔ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ |
| `nanou-botanicgarden` | Nano-U | INT8 | ✅ | ✅ | ✅ | ✅ | 🟡 | 🟡 | 🟡 | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ |
| `nanou-tinyagri` | Nano-U | INT8 | ✅ | ✅ | ✅ | ✅ | 🟡 | 🟡 | 🟡 | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ |
| `mbv2-w035-r144` | Referencia (MCUNet) | INT8 | ✅ | ✅ | ✅ | ✅ | 🟡 | ✅ | ⛔ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ |
| `proxyless-w03-r176` | Referencia (MCUNet) | INT8 | ✅ | ✅ | ✅ | ✅ | 🟡 | ✅ | ⛔ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ |
| `styolo-stresnet` | STYOLO / STResNet | — | ⛔ | ⛔ | ⚪ | ⛔ | ⛔ | ⛔ | ⛔ | ⛔ | ⛔ | ⛔ | ⛔ | ⛔ | ⛔ |
| `tinyissimo-v8` | TinyissimoYOLO | FLOAT | ✅ | ⛔ | ✅ | ✅ | ✅ | ✅ | ✅ | 🟡 | 🟡 | 🟡 | 🟡 | ⛔ | ⚪ |
| `tinyissimo-v1` | TinyissimoYOLO | FLOAT | ✅ | ⛔ | ✅ | 🟡 | 🟡 | 🟡 | ✅ | 🟡 | 🟡 | 🟡 | 🟡 | ⛔ | ⚪ |
| `tinyissimo-v1-small` | TinyissimoYOLO | FLOAT | ✅ | ⛔ | ✅ | 🟡 | 🟡 | 🟡 | ✅ | 🟡 | 🟡 | 🟡 | 🟡 | ⛔ | ⚪ |
| `tinyissimo-v5` | TinyissimoYOLO | FLOAT | ✅ | ⛔ | ✅ | 🟡 | 🟡 | 🟡 | ✅ | 🟡 | 🟡 | 🟡 | 🟡 | ⛔ | ⚪ |
| `wv-anas-benalla` | Wake Vision (comunidad) | UINT8 | ✅ | ✅ | 🟡 | 🟡 | 🟡 | 🟡 | ⛔ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ |
| `wv-apighetti` | Wake Vision (comunidad) | UINT8 | ✅ | ✅ | 🟡 | 🟡 | 🟡 | 🟡 | ⛔ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ |
| `wv-benx13` | Wake Vision (comunidad) | UINT8 | ✅ | ✅ | 🟡 | 🟡 | 🟡 | ✅ | ⛔ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ |
| `wv-cezar` | Wake Vision (comunidad) | UINT8 | ✅ | ✅ | 🟡 | 🟡 | 🟡 | 🟡 | ⛔ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ |
| `wv-mohammad-hallaq` | Wake Vision (comunidad) | UINT8 | ✅ | ✅ | 🟡 | 🟡 | 🟡 | ✅ | ⛔ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ |
| `wv-samy` | Wake Vision (comunidad) | UINT8 | ✅ | ✅ | 🟡 | 🟡 | 🟡 | ✅ | ⛔ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ |
| `wv-ymac` | Wake Vision (comunidad) | UINT8 | ✅ | ✅ | 🟡 | 🟡 | 🟡 | ✅ | ⛔ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ | ⚪ |

## Recuento por dimensión

| Dimensión | ✅ validado | 🟡 parcial | ⚪ pendiente | ⛔ bloqueado | — no aplicable |
|---|---:|---:|---:|---:|---:|
| Archivo físico | 39 | 0 | 0 | 2 | 0 |
| Pesos entrenados | 35 | 0 | 0 | 6 | 0 |
| Arquitectura | 22 | 17 | 1 | 1 | 0 |
| Matemática | 14 | 26 | 0 | 1 | 0 |
| Grafo | 1 | 38 | 0 | 2 | 0 |
| Memoria simulada | 18 | 21 | 0 | 2 | 0 |
| Validación Rust | 4 | 2 | 0 | 35 | 0 |
| Latencia | 0 | 4 | 35 | 2 | 0 |
| Memoria real | 0 | 4 | 35 | 2 | 0 |
| Kernels | 0 | 4 | 35 | 2 | 0 |
| Ensamblador | 0 | 4 | 35 | 2 | 0 |
| Exactitud | 0 | 0 | 35 | 6 | 0 |
| ESP32-S3 | 0 | 0 | 39 | 2 | 0 |

## Evidencia por familia

### ColabNAS

#### `colabnas-k2-c3`

| Dimensión | Estado | Evidencia |
|---|---|---|
| Archivo físico | ✅ validado | SHA-256 c15b8f2be126…, adquisición reproducible |
| Pesos entrenados | ✅ validado | entrenado (Wake Vision quality) |
| Arquitectura | 🟡 parcial | Reconstrucción a nivel de grafo; falta contrastar con la arquitectura publicada |
| Matemática | 🟡 parcial | MAC 226736 y parámetros sin referencia publicada contrastada |
| Grafo | 🟡 parcial | 13 operadores; plan del intérprete = flatbuffer; faltan offsets e interferencias |
| Memoria simulada | 🟡 parcial | Pico lógico y políticas simuladas; TinyEngine no admite el modelo |
| Validación Rust | ⛔ bloqueado | Ningún motor Rust probado lo carga (MicroFlow 89ad16d; tract-tflite 0.21.20 y 0.23.11) |
| Latencia | ⚪ pendiente | — |
| Memoria real | ⚪ pendiente | — |
| Kernels | ⚪ pendiente | — |
| Ensamblador | ⚪ pendiente | — |
| Exactitud | ⚪ pendiente | Sin evaluación sobre el dataset |
| ESP32-S3 | ⚪ pendiente | — |

#### `colabnas-k4-c5`

| Dimensión | Estado | Evidencia |
|---|---|---|
| Archivo físico | ✅ validado | SHA-256 8aef628705f7…, adquisición reproducible |
| Pesos entrenados | ✅ validado | entrenado (Wake Vision quality) |
| Arquitectura | 🟡 parcial | Reconstrucción a nivel de grafo; falta contrastar con la arquitectura publicada |
| Matemática | 🟡 parcial | MAC 656697 y parámetros sin referencia publicada contrastada |
| Grafo | 🟡 parcial | 17 operadores; plan del intérprete = flatbuffer; faltan offsets e interferencias |
| Memoria simulada | 🟡 parcial | Pico lógico y políticas simuladas; TinyEngine no admite el modelo |
| Validación Rust | ⛔ bloqueado | Ningún motor Rust probado lo carga (MicroFlow 89ad16d; tract-tflite 0.21.20 y 0.23.11) |
| Latencia | ⚪ pendiente | — |
| Memoria real | ⚪ pendiente | — |
| Kernels | ⚪ pendiente | — |
| Ensamblador | ⚪ pendiente | — |
| Exactitud | ⚪ pendiente | Sin evaluación sobre el dataset |
| ESP32-S3 | ⚪ pendiente | — |

#### `colabnas-k8-c5`

| Dimensión | Estado | Evidencia |
|---|---|---|
| Archivo físico | ✅ validado | SHA-256 19970e3b29f8…, adquisición reproducible |
| Pesos entrenados | ✅ validado | entrenado (Wake Vision quality) |
| Arquitectura | 🟡 parcial | Reconstrucción a nivel de grafo; falta contrastar con la arquitectura publicada |
| Matemática | 🟡 parcial | MAC 2086329 y parámetros sin referencia publicada contrastada |
| Grafo | 🟡 parcial | 17 operadores; plan del intérprete = flatbuffer; faltan offsets e interferencias |
| Memoria simulada | 🟡 parcial | Pico lógico y políticas simuladas; TinyEngine no admite el modelo |
| Validación Rust | ⛔ bloqueado | Ningún motor Rust probado lo carga (MicroFlow 89ad16d; tract-tflite 0.21.20 y 0.23.11) |
| Latencia | ⚪ pendiente | — |
| Memoria real | ⚪ pendiente | — |
| Kernels | ⚪ pendiente | — |
| Ensamblador | ⚪ pendiente | — |
| Exactitud | ⚪ pendiente | Sin evaluación sobre el dataset |
| ESP32-S3 | ⚪ pendiente | — |

### MCUBench (benchmark)

#### `mcubench`

| Dimensión | Estado | Evidencia |
|---|---|---|
| Archivo físico | ⛔ bloqueado | Sin fuente oficial de modelos (repositorio de Deeplite eliminado) |
| Pesos entrenados | ⛔ bloqueado | Sin fuente oficial de modelos (repositorio de Deeplite eliminado) |
| Arquitectura | ⛔ bloqueado | Sin fuente oficial de modelos (repositorio de Deeplite eliminado) |
| Matemática | 🟡 parcial | Solo evidencia bibliográfica (arXiv:2409.18866) |
| Grafo | ⛔ bloqueado | Sin fuente oficial de modelos (repositorio de Deeplite eliminado) |
| Memoria simulada | ⛔ bloqueado | Sin fuente oficial de modelos (repositorio de Deeplite eliminado) |
| Validación Rust | ⛔ bloqueado | Sin fuente oficial de modelos (repositorio de Deeplite eliminado) |
| Latencia | ⛔ bloqueado | Sin fuente oficial de modelos (repositorio de Deeplite eliminado) |
| Memoria real | ⛔ bloqueado | Sin fuente oficial de modelos (repositorio de Deeplite eliminado) |
| Kernels | ⛔ bloqueado | Sin fuente oficial de modelos (repositorio de Deeplite eliminado) |
| Ensamblador | ⛔ bloqueado | Sin fuente oficial de modelos (repositorio de Deeplite eliminado) |
| Exactitud | ⛔ bloqueado | Sin fuente oficial de modelos (repositorio de Deeplite eliminado) |
| ESP32-S3 | ⛔ bloqueado | Sin fuente oficial de modelos (repositorio de Deeplite eliminado) |

### MCUNet

#### `mcunet-10fps-vww`

| Dimensión | Estado | Evidencia |
|---|---|---|
| Archivo físico | ✅ validado | SHA-256 10f565b8ae92…, adquisición reproducible |
| Pesos entrenados | ✅ validado | entrenado (Wake Vision quality) |
| Arquitectura | ✅ validado | Secuencia de 16 unidades igual a la configuración JSON oficial mcunet-10fps_vww (reconstruccion-arquitecturas) |
| Matemática | 🟡 parcial | MAC 5958400 y parámetros sin referencia publicada contrastada |
| Grafo | 🟡 parcial | 99 operadores; plan del intérprete = flatbuffer; faltan offsets e interferencias |
| Memoria simulada | 🟡 parcial | Pico lógico y políticas simuladas; TinyEngine no admite el modelo |
| Validación Rust | ⛔ bloqueado | Ningún motor Rust probado lo carga (MicroFlow 89ad16d; tract-tflite 0.21.20 y 0.23.11) |
| Latencia | ⚪ pendiente | — |
| Memoria real | ⚪ pendiente | — |
| Kernels | ⚪ pendiente | — |
| Ensamblador | ⚪ pendiente | — |
| Exactitud | ⚪ pendiente | Sin evaluación sobre el dataset |
| ESP32-S3 | ⚪ pendiente | — |

#### `mcunet-5fps-vww`

| Dimensión | Estado | Evidencia |
|---|---|---|
| Archivo físico | ✅ validado | SHA-256 681f625862b7…, adquisición reproducible |
| Pesos entrenados | ✅ validado | entrenado (Wake Vision quality) |
| Arquitectura | ✅ validado | Secuencia de 17 unidades igual a la configuración JSON oficial mcunet-5fps_vww (reconstruccion-arquitecturas) |
| Matemática | 🟡 parcial | MAC 11578816 y parámetros sin referencia publicada contrastada |
| Grafo | 🟡 parcial | 106 operadores; plan del intérprete = flatbuffer; faltan offsets e interferencias |
| Memoria simulada | 🟡 parcial | Pico lógico y políticas simuladas; TinyEngine no admite el modelo |
| Validación Rust | ⛔ bloqueado | Ningún motor Rust probado lo carga (MicroFlow 89ad16d; tract-tflite 0.21.20 y 0.23.11) |
| Latencia | ⚪ pendiente | — |
| Memoria real | ⚪ pendiente | — |
| Kernels | ⚪ pendiente | — |
| Ensamblador | ⚪ pendiente | — |
| Exactitud | ⚪ pendiente | Sin evaluación sobre el dataset |
| ESP32-S3 | ⚪ pendiente | — |

#### `mcunet-320kb-1mb-vww`

| Dimensión | Estado | Evidencia |
|---|---|---|
| Archivo físico | ✅ validado | SHA-256 b2fbc5ac177f…, adquisición reproducible |
| Pesos entrenados | ✅ validado | entrenado (Wake Vision quality) |
| Arquitectura | ✅ validado | Secuencia de 24 unidades igual a la configuración JSON oficial mcunet-320kb-1mb_vww (reconstruccion-arquitecturas) |
| Matemática | 🟡 parcial | MAC 55771280 y parámetros sin referencia publicada contrastada |
| Grafo | 🟡 parcial | 155 operadores; plan del intérprete = flatbuffer; faltan offsets e interferencias |
| Memoria simulada | 🟡 parcial | Pico lógico y políticas simuladas; TinyEngine no admite el modelo |
| Validación Rust | ⛔ bloqueado | Ningún motor Rust probado lo carga (MicroFlow 89ad16d; tract-tflite 0.21.20 y 0.23.11) |
| Latencia | ⚪ pendiente | — |
| Memoria real | ⚪ pendiente | — |
| Kernels | ⚪ pendiente | — |
| Ensamblador | ⚪ pendiente | — |
| Exactitud | ⚪ pendiente | Sin evaluación sobre el dataset |
| ESP32-S3 | ⚪ pendiente | — |

#### `tinyengine-vww`

| Dimensión | Estado | Evidencia |
|---|---|---|
| Archivo físico | ✅ validado | SHA-256 dfd1a2bec6f1…, adquisición reproducible |
| Pesos entrenados | ✅ validado | entrenado (VWW) |
| Arquitectura | ✅ validado | Secuencia de 17 unidades igual a la configuración JSON oficial mcunet-5fps_vww (reconstruccion-arquitecturas) |
| Matemática | 🟡 parcial | MAC 11578816 y parámetros sin referencia publicada contrastada |
| Grafo | 🟡 parcial | 63 operadores; plan del intérprete = flatbuffer; faltan offsets e interferencias |
| Memoria simulada | ✅ validado | Simulación = arena real de TinyEngine (89600 B) |
| Validación Rust | ⛔ bloqueado | Ningún motor Rust probado lo carga (MicroFlow 89ad16d; tract-tflite 0.21.20 y 0.23.11) |
| Latencia | ⚪ pendiente | — |
| Memoria real | ⚪ pendiente | — |
| Kernels | ⚪ pendiente | — |
| Ensamblador | ⚪ pendiente | — |
| Exactitud | ⚪ pendiente | Sin evaluación sobre el dataset |
| ESP32-S3 | ⚪ pendiente | — |

#### `tinyengine-detection`

| Dimensión | Estado | Evidencia |
|---|---|---|
| Archivo físico | ✅ validado | SHA-256 ae2bf7c4d5a6…, adquisición reproducible |
| Pesos entrenados | ✅ validado | entrenado (detección de personas, por confirmar) |
| Arquitectura | 🟡 parcial | Reconstrucción a nivel de grafo; falta contrastar con la arquitectura publicada |
| Matemática | 🟡 parcial | MAC 18296320 y parámetros sin referencia publicada contrastada |
| Grafo | 🟡 parcial | 79 operadores; plan del intérprete = flatbuffer; faltan offsets e interferencias |
| Memoria simulada | ✅ validado | Simulación = arena real de TinyEngine (245760 B) |
| Validación Rust | ⛔ bloqueado | Ningún motor Rust probado lo carga (MicroFlow 89ad16d; tract-tflite 0.21.20 y 0.23.11) |
| Latencia | ⚪ pendiente | — |
| Memoria real | ⚪ pendiente | — |
| Kernels | ⚪ pendiente | — |
| Ensamblador | ⚪ pendiente | — |
| Exactitud | ⚪ pendiente | Sin evaluación sobre el dataset |
| ESP32-S3 | ⚪ pendiente | — |

#### `mcunet-in0`

| Dimensión | Estado | Evidencia |
|---|---|---|
| Archivo físico | ✅ validado | SHA-256 4791f13ac1b9…, adquisición reproducible |
| Pesos entrenados | ✅ validado | entrenado (ImageNet) |
| Arquitectura | ✅ validado | Secuencia de 17 unidades igual a la configuración JSON oficial mcunet-10fps_imagenet (reconstruccion-arquitecturas) |
| Matemática | ✅ validado | Coincide al redondeo publicado: MAC 6.36422e+06 frente a 6.4e+06; parametros_pytorch_desde_json 749840 frente a 750000 |
| Grafo | 🟡 parcial | 101 operadores; plan del intérprete = flatbuffer; faltan offsets e interferencias |
| Memoria simulada | ✅ validado | Simulación = arena real de TinyEngine (46080 B) |
| Validación Rust | ⛔ bloqueado | Ningún motor Rust probado lo carga (MicroFlow 89ad16d; tract-tflite 0.21.20 y 0.23.11) |
| Latencia | ⚪ pendiente | — |
| Memoria real | ⚪ pendiente | — |
| Kernels | ⚪ pendiente | — |
| Ensamblador | ⚪ pendiente | — |
| Exactitud | ⚪ pendiente | Sin evaluación sobre el dataset |
| ESP32-S3 | ⚪ pendiente | — |

#### `mcunet-in1`

| Dimensión | Estado | Evidencia |
|---|---|---|
| Archivo físico | ✅ validado | SHA-256 bf14b8de64ca…, adquisición reproducible |
| Pesos entrenados | ✅ validado | entrenado (ImageNet) |
| Arquitectura | ✅ validado | Secuencia de 16 unidades igual a la configuración JSON oficial mcunet-5fps_imagenet (reconstruccion-arquitecturas) |
| Matemática | ✅ validado | Coincide al redondeo publicado: MAC 1.27901e+07 frente a 1.28e+07; parametros_pytorch_desde_json 636232 frente a 640000 |
| Grafo | 🟡 parcial | 94 operadores; plan del intérprete = flatbuffer; faltan offsets e interferencias |
| Memoria simulada | ✅ validado | Simulación = arena real de TinyEngine (92160 B) |
| Validación Rust | ⛔ bloqueado | Ningún motor Rust probado lo carga (MicroFlow 89ad16d; tract-tflite 0.21.20 y 0.23.11) |
| Latencia | ⚪ pendiente | — |
| Memoria real | ⚪ pendiente | — |
| Kernels | ⚪ pendiente | — |
| Ensamblador | ⚪ pendiente | — |
| Exactitud | ⚪ pendiente | Sin evaluación sobre el dataset |
| ESP32-S3 | ⚪ pendiente | — |

#### `mcunet-in2`

| Dimensión | Estado | Evidencia |
|---|---|---|
| Archivo físico | ✅ validado | SHA-256 38c5d0794fa4…, adquisición reproducible |
| Pesos entrenados | ✅ validado | entrenado (ImageNet) |
| Arquitectura | ✅ validado | Secuencia de 20 unidades igual a la configuración JSON oficial mcunet-256kb-1mb_imagenet (reconstruccion-arquitecturas) |
| Matemática | ✅ validado | Coincide al redondeo publicado: MAC 6.72872e+07 frente a 6.73e+07; parametros_pytorch_desde_json 729392 frente a 730000 |
| Grafo | 🟡 parcial | 122 operadores; plan del intérprete = flatbuffer; faltan offsets e interferencias |
| Memoria simulada | ✅ validado | Simulación = arena real de TinyEngine (204800 B) |
| Validación Rust | ⛔ bloqueado | Ningún motor Rust probado lo carga (MicroFlow 89ad16d; tract-tflite 0.21.20 y 0.23.11) |
| Latencia | ⚪ pendiente | — |
| Memoria real | ⚪ pendiente | — |
| Kernels | ⚪ pendiente | — |
| Ensamblador | ⚪ pendiente | — |
| Exactitud | ⚪ pendiente | Sin evaluación sobre el dataset |
| ESP32-S3 | ⚪ pendiente | — |

#### `mcunet-in3`

| Dimensión | Estado | Evidencia |
|---|---|---|
| Archivo físico | ✅ validado | SHA-256 780563f544bc…, adquisición reproducible |
| Pesos entrenados | ✅ validado | entrenado (ImageNet) |
| Arquitectura | ✅ validado | Secuencia de 20 unidades igual a la configuración JSON oficial mcunet-320kb-1mb_imagenet (reconstruccion-arquitecturas) |
| Matemática | ✅ validado | Coincide al redondeo publicado: MAC 8.17855e+07 frente a 8.18e+07; parametros_pytorch_desde_json 737408 frente a 740000 |
| Grafo | 🟡 parcial | 122 operadores; plan del intérprete = flatbuffer; faltan offsets e interferencias |
| Memoria simulada | ✅ validado | Simulación = arena real de TinyEngine (247808 B) |
| Validación Rust | ⛔ bloqueado | Ningún motor Rust probado lo carga (MicroFlow 89ad16d; tract-tflite 0.21.20 y 0.23.11) |
| Latencia | ⚪ pendiente | — |
| Memoria real | ⚪ pendiente | — |
| Kernels | ⚪ pendiente | — |
| Ensamblador | ⚪ pendiente | — |
| Exactitud | ⚪ pendiente | Sin evaluación sobre el dataset |
| ESP32-S3 | ⚪ pendiente | — |

#### `mcunet-in4`

| Dimensión | Estado | Evidencia |
|---|---|---|
| Archivo físico | ✅ validado | SHA-256 1ad36261efdc…, adquisición reproducible |
| Pesos entrenados | ✅ validado | entrenado (ImageNet) |
| Arquitectura | ✅ validado | Secuencia de 19 unidades igual a la configuración JSON oficial mcunet-512kb-2mb_imagenet (reconstruccion-arquitecturas) |
| Matemática | ✅ validado | Coincide al redondeo publicado: MAC 1.25874e+08 frente a 1.259e+08; parametros_pytorch_desde_json 1.73264e+06 frente a 1.73e+06 |
| Grafo | 🟡 parcial | 115 operadores; plan del intérprete = flatbuffer; faltan offsets e interferencias |
| Memoria simulada | ✅ validado | Simulación = arena real de TinyEngine (409600 B) |
| Validación Rust | ⛔ bloqueado | Ningún motor Rust probado lo carga (MicroFlow 89ad16d; tract-tflite 0.21.20 y 0.23.11) |
| Latencia | ⚪ pendiente | — |
| Memoria real | ⚪ pendiente | — |
| Kernels | ⚪ pendiente | — |
| Ensamblador | ⚪ pendiente | — |
| Exactitud | ⚪ pendiente | Sin evaluación sobre el dataset |
| ESP32-S3 | ⚪ pendiente | — |

#### `mcunet-vww0-oficial`

| Dimensión | Estado | Evidencia |
|---|---|---|
| Archivo físico | ✅ validado | SHA-256 4676b97e2fe7…, adquisición reproducible |
| Pesos entrenados | ✅ validado | entrenado (VWW) |
| Arquitectura | ✅ validado | Secuencia de 16 unidades igual a la configuración JSON oficial mcunet-10fps_vww (reconstruccion-arquitecturas) |
| Matemática | ✅ validado | Coincide al redondeo publicado: MAC 5.9584e+06 frente a 6e+06; parametros_pytorch_desde_json 368970 frente a 370000 |
| Grafo | 🟡 parcial | 94 operadores; plan del intérprete = flatbuffer; faltan offsets e interferencias |
| Memoria simulada | ✅ validado | Simulación = arena real de TinyEngine (57344 B) |
| Validación Rust | ⛔ bloqueado | Ningún motor Rust probado lo carga (MicroFlow 89ad16d; tract-tflite 0.21.20 y 0.23.11) |
| Latencia | ⚪ pendiente | — |
| Memoria real | ⚪ pendiente | — |
| Kernels | ⚪ pendiente | — |
| Ensamblador | ⚪ pendiente | — |
| Exactitud | ⚪ pendiente | Sin evaluación sobre el dataset |
| ESP32-S3 | ⚪ pendiente | — |

#### `mcunet-vww1-oficial`

| Dimensión | Estado | Evidencia |
|---|---|---|
| Archivo físico | ✅ validado | SHA-256 d878916e93f5…, adquisición reproducible |
| Pesos entrenados | ✅ validado | entrenado (VWW) |
| Arquitectura | ✅ validado | Secuencia de 17 unidades igual a la configuración JSON oficial mcunet-5fps_vww (reconstruccion-arquitecturas) |
| Matemática | ✅ validado | Coincide al redondeo publicado: MAC 1.15788e+07 frente a 1.16e+07; parametros_pytorch_desde_json 432746 frente a 430000 |
| Grafo | 🟡 parcial | 101 operadores; plan del intérprete = flatbuffer; faltan offsets e interferencias |
| Memoria simulada | ✅ validado | Simulación = arena real de TinyEngine (89600 B) |
| Validación Rust | ⛔ bloqueado | Ningún motor Rust probado lo carga (MicroFlow 89ad16d; tract-tflite 0.21.20 y 0.23.11) |
| Latencia | ⚪ pendiente | — |
| Memoria real | ⚪ pendiente | — |
| Kernels | ⚪ pendiente | — |
| Ensamblador | ⚪ pendiente | — |
| Exactitud | ⚪ pendiente | Sin evaluación sobre el dataset |
| ESP32-S3 | ⚪ pendiente | — |

#### `mcunet-vww2-oficial`

| Dimensión | Estado | Evidencia |
|---|---|---|
| Archivo físico | ✅ validado | SHA-256 5180674a058b…, adquisición reproducible |
| Pesos entrenados | ✅ validado | entrenado (VWW) |
| Arquitectura | ✅ validado | Secuencia de 24 unidades igual a la configuración JSON oficial mcunet-320kb-1mb_vww (reconstruccion-arquitecturas) |
| Matemática | ✅ validado | Coincide al redondeo publicado: MAC 5.57713e+07 frente a 5.58e+07; parametros_pytorch_desde_json 639258 frente a 640000 |
| Grafo | 🟡 parcial | 150 operadores; plan del intérprete = flatbuffer; faltan offsets e interferencias |
| Memoria simulada | ✅ validado | Simulación = arena real de TinyEngine (165888 B) |
| Validación Rust | ⛔ bloqueado | Ningún motor Rust probado lo carga (MicroFlow 89ad16d; tract-tflite 0.21.20 y 0.23.11) |
| Latencia | ⚪ pendiente | — |
| Memoria real | ⚪ pendiente | — |
| Kernels | ⚪ pendiente | — |
| Ensamblador | ⚪ pendiente | — |
| Exactitud | ⚪ pendiente | Sin evaluación sobre el dataset |
| ESP32-S3 | ⚪ pendiente | — |

### MCUNetV2

#### `tinyengine-mcunetv2-large`

| Dimensión | Estado | Evidencia |
|---|---|---|
| Archivo físico | ✅ validado | SHA-256 3dedeab64f5a…, adquisición reproducible |
| Pesos entrenados | ✅ validado | entrenado (por confirmar tarea) |
| Arquitectura | 🟡 parcial | 16 bloques, 10 residuales, 13 SE y campo receptivo reconstruidos; sin configuración oficial con la que contrastar |
| Matemática | 🟡 parcial | MAC 216815264 y parámetros sin referencia publicada contrastada |
| Grafo | 🟡 parcial | 163 operadores; plan del intérprete = flatbuffer; faltan offsets e interferencias |
| Memoria simulada | ✅ validado | Simulación = arena real de TinyEngine (1404928 B) |
| Validación Rust | ⛔ bloqueado | Ningún motor Rust probado lo carga (MicroFlow 89ad16d; tract-tflite 0.21.20 y 0.23.11) |
| Latencia | ⚪ pendiente | — |
| Memoria real | ⚪ pendiente | — |
| Kernels | ⚪ pendiente | — |
| Ensamblador | ⚪ pendiente | — |
| Exactitud | ⚪ pendiente | Sin evaluación sobre el dataset |
| ESP32-S3 | ⚪ pendiente | — |

### MicroNets

#### `micronets-vww2-50`

| Dimensión | Estado | Evidencia |
|---|---|---|
| Archivo físico | ✅ validado | SHA-256 21d08651854c…, adquisición reproducible |
| Pesos entrenados | ✅ validado | entrenado (Wake Vision quality) |
| Arquitectura | ✅ validado | Secuencia de bloques contrastada a mano: Igual a la Figura 6(b) de MicroNets (VWW-2, MCU pequeña): conv 3×3×12, 19 IBN con sus filtros de expansión y compresión, residuales con relleno de canales, conv 1×1×128, AvgPool 2×2 y conv 1×1×2, con todas las dimensiones de tensor iguales |
| Matemática | 🟡 parcial | MAC 3143416 y parámetros sin referencia publicada contrastada |
| Grafo | 🟡 parcial | 76 operadores; plan del intérprete = flatbuffer; faltan offsets e interferencias |
| Memoria simulada | 🟡 parcial | Pico lógico y políticas simuladas; TinyEngine no admite el modelo |
| Validación Rust | ⛔ bloqueado | Ningún motor Rust probado lo carga (MicroFlow 89ad16d; tract-tflite 0.21.20 y 0.23.11) |
| Latencia | ⚪ pendiente | — |
| Memoria real | ⚪ pendiente | — |
| Kernels | ⚪ pendiente | — |
| Ensamblador | ⚪ pendiente | — |
| Exactitud | ⚪ pendiente | Sin evaluación sobre el dataset |
| ESP32-S3 | ⚪ pendiente | — |

#### `micronets-vww3-128`

| Dimensión | Estado | Evidencia |
|---|---|---|
| Archivo físico | ✅ validado | SHA-256 8f5a26865533…, adquisición reproducible |
| Pesos entrenados | ✅ validado | entrenado (Wake Vision quality) |
| Arquitectura | 🟡 parcial | Reconstrucción a nivel de grafo; falta contrastar con la arquitectura publicada |
| Matemática | 🟡 parcial | MAC 22565040 y parámetros sin referencia publicada contrastada |
| Grafo | 🟡 parcial | 76 operadores; plan del intérprete = flatbuffer; faltan offsets e interferencias |
| Memoria simulada | 🟡 parcial | Pico lógico y políticas simuladas; TinyEngine no admite el modelo |
| Validación Rust | ⛔ bloqueado | Ningún motor Rust probado lo carga (MicroFlow 89ad16d; tract-tflite 0.21.20 y 0.23.11) |
| Latencia | ⚪ pendiente | — |
| Memoria real | ⚪ pendiente | — |
| Kernels | ⚪ pendiente | — |
| Ensamblador | ⚪ pendiente | — |
| Exactitud | ⚪ pendiente | Sin evaluación sobre el dataset |
| ESP32-S3 | ⚪ pendiente | — |

#### `micronets-vww4-128`

| Dimensión | Estado | Evidencia |
|---|---|---|
| Archivo físico | ✅ validado | SHA-256 4153741f2fa0…, adquisición reproducible |
| Pesos entrenados | ✅ validado | entrenado (Wake Vision quality) |
| Arquitectura | 🟡 parcial | Reconstrucción a nivel de grafo; falta contrastar con la arquitectura publicada |
| Matemática | 🟡 parcial | MAC 18828800 y parámetros sin referencia publicada contrastada |
| Grafo | 🟡 parcial | 79 operadores; plan del intérprete = flatbuffer; faltan offsets e interferencias |
| Memoria simulada | 🟡 parcial | Pico lógico y políticas simuladas; TinyEngine no admite el modelo |
| Validación Rust | ⛔ bloqueado | Ningún motor Rust probado lo carga (MicroFlow 89ad16d; tract-tflite 0.21.20 y 0.23.11) |
| Latencia | ⚪ pendiente | — |
| Memoria real | ⚪ pendiente | — |
| Kernels | ⚪ pendiente | — |
| Ensamblador | ⚪ pendiente | — |
| Exactitud | ⚪ pendiente | Sin evaluación sobre el dataset |
| ESP32-S3 | ⚪ pendiente | — |

#### `micronets-vww2-oficial`

| Dimensión | Estado | Evidencia |
|---|---|---|
| Archivo físico | ✅ validado | SHA-256 0c295ece396e…, adquisición reproducible |
| Pesos entrenados | ✅ validado | entrenado (VWW) |
| Arquitectura | ✅ validado | Secuencia de bloques contrastada a mano: Igual a la Figura 6(b) de MicroNets (VWW-2, MCU pequeña): conv 3×3×12, 19 IBN con sus filtros de expansión y compresión, residuales con relleno de canales, conv 1×1×128, AvgPool 2×2 y conv 1×1×2, con todas las dimensiones de tensor iguales |
| Matemática | 🟡 parcial | No coincide al redondeo publicado: Mops 6.28683e+06 frente a 5.3e+06 |
| Grafo | 🟡 parcial | 71 operadores; plan del intérprete = flatbuffer; faltan offsets e interferencias |
| Memoria simulada | 🟡 parcial | Pico lógico y políticas simuladas; TinyEngine no admite el modelo |
| Validación Rust | ⛔ bloqueado | Ningún motor Rust probado lo carga (MicroFlow 89ad16d; tract-tflite 0.21.20 y 0.23.11) |
| Latencia | ⚪ pendiente | — |
| Memoria real | ⚪ pendiente | — |
| Kernels | ⚪ pendiente | — |
| Ensamblador | ⚪ pendiente | — |
| Exactitud | ⚪ pendiente | Sin evaluación sobre el dataset |
| ESP32-S3 | ⚪ pendiente | — |

#### `micronets-vww3-oficial`

| Dimensión | Estado | Evidencia |
|---|---|---|
| Archivo físico | ✅ validado | SHA-256 121956b236b8…, adquisición reproducible |
| Pesos entrenados | ✅ validado | entrenado (VWW) |
| Arquitectura | 🟡 parcial | 17 bloques, 8 residuales, 0 SE y campo receptivo reconstruidos; sin configuración oficial con la que contrastar |
| Matemática | 🟡 parcial | No coincide al redondeo publicado: Mops 4.51301e+07 frente a 4.52e+07 |
| Grafo | 🟡 parcial | 71 operadores; plan del intérprete = flatbuffer; faltan offsets e interferencias |
| Memoria simulada | 🟡 parcial | Pico lógico y políticas simuladas; TinyEngine no admite el modelo |
| Validación Rust | ⛔ bloqueado | Ningún motor Rust probado lo carga (MicroFlow 89ad16d; tract-tflite 0.21.20 y 0.23.11) |
| Latencia | ⚪ pendiente | — |
| Memoria real | ⚪ pendiente | — |
| Kernels | ⚪ pendiente | — |
| Ensamblador | ⚪ pendiente | — |
| Exactitud | ⚪ pendiente | Sin evaluación sobre el dataset |
| ESP32-S3 | ⚪ pendiente | — |

#### `micronets-vww4-oficial`

| Dimensión | Estado | Evidencia |
|---|---|---|
| Archivo físico | ✅ validado | SHA-256 5e76364e80c4…, adquisición reproducible |
| Pesos entrenados | ✅ validado | entrenado (VWW) |
| Arquitectura | 🟡 parcial | 17 bloques, 5 residuales, 0 SE y campo receptivo reconstruidos; sin configuración oficial con la que contrastar |
| Matemática | ✅ validado | Coincide al redondeo publicado: Mops 3.76576e+07 frente a 3.77e+07 |
| Grafo | 🟡 parcial | 74 operadores; plan del intérprete = flatbuffer; faltan offsets e interferencias |
| Memoria simulada | 🟡 parcial | Pico lógico y políticas simuladas; TinyEngine no admite el modelo |
| Validación Rust | ⛔ bloqueado | Ningún motor Rust probado lo carga (MicroFlow 89ad16d; tract-tflite 0.21.20 y 0.23.11) |
| Latencia | ⚪ pendiente | — |
| Memoria real | ⚪ pendiente | — |
| Kernels | ⚪ pendiente | — |
| Ensamblador | ⚪ pendiente | — |
| Exactitud | ⚪ pendiente | Sin evaluación sobre el dataset |
| ESP32-S3 | ⚪ pendiente | — |

### MobileNetV2

#### `mobilenetv2-wv`

| Dimensión | Estado | Evidencia |
|---|---|---|
| Archivo físico | ✅ validado | SHA-256 865e1b04e0c8…, adquisición reproducible |
| Pesos entrenados | ✅ validado | entrenado (Wake Vision quality) |
| Arquitectura | 🟡 parcial | 17 bloques, 11 residuales, 0 SE y campo receptivo reconstruidos; sin configuración oficial con la que contrastar |
| Matemática | 🟡 parcial | MAC 35923872 y parámetros sin referencia publicada contrastada |
| Grafo | 🟡 parcial | 72 operadores; plan del intérprete = flatbuffer; faltan offsets e interferencias |
| Memoria simulada | 🟡 parcial | Pico lógico y políticas simuladas; TinyEngine no admite el modelo |
| Validación Rust | ⛔ bloqueado | Ningún motor Rust probado lo carga (MicroFlow 89ad16d; tract-tflite 0.21.20 y 0.23.11) |
| Latencia | ⚪ pendiente | — |
| Memoria real | ⚪ pendiente | — |
| Kernels | ⚪ pendiente | — |
| Ensamblador | ⚪ pendiente | — |
| Exactitud | ⚪ pendiente | Sin evaluación sobre el dataset |
| ESP32-S3 | ⚪ pendiente | — |

### Nano-U

#### `nanou-botanicgarden`

| Dimensión | Estado | Evidencia |
|---|---|---|
| Archivo físico | ✅ validado | SHA-256 9a37bf944462…, adquisición reproducible |
| Pesos entrenados | ✅ validado | entrenado (por confirmar dataset) |
| Arquitectura | ✅ validado | Secuencia de bloques contrastada a mano: Igual a create_nano_u (upstream/Nano-U@db997ca, src/nanou/architectures.py) con el preset del paper (filters [4, 8, 16], bottleneck 16): dos DW-sep por etapa, MaxPool 2×2, 2×2 y 3×2, UpSampling 3×2, 2 y 2, decoder 16, 8 y 4 y salida 1×1 de 4→1 en logits. La Tabla I del paper difiere en los canales del decoder (16→8, 8→4, 4→1) |
| Matemática | ✅ validado | Coincide al redondeo publicado: parametros 3357 frente a 3357 |
| Grafo | 🟡 parcial | 35 operadores; plan del intérprete = flatbuffer; faltan offsets e interferencias |
| Memoria simulada | 🟡 parcial | Pico lógico y políticas simuladas; TinyEngine no admite el modelo |
| Validación Rust | 🟡 parcial | tract-tflite 0.23.11 ejecuta el modelo pero difiere de TFLite: redondeo de la recuantización (ver validacion-rust-tflite.md) |
| Latencia | ⚪ pendiente | — |
| Memoria real | ⚪ pendiente | — |
| Kernels | ⚪ pendiente | — |
| Ensamblador | ⚪ pendiente | — |
| Exactitud | ⚪ pendiente | Sin evaluación sobre el dataset |
| ESP32-S3 | ⚪ pendiente | — |

#### `nanou-tinyagri`

| Dimensión | Estado | Evidencia |
|---|---|---|
| Archivo físico | ✅ validado | SHA-256 49d2036350e3…, adquisición reproducible |
| Pesos entrenados | ✅ validado | entrenado (por confirmar dataset) |
| Arquitectura | ✅ validado | Secuencia de bloques contrastada a mano: Igual a create_nano_u (upstream/Nano-U@db997ca, src/nanou/architectures.py) con el preset del paper (filters [4, 8, 16], bottleneck 16): dos DW-sep por etapa, MaxPool 2×2, 2×2 y 3×2, UpSampling 3×2, 2 y 2, decoder 16, 8 y 4 y salida 1×1 de 4→1 en logits. La Tabla I del paper difiere en los canales del decoder (16→8, 8→4, 4→1) |
| Matemática | ✅ validado | Coincide al redondeo publicado: parametros 3357 frente a 3357 |
| Grafo | 🟡 parcial | 35 operadores; plan del intérprete = flatbuffer; faltan offsets e interferencias |
| Memoria simulada | 🟡 parcial | Pico lógico y políticas simuladas; TinyEngine no admite el modelo |
| Validación Rust | 🟡 parcial | tract-tflite 0.23.11 ejecuta el modelo pero difiere de TFLite: redondeo de la recuantización (ver validacion-rust-tflite.md) |
| Latencia | ⚪ pendiente | — |
| Memoria real | ⚪ pendiente | — |
| Kernels | ⚪ pendiente | — |
| Ensamblador | ⚪ pendiente | — |
| Exactitud | ⚪ pendiente | Sin evaluación sobre el dataset |
| ESP32-S3 | ⚪ pendiente | — |

### Referencia (MCUNet)

#### `mbv2-w035-r144`

| Dimensión | Estado | Evidencia |
|---|---|---|
| Archivo físico | ✅ validado | SHA-256 00c87d2a5f2d…, adquisición reproducible |
| Pesos entrenados | ✅ validado | entrenado (ImageNet) |
| Arquitectura | ✅ validado | Secuencia de 20 unidades igual a la configuración JSON oficial mbv2-w0.35-r144_imagenet (reconstruccion-arquitecturas) |
| Matemática | ✅ validado | Coincide al redondeo publicado: MAC 2.34992e+07 frente a 2.35e+07; parametros_pytorch_desde_json 750280 frente a 750000 |
| Grafo | 🟡 parcial | 117 operadores; plan del intérprete = flatbuffer; faltan offsets e interferencias |
| Memoria simulada | ✅ validado | Simulación = arena real de TinyEngine (290304 B) |
| Validación Rust | ⛔ bloqueado | Ningún motor Rust probado lo carga (MicroFlow 89ad16d; tract-tflite 0.21.20 y 0.23.11) |
| Latencia | ⚪ pendiente | — |
| Memoria real | ⚪ pendiente | — |
| Kernels | ⚪ pendiente | — |
| Ensamblador | ⚪ pendiente | — |
| Exactitud | ⚪ pendiente | Sin evaluación sobre el dataset |
| ESP32-S3 | ⚪ pendiente | — |

#### `proxyless-w03-r176`

| Dimensión | Estado | Evidencia |
|---|---|---|
| Archivo físico | ✅ validado | SHA-256 8cfa09445a43…, adquisición reproducible |
| Pesos entrenados | ✅ validado | entrenado (ImageNet) |
| Arquitectura | ✅ validado | Secuencia de 23 unidades igual a la configuración JSON oficial proxyless-w0.3-r176_imagenet (reconstruccion-arquitecturas) |
| Matemática | ✅ validado | Coincide al redondeo publicado: MAC 3.82822e+07 frente a 3.83e+07; parametros_pytorch_desde_json 754280 frente a 750000 |
| Grafo | 🟡 parcial | 138 operadores; plan del intérprete = flatbuffer; faltan offsets e interferencias |
| Memoria simulada | ✅ validado | Simulación = arena real de TinyEngine (247808 B) |
| Validación Rust | ⛔ bloqueado | Ningún motor Rust probado lo carga (MicroFlow 89ad16d; tract-tflite 0.21.20 y 0.23.11) |
| Latencia | ⚪ pendiente | — |
| Memoria real | ⚪ pendiente | — |
| Kernels | ⚪ pendiente | — |
| Ensamblador | ⚪ pendiente | — |
| Exactitud | ⚪ pendiente | Sin evaluación sobre el dataset |
| ESP32-S3 | ⚪ pendiente | — |

### STYOLO / STResNet

#### `styolo-stresnet`

| Dimensión | Estado | Evidencia |
|---|---|---|
| Archivo físico | ⛔ bloqueado | Licencia SLA0044, cláusula 4: solo dispositivos ST |
| Pesos entrenados | ⛔ bloqueado | Licencia SLA0044, cláusula 4: solo dispositivos ST |
| Arquitectura | ⚪ pendiente | Análisis permitido a partir del artículo (arXiv:2601.05364) |
| Matemática | ⛔ bloqueado | Licencia SLA0044, cláusula 4: solo dispositivos ST |
| Grafo | ⛔ bloqueado | Licencia SLA0044, cláusula 4: solo dispositivos ST |
| Memoria simulada | ⛔ bloqueado | Licencia SLA0044, cláusula 4: solo dispositivos ST |
| Validación Rust | ⛔ bloqueado | Licencia SLA0044, cláusula 4: solo dispositivos ST |
| Latencia | ⛔ bloqueado | Licencia SLA0044, cláusula 4: solo dispositivos ST |
| Memoria real | ⛔ bloqueado | Licencia SLA0044, cláusula 4: solo dispositivos ST |
| Kernels | ⛔ bloqueado | Licencia SLA0044, cláusula 4: solo dispositivos ST |
| Ensamblador | ⛔ bloqueado | Licencia SLA0044, cláusula 4: solo dispositivos ST |
| Exactitud | ⛔ bloqueado | Licencia SLA0044, cláusula 4: solo dispositivos ST |
| ESP32-S3 | ⛔ bloqueado | Licencia SLA0044, cláusula 4: solo dispositivos ST |

### TinyissimoYOLO

#### `tinyissimo-v8`

| Dimensión | Estado | Evidencia |
|---|---|---|
| Archivo físico | ✅ validado | ONNX regenerado desde el YAML oficial; SHA-256 en el manifiesto |
| Pesos entrenados | ⛔ bloqueado | No hay pesos publicados; pesos aleatorios |
| Arquitectura | ✅ validado | PR #44: reconstrucción YAML→ONNX verificada |
| Matemática | ✅ validado | PR #44: 839 392 parámetros y 44 901 120 MAC de convolución |
| Grafo | ✅ validado | PR #44/#45: 313 nodos ONNX; 547 nodos de Tract, 435 evaluados |
| Memoria simulada | ✅ validado | PR #47: arena CP-SAT de 786 432 B con óptimo certificado |
| Validación Rust | ✅ validado | PR #41/#42/#45: 8064 valores y 128/128 intermedias dentro de tolerancia (Tract) |
| Latencia | 🟡 parcial | PR #45 y perfil sin instrumentar (ETW y muestreador propio, núcleo P): solo host x86-64 |
| Memoria real | 🟡 parcial | Heap de host (PR #45), fallos de página y VirtualAlloc exactos por ETW; no es RAM del MCU |
| Kernels | 🟡 parcial | Kernels x86-64 ejecutados identificados por muestreo (fma_mmm 16x6, 24x4, 8x8 y fma_sigmoid) |
| Ensamblador | 🟡 parcial | Bucles internos AVX2/FMA desensamblados con Capstone; falta ELF Xtensa LX7 |
| Exactitud | ⛔ bloqueado | Sin pesos entrenados |
| ESP32-S3 | ⚪ pendiente | Sin binario Xtensa ni medición física |

#### `tinyissimo-v1`

| Dimensión | Estado | Evidencia |
|---|---|---|
| Archivo físico | ✅ validado | ONNX regenerado (semilla 42); SHA-256 en el manifiesto |
| Pesos entrenados | ⛔ bloqueado | No hay pesos publicados; pesos aleatorios |
| Arquitectura | ✅ validado | PR #46: reconstrucción desde el código oficial |
| Matemática | 🟡 parcial | PR #46: pico lógico; faltan ecuaciones por bloque |
| Grafo | 🟡 parcial | Grafo ONNX (PR #46) y grafo optimizado de Tract volcado; falta su análisis por bloque |
| Memoria simulada | 🟡 parcial | PR #46: pico lógico de activaciones; falta la arena |
| Validación Rust | ✅ validado | PR #46: 17 664 valores dentro de tolerancia (pesos aleatorios) |
| Latencia | 🟡 parcial | Perfil sin instrumentar en host (ETW y muestreador propio, núcleo P) |
| Memoria real | 🟡 parcial | Fallos de página y VirtualAlloc exactos en host; no es RAM del MCU |
| Kernels | 🟡 parcial | Kernels x86-64 ejecutados identificados por muestreo |
| Ensamblador | 🟡 parcial | Bucles internos AVX2/FMA desensamblados; falta Xtensa LX7 |
| Exactitud | ⛔ bloqueado | Sin pesos entrenados |
| ESP32-S3 | ⚪ pendiente | — |

#### `tinyissimo-v1-small`

| Dimensión | Estado | Evidencia |
|---|---|---|
| Archivo físico | ✅ validado | ONNX regenerado (semilla 42); SHA-256 en el manifiesto |
| Pesos entrenados | ⛔ bloqueado | No hay pesos publicados; pesos aleatorios |
| Arquitectura | ✅ validado | PR #46: reconstrucción desde el código oficial |
| Matemática | 🟡 parcial | PR #46: pico lógico; faltan ecuaciones por bloque |
| Grafo | 🟡 parcial | Grafo ONNX (PR #46) y grafo optimizado de Tract volcado; falta su análisis por bloque |
| Memoria simulada | 🟡 parcial | PR #46: pico lógico de activaciones; falta la arena |
| Validación Rust | ✅ validado | PR #46: 17 664 valores dentro de tolerancia (pesos aleatorios) |
| Latencia | 🟡 parcial | Perfil sin instrumentar en host (ETW y muestreador propio, núcleo P) |
| Memoria real | 🟡 parcial | Fallos de página y VirtualAlloc exactos en host; no es RAM del MCU |
| Kernels | 🟡 parcial | Kernels x86-64 ejecutados identificados por muestreo |
| Ensamblador | 🟡 parcial | Bucles internos AVX2/FMA desensamblados; falta Xtensa LX7 |
| Exactitud | ⛔ bloqueado | Sin pesos entrenados |
| ESP32-S3 | ⚪ pendiente | — |

#### `tinyissimo-v5`

| Dimensión | Estado | Evidencia |
|---|---|---|
| Archivo físico | ✅ validado | ONNX regenerado (semilla 42); SHA-256 en el manifiesto |
| Pesos entrenados | ⛔ bloqueado | No hay pesos publicados; pesos aleatorios |
| Arquitectura | ✅ validado | PR #46: reconstrucción desde el código oficial |
| Matemática | 🟡 parcial | PR #46: pico lógico; faltan ecuaciones por bloque |
| Grafo | 🟡 parcial | Grafo ONNX (PR #46) y grafo optimizado de Tract volcado; falta su análisis por bloque |
| Memoria simulada | 🟡 parcial | PR #46: pico lógico de activaciones; falta la arena |
| Validación Rust | ✅ validado | PR #46: 17 664 valores dentro de tolerancia (pesos aleatorios) |
| Latencia | 🟡 parcial | Perfil sin instrumentar en host (ETW y muestreador propio, núcleo P) |
| Memoria real | 🟡 parcial | Fallos de página y VirtualAlloc exactos en host; no es RAM del MCU |
| Kernels | 🟡 parcial | Kernels x86-64 ejecutados identificados por muestreo |
| Ensamblador | 🟡 parcial | Bucles internos AVX2/FMA desensamblados; falta Xtensa LX7 |
| Exactitud | ⛔ bloqueado | Sin pesos entrenados |
| ESP32-S3 | ⚪ pendiente | — |

### Wake Vision (comunidad)

#### `wv-anas-benalla`

| Dimensión | Estado | Evidencia |
|---|---|---|
| Archivo físico | ✅ validado | SHA-256 7fc9d7390b59…, adquisición reproducible |
| Pesos entrenados | ✅ validado | entrenado (Wake Vision quality) |
| Arquitectura | 🟡 parcial | Reconstrucción a nivel de grafo; falta contrastar con la arquitectura publicada |
| Matemática | 🟡 parcial | MAC 4882640 y parámetros sin referencia publicada contrastada |
| Grafo | 🟡 parcial | 33 operadores; plan del intérprete = flatbuffer; faltan offsets e interferencias |
| Memoria simulada | 🟡 parcial | Pico lógico y políticas simuladas; TinyEngine no admite el modelo |
| Validación Rust | ⛔ bloqueado | Ningún motor Rust probado lo carga (MicroFlow 89ad16d; tract-tflite 0.21.20 y 0.23.11) |
| Latencia | ⚪ pendiente | — |
| Memoria real | ⚪ pendiente | — |
| Kernels | ⚪ pendiente | — |
| Ensamblador | ⚪ pendiente | — |
| Exactitud | ⚪ pendiente | Sin evaluación sobre el dataset |
| ESP32-S3 | ⚪ pendiente | — |

#### `wv-apighetti`

| Dimensión | Estado | Evidencia |
|---|---|---|
| Archivo físico | ✅ validado | SHA-256 76f0a84c52e3…, adquisición reproducible |
| Pesos entrenados | ✅ validado | entrenado (Wake Vision quality) |
| Arquitectura | 🟡 parcial | Reconstrucción a nivel de grafo; falta contrastar con la arquitectura publicada |
| Matemática | 🟡 parcial | MAC 628109 y parámetros sin referencia publicada contrastada |
| Grafo | 🟡 parcial | 14 operadores; plan del intérprete = flatbuffer; faltan offsets e interferencias |
| Memoria simulada | 🟡 parcial | Pico lógico y políticas simuladas; TinyEngine no admite el modelo |
| Validación Rust | ⛔ bloqueado | Ningún motor Rust probado lo carga (MicroFlow 89ad16d; tract-tflite 0.21.20 y 0.23.11) |
| Latencia | ⚪ pendiente | — |
| Memoria real | ⚪ pendiente | — |
| Kernels | ⚪ pendiente | — |
| Ensamblador | ⚪ pendiente | — |
| Exactitud | ⚪ pendiente | Sin evaluación sobre el dataset |
| ESP32-S3 | ⚪ pendiente | — |

#### `wv-benx13`

| Dimensión | Estado | Evidencia |
|---|---|---|
| Archivo físico | ✅ validado | SHA-256 d16b388861bf…, adquisición reproducible |
| Pesos entrenados | ✅ validado | entrenado (Wake Vision quality) |
| Arquitectura | 🟡 parcial | Reconstrucción a nivel de grafo; falta contrastar con la arquitectura publicada |
| Matemática | 🟡 parcial | MAC 1674512 y parámetros sin referencia publicada contrastada |
| Grafo | 🟡 parcial | 40 operadores; plan del intérprete = flatbuffer; faltan offsets e interferencias |
| Memoria simulada | ✅ validado | Simulación = arena real de TinyEngine (27648 B) |
| Validación Rust | ⛔ bloqueado | Ningún motor Rust probado lo carga (MicroFlow 89ad16d; tract-tflite 0.21.20 y 0.23.11) |
| Latencia | ⚪ pendiente | — |
| Memoria real | ⚪ pendiente | — |
| Kernels | ⚪ pendiente | — |
| Ensamblador | ⚪ pendiente | — |
| Exactitud | ⚪ pendiente | Sin evaluación sobre el dataset |
| ESP32-S3 | ⚪ pendiente | — |

#### `wv-cezar`

| Dimensión | Estado | Evidencia |
|---|---|---|
| Archivo físico | ✅ validado | SHA-256 6387126b7f7d…, adquisición reproducible |
| Pesos entrenados | ✅ validado | entrenado (Wake Vision quality) |
| Arquitectura | 🟡 parcial | Reconstrucción a nivel de grafo; falta contrastar con la arquitectura publicada |
| Matemática | 🟡 parcial | MAC 20220128 y parámetros sin referencia publicada contrastada |
| Grafo | 🟡 parcial | 22 operadores; plan del intérprete = flatbuffer; faltan offsets e interferencias |
| Memoria simulada | 🟡 parcial | Pico lógico y políticas simuladas; TinyEngine no admite el modelo |
| Validación Rust | ⛔ bloqueado | Ningún motor Rust probado lo carga (MicroFlow 89ad16d; tract-tflite 0.21.20 y 0.23.11) |
| Latencia | ⚪ pendiente | — |
| Memoria real | ⚪ pendiente | — |
| Kernels | ⚪ pendiente | — |
| Ensamblador | ⚪ pendiente | — |
| Exactitud | ⚪ pendiente | Sin evaluación sobre el dataset |
| ESP32-S3 | ⚪ pendiente | — |

#### `wv-mohammad-hallaq`

| Dimensión | Estado | Evidencia |
|---|---|---|
| Archivo físico | ✅ validado | SHA-256 cbd8529df6d6…, adquisición reproducible |
| Pesos entrenados | ✅ validado | entrenado (Wake Vision quality) |
| Arquitectura | 🟡 parcial | Reconstrucción a nivel de grafo; falta contrastar con la arquitectura publicada |
| Matemática | 🟡 parcial | MAC 3818358 y parámetros sin referencia publicada contrastada |
| Grafo | 🟡 parcial | 66 operadores; plan del intérprete = flatbuffer; faltan offsets e interferencias |
| Memoria simulada | ✅ validado | Simulación = arena real de TinyEngine (76800 B) |
| Validación Rust | ⛔ bloqueado | Ningún motor Rust probado lo carga (MicroFlow 89ad16d; tract-tflite 0.21.20 y 0.23.11) |
| Latencia | ⚪ pendiente | — |
| Memoria real | ⚪ pendiente | — |
| Kernels | ⚪ pendiente | — |
| Ensamblador | ⚪ pendiente | — |
| Exactitud | ⚪ pendiente | Sin evaluación sobre el dataset |
| ESP32-S3 | ⚪ pendiente | — |

#### `wv-samy`

| Dimensión | Estado | Evidencia |
|---|---|---|
| Archivo físico | ✅ validado | SHA-256 318be1ec0712…, adquisición reproducible |
| Pesos entrenados | ✅ validado | entrenado (Wake Vision quality) |
| Arquitectura | 🟡 parcial | Reconstrucción a nivel de grafo; falta contrastar con la arquitectura publicada |
| Matemática | 🟡 parcial | MAC 5588880 y parámetros sin referencia publicada contrastada |
| Grafo | 🟡 parcial | 14 operadores; plan del intérprete = flatbuffer; faltan offsets e interferencias |
| Memoria simulada | ✅ validado | Simulación = arena real de TinyEngine (70400 B) |
| Validación Rust | ⛔ bloqueado | Ningún motor Rust probado lo carga (MicroFlow 89ad16d; tract-tflite 0.21.20 y 0.23.11) |
| Latencia | ⚪ pendiente | — |
| Memoria real | ⚪ pendiente | — |
| Kernels | ⚪ pendiente | — |
| Ensamblador | ⚪ pendiente | — |
| Exactitud | ⚪ pendiente | Sin evaluación sobre el dataset |
| ESP32-S3 | ⚪ pendiente | — |

#### `wv-ymac`

| Dimensión | Estado | Evidencia |
|---|---|---|
| Archivo físico | ✅ validado | SHA-256 6a62d6cfd2d9…, adquisición reproducible |
| Pesos entrenados | ✅ validado | entrenado (Wake Vision quality) |
| Arquitectura | 🟡 parcial | Reconstrucción a nivel de grafo; falta contrastar con la arquitectura publicada |
| Matemática | 🟡 parcial | MAC 382611 y parámetros sin referencia publicada contrastada |
| Grafo | 🟡 parcial | 22 operadores; plan del intérprete = flatbuffer; faltan offsets e interferencias |
| Memoria simulada | ✅ validado | Simulación = arena real de TinyEngine (27500 B) |
| Validación Rust | ⛔ bloqueado | Ningún motor Rust probado lo carga (MicroFlow 89ad16d; tract-tflite 0.21.20 y 0.23.11) |
| Latencia | ⚪ pendiente | — |
| Memoria real | ⚪ pendiente | — |
| Kernels | ⚪ pendiente | — |
| Ensamblador | ⚪ pendiente | — |
| Exactitud | ⚪ pendiente | Sin evaluación sobre el dataset |
| ESP32-S3 | ⚪ pendiente | — |
