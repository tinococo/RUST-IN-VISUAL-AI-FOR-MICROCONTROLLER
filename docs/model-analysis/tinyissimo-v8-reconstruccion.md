# TinyissimoYOLO V8 por dentro

Reconstrucción del 3 de diciembre de 2026 para el Issue #6. La unidad de estudio es la variante `b` de 20 clases con entrada FP32 NCHW `[1,3,128,128]`. Se reconstruyó el modelo desde el YAML y se ejecutó una pasada en CPU con ceros para instrumentar dimensiones y llamadas. Los MACs son cálculos sobre esas formas. La prueba no evalúa detecciones ni mide latencia.

## Del YAML al detector

Se verificó el commit local `19bea4bd1ea1e2c29a6ee6b14bd7494ce8c6ba25` y el estado de las rutas inspeccionadas. En `parse_model`, un ancho nominal C pasa a `8·ceil(0.18·min(C,1024)/8)`; una repetición nominal r mayor que uno pasa a `max(round(0.30·r),1)`. Así, 128 canales nominales producen 24 efectivos y seis repeticiones producen dos. Los comentarios de otras escalas del YAML no intervienen en este cálculo. [YAML original](https://github.com/ETH-PBL/TinyissimoYOLO/blob/19bea4bd1ea1e2c29a6ee6b14bd7494ce8c6ba25/ultralytics/cfg/models/tinyissimo/tinyissimo-v8.yaml) · [Construcción de la red](https://github.com/ETH-PBL/TinyissimoYOLO/blob/19bea4bd1ea1e2c29a6ee6b14bd7494ce8c6ba25/ultralytics/nn/tasks.py)

Las formas de la tabla omiten el lote unitario. En C2f, `n` cuenta los Bottleneck internos y `c` es el ancho de cada rama tras Split. Una suma residual pertenece al interior de cada Bottleneck señalado. Las cuatro concatenaciones entre niveles unen canales de mapas con igual resolución.

| Bloque | Entradas | Transformación | Salida C×H×W |
|---:|---|---|---|
|0|RGB|Conv 3×3, stride 2|16×64×64|
|1|0|Conv 3×3, stride 2|24×32×32|
|2|1|C2f, n=1, c=12, residual|24×32×32|
|3|2|Conv 3×3, stride 2|48×16×16|
|4|3|C2f, n=2, c=24, residual|48×16×16|
|5|4|Conv 3×3, stride 2|96×8×8|
|6|5|C2f, n=2, c=48, residual|96×8×8|
|7|6|Conv 3×3, stride 2|192×4×4|
|8|7|C2f, n=1, c=96, residual|192×4×4|
|9|8|SPPF, c=96|192×4×4|
|10|9|Resize ×2|192×8×8|
|11|10, 6|Concat|288×8×8|
|12|11|C2f, n=1, c=12|24×8×8|
|13|12|Resize ×2|24×16×16|
|14|13, 4|Concat|72×16×16|
|15|14|C2f, n=1, c=8|16×16×16|
|16|15|Conv 3×3, stride 2|8×8×8|
|17|16, 12|Concat|32×8×8|
|18|17|C2f, n=1, c=24|48×8×8|
|19|18|Conv 3×3, stride 2|24×4×4|
|20|19, 9|Concat|216×4×4|
|21|20|C2f, n=1, c=24|48×4×4|
|22|15, 18, 21|Detect con strides 8, 16 y 32|24×336 (canal × posición)|

## Convolución, normalización y activación

La clase `Conv` aplica correlación cruzada, BatchNorm y SiLU en ese orden. Para un grupo con I canales locales y O canales de salida totales, el valor del canal o en posición (u,v) es

```text
Y[b,o,u,v] = bias[o] + Σᵢ Σₚ Σq W[o,i,p,q] · X[b,g·I+i,u·sₕ+p·dₕ−pₜ,v·sw+q·dw−pₗ]
```

Aquí g es el índice de grupo de o, s es el stride, d la dilatación y pₜ,pₗ el padding superior e izquierdo. El padding aporta ceros. La altura es `floor((H+pₜ+pᵦ−dₕ·(Kₕ−1)−1)/sₕ)+1`, con expresión análoga en ancho. Hay `O·I·Kₕ·Kw` pesos. Un paso directo necesita `B·Ho·Wo·O·I·Kₕ·Kw` MACs nominales, incluidos los taps de borde. Un sesgo añade O parámetros si existe. La salida materializada requiere `B·O·Ho·Wo` elementos. El coste de un empaquetado de pesos o im2col depende del kernel.

En evaluación, `BNₒ(z)=γₒ(z−μₒ)/sqrt(vₒ+ε)+βₒ`, con media y varianza acumuladas, ε=0.001 en este código. Hay dos parámetros entrenables por canal y dos estadísticas persistentes. En la convolución del bloque PyTorch el sesgo está desactivado. Con `αₒ=γₒ/sqrt(vₒ+ε)`, el kernel fusionado usa `W′ₒ=αₒWₒ` y `b′ₒ=βₒ+αₒ(bₒ−μₒ)`. Esto requiere estadísticas fijas. El orden de redondeo FP32 puede cambiar. La activación aplica `SiLU(z)=z/(1+exp(−z))`. En ONNX, Sigmoid genera el factor y Mul consume tanto este factor como la entrada. Ambas operaciones recorren todos los elementos. [Conv](https://github.com/ETH-PBL/TinyissimoYOLO/blob/19bea4bd1ea1e2c29a6ee6b14bd7494ce8c6ba25/ultralytics/nn/modules/conv.py) · [Fusión e inicialización](https://github.com/ETH-PBL/TinyissimoYOLO/blob/19bea4bd1ea1e2c29a6ee6b14bd7494ce8c6ba25/ultralytics/utils/torch_utils.py)

Por ejemplo, el bloque 0 tiene 432 pesos de kernel y 32 parámetros BN. Genera 65 536 elementos, equivalentes a 262 144 bytes FP32. Sus 27 MACs por salida dan 1 769 472 MACs. La convolución fusionada representa los mismos canales mediante 432 pesos y 16 sesgos.

## Ramas C2f y SPPF

En C2f sean H,W el tamaño espacial, A,C los canales de entrada y salida y c=C/2. La proyección 1×1 transforma A en 2c canales. Split divide el resultado en dos tensores `u,v` de c canales. Se fija `z₀=v` y se calcula `zⱼ=F₂(F₁(zⱼ₋₁))`, con dos bloques Conv 3×3 de c canales cada uno. Cuando hay shortcut, se suma `zⱼ₋₁` antes de guardar `zⱼ`. Finalmente, una Conv 1×1 transforma `Concat(u,v,z₁,…,zₙ)` de (2+n)c canales en C. Todas las ramas se necesitan hasta la concatenación. Los seis Bottleneck del backbone suman su residual. Los cuatro del neck aplican solo la rama transformada.

Para grupos unitarios, los pesos convolucionales de C2f suman `P=A·2c+n·18c²+(2+n)c·C`; el coste es `B·H·W·P` MACs. BN aporta `2·(2c+2nc+C)` parámetros. En el bloque 4 esto da 27 648 pesos, 384 parámetros BN y 7 077 888 MACs. Las sumas residuales añaden `n·B·H·W·c` adiciones si están habilitadas. Un Concat materializado necesita tantos elementos de salida como entradas sumadas.

En SPPF la primera Conv 1×1 proyecta 192→96. Sean `q₀` ese resultado y `qⱼ=MaxPool₅ₓ₅(qⱼ₋₁)` para j=1,2,3. El máximo se toma por canal con stride 1 y padding 2, excluyendo los vecinos fuera del mapa (equivalente a −∞). Los campos receptivos de estas ramas sobre q₀ cubren 1, 5, 9 y 13 píxeles por lado antes del recorte. Las cuatro salidas tienen 96×4×4 y se reúnen en 384×4×4 antes de la proyección 384→192. Las dos convoluciones aportan `16·(192·96+384·192)=1 474 560` MACs. Cada pooling materializado produce 1 536 valores y un cálculo directo hace hasta 24 comparaciones por valor. [C2f, Bottleneck, SPPF y DFL](https://github.com/ETH-PBL/TinyissimoYOLO/blob/19bea4bd1ea1e2c29a6ee6b14bd7494ce8c6ba25/ultralytics/nn/modules/block.py)

## Cabeza, integral DFL y coordenadas

Para cada uno de los tres mapas, la rama de regresión aplica dos Conv 3×3 con 16 canales intermedios y una Conv2d lineal 1×1 con 16 salidas. Clasificación usa 20 canales intermedios y 20 salidas. Cada mapa produce 36 canales, agrupados como 16 logits de regresión y 20 logits de clase. Los tamaños espaciales aplanados son 256, 64 y 16. Concat en el eje de posiciones forma `[1,36,336]` y Split divide los canales en dos. El orden dentro de cada mapa avanza primero por columna.

DFL reconstruye una distancia para cada lado t ∈ {izquierda, arriba, derecha, abajo} en cada posición a. Reshape produce `[1,4 lados,4 bins,336]` y Transpose intercambia los ejes de lados y bins. Softmax en eje 1 produce `pₖ=exp(zₖ−m)/Σⱼexp(zⱼ−m)`, con m el máximo de los cuatro logits. La proyección fija `dₜₐ=Σₖ k·pₖ` usa los cuatro pesos congelados [0,1,2,3] compartidos por todos los lados. Representa una esperanza entre 0 y 3 celdas. Esta convolución 1×1 aporta `4·336·4=5376` MACs. Se calculan 1 344 distribuciones de cuatro bins.

Para la celda de fila i y columna j, `a=(j+0.5,i+0.5)`. En unidades de celda, las esquinas son `q=a−(l,t)` y `r=a+(r_dist,b)`. El resultado del detector es `stride·[(q+r)/2,r−q]` en píxeles de la entrada al modelo, con canales centro x, centro y, ancho y alto. Cada logit de clase recibe un Sigmoid independiente. Concat final une cuatro coordenadas y veinte puntuaciones. El modelo devuelve 336 candidatos antes de filtrado y NMS. [Cabeza Detect](https://github.com/ETH-PBL/TinyissimoYOLO/blob/19bea4bd1ea1e2c29a6ee6b14bd7494ce8c6ba25/ultralytics/nn/modules/head.py) · [Anclas y dist2bbox](https://github.com/ETH-PBL/TinyissimoYOLO/blob/19bea4bd1ea1e2c29a6ee6b14bd7494ce8c6ba25/ultralytics/utils/tal.py)

## Operaciones auxiliares en el ONNX

E denota el número de elementos producidos, R el rango del tensor y K los elementos por ventana o distribución. La columna de espacio describe elementos de salida lógica. Una implementación puede compartir almacenamiento o evaluar simultáneamente varias operaciones.

| Operador | Regla aplicada en el modelo | Trabajo y espacio de salida |
|---|---|---|
| Resize | Modo nearest, transformación asymmetric, redondeo floor. Para ×2, Y[u,v]=X[⌊u/2⌋,⌊v/2⌋]. | Θ(E) lecturas/escrituras al materializar, E elementos. |
| Split | En el eje elegido, Yⱼ[i]=X[i+desplazamientoⱼ]. Conserva el resto de índices. | Metadatos si se admiten vistas; al copiar, Θ(E) y E en total. |
| Concat | Coloca cada entrada en el intervalo de índices consecutivos de su eje. En el neck crecen canales, en Detect también se concatenan posiciones. | Θ(E) y E al materializar. |
| Add, Sub, Mul, Div | Aritmética elemento a elemento con broadcasting. Aparecen sumas residuales, SiLU, escalado por stride, cálculo de esquinas y división por dos. La división entera del subgrafo de formas calcula un límite de corte. | Θ(E) y E. |
| Sigmoid | Y=1/(1+exp(−X)), aplicado a SiLU y a las clases. | Θ(E) y E. |
| MaxPool | Máximo local por canal. | O(EK) y E. |
| Softmax | Exponencial normalizada a lo largo del eje de bins, con reducción por grupo. | Θ(E) y E. |
| Reshape | Conserva el orden lineal y el número de elementos. | O(R) metadatos con vista; Θ(E) si exige copia. |
| Transpose | Y[b,k,t,a]=X[b,t,k,a]. | O(R) al permutar strides o Θ(E) si se materializa. |
| Slice | Dos cortes extraen los primeros y los últimos dos canales de distancias. | O(R) para una vista o Θ(E) para una copia. |
| Shape | Devuelve el vector entero de dimensiones de la entrada DFL. | Θ(R) y R enteros. |
| Gather | Lee el elemento solicitado del vector de dimensiones en eje 0. | O(1) y un entero en este grafo. |
| Constant, Identity | Constant entrega un literal del grafo. Cada uno de los 51 Identity apunta directamente a un inicializador y devuelve su mismo valor. | O(1) si se usa la referencia al almacenamiento existente; Θ(E) si se copia. |

## Contraste y reproducción

En el YAML instanciado hay 57 convoluciones con BN y SiLU, seis proyecciones finales con sesgo y la proyección fija DFL. El total de pesos de kernel es 834 196. Antes de la fusión se añaden 108 sesgos de las seis proyecciones (3×(16+20)) y 5 088 parámetros BN (2×2 544), para 839 392 parámetros. Después de la fusión, las conexiones lógicas de Conv consumen 834 196 pesos y 2 652 sesgos. La exportación comparte valores idénticos mediante Identity y almacena 834 688 elementos únicos en 76 inicializadores. Los literales Constant pertenecen a otra categoría. Esta diferencia de representación explica por qué contar inicializadores directamente no recupera los parámetros del modelo entrenable.

La instrumentación contabilizó 64 llamadas Conv2d, 44 901 120 MACs y una salida de 8 064 elementos FP32. El script calcula los MACs a partir de las dimensiones efectivamente producidas por cada convolución. Comprueba las cifras del registro previo y guarda los resultados por bloque. Las lecturas y escrituras de Split y Concat, los exponentes de SiLU y Softmax y las comparaciones de pooling quedan fuera de la convención MAC. Un MAC nominal carece de equivalencia fija en ciclos o tráfico físico.

Desde la raíz del repositorio de investigación y con el entorno local de upstream:

```powershell
& ../upstream/TinyissimoYOLO/.venv/Scripts/python.exe scripts/vision/reconstruir_bloques_v8.py ../upstream/TinyissimoYOLO results/modelos/ingenieria-tinyissimo-v8/bloques.csv
```

El script usa los pesos que PyTorch inicializa al construir el YAML y registra el grafo antes de fusionar BN. Como contraste de las ecuaciones, recupera los logits de los tres mapas, reconstruye DFL, anclas, coordenadas y Sigmoid en NumPy FP64 y compara los 8 064 valores con la salida PyTorch FP32. En la entrada de ceros el error absoluto máximo observado fue 1.29353511409×10⁻¹¹ y la comparación pasó con atol=10⁻⁴ y rtol=10⁻³. Esta entrada tiene poca diversidad de logits. La identificación del ONNX particular requiere su hash y su análisis separado.
