---
date: 2026-12-05
---

# VGG-Tiny y MobileNet-Tiny de MCU-MixQ: el código público no es la red del paper

**Objetivo.** Reconstruir las arquitecturas (etapas A y B) de VGG-Tiny y MobileNet-Tiny del paper #17, MCU-MixQ (Issue #6). Lo hizo el agente de apoyo (1chan) el 5 de diciembre de 2026. Detalle en [Reconstrucción de arquitecturas directas, §7](../../model-analysis/reconstruccion-arquitecturas-directas.md).

<!-- more -->

**Pasos.**

1. El repositorio anónimo que cita el paper carga su contenido con JavaScript. Su API responde con un 302 a `github.com/blacknickwield/MCU-MixQ`, que se leyó con `gh api` (commit `88dfff9d`, sin licencia: solo análisis).
2. Se leyeron `MCU-MixQ/nas/model.py` y `search.py`, y se reconstruyó `MixQTinyVGG` en `scripts/vision/reconstruir_faltantes.py`.
3. Se renderizó la Tabla I del paper (pág. 8) para leerla sin la desalineación de la extracción de texto.
4. Se actualizó la fila #17 del universo de arquitecturas y se regeneró con `scripts/literature/universo_arquitecturas.py`.

**Resultados.**

- `MixQTinyVGG` (CIFAR-10, 32×32) tiene 1 185 482 parámetros, 152,8 M MAC y un pico INT8 de 128 KiB.
- La VGG-Tiny de la Tabla I (TinyEngine, 8 bits) declara 584,65 KB de Flash, un pico de 51,93 KB y 3,7 M ciclos.
- Son incompatibles: los pesos no caben, el pico es mayor que el declarado y harían falta 41 MAC por ciclo.
- MobileNet-Tiny no está en el repositorio.
- Estado: no reproducido.

**Nota.** Al regenerar el universo se actualiza también la columna `estado_ingenieria_inversa` de 7 filas, que estaba desfasada desde que se integró el PR #57.

**Limitaciones.** Solo cuentan los artefactos públicos. Si los autores publicaran la configuración desplegada, habría que repetir el contraste.
