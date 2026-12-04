---
date: 2026-12-04
---

# Ingeniería inversa de 35 modelos TinyAI en TFLite

**Objetivo.** Generalizar la metodología aplicada a TinyissimoYOLO V8 a los demás candidatos de la Fase 3 (Issues #6, #7 y #15). El trabajo lo hizo Claude Code el 4 de diciembre de 2026. Detalle en [Ingeniería inversa de modelos TinyAI en TFLite](../../model-analysis/tinyai-tflite.md).

<!-- more -->

**Pasos.**

1. Se escribió `scripts/vision/analizar_tflite.py`, que lee el flatbuffer con `tensorflow.lite.tools.flatbuffer_utils` y el esquema `schema_py_generated` de TF 2.15.1.
2. Se analizaron los 22 TFLite que ya había en `upstream` (Wake Vision, TinyEngine y Nano-U).
3. Se descargaron de sus fuentes oficiales los 10 TFLite de MCUNet (`hanlab18.mit.edu`) y los 3 MicroNets de visión (objetos LFS de ML-zoo, sin modificar el índice local, que tiene 562 borrados preparados). Las rutas y los SHA-256 están en `procedencia.csv`.
4. Se contrastaron los resultados con las tablas oficiales de MCUNet y TinyEngine.

**Errores y soluciones.**

- La primera comprobación cruzada falló: el intérprete por defecto añade un nodo `DELEGATE` de XNNPACK. Con `BUILTIN_REF`, el plan coincide con el flatbuffer.
- El recuento de parámetros incluía constantes auxiliares, como los ejes de `MEAN`; ahora se separan.
- Un borrado recursivo de resultados fue bloqueado por la protección de Claude Code. No era necesario, porque el analizador sobrescribe los archivos.
- Dos afirmaciones del borrador (los modelos por encima de 512 KiB y la explicación de wv-anas-benalla) se corrigieron tras verificarlas con scripts.

**Decisiones.**

- STResNet y STYOLO no se descargan: la licencia SLA0044, cláusula 4, restringe la ejecución a dispositivos de STMicroelectronics.
- MCUBench no tiene fuente oficial disponible: el repositorio de Deeplite fue eliminado.
- No se modificó ninguna arquitectura.

**Resultados.**

- Los MAC de los 8 MCUNet coinciden con los publicados.
- En toda la familia MCUNet/MobileNetV2/ProxylessNAS, el pico capa a capa está en un `PAD` explícito.
- Simular el PAD fusionado junto con la depthwise in situ da entre el 94,0 % y el 98,5 % de la memoria pico publicada por TinyEngine en 9 modelos.

**Limitaciones y próximos pasos.** Memoria teórica, sin medición en ningún MCU. Pendientes:

1. Validación en Rust con las fixtures.
2. Perfil del runtime.
3. Ensayo real de las dos políticas.
4. MCUNetV2 por parches.
5. ESP32-S3.
