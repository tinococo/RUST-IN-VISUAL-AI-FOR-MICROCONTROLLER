# Reconstrucción arquitectónica y matemática de las arquitecturas directas

**Fecha:** 5 de diciembre de 2026. **Autor:** el agente de apoyo. **Issues:** #6 y #7.

**Alcance:** las arquitecturas que los 20 papers proponen o ejecutan y de las que tenemos un artefacto entrenado (ver el universo de arquitecturas, PR #56):

- MCUNet (8 modelos).
- MobileNetV2-0.35 y ProxylessNAS-0.3 escaladas.
- MicroNet-VWW (3).
- Nano-U (2).
- El control MobileNetV1-0.25 (`person_detect` de TFLM).
- Dos modelos de familia: `mobilenetv2-wv` y `tinyengine-mcunetv2-large`.

TinyissimoYOLO no se repite: su reconstrucción está en los PR #44–#46 y #55.

**Qué cubre esta página:** las etapas A (arquitectura) y B (matemática) de la metodología. Las etapas C a F (algoritmos, kernels, memoria real y ejecución) parten del censo de operadores de la sección 6.

**Método:**

- `scripts/vision/reconstruir_arquitectura.py` lee el flatbuffer con el parser auditado de `analizar_tflite.py`, sin el intérprete. Por eso admite `person_detect`, que TF 2.15 rechaza.
- Procesa los 35 TFLite y el control.
- Los resultados están en `results/modelos/reconstruccion-arquitecturas/`:
    - Por modelo: `capas.csv`, `bloques.csv` y `distribucion-resolucion.csv`.
    - Globales: `resumen.csv`, `contraste-config-oficial.csv`, `contraste-cifras-publicadas.csv` y los dos censos de operadores.

## 1. Segmentación en bloques

La segmentación parte de cada `DEPTHWISE_CONV_2D` y aplica estas reglas:

1. **Hacia atrás:** si la depthwise se alimenta de una convolución 1×1 de consumidor único, esa 1×1 es la **expansión** y su entrada es la entrada del bloque.
2. **Hacia delante:** si la salida va a una única 1×1, esa 1×1 es la **proyección**.
3. **Residual:** la hay si la salida de la proyección entra en un `ADD` junto con la entrada del bloque.
4. **Squeeze-and-excitation (SE):** se reconoce cuando la salida de la depthwise alimenta a la vez un `MEAN` y un `MUL` espacial.
5. **`PAD`:** se atraviesan en ambos sentidos, porque son relleno explícito (sección 5).

Tipos resultantes:

- **MBConv:** expansión, depthwise y proyección lineal.
- **DW-sep lineal:** depthwise y proyección sin activación. Es el MBConv con razón de expansión 1.
- **DW-sep:** depthwise y proyección con activación, como en MobileNetV1.

## 2. Contraste con la arquitectura publicada

### MCUNet, MbV2 y Proxyless: igual que la configuración oficial

MIT publica, junto a cada TFLite, la configuración JSON que construye el modelo PyTorch (`hanlab18.mit.edu/projects/tinyml/mcunet/release/<net>.json`, el `url_base` de `mcunet/model_zoo.py@9c164f8`). Se descargaron las 10 configuraciones; sus SHA-256 están en `upstream/mcunet-release/procedencia.csv`.

De cada configuración se toma la secuencia de unidades:

- La convolución inicial.
- Cada `MBInvertedConvLayer`, con su kernel, stride, razón de expansión, canales de salida y atajo.
- La capa de mezcla y el clasificador.

Se omiten los `ZeroLayer`, bloques que la búsqueda eliminó y cuyo atajo identidad los sustituye. Proxyless tiene dos.

| Modelo TFLite | Configuración | Unidades iguales |
|---|---|---|
| `mcunet-in0` … `in4` | `mcunet-{10fps,5fps,256kb-1mb,320kb-1mb,512kb-2mb}_imagenet` | 17/17, 16/16, 20/20, 20/20, 19/19 |
| `mcunet-vww0/1/2-oficial` | `mcunet-{10fps,5fps,320kb-1mb}_vww` | 16/16, 17/17, 24/24 |
| `mbv2-w035-r144` | `mbv2-w0.35-r144_imagenet` | 20/20 |
| `proxyless-w03-r176` | `proxyless-w0.3-r176_imagenet` | 23/23 |
| Redundantes: `mcunet-{10fps,5fps,320kb-1mb}-vww` (Wake Vision) y `tinyengine-vww` | las de VWW | 16/16, 17/17, 24/24 y 17/17 |

**Resultado:** 14 de 14 modelos reproducen la configuración oficial unidad por unidad.

### Redundancia verificada

La firma arquitectónica es el SHA-256 de la secuencia de unidades con pesos. Es idéntica entre cada modelo redundante y su versión directa:

| Firmas iguales | Modelos |
|---|---|
| 3 MCUNet-VWW | Reentrenados con Wake Vision |
| 3 MicroNets | Reentrenados con Wake Vision |
| 1 | `tinyengine-vww` = `mcunet-vww1-oficial` |

La clasificación «redundante» del universo queda, por tanto, comprobada sobre el grafo, no solo por el nombre.

### Nano-U frente a su Tabla I

Se contrastó a mano con la Tabla I del paper, renderizada desde el PDF:

| Elemento | Tabla I | TFLite (`db997ca`) | Coincide |
|---|---|---|---|
| Encoder | 3→4, 4→8 y 8→16; MaxPool 2×2, 2×2 y 3×2 | Igual: dos DW-sep por etapa | Sí |
| Bottleneck | 16→16 a 5×10, DW-sep | Igual | Sí |
| Upsampling | NN 3×2, 2×2 y 2×2 | `RESIZE_NEAREST_NEIGHBOR` 5×10→15×20→30×40→60×80 | Sí |
| Canales del decoder | 16→8, 8→4 y 4→1 | 16, 8 y 4 a 15×20, 30×40 y 60×80, más una 1×1 de 4→1 | **No** |
| Parámetros (Tabla IV) | 3357 | 3351 entrenables + 6 constantes de `RESIZE` = 3357 | Sí |

El TFLite publicado coincide con la Tabla IV, pero sus canales del decoder están desplazados una etapa respecto a la Tabla I. Los presets oficiales del paper (`config/presets/botanicgarden-paper.yaml` y `tinyagri-paper.yaml`) declaran `filters: [4, 8, 16]`, `bottleneck: 16` y `decoder_filters: [16, 8, 4]`, igual que el TFLite. Además, `create_nano_u` (`src/nanou/architectures.py`) construye exactamente la secuencia reconstruida: dos DW-sep por etapa, MaxPool 2×2, 2×2 y 3×2, UpSampling 3×2, 2 y 2, y un decoder con `filters[2]`, `filters[1]` y `filters[0]`. Ni siquiera usa `decoder_filters`. **La arquitectura queda validada contra el código y el preset oficiales; la discrepancia está en la columna de canales del decoder de la Tabla I.**

**Salida.** El grafo termina en logits, sin `LOGISTIC`. El código evalúa con `from_logits=True` y umbral 0,5 (`src/nanou/distill.py`). Como σ es monótona, $\sigma(x) > 0{,}5 \iff x > 0 \iff q > z_{out}$: en el dispositivo, la máscara binaria es una comparación entera con el punto cero, sin evaluar la sigmoide.

### MicroNets, `mobilenetv2-wv` y MCUNetV2

No hay configuración legible por máquina:

- **MicroNet-VWW-2: validada a mano contra la Figura 6(b) del paper**, renderizada desde el PDF. La figura describe la arquitectura para la MCU pequeña, con entrada 50×50×1: conv 3×3×12, 19 IBN, conv 1×1×128, AvgPool 2×2 y conv 1×1×2. Coinciden los filtros de expansión y compresión de los 19 IBN y todas las dimensiones de tensor. Esto incluye los residuales con relleno de canales, como IBN 28,20 → 13×13×24. Del archivo del ML-zoo (`vww2_50_50_INT8`) también coincide el SHA-1 con su README (`5d887ca4…`).
- **MicroNet-VWW-3 y VWW-4:** no aparecen en la Figura 6. Quedan reconstruidas, pero «parciales». Tienen 17 bloques con 8 y 5 residuales.
- **`mobilenetv2-wv`:** 17 bloques con 11 residuales. Uno más que la MobileNetV2 estándar porque, con anchura 0,25 y canales múltiplos de 8, el primer bloque pasa de 8 a 8 canales con stride 1 y admite atajo.
- **`tinyengine-mcunetv2-large`:** 16 bloques, 10 residuales y 13 con SE. El SE está implementado como:
    1. Dos `MEAN` separables: primero sobre W y después sobre H.
    2. Una 1×1 de reducción, de 240 a 10 canales, y una 1×1 de expansión, de 10 a 240.
    3. La compuerta hard-sigmoid. Se verificó en las constantes cuantizadas: `ADD` de 127 × 0,023622 = 3,0 con ReLU6 fusionada, y `MUL` por 127 × 0,0013123 = 1/6. Es decir, $g = \mathrm{ReLU6}(x+3)/6$.

## 3. Contraste con las cifras publicadas

| Modelo | Métrica | Publicado | Reconstruido | Coincide al redondeo |
|---|---|---|---|---|
| 10 modelos MCUNet, MbV2 y Proxyless | MAC | README del model zoo | Los 10 | **Sí** |
| Los mismos 10 | Parámetros | README | TFLite: entre un 0,2 % y un 1,7 % por debajo | No (explicado abajo) |
| Los mismos 10 | Parámetros PyTorch desde el JSON | README | Los 10 | **Sí** |
| MicroNet-VWW-4 | Mops | 37,7 (Tabla 4) | 2×MAC = 37,66 | **Sí** |
| MicroNet-VWW-3 | Mops | 45,2 | 2×MAC = 45,13 (−0,15 %) | No |
| MicroNet-VWW-2 | Mops | 5,3 | 2×MAC = 6,29 (+18,6 %) | **No: discrepancia abierta** |
| Nano-U (2) | Parámetros | 3357 (Tabla IV) | 3357 | **Sí** |
| `person_detect` | Parámetros | 210 708 (Nano-U, Tabla IV) | 210 706 + 2 = 210 708 | **Sí** |
| `person_detect` | Capas | 30 (MicroFlow, Tabla 3) | 31 operadores | No: probablemente no cuenta el `RESHAPE` |

### Por qué los parámetros de TFLite son menores

El README cuenta los parámetros del modelo PyTorch, en el que cada convolución (sin sesgo) va seguida de una BatchNorm con dos parámetros entrenables por canal, $\gamma_c$ y $\beta_c$. El conversor pliega la BN en la convolución:

$$
W'_{c} = \frac{\gamma_c}{\sqrt{\sigma_c^2+\varepsilon}}\,W_c, \qquad
b'_c = \beta_c - \frac{\gamma_c\,\mu_c}{\sqrt{\sigma_c^2+\varepsilon}}
$$

Cada canal pasa de 2 parámetros de BN a 1 sesgo, así que:

$$
P_{\mathrm{TFLite}} = P_{\mathrm{PyTorch}} - \sum_{\ell \in \mathrm{BN}} C_\ell
$$

Calculando $P_{\mathrm{PyTorch}}$ y $\sum C_\ell$ analíticamente desde el JSON, la igualdad es **exacta en 14 de 14 modelos**. Por ejemplo, en `mcunet-in1`: 636 232 − 6 008 = 630 224. El desfase con el README es, por tanto, una diferencia de convención de recuento, no de arquitectura.

### Constantes que algunos autores cuentan

Nano-U y `person_detect` cuentan como parámetros todos los elementos constantes del TFLite:

- Nano-U: los tensores de tamaño (2 elementos) de sus 3 `RESIZE_NEAREST_NEIGHBOR`.
- `person_detect`: el tensor de forma (2 elementos) del `RESHAPE`.

Con esa convención, las cifras de la Tabla IV de Nano-U se reproducen exactamente.

### MicroNets: Mops = 2×MAC

La definición se infiere de VWW-3 y VWW-4: una multiplicación y una suma por MAC. VWW-2, en cambio, discrepa un 18,6 %, aunque su arquitectura es idéntica a la de la Figura 6(b). Por tanto, la discrepancia no es arquitectónica.

Revisión de 1chan, comprobada en el PDF:

- La nota 2 del paper define que un MAC son dos operaciones. La Tabla 4 renderizada confirma que la fila de VWW-2 es Flash 230, SRAM 69,5 y 5,3 Mops.
- La convención compatible a la vez con VWW-3 y VWW-4 es 2·MAC más una operación por elemento de ADD: da 45,18 M y 37,71 M. Sin embargo, en VWW-2 da 6,30 M.
- Contar solo las 1×1 (5,35 M) no es consistente: en VWW-3 y VWW-4 daría 40,1 y 33,5.
- Ninguna resolución de entrada cuadrada da 5,3 con esta arquitectura: 4,80 M a 47-48 px y 6,29 M a 49-50 px.

**Estado: no reproducido.**

## 4. Campo receptivo y distribución de la memoria

### Ecuaciones

Para cada operador con núcleo $k$, dilatación $d$ y stride $s$, el campo receptivo teórico $r$ y el salto acumulado $j$ (en píxeles de entrada) se propagan así:

$$
r_{\ell} = r_{\ell-1} + (k_\ell - 1)\, d_\ell \, j_{\ell-1}, \qquad j_\ell = j_{\ell-1}\, s_\ell
$$

- Un `MEAN` sobre un eje extiende $r$ a toda la extensión de ese eje.
- `RESIZE_NEAREST_NEIGHBOR` divide $j$ por el factor de escala.
- En las uniones (`ADD`, `MUL`) se toma el máximo de las ramas.

Es el campo receptivo **teórico**, una cota superior. El campo receptivo efectivo no se mide aquí.

### Resultados

| Modelo | Entrada | Primer operador con $r \ge H$ (de N) | MAC tras cubrir la entrada | Pico entrada+salida en la posición relativa | Parámetros en la 2.ª mitad |
|---|---|---|---|---|---|
| `mcunet-in1` | 96×96 | 42/94 | 46 % | 0,10 | 92 % |
| `mcunet-in4` | 160×160 | 50/115 | 45 % | 0,08 | 94 % |
| `mcunet-vww2-oficial` | 144×144 | 57/150 | 46 % | 0,15 | 85 % |
| `mbv2-w035-r144` | 144×144 | 63/117 | 40 % | 0,08 | 95 % |
| `proxyless-w03-r176` | 176×176 | 56/138 | 44 % | 0,07 | 95 % |
| MicroNet-VWW-3 | 128×128×1 | 33/71 | 45 % | 0,07 | 61 % |
| MicroNet-VWW-4 | 128×128×1 | 35/74 | 48 % | 0,01 | 64 % |
| Nano-U | 60×80 | 16/35 | 64 % | 0,89 | 57 % |
| `person_detect` | 96×96×1 | 16/31 | 48 % | 0,10 | 83 % |
| `tinyengine-mcunetv2-large` | 224×224 | 16/163 (por el SE) | 72 % | 0,04 | 87 % |

### Lectura

- **Desequilibrio en MCUNet, MbV2 y Proxyless.** El pico de memoria de activación de un operador cae en el primer 7–15 % de la red, mientras que entre el 85 % y el 95 % de los parámetros están en la segunda mitad. Es el desequilibrio que motiva la inferencia por parches de MCUNetV2 (#16, sección 2 y Figura 1). Aquí queda **cuantificado** en nuestros artefactos; la técnica es de sus autores.
- **MicroNets está más equilibrado.** Solo entre el 61 % y el 64 % de los parámetros están en la segunda mitad. Su DNAS busca arquitecturas que cumplan a la vez restricciones de SRAM, eFlash y latencia (#8). No se ha verificado que esa sea la causa del equilibrio.
- **Nano-U es la excepción.** Su pico está al final, en el decoder a 60×80, porque la salida es una máscara de resolución completa. Sin conexiones de salto, ningún tensor del encoder sobrevive, como el paper justifica para MicroFlow.
- **Cálculo con el campo receptivo ya global.** Entre el 40 % y el 64 % de los MAC se gastan después de que el campo receptivo teórico cubra toda la imagen. El SE de MCUNetV2 hace global el campo desde el primer bloque con SE (operador 16 de 163). Si ese cómputo tardío es redundante es una **pregunta abierta** para NEUROYAMS, que exige medir el campo receptivo efectivo. No es un resultado.

La «memoria de entrada+salida de un operador» de esta tabla no es la arena: no incluye la reutilización, el in-place ni los buffers residuales. La arena real ya está contrastada con TinyEngine en la [auditoría de memoria](auditoria-politicas-memoria.md).

## 5. `PAD` nulos: coste de la exportación, no de la arquitectura

Los TFLite oficiales de MCUNet (`hanlab18`) contienen `PAD` con relleno `[[0,0],[0,0],[0,0],[0,0]]` delante de cada convolución 1×1 y detrás de cada depthwise. Matemáticamente son la identidad, pero un intérprete que los ejecute copia el tensor completo.

| Modelos | `PAD` totales | `PAD` nulos | Bytes copiados por inferencia en `PAD` nulos |
|---|---|---|---|
| `mcunet-in0` … `in4` | 45, 42, 54, 54 y 51 | 29, 27, 35, 35 y 33 | 87 144, 203 760, 1 050 400, 1 225 880 y 1 343 200 |
| `mcunet-vww0/1/2-oficial` | 42, 45 y 66 | 27, 29 y 43 | 103 488, 193 520 y 896 112 |
| `mbv2-w035-r144` y `proxyless-w03-r176` | 52 y 61 | 34 y 40 | 500 968 y 689 288 |
| Las mismas MCUNet reentrenadas con Wake Vision | igual | igual | igual |
| `tinyengine-vww` (misma arquitectura) | 4 | **0** | 0 |
| MicroNets, Nano-U, `person_detect` y `mobilenetv2-wv` | 0–8 | 0 | 0 |

Eliminar un `PAD` nulo es una reescritura exacta del grafo: no cambia ningún bit de la salida. La versión de TinyEngine ya no los tiene. Por tanto, cualquier runtime Rust que ejecute los TFLite oficiales debería eliminarlos o fusionarlos al cargar el modelo. Es una técnica estándar de optimización de grafos, no una contribución propia.

## 6. Censo de operadores: qué kernels hay que estudiar

Sobre las arquitecturas directas y de familia (18 modelos), en `censo-operadores-directas.csv`:

| Operador | Kernel / stride | Fracción de MAC | Modelos |
|---|---|---|---|
| `CONV_2D` 1×1 (expansión, proyección, cabeza) | 1×1 / 1 | **76,2 %** | 18 |
| `DEPTHWISE_CONV_2D` | 5×5 / 1 | 6,2 % | 10 |
| `DEPTHWISE_CONV_2D` | 7×7 / 1 | 4,9 % | 9 |
| `DEPTHWISE_CONV_2D` | 3×3 / 1 | 4,6 % | 18 |
| `CONV_2D` inicial | 3×3 / 2 | 4,2 % | 15 |
| `DEPTHWISE_CONV_2D` | 7×7, 3×3 y 5×5 / 2 | 4,0 % | 7–14 |
| `FULLY_CONNECTED` | — | 0,05 % | 2 |

Operadores sin MAC, pero con coste de memoria o de recuantización:

- `PAD`: 539 apariciones.
- `ADD` cuantizado (residual): 164.
- `AVERAGE_POOL_2D` y `MEAN`.
- `RESHAPE`, `SOFTMAX`, `RESIZE_NEAREST_NEIGHBOR`, `MAX_POOL_2D` y `MUL` (SE).

**Consecuencia para las etapas C y D.** Tres kernels INT8 cubren prácticamente el 100 % de los MAC de las arquitecturas directas:

1. Convolución 1×1, que es una GEMM.
2. Depthwise k×k con k ∈ {3, 5, 7} y s ∈ {1, 2}.
3. Convolución 3×3 de stride 2 sobre 3 canales.

A ellos se suman la recuantización por canal (punto fijo Q31) y el `ADD` con reescalado de dos entradas. Su ingeniería inversa se hará una sola vez y se reutilizará en todas las arquitecturas, variando solo las dimensiones y la frecuencia de cada kernel.

## 7. Arquitecturas sin TFLite, reconstruidas desde el código oficial

`scripts/vision/reconstruir_faltantes.py` calcula analíticamente los parámetros y los MAC a partir del código publicado. Para EtinyNet, además, lee **solo los nombres y las formas** del checkpoint `.params` (formato NDArray V2 de MXNet) con `struct`, sin MXNet ni pickle. Los pesos no se copian ni se redistribuyen. Resultados en `results/modelos/reconstruccion-arquitecturas/faltantes.csv` y `etinynet-checkpoint-formas.csv`.

### BU-Net, el profesor de Nano-U (#20)

Datos de partida:

- **Código:** `create_bu_net` y `triple_conv` (`upstream/Nano-U@db997ca`).
- **Filtros:** [64, 128, 256, 512, 1024], con cuello 1024 (preset del paper).
- **Estructura:** cada `triple_conv` son 3 × (DW 3×3 sin sesgo + BN + PW 1×1 sin sesgo + BN + ReLU). El decoder concatena el salto recortado (`PadToMatch`) antes de cada `triple_conv`.

| Recuento | Parámetros |
|---|---|
| Pesos | 12 722 972 |
| Entrenables (+ γ, β) | 12 786 722 |
| **Total de Keras (+ media y varianza móviles)** | **12 850 472 ≈ 12,85 M, la cifra del paper** |
| Equivalente con BN plegada (TFLite) | 12 754 847 |

El «12,85 M» del paper es el recuento de Keras con las estadísticas no entrenables de BN. Es una convención distinta de la del README de MCUNet (sección 3).

### EtinyNet (#12)

Datos de partida:

- **Código:** `etinynet.py` de `github.com/aztc/EtinyNet@d3270389`, en MXNet Gluon y sin licencia.
- **Stem:** convolución 3×3 s2 de 3 a 32 canales, ReLU, BN y MaxPool 2×2.
- **`LinearBottleneck`:** depthwise 3×3 **sin activación** + BN, 1×1 + ReLU + BN y depthwise 3×3 + ReLU + BN. Tiene atajos «densos» alrededor de la segunda depthwise en `features2` y `features3`.
- **Clasificador:** global average pooling y 1×1 de 512 a 1000.

A diferencia de MBConv, **no expande canales**: la anchura la fija la 1×1 central.

| Variante (224×224) | Backbone entrenable | Total entrenable | Total con estadísticas BN | MAC |
|---|---|---|---|---|
| 1,0× | 450 816 | 963 816 | **976 360 ≈ 0,98 M (README)** | 113,7 M |
| 0,75× | 262 848 | 647 848 | 657 256 | 69,2 M |
| 0,5× | 125 056 | 382 056 | 388 328 | 35,4 M |

**Lo que contiene realmente el checkpoint publicado** (`0.6662_imagenet_etinynet_477k-294-best.params`, 3,2 MB). Se nombra como ImageNet, pero no contiene el clasificador de 1000 clases. Sus 221 tensores son:

| Componente | Elementos | Comentario |
|---|---|---|
| Backbone (pesos) | 438 272 | **Idéntico** al backbone analítico de `etinynet.py` |
| BN γ, β y estadísticas | 12 544 + 12 544 | 6 272 canales con BN, como en el análisis |
| Cabezas SSD (`class_predictors` y `box_predictors`) | 16 896 | Sobre `features2` (192 canales) y `features3` (512): 4 anclas por posición, 2 clases (1 objeto + fondo) y 4 coordenadas |
| Anclas (`anchor_generators`) | 327 680 | Constantes precalculadas de 128×128 y 64×64 posiciones. Es la reserva por defecto de GluonCV, no la resolución de entrada |

El archivo es, por tanto, un **detector SSD de dos escalas con backbone EtinyNet-1.0**, coherente con la demostración de detección del #12, no el clasificador de ImageNet. El README cita como pesos de EtinyNet-1.0 otro archivo (`0.6553-imagenet-mobilenet_lite313_477k_nownorm_4433_224-293-best.py`) que no está en el repositorio.

La cifra «477 K» (nombre del archivo y #12) **no se reproduce** con ninguna convención probada:

| Convención | Elementos |
|---|---|
| Pesos | 438 272 |
| Entrenables | 450 816 |
| Con estadísticas BN | 463 360 |
| Con cabezas | 480 256 |

Revisión de 1chan, con la Tabla II y la Figura 3(c) renderizadas, y comprobación propia:

**Hay tres descripciones incompatibles.**

| Fuente | Configuración | Cifras |
|---|---|---|
| Código (`etinynet.py`) | Entrada de 224; `features3` = 192→256, 256, 256→512 | 113,7 M MAC a 224; 147,85 M a 256 |
| Figura 3(c) | Entrada de 256×256; `DLB` 512 ×3 | Indica 152 M MAdds y 477 K de pesos. Tomada al pie de la letra da 824 320 pesos y 172,55 M MAC a 256 |
| Tabla II | — | 477 / 296 / 126 K de backbone para 1,0 / 0,75 / 0,5 |

Ninguna configuración da a la vez 477 K y 152 M.

**Coincidencia numérica, solo en 1,0.** El texto dice «477KB model weights». Con pesos INT8 más 8 B por canal de salida (por ejemplo, sesgo `int32` y escala por canal), el backbone 1,0 ocupa 438 272 + 6272 × 8 = 488 448 B = **477,0 KiB**. Con el mismo criterio, 0,75 y 0,5 dan 284,2 y 140,5 KiB, frente a los 296 y 126 publicados. No es consistente entre variantes y **no se toma como explicación**.

**Estado: «477 K» y «152 M» no se reproducen.**

### TinyissimoYOLO original (#14)

Las 18 configuraciones `TY:C-k-R` del paper no tienen pesos ni código publicados. Son distintas de las variantes V8, V5 y V1-small que ya estudió el proyecto. `scripts/vision/reconstruir_tinyissimo_original.py` las reconstruye desde la **Figura 1**, renderizada del PDF:

- 10 convoluciones 3×3 con canales 3→16→16→16→32→32→64→64→64→128→128. La primera puede ser de 3×3 o de 7×7.
- ReLU y max-pool 2×2 s2 detrás de las convoluciones 1, 3, 5, 7 y 10.
- Una capa FC a $S \times S \times (B \cdot 5 + C)$, con $S = 4$ y $B = 2$.

**Parámetros.** Con 3 parámetros por canal además de los pesos (sesgo, γ y β):

$$P(C, k, R) = \underbrace{332\,208 + 48(k^2 - 9)}_{\text{pesos conv}} + \underbrace{3 \cdot 560}_{\text{por canal}} + \underbrace{128 f^2 \cdot 16(10 + C) + 16(10 + C)}_{\text{FC}}, \qquad f = \lfloor R / 32 \rfloor$$

| Contraste con la Tabla 2 | Resultado |
|---|---|
| Configuraciones con primera capa 3×3 | **9 de 9 exactas** |
| Configuraciones con primera capa 7×7 | 5 de 9 exactas. TY:3-7-224, TY:10-7-112, TY:10-7-224 y TY:20-7-112 publican **17 280 parámetros más**: el mismo desfase en las cuatro. Contradicen el §4.1 del propio paper, que afirma que pasar de 3×3 a 7×7 aumenta los parámetros en una constante de 1920, que es la que da la fórmula. Posible errata, que la fuente no confirma (revisión de 1chan) |

El texto del paper da un intervalo de «441 K a 888 K» parámetros para las redes desplegadas. 441 K corresponde a TY:3-3-88. Ninguna configuración da 888 K: la más cercana es TY:20-3-112, con 887 328.

**MAC.** La posición de los max-pool no cambia los parámetros, pero sí los MAC. Se contrastan con las cifras de rendimiento publicadas (ciclos × MAC/ciclo):

| Configuración | Fuente | MAC derivados | MAC reconstruidos | Dentro del redondeo |
|---|---|---|---|---|
| TY:3-3-88 | Un núcleo: 26 Mciclos × 1,25 | 32,50 M ± 0,63 M | 32,21 M | Sí |
| TY:10-3-112 | Un núcleo: 42 Mciclos × 1,29 | 54,18 M ± 0,65 M | 54,56 M | Sí |
| TY:3-3-88 | Acelerador: 785 kciclos × 41,22 | 32,36 M | 32,21 M | No (+0,5 %) |
| TY:10-3-112 | Acelerador: 3,46 ms × 370 MHz × 42,84 | 54,84 M | 54,56 M | No (+0,5 %) |

Las cifras del acelerador quedan un 0,5 % por encima en los dos casos, una diferencia sistemática que no se explica con el redondeo publicado. Los «57 MMAC» que da el texto como máximo de las redes desplegadas no se reproducen: las de 112×112 con primera capa 3×3 dan entre 54,4 y 54,7 M.

**Memoria de activaciones INT8 (simulación, no medición).** Se calcula el máximo de entrada + salida por operador:

| Resolución | Max-pool como operador aparte | Max-pool fusionado en la convolución anterior |
|---|---|---|
| 88 | 154 880 B, en `pool1` | 61 952 B, en `conv2` |
| 112 | 250 880 B | 100 352 B |
| 224 | 1 003 520 B | 401 408 B |

La fusión de la convolución con el max-pool es una política conocida, no propia. Aquí solo se cuantifica. Resultados en `results/modelos/reconstruccion-arquitecturas/tinyissimo-original*.csv`.

### VGG-Tiny y MobileNet-Tiny de MCU-MixQ (#17)

**Fecha:** 5 de diciembre de 2026. **Autor:** el agente de apoyo (1chan).

**Fuente.** El paper cita un repositorio anónimo (`anonymous.4open.science/r/MCU-MixQ-FCD7`), cuya página carga el contenido con JavaScript. Su API de archivos (`/api/repo/MCU-MixQ-FCD7/files`) responde con un **302 a `github.com/blacknickwield/MCU-MixQ`**. Se leyó el commit `88dfff9d` (2025-11-01). El repositorio **no tiene licencia**: solo se analiza, sin copiar ni redistribuir código.

Contiene una copia de TinyEngine y tres archivos propios: `MCU-MixQ/nas/model.py`, `search.py` y `quant.py`.

- **MobileNet-Tiny no está definida.** El script `MCU-MixQ/QAT/quantization_aware_train.py` que cita el README tampoco existe en el árbol.
- **VGG-Tiny.** `MixQTinyVGG` (`model.py:5-51`) usa `cfg_tiny = [64, 64, 'M', 128, 128, 'M', 256, 256, 'M']`: convoluciones 3×3 con stride 1 y padding 1 seguidas de BN, `MaxPool2d(2, 2)`, entrada 3×32×32 y `QActivLinear(256·4·4 → 10)`. `search.py` la entrena con CIFAR-10 y `cfg=None`, así que es la única VGG-Tiny del código.

**Reconstrucción (A/B)** con `reconstruir_faltantes.py` (`faltantes.csv`):

| Métrica | `MixQTinyVGG` (código) | VGG-Tiny, Tabla I del paper (TinyEngine, 8 bits) |
|---|---:|---:|
| Parámetros (sin BN) | 1 185 482 (conv 1 144 512; FC 40 970) | — |
| Pesos INT8 | 1 185 482 B = 1157,7 KiB | Flash 584,65 KB |
| Pico de activaciones INT8 (entrada + salida) | 131 072 B = 128 KiB (conv2, 64×32×32) | 51,93 KB |
| MAC | 152 805 376 | 3 715 233 ciclos a 216 MHz (17,2 ms) |
| MAC por ciclo necesarios | 41,1 | — |

**Conclusión: no reproducido.** La VGG-Tiny de la Tabla I del paper (pág. 8, leída sobre la página renderizada) **no es** la `MixQTinyVGG` del repositorio público.

- Sus pesos de 8 bits no caben en la Flash publicada.
- Su conv2 necesita 128 KiB simultáneos, frente a un pico de 51,93 KB.
- Ejecutar 152,8 M de MAC en 3,7 M de ciclos exigiría 41 MAC por ciclo, imposible en un Cortex-M7.

Que los 591,12 KB de Flash de MCU-MixQ equivalgan a unos 4 bits de media por parámetro es compatible con `MixQTinyVGG`, pero no se toma como explicación: no hay asignación de bits publicada que lo verifique, y la fila de TinyEngine en 8 bits sigue siendo incompatible. La fila de CMix-NN, además, repite 146,33 KB en el pico y en la Flash.

**Estado:** VGG-Tiny queda **no reproducida con el código público; la configuración evaluada en el paper no está publicada**. MobileNet-Tiny queda «sin artefacto». No se afirma que el paper esté equivocado, ni se infiere ninguna arquitectura que no esté en una fuente. `nas/search.py` solo busca anchos de bits (`--w_bits`/`--a_bits`, líneas 16-17) con la arquitectura fija `cfg=None` (líneas 59-66), así que el código no contiene otra VGG-Tiny. 3chan lo comprobó en su revisión.

### MCUNet, MCUNetV2 y MobileNetV1 de los papers #6, #16 y #2

**Fecha:** 6 de diciembre de 2026. **Autor:** el agente de apoyo (1chan). **Issue:** #6.

**Alcance.** Las arquitecturas de los papers #6, #16 y #2 que el [universo de arquitecturas](universo-arquitecturas.md) marcaba «sin artefacto», más la correspondencia de `tinyengine-mcunetv2-large`. No se entrena ni se ejecuta nada: solo se reconstruye y se contrasta con cifras publicadas. Las tablas se leyeron sobre las páginas renderizadas (`pdftoppm -r 150`): #6 pág. 8 (Tabla 5) y #16 págs. 7-10 (Tablas 2-4 y Figura 9). Cálculo en `reconstruir_faltantes.py` (función `filas_6_2_16`); las filas nuevas están **al final** de `faltantes.csv` y las 39 anteriores no cambian.

**Convenciones verificadas.**

- **«FLOPs» de #6 = MAC.** La Tabla 3 de #16, de los mismos autores, repite las dos filas de la Tabla 5 de #6 (34 M y 168 M) en una columna titulada «MACs». Es la misma convención que el README del zoo, ya verificada en la sección 3.
- **Parámetros.** Para MobileNetV2/MCUNet se usa la convención del README (PyTorch: pesos + γ y β de BN), verificada en la sección 3. Como la Tabla 5 de #6 no dice qué cuenta, se informa también el recuento con las estadísticas de BN (como Keras, ver BU-Net).
- **Validación de los generadores.** El generador de MobileNetV2, copia de la lógica de `mobilenet_v2.py@9c164f8` con su `make_divisible`, produce **exactamente** las unidades del JSON `mbv2-w0.35-r144` y su README: 750 280 parámetros (0,75 M) y 23 499 152 MAC (23,5 M). El de MobileNetV1 da, con α = 0,25 y entrada de 1 canal, **210 706** parámetros: los de `person_detect.tflite`.

#### #6, Tabla 5: los dos detectores YOLOv2 de Pascal VOC

La cabeza de YOLOv2 para VOC termina en una 1×1 de «5 boxes with 5 coordinates each and 20 classes per box so 125 filters» (Redmon y Farhadi, 2017, «Training for detection», ref. [40] de #6). La cabeza completa añade antes tres 3×3 de 1024 filtros: una sola de ellas tiene 9·1024·1024 ≈ 9,4 M pesos, más que cualquiera de los dos detectores. **Por tanto, los autores usaron una cabeza reducida que no publican.** Como cota inferior se prueba solo la 1×1 final (rejilla de 4×4 a 128 px).

| Modelo de la Tabla 5 | Publicado | Hipótesis probada | Calculado | Estado |
|---|---|---|---|---|
| MbV2 + CMSIS-NN, 128×128 | 0,87 M parámetros, 34 M MAC, 519 kB (OOM) | MbV2 w = 0,5, última capa de 1280 (valor por defecto de `mobilenet_v2.py:23-27`) + 1×1→125 | 847 805 (0,85 M); 866 349 (0,87 M) con estadísticas de BN; 33 858 560 MAC (34 M) | **No determinado.** Coincide al redondeo solo si se cuentan las estadísticas de BN, convención que #6 no declara |
| Mismo | Igual | w = 0,35 / 0,75 / 1,0, y última capa escalada como en el JSON de `mbv2-w0.35` | 0,36–2,38 M; 18,3–100,4 M MAC | Descartadas |
| MCUNet + YOLOv2, 224×224 | 1,20 M, 168 M | Cada uno de los 10 backbones del zoo + 1×1→125 | 0,36–1,45 M; 56–248 M MAC. El más cercano en parámetros, `mcunet-512kb-2mb`, da 1,45 M y 248 M | **No reproducido**: el backbone del detector no está publicado |

El pico INT8 de entrada + salida del candidato MbV2-0,5 es de 245 760 B, en la depthwise del bloque 2. No se compara con los 519 kB de CMSIS-NN, que incluyen buffers de im2col y del runtime que no se modelan aquí.

#### #16: MCUNetV2 y `tinyengine-mcunetv2-large`

Las Tablas 2-4 publican MAC, SRAM, Flash y exactitud, pero **ni anchuras, ni resolución, ni secuencia de bloques**, y no hay configuraciones JSON de MCUNetV2 en `mcunet@9c164f8` (el zoo solo tiene MCUNet, MbV2, Proxyless y `person-det`) ni en `tinyengine@47bb283`. El espacio de búsqueda descrito (§3.3: k ∈ {3, 5, 7}, e ∈ {3, 4, 6}, d ∈ {2, 3, 4}, w[ ] ∈ {0,5; 0,75; 1,0}, r ∈ 96–256, p, n) no basta para fijar una red.

**¿Es `tinyengine-mcunetv2-large` una fila del paper?** Es el `assets/mcunetv2_large.tflite` de TinyEngine (SHA-256 `3dedeab6…`), añadido en `f27eded` («Test for SE module (#56)», 2023-02-15). El ejemplo que lo usa lo describe como «The model with SE blocks for testing purpose» (`examples/mcunetv2_se_large.py:28`) y lo ejecuta con `n_patches = 4` y `split_index = 8` (líneas 31-33).

| Fila del paper | Publicado | `tinyengine-mcunetv2-large` | Resultado |
|---|---|---|---|
| MCUNetV2-M4 (Tabla 2) | 119 M MAC, 196 kB SRAM, 1010 kB Flash | 1 799 208 parámetros TFLite: los pesos INT8, aun sin los sesgos, superan 1010 kB | **No corresponde** |
| MCUNetV2-H7 (Tabla 2) | 256 M MAC, 465 kB SRAM, 2032 kB Flash | 216 815 264 MAC a 224×224 (−15,3 %). Arena de TinyEngine con la configuración del ejemplo: 441 000 B (`contraste-tinyengine.csv`, PR #62) | **No reproducido a 224** |
| Ídem, reescalando la resolución | 256 M | 240×240: 254 576 848 MAC (255 M); con las multiplicaciones de la compuerta SE, 255 665 152 (256 M). 232 y 248 px: 246,7 y 274,6 M | Coincidencia que exige **dos supuestos sin fuente** (r = 240 y contar los `MUL` del SE): **no determinado** |
| Detector M4 / H7 (Tabla 3) | 0,47 M / 172 M; 0,67 M / 343 M | `tinyengine-detection`: 163 494 parámetros, 18 296 320 MAC, 128×160 | **No corresponde** |
| Modelo VWW de la Figura 9 | 160×160; stem 3×3 s2 + 1×1 y 13 bloques MB (MB3 3×3 s2, MB4 3×3 s2, MB4 5×5, MB4 3×3, MB4 7×7 s2, MB4 7×7 ×2, MB6 5×5, MB6 3×3 s2, MB6 5×5, MB3 3×3, MB3 7×7, MB6 5×5) | Entrada 224, 1000 clases, empieza con MB6 3×3 s2 y MB4 3×3 s2, SE en 13 bloques | **No corresponde** |

Dos rasgos más lo alejan del paper: el SE no figura en el espacio de búsqueda descrito en §3.3, y su reducción (240→10, 576→36: un cuarto de la anchura de **entrada** del bloque) no es la del `SEModule` de `mcunet` (`pytorch_modules.py:115-136`: `make_divisible(C_expandido // 4)`, 240→64). La compuerta (`Hsigmoid`, `x.mean(3).mean(2)`) sí coincide con ese código. **Conclusión: no se ha encontrado ninguna fila de #16 que corresponda a `tinyengine-mcunetv2-large`; la etiqueta «familia» sigue siendo la correcta.**

**Resto de #16, no determinado.** Detectores VOC (Tabla 3), MCUNetV2-L (1,10 G MAC) y MCUNetV2-S (0,11 G MAC) de WIDER FACE (Tabla 4) y puntos VWW (Figura 7): ninguna fuente publica anchuras ni resolución. La Figura 9 da la secuencia, pero sin canales, así que no se pueden calcular parámetros ni MAC. Además, #16 entrena sus detectores con YOLOv3 (§4.3) mientras que #6 usaba YOLOv2; las filas de MCUNet y MbV2 de su Tabla 3 son las de #6.

#### #2: MobileNetV1 de Edge Impulse en la ESP32-CAM

El paper (texto de Europe PMC, PMC11945263) solo dice MobileNet v1, entrada 96×96 RGB888, transferencia desde ImageNet en Edge Impulse y exportación a TFLM como biblioteca de Arduino. **No publica α, ni tamaño del modelo, ni RAM, ni Flash.** Del hardware cita 520 KB de SRAM y 4 MB de PSRAM, y en la Figura 12 (opción 2, broker local) el «recognition» se mantiene en torno a 220–228 ms (lectura de la gráfica). La documentación de Edge Impulse (<https://docs.edgeimpulse.com/docs/edge-impulse-studio/learning-blocks/transfer-learning-images>, consultada el 2026-12-06) ofrece tres MobileNetV1 a 96×96 y no describe la cabeza.

Familia calculada: MobileNetV1 de Howard et al. (2017), anchuras `int(c·α)` como `keras/src/applications/mobilenet.py:375,437` (Keras 2.15), cabeza GAP + 1×1 a 2 clases (líneas 283-287) y BN plegada (un sesgo por canal).

| α | Parámetros TFLite | MAC | Pico INT8 entrada + salida | Edge Impulse (RAM / ROM) |
|---|---:|---:|---:|---|
| 0,1 | 36 835 | 1 447 035 | 34 560 B | 53,2 K / 101 K |
| 0,2 | 136 141 | 4 873 566 | 41 472 B | 83,1 K / 218,3 K |
| 0,25 | 210 850 | 7 489 664 | 55 296 B | 105,9 K / 301,6 K |
| 0,35 | 403 779 | 13 795 835 | 76 032 B | no ofrecido |
| 0,5 | 814 146 | 27 365 632 | 110 592 B | no ofrecido |
| 0,75 | 1 809 890 | 59 627 904 | 165 888 B | no ofrecido |
| 1,0 | 3 198 082 | 104 276 480 | 221 184 B | no ofrecido |

Con una cabeza `Flatten` + densa en lugar de GAP, los parámetros suben entre 1632 (α = 0,1) y 16 384 (α = 1,0); los MAC apenas cambian.

**Estado: α no determinado.** Todos los candidatos caben en la memoria citada, así que el hardware no discrimina. Si el modelo es uno del catálogo actual de Edge Impulse, quedan α ∈ {0,1; 0,2; 0,25}, pero no se ha verificado que el catálogo de la fecha del experimento fuera el mismo. Los 220–228 ms no se usan para elegir: no consta la versión del SDK ni si usa ESP-NN, ni dónde está el arena, ni si «recognition» incluye el preprocesado. Como referencia, el README de `esp-nn@9f16d67` da 380 ms para `person_detect` (α = 0,25, 1 canal) en un ESP32 con ESP-NN, pero esa comparación mezcla versiones y configuraciones. La comprobación que discriminaría es medir los tres candidatos con el mismo SDK en una ESP32-CAM, o pedir a los autores el α.

## Limitaciones

- La segmentación es heurística: reconoce MBConv, DW-sep y SE. Los modelos auxiliares con otros patrones, como ColabNAS o los de la comunidad Wake Vision, quedan como operadores sueltos.
- El campo receptivo es teórico.
- Las cifras de MicroNets se leyeron de la Tabla 4 renderizada desde el PDF, y las de MCUNet, del README de `mcunet@9c164f8`.
- Nada de esto es una medición de tiempo ni de memoria en ejecución. Todo es análisis estático contrastado con referencias publicadas.
- Los candidatos de #2 y #6 son familias calculadas, no arquitecturas identificadas: ninguna fuente fija el α de #2, la cabeza de los detectores de #6 ni las anchuras de MCUNetV2.

## Reproducción

```text
.tflite-venv/Scripts/python.exe -I scripts/vision/reconstruir_arquitectura.py --salida results/modelos/reconstruccion-arquitecturas
python -I scripts/vision/reconstruir_faltantes.py --salida results/modelos/reconstruccion-arquitecturas
python -I scripts/vision/reconstruir_tinyissimo_original.py --salida results/modelos/reconstruccion-arquitecturas
python -I scripts/vision/estado_modelos.py --raiz . --csv results/modelos/inventario-modelos/estado-modelos.csv
```

Necesita los TFLite del manifiesto en `NEUROYAMS-LAB/upstream`, las configuraciones JSON en `upstream/mcunet-release/configs` y `person_detect.tflite` en `.vision-data`. `estado_modelos.py` escribe la [matriz por modelo](matriz-estado-modelos.md) si se pasa `--md docs/model-analysis/matriz-estado-modelos.md`; ya no genera HTML.
