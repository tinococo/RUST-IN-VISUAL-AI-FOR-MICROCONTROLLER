# Auditoría de las políticas «PAD fusionado» y «depthwise in situ»

**Fecha:** 4 de diciembre de 2026. **Autor:** el agente de apoyo. **Issues:** #15 y #6. **Origen:** simulación del PR #48 (commit `a19021f`, revertido en el PR #50).

El PR #48 afirmaba que, al simular la eliminación del `PAD` explícito y la depthwise in situ, se obtenía entre el 94 % y el 98,5 % de la memoria publicada por TinyEngine en 9 modelos. Esta auditoría revisa esa afirmación con el código y el planificador reales de TinyEngine. **Todas las cifras son de planificación en host; ninguna es una medición en un MCU.**

## 1. Qué publica TinyEngine

Fuente: `mit-han-lab/tinyengine@47bb283`, `code_generator/GeneralMemoryScheduler.py`.

- **Memoria total:** se calcula en la línea 355 como `allocator.get_peak() + buffers["im2col"] + buffers["kernel"]`. Es decir, la arena de activaciones (asignador `FirstFit`) más los búferes máximos de im2col y de kernel (líneas 248-249).
- **Valor devuelto:** `GenerateSourceFilesFromTFlite` (`CodegenUtilTFlite.py`) devuelve solo `buffers["input_output"]`, que es la arena.
- **Unidades:** las cifras «kB» del README son **KiB del total**. `scripts/vision/planificar_tinyengine.py` ejecuta el planificador real (`.tinyengine-venv`: numpy 1.26.4, matplotlib 3.8.4, tqdm 4.66.4 y flatbuffers 23.5.26) sobre los mismos TFLite:

| Modelo | Publicado | Total / 1024 | Total / 1000 | Arena (B) | im2col + kernel (B) |
|---|---|---|---|---|---|
| mcunet-vww0 | 59 | 59,38 | 60,80 | 57 344 | 3 456 |
| mcunet-vww1 | 92 | 91,79 | 93,99 | 89 600 | 4 392 |
| mcunet-vww2 | 174 | 173,54 | 177,70 | 165 888 | 11 816 |
| mcunet-in0 | 49 | 48,89 | 50,06 | 46 080 | 3 984 |
| mcunet-in1 | 96 | 95,73 | 98,02 | 92 160 | 5 864 |
| mcunet-in2 | 215 | 214,62 | 219,78 | 204 800 | 14 976 |
| mcunet-in3 | 260 | 260,10 | 266,34 | 247 808 | 18 536 |
| mcunet-in4 | 416 | 416,13 | 426,12 | 409 600 | 16 520 |
| proxyless-w0.3-r176 | 259 | 259,38 | 265,60 | 247 808 | 17 792 |

El total dividido entre 1024 coincide, redondeado, en 9 de 9 modelos; dividido entre 1000 solo en 1. **Corrección del PR #48:** ese 94–98,5 % comparaba la arena simulada con el total publicado, que incluye im2col y kernel. La diferencia era scratch, no un error de la simulación.

## 2. Supuestos implícitos de TinyEngine

| Política | Código | Supuesto |
|---|---|---|
| Fusión de `PAD` | `TfliteConvertor.py:159-169`, `converters/tflite_parser/conv2d.py:86-108` | No lee el tensor `paddings`. Supone relleno simétrico de `floor(kernel_h/2)` en alto y ancho (usa `kernel_h` también para el ancho). Solo fusiona con la convolución que sigue. |
| `QUANTIZE`, `DEQUANTIZE` y `RESHAPE` | `constant.py:29` (`SKIP_OPs`) | No se ejecutan en la arena: la aplicación entrega la entrada ya en int8. |
| Depthwise in situ | `GeneralMemoryScheduler.py:79-100` y `:175-180` | Cualquier `DEPTHWISE_CONV_2D` int8 escribe sobre su entrada. **No comprueba** si otro operador vuelve a leer esa entrada ni el `depth_multiplier`. |
| Base bibliográfica | MCUNet [6], Figura 6 (pp. 5-6) | La depthwise in situ reduce la memoria de activaciones de 2N a N+1: un canal temporal. |

## 3. Condiciones verificadas

`scripts/vision/auditar_politicas.py` hace dos comprobaciones.

**A. Grafos reales.** Recorre 728 `PAD` y 467 depthwise de los 35 TFLite:

| Comprobación | Resultado |
|---|---|
| `PAD` con un único consumidor, que es el operador siguiente | 728 de 728 |
| `PAD` con la misma cuantización en entrada y salida (relleno = zero point) | 728 de 728 (todos son `PAD`; no hay `PADV2`) |
| `PAD` simétricos | 724 de 728 |
| `PAD` que cumplen el supuesto de TinyEngine | 688 de 728 |
| Depthwise con `depth_multiplier = 1` | 467 de 467 |
| Depthwise que admiten in situ (último lector y entrada que no es del modelo) | 462 de 467 |

**B. Casos numéricos.** Son nueve casos INT8 con la semántica de referencia de TFLite y acumulador de 64 bits (`casos.csv`):

1. `PAD` con el zero point seguido de una convolución `VALID` equivale al padding implícito. ✔
2. Si el `PAD` rellena con 0 y el zero point es −5, no son equivalentes: **el relleno debe ser el zero point**. ✘
3. Un `PAD` asimétrico (0,1) con stride 2 cambia la forma si se fusiona con el supuesto simétrico. ✘
4. El mismo `PAD` asimétrico fusionado con su relleno real sí equivale, pero requiere un kernel con padding asimétrico. ✔
5. La depthwise in situ por canales con stride 1 equivale a la ejecución normal. ✔
6. Lo mismo con stride 2. ✔
7. Si otro operador lee la entrada después de la depthwise in situ, encuentra datos destruidos: **la depthwise debe ser el último lector**. ✘
8. Con `depth_multiplier = 2` la salida tiene más canales que la entrada y el in situ no cabe. ✘
9. La memoria de la depthwise in situ es N más un canal, no N. ✔

**Violaciones por modelo:** ninguna corresponde a un modelo que TinyEngine planifique.

| Modelo | Violación |
|---|---|
| MicroNets (6 artefactos) | Sus `PAD` rellenan canales (`pad_c=[0,4]` o `[0,12]`) y los consume un `ADD`. No se pueden fusionar en una convolución. |
| MobileNetV2-WV | 4 `PAD` asimétricos (0,1) antes de depthwise con stride 2. Además, una depthwise cuya entrada se vuelve a leer. |
| wv-cezar | 2 depthwise cuya entrada se vuelve a leer. |
| Nano-U (2 artefactos) | La primera depthwise lee la entrada del modelo. |

## 4. Corrección de la simulación y contraste exacto

En `pico_politica` del PR #48 (`analizar_tflite.py:197-237`), la línea 230 fusionaba **cualquier** `PAD`. La copia auditada (`scripts/vision/analizar_tflite.py`) clasifica cada `PAD` con su tensor `paddings` y sus consumidores reales:

- **`te`:** cumple todos los supuestos de TinyEngine.
- **`espacial`:** el relleno es solo espacial y todos los consumidores son convoluciones; requiere kernels con padding asimétrico.
- **Resto:** no se fusiona.

La depthwise in situ exige además `depth_multiplier = 1`. La variante `convencion_tinyengine` aplica `te`, la depthwise in situ y `SKIP_OPs`.

| Comprobación | Resultado |
|---|---|
| Regeneración con la política original (`pad_todos_y_dw`) | 35 de 35 picos y 175 de 175 métricas iguales al PR #48; 70 de 70 fixtures con el mismo SHA-256 |
| `convencion_tinyengine` frente a la arena real de TinyEngine | **17 de 17 iguales byte a byte** |
| Sin `SKIP_OPs` | 15 de 17. En `tinyengine-vww` y `tinyengine-detection` el pico es el `QUANTIZE` de la entrada FLOAT32 |
| MobileNetV2-WV | Con `espacial`, 702 464 B; con `te`, 1 215 024 B (no hay ahorro, porque sus `PAD` son asimétricos) |
| MicroNets | Los `PAD` de canales no fijan el pico: excluirlos no cambia las cifras |

**Conclusión verificada.** El modelo de políticas reproduce exactamente la arena que planifica TinyEngine en los 17 modelos que admite. Es una equivalencia entre **planificadores**. No demuestra la memoria real en un MCU, ni la corrección numérica del código C generado, ni el comportamiento de TinyEngine en modelos que no admite.

## 5. Diseño experimental propuesto (pendiente de revisión del equipo)

No se ha modificado ningún runtime. Se propone un experimento por política, cada uno en una rama y un crate aislados, con el mismo modelo, la misma entrada y la misma precisión.

| Experimento | Cambio | Condiciones de equivalencia | Pruebas |
|---|---|---|---|
| **A. Runtime original** | Ninguno (Tract 0.21.20 o motor TFLite en Rust) | — | Línea base de salidas, intermedias, heap y latencia (30 calentamientos y 300 mediciones) |
| **B. `Pad` sin doble copia** | `Pad::eval_t` escribe directamente en el `Tensor` de salida, sin `ArrayD` temporal (`[patch.crates-io]`) | Mismos valores bit a bit | 8064 salidas y 128 intermedias de V8; crecimiento de heap frente a 822 004 B (simulado: 543 252 B) |
| **C. Padding implícito fusionado** | El consumidor (`LazyIm2col` o el kernel TFLite) lee la entrada sin relleno y genera el padding al vuelo | Relleno = zero point; relleno real (no supuesto simétrico); un único consumidor; misma cuantización | Casos 1-4 de `casos.csv` como tests unitarios; equivalencia bit a bit en INT8 y tolerancia actual en FP32 |
| **D. Depthwise in situ** | Escritura por canal sobre la entrada con un temporal de un canal | `depth_multiplier = 1`; la depthwise es el último lector; la entrada no es del modelo; orden canal a canal | Casos 5-8 como tests; detección de lectores posteriores en el grafo |
| **E. C + D** | Las dos políticas compatibles | Las de C y D | Pico de la arena frente a la simulación `pad_te_y_dw` o `pad_espacial_y_dw` |

**Métricas comunes:** heap y arena (asignador instrumentado), latencia y salidas intermedias. En el ESP32-S3: SRAM interna, PSRAM y stack.

**Criterio de éxito:** igualdad numérica y reducción de memoria igual a la simulada, con cualquier diferencia explicada.

## Reproducción

```text
.reverse-venv/Scripts/python.exe -I scripts/vision/auditar_politicas.py --salida results/runtime/auditoria-politicas <nombre=ruta.tflite ...>
.tinyengine-venv/Scripts/python.exe -I scripts/vision/planificar_tinyengine.py --tinyengine upstream/tinyengine --trabajo <tmp> --salida results/runtime/auditoria-politicas/tinyengine-plan.csv <nombre=ruta.tflite ...>
.tflite-venv/Scripts/python.exe -I scripts/vision/analizar_tflite.py --salida results/modelos/tinyai-tflite-auditado <nombre=ruta.tflite ...>
```

Las listas `nombre=ruta` se generan desde `results/modelos/inventario-modelos/manifiesto.csv`.

## Compatibilidad con TinyEngine

TinyEngine planifica 17 modelos y rechaza 18:

| Motivo | Modelos |
|---|---|
| `SOFTMAX` | ColabNAS, MobileNetV2-WV, wv-anas-benalla y wv-cezar |
| `SHAPE` | Copias de MCUNet y MicroNets reentrenadas en Wake Vision |
| `pad_h` sin asignar, por los `PAD` de canales | MicroNets de ML-zoo |
| `TypeError` en una escala escalar | wv-apighetti y Nano-U |

Detalle en `results/runtime/auditoria-politicas/tinyengine-plan.csv`.
