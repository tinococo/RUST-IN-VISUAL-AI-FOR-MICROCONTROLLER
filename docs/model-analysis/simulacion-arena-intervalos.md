# Simulación de arena por intervalos en TinyissimoYOLO V8

El objetivo del Issue #15 es determinar cuánta memoria de activaciones puede reservar una arena estática que ejecute en serie el ONNX materializado de V8. Se reutilizó el CSV de vidas del PR #44 en el commit base `6e238eb8ab7741f056dfa78af48523205e45236d`. La simulación del 4 de diciembre de 2026 incluye 248 activaciones y la entrada. Las 74 constantes y los 76 inicializadores quedan fuera del presupuesto. Los offsets, la configuración con hash y las estadísticas del solver se conservan en `results/runtime/arena-intervalos-v8/`.

| Estrategia simulada | Arena en bytes | Exceso sobre el máximo simultáneo |
|---|---:|---:|
| Reservas secuenciales sin reutilización | 5 527 024 | 4 740 592 |
| Intervalos en orden de producción, primer hueco | 983 040 | 196 608 |
| Greedy por tamaño descendente, primer hueco | 786 432 | 0 |
| CP-SAT con una guía greedy y una cota de volumen | 786 432 | 0 |

El mayor volumen ocurre donde la primera SiLU del ONNX materializa tres mapas de 262 144 B. Una arena que admita esas tres vidas simultáneas necesita al menos 786 432 B. El verificador independiente comprobó un mapa con ese tamaño en el que cada tensor cabe, conserva el alineamiento y respeta los saltos residuales. Este par de cotas certifica optimalidad dentro del modelo de planificación. La formulación CP-SAT también devolvió OPTIMAL con cota 49 152 unidades de 16 B. El plan sugerido ya alcanzaba esa cota y la ejecución requirió cero ramas de búsqueda. La coincidencia es específica de este grafo y calendario.

El estado de Tract, los pesos, el stack y los espacios de trabajo de kernels exigen presupuestos adicionales. El ejemplo supone una sola región de memoria, ejecución serial, formas estáticas y salidas independientes. Una vista requiere conservar su almacenamiento base hasta el último lector de todos los alias. Adoptar esa semántica o introducir fusión cambiaría el conjunto de intervalos. El análisis de un backend debe usar su plan optimizado y sus contratos de kernels.

## Formulación

Sea $I_i=[p_i,u_i]$ la vida inclusiva desde el productor hasta el último consumidor del tensor $i$. La entrada comienza en el paso cero y el resultado final conserva el centinela de salida. Los bytes lógicos $b_i$ se reservan en unidades de $a=16$ bytes, con $q_i=\lceil b_i/a\rceil$. Dos tensores interfieren cuando $\max(p_i,p_j)\leq\min(u_i,u_j)$. Compartir el paso del último lector impide solapar sus direcciones. NetworkX representa este grafo de interferencia con 249 vértices y 890 aristas.

El offset entero de cada tensor es $a x_i$. Se minimiza $aH$, sujeto a $x_i\geq0$ y $x_i+q_i\leq H$. Cada arista introduce un booleano $z_{ij}$ que activa exactamente una de las desigualdades $x_i+q_i\leq x_j$ o $x_j+q_j\leq x_i$. La barrida de eventos suma $q_i$ en $p_i$ y lo resta en $u_i+1$. Su máximo es una cota inferior de $H$. El mejor mapa heurístico determina la cota superior. Los métodos por intervalos y por tamaño buscan el primer hueco en las direcciones ocupadas por tensores que interfieren. El segundo puede colocar primero un tensor producido tarde, ya que la planificación es previa a la ejecución.

| Método | Trabajo de esta implementación | Almacenamiento de planificación |
|---|---|---|
| Secuencial | O(n) para asignar tras ordenar | O(n) |
| Barrida de volumen vivo | O(n log n) | O(n) |
| Primer hueco por intervalos o por tamaño | O(n² log n) en el peor caso, al ordenar las reservas en conflicto para cada tensor | O(n) para offsets y huecos de la iteración |
| Grafo NetworkX | O(n²) comprobaciones de intersección | O(n+m) con m aristas |
| CP-SAT | Modelo de O(n+m) variables y restricciones. La búsqueda combinatoria puede explorar órdenes exponencialmente numerosos | Grafo, formulación y memoria interna del solver según instancia |
| Verificación independiente | O(n²) cotejando pares sin usar las aristas del solver | O(n) |

## Diseño propuesto de componentes

| Componente | Objetivo y restricciones | Algoritmo, producto y coste |
|---|---|---|
| GraphAnalyzer | Reconstruir el DAG conservando puertos, formas, tipos, dependencias y pesos. Rechazar ciclos, formas incompatibles o dinámicas sin cota | Indexar productor y consumidores por tensor, comprobar entradas, ordenar topológicamente. O(V+E) en tiempo y espacio, además del tamaño de metadatos |
| LifetimeAnalyzer | Obtener productor y último lector, con centinelas para entrada y salida, contemplando reutilización por salto y concurrencia | Bajo orden serial, recorrer aristas para mínimos y máximos O(V+E). Si hay vistas, propagar fin máximo al propietario. Para ejecuciones paralelas se requieren relaciones de precedencia o eventos de sincronización |
| MemoryPlanner | Minimizar la capacidad por región respetando vidas y alineación | Barrida y greedy para plan inicial, CP-SAT para certificar o acotar según presupuesto. Las complejidades anteriores aplican a la instancia monorregión |
| BufferArena | Servir direcciones previamente verificadas, con capacidad y alineación de la base compatibles con el plan | Consultar offset por id, verificar offset+tamaño y devolver vista en O(1). En Rust, delimitar préstamos según la vida y separar regiones simultáneamente mutables. Construir tabla de n offsets O(n) |
| KernelOptimizer | Comparar implementaciones equivalentes de cada operador sujetas a exactitud, ISA, layout, presupuesto de scratch y alineación | Evaluar K candidatos por nodo con fixtures. O(KV) evaluaciones más el coste de ejecutarlas. La selección global acopla conversiones y espacio de trabajo entre nodos. Requiere planificación conjunta o estimación explícita de transiciones |
| MemoryProfiler | Contrastar un plan con asignaciones y liberaciones reales, también de scratch, conservando ventanas de inicialización e inferencia | Para A eventos, barrida O(A) con tabla hash de punteros vivos y contadores de pico por región. Registrar residencias del proceso y bytes solicitados por separado, validar el coste de la instrumentación. Espacio O(L) con L reservas vivas, más O(A) si se retiene toda la traza |

Se implementó aquí el simulador de planificación offline y su verificador. La integración de los componentes propuestos en firmware requiere kernels compatibles, validación de alias y observaciones en el destino.

## Contraste con sistemas publicados

- **TinyEngine** genera código especializado y dispone de un planificador en su generador. Para este estudio interesa ubicar las activaciones antes del despliegue e inspeccionar alias permitidos por cada kernel. Su plan efectivo depende de las formas y de las transformaciones elegidas. [Implementación TinyEngine](https://github.com/mit-han-lab/tinyengine)
- **TFLite Micro** distingue head para asignaciones compartidas, espacio temporal y tail persistente. Admite un plan offline y puede colocar scratch alrededor de offsets fijos. De ahí que el resultado matemático de esta simulación cubra solamente una parte de la arena requerida en una ejecución TFLM. [Gestión de memoria de TFLM](https://github.com/tensorflow/tflite-micro/blob/main/tensorflow/lite/micro/docs/memory_management.md)
- **MicroFlow** genera código Rust para el modelo durante la compilación. Para comparar el enfoque generado con una arena explícita se deben revisar los operadores admitidos y el mapa de memoria del binario concreto, distinguiendo estáticos, stack y heap. [Artículo de MicroFlow](https://arxiv.org/abs/2409.19432)
- **MCUNetV2** programa regiones espaciales en etapas tempranas. Cambian las vidas y tamaños de los tensores intermedios y aparece cómputo redundante en los halos. Una prueba comparable exigiría otro calendario, con su propia cota y el recuento del trabajo extra. [Publicación de MCUNetV2](https://arxiv.org/abs/2110.15352)
- **MCU-MixQ** vincula precisión mixta con kernels y soporte de hardware. Cambiar bits por valor altera los anchos, pero también introduce empaquetado, posibles conversiones y restricciones de exactitud. La transferencia al ESP32-S3 necesita comprobar instrucciones, scratch y calibración con pesos entrenados. [Publicación de MCU-MixQ](https://arxiv.org/abs/2407.18267)

## Reproducción

Desde la raíz, con Python 3.11 en un entorno aislado, instalar las versiones registradas y ejecutar las pruebas y el simulador. Para otro modelo, aportar un CSV compatible con nombre único, clase, tamaño, productor, último uso y lista de consumidores por fila. La alineación y el presupuesto determinista de CP-SAT son configurables.

```powershell
python -m pip install -r results/runtime/arena-intervalos-v8/requirements.txt
python scripts/vision/test_simular_arena.py
python scripts/vision/simular_arena.py results/modelos/ingenieria-tinyissimo-v8/tensores.csv results/runtime/arena-intervalos-v8
python -m mkdocs build --strict
```

Las pruebas cubren intersección en extremos inclusivos, liberación entre pasos consecutivos, alineación y una rama retenida hasta su último consumidor. Antes de trasladar un plan al MCU quedan pendientes los efectos del layout de cada kernel, la ubicación en SRAM/PSRAM, scratch por nodo, DMA, fragmentación externa y la validación física.
