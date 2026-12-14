---
date: 2026-12-06
---

# Reconstrucción de las arquitecturas sin artefacto de los papers #6, #2 y #16

**Objetivo.** Completar las etapas A (arquitectura) y B (matemática) de las arquitecturas de los papers #6 (MCUNet), #2 (ESP32-CAM con MobileNetV1) y #16 (MCUNetV2) que no tenían artefacto. También se quería verificar si `tinyengine-mcunetv2-large` corresponde a alguna fila de #16. Lo ejecutó el agente de apoyo (1chan) el 6 de diciembre de 2026 (tarea 3 del usuario; Issue #6). Solo hay reconstrucción y contraste con cifras publicadas: no se entrenó, ni se simuló, ni se usó la placa. Detalle en la [reconstrucción de las arquitecturas directas, §7](../../model-analysis/reconstruccion-arquitecturas-directas.md#mcunet-mcunetv2-y-mobilenetv1-de-los-papers-6-16-y-2).

<!-- more -->

**Archivos.**

- `scripts/vision/reconstruir_faltantes.py`: nueva función `filas_6_2_16` y generadores de MobileNetV1 y MobileNetV2.
- `results/modelos/reconstruccion-arquitecturas/faltantes.csv`: 125 filas nuevas al final. Las 39 anteriores son idénticas, comprobado por prefijo.
- `scripts/literature/universo_arquitecturas.py`, más su CSV y su tabla regenerados.
- `docs/model-analysis/universo-arquitecturas.md` y `reconstruccion-arquitecturas-directas.md`.

**Pasos y comandos.**

1. Lectura de las tablas sobre la página renderizada: `pdftoppm -r 150 -f 8 -l 8 -png 06.pdf` y `-f 7 -l 10` de `16.pdf`.
2. #2: texto de Europe PMC (`literatura/texto-europepmc/02-PMC11945263.xml`). La Figura 12 se descargó del CDN de PMC al directorio temporal, sin copiarla al repositorio.
3. Catálogo de MobileNetV1 de la documentación de Edge Impulse, consultado el 2026-12-06.
4. Frase de la cabeza de YOLOv2 leída en el PDF de arXiv 1612.08242.
5. `python -I scripts/vision/reconstruir_faltantes.py --salida results/modelos/reconstruccion-arquitecturas`
6. `python -I scripts/literature/universo_arquitecturas.py`

**Resultados.**

- **Convención:** las «FLOPs» de la Tabla 5 de #6 son MAC. La Tabla 3 de #16 repite 34 M y 168 M bajo «MACs».
- **Validaciones:** el generador de MobileNetV2 reproduce el JSON `mbv2-w0.35-r144` y su README (0,75 M y 23,5 M). El de MobileNetV1 reproduce `person_detect` (210 706).
- **#6, MbV2 + YOLOv2 (0,87 M y 34 M):** con w = 0,5 a 128 y la 1×1 final de YOLOv2 salen 0,848 M y 33,86 M. Da 0,87 M solo si se cuentan las estadísticas de BN. **No determinado.**
- **#6, MCUNet + YOLOv2 (1,20 M y 168 M):** ningún backbone del zoo lo reproduce. **No reproducido.**
- **#16:** `tinyengine-mcunetv2-large` no es M4, porque sus pesos INT8 superan la Flash de 1010 kB. Tampoco reproduce H7 a 224 (216,8 M frente a 256 M MAC). Solo coincidiría a 240 px y contando los `MUL` del SE, dos supuestos sin fuente. Tampoco es el modelo VWW de la Figura 9. Ni el detector, ni L/S, ni VWW tienen configuración publicada: **no determinados.**
- **#2:** α no determinado. Edge Impulse ofrece hoy α ∈ {0,1; 0,2; 0,25} a 96×96. Se calculó la familia completa (de 0,1 a 1,0).

**Explicación técnica.** Los MAC a otra resolución se obtienen reescalando cada capa espacial de `capas.csv` por $\lceil r/s \rceil^2$, donde $s$ es el stride acumulado. Las 1×1 sobre un solo píxel (SE y FC) no cambian. No hay código Rust en este trabajo.

**Decisiones.**

- No se elige ningún candidato. Cuando una coincidencia exige supuestos que ninguna fuente fija, como la convención de recuento o la resolución, se declara «no determinado».
- El universo marcaba solo MCUNetV2-L en la Tabla 4. Se añadió MCUNetV2-S, que está en la misma tabla.

**Limitaciones.** Los candidatos son familias calculadas, no arquitecturas identificadas. El catálogo de Edge Impulse puede haber cambiado desde el experimento de #2. La lectura de la Figura 12 (220–228 ms) es aproximada.

**Próximos pasos.**

- Pedir el α a los autores de #2, o medir los tres candidatos con el mismo SDK.
- Buscar configuraciones de MCUNetV2 en material suplementario o en versiones posteriores de TinyEngine.
