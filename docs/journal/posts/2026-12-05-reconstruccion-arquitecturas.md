---
date: 2026-12-05
---

# Reconstrucción de las arquitecturas directas de los papers

**Objetivo.** Aplicar las etapas A (arquitectura) y B (matemática) de la metodología a las arquitecturas que los 20 papers proponen o ejecutan y de las que tenemos pesos entrenados: MCUNet, MbV2, Proxyless, MicroNet-VWW, Nano-U y el control MobileNetV1-0.25. TinyissimoYOLO no se repite (Issues #6 y #7). Detalle en [Reconstrucción arquitectónica y matemática de las arquitecturas directas](../../model-analysis/reconstruccion-arquitecturas-directas.md).

<!-- more -->

## Qué se hizo

- `scripts/vision/reconstruir_arquitectura.py` segmenta los 36 TFLite en bloques (MBConv, DW-sep y SE con residuales), propaga el campo receptivo teórico, agrupa parámetros y MAC por resolución, calcula firmas arquitectónicas y contrasta con las referencias oficiales.
- Se descargaron las 10 configuraciones JSON oficiales de MCUNet del mismo origen que sus TFLite. Su procedencia y SHA-256 están en `upstream/mcunet-release/procedencia.csv`.
- Se renderizaron desde el PDF la Tabla 4 de MicroNets y la Tabla I de Nano-U, porque `pdftotext` desalinea sus columnas.

## Resultados verificados

- **Configuración oficial:** 14 de 14 modelos MCUNet, MbV2 y Proxyless (directos y redundantes) la reproducen unidad por unidad.
- **Parámetros:** $P_{\mathrm{TFLite}} = P_{\mathrm{PyTorch}} - \sum C_{\mathrm{BN}}$ se cumple exactamente en 14 de 14 modelos. El desfase con el README se debe al plegado de BatchNorm, no a la arquitectura.
- **Redundancia:** las 7 redundantes tienen la misma firma arquitectónica que su versión directa.
- **Nano-U:**
    - 3357 parámetros = 3351 + 6 constantes de `RESIZE`, la cifra de la Tabla IV.
    - Los canales del decoder del TFLite no coinciden con la Tabla I.
- **`person_detect`:** 210 708 = 210 706 + 2 del tensor de forma.
- **MicroNets:** Mops = 2×MAC para VWW-4 al redondeo, y para VWW-3 con un −0,15 %. VWW-2 discrepa un +18,6 %, y la discrepancia queda abierta.
- **SE de MCUNetV2:** hard-sigmoid verificada en las constantes cuantizadas, $g = \mathrm{ReLU6}(x+3)/6$.
- **`PAD` nulos:** los TFLite oficiales de MCUNet contienen entre 27 y 43, que copian de 87 KB a 1,34 MB por inferencia. Es un artefacto de la exportación; la versión de TinyEngine no los tiene.
- **Censo de MAC:** la convolución 1×1 concentra el 76,2 % de los MAC de las arquitecturas directas, y la depthwise 3/5/7, el 19,6 %. Esos kernels son el objetivo de la etapa D.

## Arquitecturas sin TFLite

- **BU-Net**, el profesor de Nano-U: 12 850 472 parámetros con el recuento de Keras, la cifra de 12,85 M del paper.
- **Nano-U:** el preset oficial (`decoder_filters: [16, 8, 4]`) confirma que la discrepancia del decoder está en la Tabla I del paper.
- **EtinyNet:**
    - El código da 0,98 M parámetros, la cifra del README.
    - El checkpoint publicado como «imagenet» es un detector SSD de dos escalas con backbone EtinyNet-1.0, verificado por formas: 438 272 pesos de backbone, idénticos al análisis.
    - La cifra «477 K» no se reproduce: el código, la Figura 3(c) y la Tabla II describen redes incompatibles (revisión de 1chan).

## Contraste manual

- **MicroNet-VWW-2** coincide bloque a bloque con la Figura 6(b) del paper, así que su discrepancia de Mops no es arquitectónica. Sigue sin reproducirse: ninguna convención consistente con VWW-3 y VWW-4 da 5,3 (revisión de 1chan).
- **Nano-U** coincide con `create_nano_u` y con el preset oficial: arquitectura validada.

## TinyissimoYOLO original (#14)

- **Fuente:** las 18 configuraciones de la Figura 1 y de la Tabla 2 del paper, que no tienen pesos publicados.
- **Parámetros:**
    - 9 de 9 configuraciones exactas con la primera capa de 3×3.
    - 5 de 9 exactas con la primera capa de 7×7. Las 4 restantes publican el mismo desfase de +17 280, que contradice el §4.1 del propio paper (+1920 constante).
- **MAC:** coherentes con los ciclos × MAC/ciclo publicados para un núcleo. Las cifras del acelerador quedan un 0,5 % por encima.

## Estado actualizado

`estado-modelos.csv` pasa a «validado» en arquitectura para 14 modelos, y en matemática para MbV2, Proxyless, Nano-U y MicroNet-VWW-4. El HTML no se regeneró: `estado_modelos.py` solo lo escribe si se pasa `--html`.

## Limitaciones

- Todo es análisis estático contrastado con referencias publicadas. No se ha medido nada en ejecución.
- El campo receptivo es teórico.

## Próximo paso

Etapas C y D sobre los kernels INT8 compartidos: convolución 1×1, depthwise k×k, recuantización Q31 y `ADD` con reescalado. Se estudiarán en las implementaciones de referencia (TFLM) y del ESP32-S3 (ESP-NN) con las binutils de Xtensa.
