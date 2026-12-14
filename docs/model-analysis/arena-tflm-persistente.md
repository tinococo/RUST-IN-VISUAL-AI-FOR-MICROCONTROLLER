# Cola persistente y memoria temporal del arena de TFLM con ESP-NN en el ESP32-S3

**Fecha:** 5-6 de diciembre de 2026. **Autor:** el agente de apoyo (1chan). **Issue:** #15. **Etapa:** E (memoria).

Este documento completa [Arena de TFLM con los scratch de ESP-NN](arena-tflm-esp-nn.md), que solo calcula la sección no persistente (*head*: activaciones y scratch). Aquí se reconstruye, a partir del código fuente, todo lo demás que TFLM coloca en el arena durante `MicroInterpreter::AllocateTensors()` para los mismos 18 modelos:

- la **cola persistente**, desglosada por concepto;
- la **memoria temporal** de `Prepare` y de la planificación;
- una **arena mínima estimada**, que combina las fases con el *head* de la etapa E.

**Es una simulación en host. Ninguna cifra es una medición en el ESP32-S3.** Los tamaños de las estructuras sí son los del destino: se obtuvieron compilando con el toolchain de Xtensa y leyendo el objeto, no se suponen.

## 1. Fuentes y versiones

| Componente | Versión | Papel |
|---|---|---|
| `tflite-micro` | `c30ea54c` | Allocator, intérprete, planificador y kernels comunes. Cabeceras para la sonda de tamaños |
| `esp-tflite-micro` | `131773e6` | Glue de ESP-NN (`kernels/esp_nn/*.cc`). Su `CMakeLists.txt:56-70` decide qué kernels se sustituyen |
| `flatbuffers` | `v25.9.23` (`18724097`) | Solo cabeceras, para compilar la sonda. Es la versión que exige `schema_generated.h:11-14`. Se clonó en un directorio temporal, fuera del repositorio |
| Compilador | `xtensa-esp32s3-elf-g++` 16.1.0 (crosstool-NG esp-16.1.0_20260609) | Tamaños y alineaciones en Xtensa LX7 (`__SIZEOF_POINTER__ = 4`, `__SIZEOF_SIZE_T__ = 4`) |

`procedencia.json` guarda el blob de Git de los 29 archivos consultados en ambos repositorios. Coinciden 27. Los dos que difieren son `micro_interpreter.cc` y `micro_interpreter_graph.cc`: se revisó el diff y solo toca el profiler y los vectores de E/S ausentes. No cambia ninguna reserva.

En `esp-tflite-micro`, ESP-NN sustituye `add`, `conv`, `depthwise_conv`, `fully_connected`, `quantize`, `mul`, `pad`, `pooling`, `reduce`, `softmax` y `transpose`, entre otros (`CMakeLists.txt:59-60`). `RESHAPE`, `RESIZE_NEAREST_NEIGHBOR` y `DEQUANTIZE` usan el kernel de referencia de TFLM. `USE_TFLM_COMPRESSION` no se define, así que no hay reservas de compresión.

## 2. Método

### 2.1 Tamaños de las estructuras

`scripts/vision/arena_tflm_persistente_sizeof.cc` incluye las cabeceras de TFLM y define una constante `extern "C" const unsigned` con `sizeof` y `alignof` por estructura. Se compila con las banderas de `esp-tflite-micro` (`-DTF_LITE_STATIC_MEMORY -DESP_NN …`, `CMakeLists.txt:123-129`). Los valores se leen del `.rodata` del objeto con `xtensa-esp32s3-elf-nm -S` y `xtensa-esp32s3-elf-objdump -s -j .rodata`.

Hay dos excepciones:

- Las estructuras locales a un espacio de nombres anónimo de un `.cc` no se pueden incluir. Se replican campo a campo en la sonda, con la cita de su definición, y se compilan igual. Son `MicroBuiltinDataAllocator` (`micro_allocator.cc:60-79`), `NodeData` de conv/depthwise (`esp_nn/conv.cc:40-45`, `esp_nn/depthwise_conv.cc:39-44`) y de softmax (`esp_nn/softmax.cc:43-48`), y `QuantizeLutData` (`esp_nn/quantize.cc:37-41`).
- Para evaluar `GreedyMemoryPlanner::per_buffer_size()` como constante, sus tipos anidados privados se abren solo durante el `#include` de esa cabecera. La disposición en memoria no cambia.

`XTENSA` no está predefinida: `__XTENSA__` sí lo está. Por eso los campos `#if defined(XTENSA)` de `conv.h` y `fully_connected.h`, que son de los kernels HiFi de Cadence, no entran.

| Estructura | sizeof (B) | alignof (B) | Origen |
|---|---:|---:|---|
| `TfLiteEvalTensor` | 12 | 4 | compilado |
| `TfLiteTensor` | 40 | 4 | compilado |
| `TfLiteNode` | 28 | 4 | compilado |
| `TFLMRegistration` | 28 | 4 | compilado |
| `NodeAndRegistration` | 32 | 4 | compilado |
| `ScratchBufferHandle` | 4 | 4 | compilado |
| `internal::ScratchBufferRequest` | 12 | 4 | compilado |
| `AllocationInfo` | 24 | 4 | compilado |
| `SubgraphAllocations` | 8 | 4 | compilado |
| `MicroAllocator` | 36 | 4 | compilado |
| `SingleArenaBufferAllocator` | 36 | 4 | compilado |
| `GreedyMemoryPlanner` | 44 | 4 | compilado |
| `GreedyMemoryPlanner::per_buffer_size()` | 40 | — | compilado |
| `MicroBuiltinDataAllocator` | 8 | 4 | réplica compilada |
| `TfLiteAffineQuantization` | 12 | 4 | compilado |
| `TfLiteIntArray` (cabecera; + 4 B por elemento) | 4 | 4 | compilado |
| `MicroArenaBufferAlignment()` | 16 | — | compilado |
| `NodeData` de conv y depthwise (`OpDataConv` 56 + `buffer_idx`) | 60 | 4 | réplica compilada |
| `OpDataFullyConnected` | 48 | 4 | compilado |
| `OpDataPooling` | 32 | 4 | compilado |
| `OpDataAdd` | 60 | 4 | compilado |
| `OpDataMul` | 36 | 4 | compilado |
| `OpData` de pad | 56 | 4 | compilado |
| `OpDataReduce` | 44 | 4 | compilado |
| `NodeData` de softmax (`SoftmaxParams` + `buffer_idx`) | 64 | 8 | réplica compilada |
| `QuantizeLutData` (`OpDataQuantizeReference` 32 + LUT de 256 + `bool`) | 296 | 8 | réplica compilada |
| `DequantizeOpData` | 32 | 8 | compilado |
| `TfLiteConvParams` / `TfLiteDepthwiseConvParams` | 28 / 28 | 4 | compilado |
| `TfLitePoolParams` / `TfLiteReshapeParams` | 40 / 36 | 4 | compilado |
| `TfLiteFullyConnectedParams` / `TfLiteAddParams` | 24 / 8 | 4 | compilado |
| `TfLiteMulParams` / `TfLiteSoftmaxParams` | 4 / 4 | 4 | compilado |
| `TfLiteReducerParams` / `TfLiteResizeNearestNeighborParams` | 1 / 2 | 1 | compilado |

Ningún tamaño es estimado: si algo no hubiera compilado, se habría marcado como estimación.

### 2.2 Flujo de asignación reconstruido

Se supone la construcción habitual `MicroInterpreter(model, resolver, tensor_arena, size)`, con un arena alineado a 16 B en la base y en el tamaño. Con `preserve_all_tensors = false`, el planificador es `GreedyMemoryPlanner` (`micro_interpreter.cc:64-66`).

`SingleArenaBufferAllocator` usa dos extremos del arena:

- La **cola** crece hacia abajo desde el final: `tail = AlignPointerDown(tail - n, a)` (`single_arena_buffer_allocator.cc:107-122`).
- El ***head*/temp** crece hacia arriba desde el inicio. `AllocateTemp` alinea hacia arriba y `DeallocateTemp` no devuelve memoria (`:124-160`). Solo `ResetTempAllocations` devuelve `temp_` al *head*.

Cada reserva falla si las dos zonas se cruzan. El script simula ese puntero, en el orden real del código:

| Fase | Reserva | Zona | Alineación | Código |
|---|---|---|---|---|
| `MicroAllocator::Create` | `SingleArenaBufferAllocator`, `GreedyMemoryPlanner`, `MicroAllocator` | cola | `alignof` | `micro_allocator.cc:552-579`, `84-102`; `single_arena_buffer_allocator.cc:43-52` |
| `StartModelAllocation` | `MicroBuiltinDataAllocator`, `SubgraphAllocations`, `TfLiteEvalTensor` × tensores, `NodeAndRegistration` × operadores | cola | `alignof` | `micro_allocator.cc:636-664`, `1036-1068`, `770-793` |
| `StartModelAllocation` | `ScratchBufferRequest` × 12 (búfer redimensionable) | *head* | 4 | `:1232-1248`, `:53` |
| Parse | `TfLite*Params` de cada operador con opciones (no los de PAD, QUANTIZE, DEQUANTIZE y TRANSPOSE) | cola | `alignof` | `micro_interpreter.cc:107-198`; `flatbuffer_conversions.cc` (`Allocate<T>()`) |
| `InitSubgraphs` | `user_data` de cada Init | cola | **16** | `micro_interpreter_graph.cc:101-137`; `micro_allocator.cc:689-692` |
| `Prepare` del nodo i | `TfLiteTensor` temporales, más `TfLiteAffineQuantization` y `zero_point` si el tensor está cuantizado | temp | 4 | `micro_allocator.cc:861-903`, `286-330` |
| `Prepare` del nodo i | multiplicador y desplazamiento por canal (`4 × canales` cada uno) | cola | **16** | `esp_nn/conv.cc:100-106`, `esp_nn/depthwise_conv.cc:218-223`, `fully_connected_common.cc:111-116` |
| fin del nodo i | `ResetTempAllocations` y redimensionado a `12 × (peticiones + 12)` | *head* | 4 | `micro_allocator.cc:735-763` |
| `FinishModelAllocation` | `ScratchBufferHandle` × peticiones | cola | `alignof` | `:1213-1230` |
| `CommitStaticMemoryPlan` | `subgraph_offsets` y `AllocationInfo` × (tensores + peticiones) | temp | 4 | `micro_allocation_info.cc:104-145` |
| `CommitStaticMemoryPlan` | todo el hueco restante, para las tablas del greedy (`per_buffer_size` × búferes) | temp | 16 | `micro_allocator.cc:1158-1172`; `greedy_memory_planner.cc:63-87` |
| tras planificar | *head* = máximo del plan (`ReserveNonPersistentOverlayMemory`) | *head* | 16 | `micro_allocator.cc:1200-1210` |
| `AllocateTensors` | punteros de E/S y `TfLiteTensor` persistentes de E/S, con su cuantización | cola | 16 / `alignof` | `micro_interpreter.cc:232-276`; `micro_allocator.cc:795-835` |

Tensores temporales por operador, en el orden de llamada:

| Operador | Tensores temporales | Código |
|---|---|---|
| `CONV_2D`, `DEPTHWISE_CONV_2D` | 3 del glue (salida, entrada, filtro) + 4 de `CalculateOpData*` (entrada, filtro, sesgo, salida) | `esp_nn/conv.cc:62-70` y `conv_common.cc:97-106`; `esp_nn/depthwise_conv.cc:174-182` y `depthwise_conv_common.cc:99-108` |
| `FULLY_CONNECTED` | entrada, filtro, sesgo, salida | `esp_nn/fully_connected.cc:56-65` |
| `ADD`, `MUL` | 2 entradas y la salida | `add_common.cc:85-92`, `mul_common.cc:40-47` |
| `PAD` | entrada, paddings, valor constante (si hay 3 entradas), salida | `pad_common.cc:37-48` |
| `AVERAGE_POOL_2D`, `MAX_POOL_2D`, `RESHAPE`, `SOFTMAX`, `DEQUANTIZE` | entrada y salida | `pooling_common.cc:58-62`, `reshape_common.cc:34-38`, `esp_nn/softmax.cc:138-141`, `dequantize_common.cc:37-39` |
| `QUANTIZE` | entrada y salida, dos veces (referencia + LUT de ESP-NN) | `quantize_common.cc:40-42`, `esp_nn/quantize.cc:64-65` |
| `MEAN` | entrada, salida y ejes | `reduce_common.cc:237-242` |
| `RESIZE_NEAREST_NEIGHBOR`, `TRANSPOSE` | 2 entradas y la salida | `resize_nearest_neighbor.cc:40-45`, `transpose.h:29-35` |

El número de peticiones de scratch por nodo se toma de `results/runtime/arena-tflm-esp-nn/scratch-por-capa.csv`, variante de 64 KB. Para `MEAN` se cuenta con `reduce_common.cc:250-264`. El total coincide en los 18 modelos con `peticiones_scratch_64K` de la etapa E, y el número de tensores planificados con `tensores_planificados`. El script se detiene si no coinciden.

### 2.3 Requisito de cada fase

- **Prepare del nodo i:** fin de sus temporales más la cola tras su `Prepare`. En conv y depthwise es exacto, porque la última reserva temporal (de `CalculateOpData*`) es posterior a la persistente por canal. En el resto de operadores es una cota superior.
- **Planificación:** `AlignUp(fin de AllocationInfo, 16)` + `per_buffer_size × búferes` + `AlignUp(cola antes de las E/S, 16)`.
- **Final:** *head* de la etapa E (`arena_greedy_64K_B`) más la cola final.

La **arena mínima estimada** es `AlignUp(máximo de las tres, 16)`. La fase final debería coincidir con lo que devuelve `arena_used_bytes()` justo después de `AllocateTensors()`, siempre que el arena esté alineado. Lo devuelve `GetNonPersistentUsedBytes() + GetPersistentUsedBytes()` (`micro_allocator.cc:765-768`). Es una predicción que se puede refutar con una medición.

## 3. Resultados

| Modelo | *Head* etapa E (B) | Cola persistente (B) | de ella, por canal (B) | Temporal de planificación (B) | Prepare máx. (B) | Planificación (B) | Arena mínima estimada (B) | Persistente / arena |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| mcunet-in0 | 87 040 | 77 004 | 62 656 | 13 488 | 89 780 | 90 368 | 164 048 | 46,9 % |
| mcunet-in1 | 153 728 | 69 452 | 56 064 | 12 592 | 82 208 | 81 920 | 223 184 | 31,1 % |
| mcunet-in2 | 453 600 | 87 212 | 69 952 | 16 160 | 100 064 | 103 248 | 540 816 | 16,1 % |
| mcunet-in3 | 449 728 | 86 764 | 69 504 | 16 160 | 99 616 | 102 800 | 536 496 | 16,2 % |
| mcunet-in4 | 662 208 | 109 932 | 93 632 | 15 280 | 122 748 | 125 072 | 772 144 | 14,2 % |
| mcunet-vww0-oficial | 111 360 | 54 316 | 40 928 | 12 592 | 58 344 | 66 784 | 165 680 | 32,8 % |
| mcunet-vww1-oficial | 161 472 | 63 276 | 48 928 | 13 488 | 66 172 | 76 640 | 224 752 | 28,1 % |
| mcunet-vww2-oficial | 304 064 | 94 060 | 72 928 | 19 728 | 99 432 | 113 664 | 398 128 | 23,6 % |
| mbv2-w035-r144 | 511 680 | 74 236 | 57 664 | 15 544 | 87 064 | 89 656 | 585 920 | 12,7 % |
| proxyless-w03-r176 | 388 992 | 73 884 | 54 400 | 18 232 | 86 788 | 91 992 | 462 880 | 16,0 % |
| micronets-vww2-oficial | 68 624 | 38 796 | 27 712 | 11 552 | 41 128 | 50 224 | 107 424 | 36,1 % |
| micronets-vww3-oficial | 194 032 | 58 764 | 47 680 | 11 584 | 61 096 | 70 224 | 252 800 | 23,2 % |
| micronets-vww4-oficial | 131 328 | 54 236 | 42 816 | 11 768 | 56 568 | 65 880 | 185 568 | 29,2 % |
| nanou-botanicgarden | 153 856 | 7 900 | 2 336 | 6 120 | 8 548 | 13 896 | 161 760 | 4,9 % |
| nanou-tinyagri | 153 856 | 7 900 | 2 336 | 6 120 | 8 548 | 13 896 | 161 760 | 4,9 % |
| person-detect-tflm | 73 904 | 27 116 | 21 920 | 5 768 | 30 768 | 32 760 | 101 024 | 26,8 % |
| mobilenetv2-wv | 1 215 024 | 54 220 | 42 624 | 11 672 | 70 380 | 65 752 | 1 269 248 | 4,3 % |
| tinyengine-mcunetv2-large | 2 451 840 | 151 000 | 128 128 | 28 072 | 157 264 | 178 984 | 2 602 848 | 5,8 % |

«Temporal de planificación» es el *head* de peticiones más `AllocationInfo` más las tablas del greedy. En la tabla aparece sin la cola. Las columnas «Prepare máx.» y «Planificación» sí incluyen la cola de su momento.

Observaciones:

1. **La fase final fija la arena en los 18 modelos.** Las tablas temporales (de 5 768 B a 28 072 B) caben siempre en el hueco que después ocupa el *head*, y la fase final supera a las otras dos en al menos 57 196 B (micronets-vww2). Por tanto, arena mínima estimada = *head* + cola persistente, redondeado a 16 B.
2. **La cola persistente va de 7 900 B (Nano-U) a 151 000 B (TinyEngine MCUNetV2-large).** Es del 4,3 % al 46,9 % de la arena estimada. Frente al *head* del PR #59, la arena crece entre ×1,045 (mobilenetv2-wv) y ×1,885 (mcunet-in0).
3. **Los multiplicadores y desplazamientos por canal dominan la cola:** del 30 % (Nano-U) al 85 % (TinyEngine). Son `2 × 4 × canales_de_salida` por conv o depthwise, con alineación a 16. En los modelos tipo MobileNetV2 con expansión, superan al resto de estructuras juntas.
4. **Las demás partes son pequeñas.** `TfLiteEvalTensor` ocupa de 1 068 B a 4 560 B, `NodeAndRegistration` de 992 B a 5 216 B, los datos de operador de 1 888 B a 9 696 B y los datos de builtin de 864 B a 2 524 B. El relleno de alineación suma de 136 B a 976 B.
5. **Casos extremos.**
    - mcunet-in0: el *head* es pequeño (87 040 B) y la cola casi lo iguala (77 004 B). Es el caso en que más error introducía ignorar la cola.
    - micronets-vww2: arena estimada de 107 424 B frente a 68 624 B de *head* (+56 %).
    - mobilenetv2-wv y Nano-U: la cola es menor del 6 % y la arena la fija el *head*.

Ninguna de estas cifras dice si el modelo cabe en la SRAM interna del ESP32-S3. Faltan la RAM del resto del firmware y la medición en el dispositivo.

## 4. Reproducción

```bash
# Desde la raíz del repositorio. Cabeceras de flatbuffers 25.9.23 en un directorio temporal nuevo.
T="$(cygpath -w "$TEMP")\\neuroyams-persistente"
git clone --depth 1 --branch v25.9.23 https://github.com/google/flatbuffers.git "$T\\flatbuffers-src"
../.tflite-venv/Scripts/python.exe -I scripts/vision/arena_tflm_persistente.py \
    --flatbuffers "$T\\flatbuffers-src\\include" --compilacion "$T\\obj"
# Sin toolchain de Xtensa, reutilizando los tamaños ya compilados:
../.tflite-venv/Scripts/python.exe -I scripts/vision/arena_tflm_persistente.py \
    --reutilizar-tamanos results/runtime/arena-tflm-persistente/procedencia.json
```

Requiere el toolchain `~/.rustup/toolchains/esp/xtensa-esp-elf/bin/xtensa-esp32s3-elf-{g++,nm,objdump}` y los resultados de la etapa E en `results/runtime/arena-tflm-esp-nn/`. Escribe en `results/runtime/arena-tflm-persistente/`:

- `arena-minima-por-modelo.csv`: una fila por modelo, con la cola por concepto, los requisitos de cada fase, la fase limitante, la arena mínima estimada y las fracciones.
- `persistente-por-concepto.csv`: modelo, fase, concepto, número de reservas, bytes pedidos y bytes consumidos con alineación.
- `prepare-por-nodo.csv`: por nodo, los tensores temporales, el *head* de peticiones, el fin de temporales, la cola y el requisito.
- `procedencia.json`: commits, blobs de las fuentes y del glue, versión y commit de flatbuffers, compilador, banderas, comandos (con rutas anonimizadas), tamaños compilados, SHA-256 de los scripts, de la entrada de la etapa E y de los modelos.

## 5. Limitaciones

- **No es una medición.** Falta ejecutar en el ESP32-S3 con `RecordingMicroAllocator` o leer `arena_used_bytes()` tras `AllocateTensors()`. Hasta entonces, la arena mínima es una estimación, **NO DEMOSTRADA** en el dispositivo.
- **Configuración supuesta.** ESP-NN activado (`-DESP_NN`), caché de datos de 64 KB, planificador greedy, un solo subgrafo, sin plan offline ni tensores variables, int8 en conv y depthwise y sin softmax int16. Arena alineado a 16 B; si no lo está, se pierden hasta 15 B.
- **Réplicas.** Cuatro estructuras locales de `.cc` y `MicroBuiltinDataAllocator` se replicaron a mano. Están compiladas, pero dependen de que la réplica sea fiel; las definiciones citadas se pueden comparar línea a línea.
- **`Prepare` de operadores sin reserva por canal.** Su requisito es una cota superior. No influye en el resultado, porque esa fase nunca limita.
- **Fuera del arena.** No se cuentan el objeto `MicroInterpreter`, el resolver, la pila, el heap de ESP-IDF, los búferes del worker de doble núcleo de ESP-NN ni las cachés.
- **Dependencias externas.** Las cabeceras de flatbuffers se descargaron (v25.9.23) para compilar la sonda. No afectan a ningún tamaño de las estructuras medidas, pero son una dependencia de reproducción.

## 6. Próximos pasos

1. Medir `arena_used_bytes()` en el ESP32-S3 con, al menos, mcunet-in0, micronets-vww2 y person-detect. Son los tres casos en que la cola pesa más. Contrastarlo con `requisito_final_B`.
2. Si se confirma, usar `arena_minima_estimada_B` en lugar del *head* en las comparaciones de memoria de la etapa E.
3. Hipótesis para una propuesta aparte, sin tocar el runtime: los multiplicadores por canal podrían precalcularse en flash, como hace el generador de TinyEngine (`const int32_t multiplier…[]`, `upstream/tinyengine/code_generator/CodeGenerator.py:937-947`). Antes hay que demostrar la equivalencia numérica y medir el efecto en latencia.
