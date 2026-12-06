# Estado de los modelos

**Fecha:** 4 de diciembre de 2026. **Generado por:** `scripts/vision/estado_modelos.py`. **Datos:** `results/inventario-modelos/estado-modelos.csv`.

**[Abrir la matriz interactiva por modelo](../dashboards/estado-modelos.html)**: se puede filtrar por familia y por estado, y al pasar el cursor por una celda se ve su evidencia.

## Criterios

| Estado | Significado |
|---|---|
| validado | Comprobado contra una referencia independiente: tabla publicada, otro runtime o el planificador real. |
| parcial | Hay análisis o medición, pero incompletos o solo en host x86-64. |
| pendiente | Sin trabajo aún. |
| bloqueado | Impedido por falta de artefacto, de pesos o de licencia. |
| no aplicable | No corresponde a ese modelo. |

Generar CSV de operadores no basta para marcar «validado». Una medición en host nunca se cuenta como medición en el ESP32-S3.

## Resumen por familia

| Familia | Modelos | Archivo | Pesos entr. | Arquitectura | Matemática | Grafo | Memoria sim. | Rust | Latencia | Memoria real | Kernels | Ensamblador | Exactitud | ESP32-S3 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| TinyissimoYOLO | 4 | validado | bloqueado | validado | parcial 3 / validado 1 | parcial 3 / validado 1 | parcial 3 / validado 1 | validado | pendiente 3 / parcial 1 | pendiente 3 / parcial 1 | pendiente 3 / parcial 1 | pendiente 3 / parcial 1 | bloqueado | pendiente |
| ColabNAS | 3 | validado | validado | parcial | parcial | parcial | parcial | bloqueado | pendiente | pendiente | pendiente | pendiente | pendiente | pendiente |
| MCUNet | 13 | validado | validado | validado 12 / parcial 1 | validado 8 / parcial 5 | parcial | validado 10 / parcial 3 | bloqueado | pendiente | pendiente | pendiente | pendiente | pendiente | pendiente |
| MicroNets | 6 | validado | validado | parcial 4 / validado 2 | parcial 5 / validado 1 | parcial | parcial | bloqueado | pendiente | pendiente | pendiente | pendiente | pendiente | pendiente |
| MobileNetV2 | 1 | validado | validado | parcial | parcial | parcial | parcial | bloqueado | pendiente | pendiente | pendiente | pendiente | pendiente | pendiente |
| Wake Vision (comunidad) | 7 | validado | validado | parcial | parcial | parcial | validado 4 / parcial 3 | bloqueado | pendiente | pendiente | pendiente | pendiente | pendiente | pendiente |
| MCUNetV2 | 1 | validado | validado | parcial | parcial | parcial | validado | bloqueado | pendiente | pendiente | pendiente | pendiente | pendiente | pendiente |
| Referencia (MCUNet) | 2 | validado | validado | validado | validado | parcial | validado | bloqueado | pendiente | pendiente | pendiente | pendiente | pendiente | pendiente |
| Nano-U | 2 | validado | validado | validado | validado | parcial | parcial | parcial | pendiente | pendiente | pendiente | pendiente | pendiente | pendiente |
| MCUBench (benchmark) | 1 | bloqueado | bloqueado | bloqueado | parcial | bloqueado | bloqueado | bloqueado | bloqueado | bloqueado | bloqueado | bloqueado | bloqueado | bloqueado |
| STYOLO / STResNet | 1 | bloqueado | bloqueado | pendiente | bloqueado | bloqueado | bloqueado | bloqueado | bloqueado | bloqueado | bloqueado | bloqueado | bloqueado | bloqueado |

## Lectura

- **Memoria simulada validada:** las arenas de 17 TFLite coinciden byte a byte con el planificador real de TinyEngine ([auditoría](auditoria-politicas-memoria.md)). En V8, con la arena CP-SAT del PR #47.
- **Rust:** solo están validados TinyissimoYOLO V8 y las variantes V1, V1-small y V5, todos con pesos aleatorios. De los 35 TFLite entrenados, ninguno se valida: 33 no los carga ningún motor Rust probado y los 2 de Nano-U difieren por el redondeo de la recuantización ([validación en Rust](validacion-rust-tflite.md)).
- **Latencia, memoria real, kernels y ensamblador:** solo hay evidencia parcial en host x86-64, y solo para V8.
- **Exactitud y ESP32-S3:** pendientes o bloqueadas en todos los modelos.
