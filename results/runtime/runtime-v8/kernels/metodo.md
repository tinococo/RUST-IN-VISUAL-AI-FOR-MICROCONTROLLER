# Atribución temporal a C2f 4 y 6

El grafo optimizado contiene diez productos `OptMatMul` por cada seis convoluciones originales en cada bloque. Tract divide el trabajo de las proyecciones 1×1. Dos productos pueden consumir paneles del mismo productor. El script cuenta cada productor una sola vez en el subtotal y usa el id de evaluación para enlazar las 30 muestras del plan con su arista de entrada. El nombre del kernel es el candidato único configurado para ese nodo ejecutado; el PR #44 confirmó por breakpoint la entrada en esos símbolos para el modelo completo.

En las convoluciones espaciales aparece `LazyIm2col`. Su evaluación entrega un descriptor que conserva el tensor y los parámetros de acceso. La materialización diferida de paneles durante el producto se carga al tiempo de `OptMatMul`. Para las proyecciones 1×1, `OptMatMulPack` realiza trabajo de empaquetado explícito. La columna `pack_ns` suma la preparación explícita y la construcción de descriptores. Es una medida parcial del empaquetado total. `mmm_ns` incluye cálculo, empaquetado diferido, operaciones fusionadas y gestión del scratch. Los tiempos instrumentados no permiten descomponer por sí solos ese intervalo ni cuantificar la preparación de pesos en la inicialización.

Se obtiene un subtotal por pasada sumando los intervalos de los nodos atribuidos al bloque por prefijo, más cualquier preparador identificado por arista. Las medianas se calculan después de sumar. El denominador del porcentaje del grafo es la suma de intervalos de nodos en esa misma pasada. La ejecución exterior incluye además planificación y otros costes. La precisión indicada en los CSV corresponde a unidades del reloj; la variabilidad del sistema operativo limita la interpretación de diferencias pequeñas.

Para reproducir, generar primero `../tract/grafo.csv` y `../tract/tiempos.csv` con el ejecutable instrumentado, y después ejecutar desde la raíz:

```powershell
python results/runtime/runtime-v8/kernels/atribuir.py
```

`convoluciones.csv` enlaza los productos y preparadores, identifica los demás productores y conserva las medianas individuales. `muestras.csv` conserva los subtotales por pasada y `resumen.csv` las medianas por bloque. El código comprueba la unicidad del kernel candidato. Los valores corresponden al modelo, tensor y CPU de la ejecución instrumentada.
