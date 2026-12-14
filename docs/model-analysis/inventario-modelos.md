# Inventario físico de modelos

**Fecha:** 4 de diciembre de 2026. **Autor:** el agente de apoyo, por encargo del equipo. **Issue:** #5.

## Objetivo y método

El objetivo es comprobar que cada modelo de estudio está realmente en el laboratorio. Que exista un repositorio, un enlace o un CSV no basta.

- **Registro curado:** `results/modelos/inventario-modelos/registro.csv`. Recoge familia, variante, arquitectura, ruta relativa al laboratorio, URL oficial, commit, licencias y estado de entrenamiento.
- **Manifiesto:** `scripts/vision/inventariar_modelos.py` (entorno `.reverse-venv`) genera `manifiesto.csv`. Para cada archivo registra:
    - Tamaño y SHA-256 recalculado.
    - Firma binaria: `TFL3` para TFLite, protobuf para ONNX y la cabecera `version https://git-lfs` para un puntero LFS.
    - dtype y forma de entradas y salidas.
    - Histograma de operadores, dtypes de pesos y activaciones, y cuantización por canal o por tensor.
- **Contraste con el PR #48:** el manifiesto se compara con `procedencia.csv` del PR #48, recuperado del commit `a19021f` sin restaurarlo en la rama.

## Resultados

| Estado | Modelos |
|---|---|
| Archivo real verificado | 39 (35 TFLite y 4 ONNX) |
| Puntero LFS sin contenido | 0 |
| Sin artefacto ejecutable | 2 familias: MCUBench y STYOLO/STResNet |
| SHA-256 distinto del PR #48 | 0 de 35 |

| Interfaz (entrada/salida) | Modelos | Origen |
|---|---|---|
| UINT8 | 17 | model zoo de Wake Vision (incluye las copias reentrenadas de MCUNet y MicroNets) |
| INT8 | 15 | publicación de MCUNet, ML-zoo y Nano-U |
| FLOAT32 con `QUANTIZE`/`DEQUANTIZE` internos | 3 | `tinyengine/assets` |
| FP32 (ONNX) | 4 | TinyissimoYOLO V8, V1, V1-small y V5, con pesos aleatorios |

Los pesos de los 35 TFLite están cuantizados a INT8 con escalas por canal en las convoluciones. ColabNAS y los envíos de la comunidad de Wake Vision mezclan además tensores por tensor.

**Mismo modelo, artefactos distintos.** `tinyengine-vww` y `mcunet-vww1-oficial` contienen la misma red (mcunet-5fps_vww), pero no son el mismo archivo:

| Artefacto | Operadores | `PAD` | Interfaz |
|---|---|---|---|
| `tinyengine-vww` | 63 | 4 | FLOAT32 |
| `mcunet-vww1-oficial` | 101 | 45 | INT8 |

El planificador de TinyEngine produce el mismo plan para ambos (ver [auditoría de políticas](auditoria-politicas-memoria.md)). Aun así, cualquier comparación debe indicar qué artefacto se usa.

## Adquisición reproducible

`scripts/vision/adquirir_modelos.py` descarga cada TFLite de su fuente oficial fijada y verifica tamaño y SHA-256 contra el manifiesto. Un archivo que no coincide no se guarda.

| Fuente | Método |
|---|---|
| Wake Vision `bab1ce4`, TinyEngine `47bb283` y Nano-U `db997ca` | `raw.githubusercontent.com` en el commit fijado (ninguno de esos archivos usa LFS) |
| MCUNet | URL de publicación de `hanlab18.mit.edu`, enlazada desde `mit-han-lab/mcunet` |
| MicroNets | API batch de Git LFS con el OID del puntero del commit `fec0bb5`. El repositorio se trasladó de `ARM-software/ML-zoo` a `Arm-Examples/ML-zoo` (redirección 307 comprobada el 2026-12-04) |

**Prueba completa en un directorio vacío:**

1. La primera ejecución descargó y verificó 30 modelos y se detuvo por esa redirección.
2. Tras usar la URL nueva, la segunda completó los 5 restantes.

En total, 35 de 35 modelos tienen el mismo SHA-256 que el laboratorio. La salida está en `results/modelos/inventario-modelos/adquisicion-prueba.txt`. No se alteraron los 562 borrados preparados de `upstream/ML-zoo`.

## Licencias y redistribución

| Familia | Licencia del código | Pesos | Redistribución en este repositorio |
|---|---|---|---|
| Wake Vision (ColabNAS, comunidad, copias reentrenadas) | Apache-2.0 | `model_zoo` del mismo repositorio | Permitida (Apache-2.0); no se suben pesos sin decisión del equipo |
| MCUNet (publicación oficial) | MIT (`mit-han-lab/mcunet`) | Sin licencia explícita para los pesos | **Por verificar** |
| TinyEngine (`assets`) | MIT | En el repositorio MIT | Permitida |
| MicroNets (ML-zoo) | Apache-2.0 | Apache-2.0 | Permitida |
| Nano-U | MIT o Apache-2.0, a elección | En el repositorio | Permitida |
| TinyissimoYOLO | **Sin `LICENSE`** en `ETH-PBL/TinyissimoYOLO@19bea4b` (la API de GitHub da `license: null`); el código deriva de Ultralytics, cuyos archivos llevan la cabecera AGPL-3.0 | No hay pesos publicados; usamos pesos aleatorios propios | **No**: licencia sin aclarar. Los ONNX se regeneran con los scripts de los PR #41 y #46 y no se versionan |
| STYOLO/STResNet | SLA0044 | Cláusula 4: solo dispositivos de STMicroelectronics | **No se descargan** |

Los ONNX de V1, V1-small y V5 estaban en un directorio temporal. Se copiaron a `NEUROYAMS-LAB/modelos-generados/tinyissimo/`, fuera del repositorio, con los mismos SHA-256 que registra el PR #46.

## MCUBench: nueva verificación

- El artículo (arXiv:2409.18866) solo enlaza `github.com/Deeplite/deeplite-torch-zoo`, que ya no existe.
- Software Heritage responde `NotFoundExc` para ese origen.
- La consulta a Wayback Machine devolvió un error 502 el 2026-12-04, así que queda sin resolver.
- No se usa ningún sustituto: MCUBench se estudia solo como evidencia bibliográfica y sus resultados no se atribuyen a otros modelos.

## Limitaciones

- **Licencias:** se registran según la licencia declarada en cada repositorio, sin interpretación jurídica.
- **Estado de entrenamiento:** el dataset de entrenamiento de Nano-U y de los modelos de TinyEngine se marca como «por confirmar», porque no se ha contrastado con su documentación.
- **Estado de cada modelo:** ver [Estado de los modelos](estado-modelos.md).
