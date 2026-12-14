# Ingeniería inversa de TinyissimoYOLO en host: por qué cuesta cada operador

**Fecha:** 5 de diciembre de 2026. **Autor:** el agente de apoyo. **Issues:** #14, #15 y #18. **Modelos:** V8, V1, V1-small y V5 (ONNX FP32 de 128 × 128 con pesos sin entrenar).

Todas las cifras son de **host x86-64**: Intel Core i7-13650HX, Windows 11, `tract-onnx 0.21.18` con `tract-core`/`tract-linalg 0.21.20` y el `Cargo.lock` del PR #45. **Nada de esta página describe el ESP32-S3 ni el Xtensa LX7.** El objetivo no es solo saber qué operador tarda más, sino explicar por qué, desde la matemática del operador hasta las instrucciones y la gestión de memoria.

## 1. Muestreo estadístico frente a medición exacta

| Método | Qué mide | Exactitud | Limitación de atribución |
|---|---|---|---|
| Perfil instrumentado (PR #45) | Tiempo de cada nodo con `Instant` | Exacto por nodo, pero perturbado | La instrumentación añade un coste fijo en cada uno de los 435 nodos evaluados: la suma (7,44 ms) supera la latencia real |
| Muestreador propio (`firmware/muestreador-cpu`) | Pila del hilo de inferencia cada 0,5–1,5 ms aleatorios | Estadística: IC del 95 % ≤ ±1 punto con 9 286 muestras | Pausa el hilo (mediana 29 µs); no ve el tiempo del kernel de Windows |
| ETW con xperf (registrador del kernel, 4 kHz) | Pila de usuario y kernel en cada interrupción del temporizador | Estadística: 61 905 muestras, IC ≤ ±0,4 puntos | Sesgo de *skid*: la muestra cae en la instrucción siguiente a la que espera |
| Eventos ETW `VirtualAlloc`/`VirtualFree` | Cada llamada de memoria virtual | **Exacto** (recuento de eventos) | Solo memoria virtual, no el heap interno |
| Contador `PageFaultCount` del proceso | Fallos de página | **Exacto** | No separa fallos blandos y duros |

**Atribución de las pilas.** Las pilas que caen en los kernels de ensamblador de `tract-linalg` se truncan: no se ve qué operador los llamó. REA (`inspect-pe-unwind-ranges`) muestra la causa: el directorio de excepciones tiene 36 247 entradas `.pdata`, pero ninguna cubre el bloque `0xc720b1`–`0xc86b00`, donde están `fma_mmm_f32_*` y `fma_sigmoid_f32`. Esas muestras se atribuyen por la hoja, y la regla se apoya en el código fuente: en estos grafos solo `OptMatMul` invoca los kernels MMM y solo el Sigmoid de la SiLU usa `fma_sigmoid`. Las dos fuentes de muestreo coinciden:

| Operador (V8) | Muestreador propio | ETW | Instrumentado (PR #45, medianas) |
|---|---:|---:|---:|
| `OptMatMul` | 50,7 % | 50,9 % | 51,7 % |
| `Resize` | 16,8 % | 15,4 % | 13,3 % |
| `Softmax` (DFL) | 11,7 % | 12,4 % | 10,6 % |
| `Pad` | 6,7 % | 7,0 % | 7,7 % |
| `OptMatMulPack` | 4,4 % | 4,6 % | 7,8 % |
| Sigmoid (SiLU) | 4,0 % | 3,9 % | 3,5 % |

Las fracciones están calculadas sobre las muestras dentro de la inferencia (`results/runtime/perfil-muestreo/v8-r1`). Sin instrumentación, `Resize` y `Softmax` (1–2 nodos) pesan más y `OptMatMulPack` (51 nodos) pesa menos: el coste fijo que la instrumentación añade a cada nodo infla a los operadores con muchos nodos.

**Coste de medir.** Con la misma afinidad, la latencia media es de 4,80 ms sin perfilador, 4,95 ms con el muestreador (+3 %) y 5,11 ms con ETW (+6 %).

## 2. Procesador híbrido: núcleos P y E

La i7-13650HX combina núcleos P (procesadores lógicos 0–11, clase de eficiencia 1) y núcleos E (12–19, clase 0), según `GetSystemCpuSetInformation`.

- En una ejecución sin afinidad, Windows colocó el 76,5 % de las muestras en núcleos E y la latencia subió a **7,11 ms** (`results/runtime/perfil-muestreo/v8-sin-afinidad`).
- Con `NEUROYAMS_AFINIDAD=0xFFF` (solo núcleos P), el 100 % de las muestras ETW cayó en núcleos P.

**Toda comparación de latencia en este equipo debe fijar el tipo de núcleo.**

Durante las mediciones del 5 de diciembre había carga ajena en segundo plano: un proceso de usuario (~0,4 núcleos) y Microsoft Defender. Está registrada en `procesos-en-segundo-plano.txt`. Las latencias absolutas de esta página no son comparables con los 4,04–4,75 ms de sesiones anteriores; las fracciones sí lo son.

## 3. Por qué cuesta cada operador (V8)

El tiempo por inferencia se estima como `fracción × 4,80 ms`. Los bytes se modelan desde el código fuente (`scripts/vision/cuantificar_operadores.py`).

| Operador | Nodos | Elementos procesados | Bytes escritos/inferencia | Tiempo estimado | ns/elemento |
|---|---:|---:|---:|---:|---:|
| `Resize` | 2 | 27 648 | 110 592 | 741 µs | **26,8** |
| `Softmax` | 1 | 5 376 | 43 008 | 594 µs | **110,4** |
| `Pad` | 39 | 322 332 | 3 645 920 | 336 µs | 1,04 |
| Sigmoid | 66 | 333 120 | 2 638 080 | 189 µs | 0,57 |

### 3.1 `Resize`: la indexación genérica domina, no la aritmética

**Matemática.** El sobremuestreo ×2 por vecino más cercano es una copia: `y[c,i,j] = x[c,⌊i/2⌋,⌊j/2⌋]`. Los dos `Resize` de V8 producen 12 288 y 6 144 valores (192×8×8 y 24×16×16). Una copia ideal escribiría 72 KiB.

**Algoritmo en Tract** (`tract-onnx-0.21.18/src/ops/resize.rs:227-263`):

- Procesa cada eje con escala ≠ 1 por separado: dos pasadas con salidas intermedias, 27 648 evaluaciones en total.
- Cada evaluación es una llamada a la clausura de `ArrayD::from_shape_fn`. Esa llamada:
    - avanza un iterador de índices `IxDyn` (dimensión dinámica, con acarreo);
    - copia el índice;
    - transforma la coordenada en `f32`;
    - hace **dos** lecturas indexadas `data[&co_i]`, cada una con el producto escalar de cuatro índices por cuatro strides y comprobación de límites;
    - interpola, aunque el modo sea el vecino más cercano.

**Evidencia.** Ninguna hoja del 100 % de las muestras de `Resize` es una copia de memoria:

| Hoja | Parte de `Resize` |
|---|---:|
| Clausura de `to_vec_mapped` | 48 % |
| `IndicesIter::fold` | 27 % |
| `NdIndex::index_checked` | 13 % |
| `IndexMut` de `IxDyn` | 8 % |

**Resultado.** Cada evaluación cuesta 26,8 ns, unas 100 veces más que copiar un `f32`. A 0,15 GB/s de escritura efectiva, el operador está limitado por instrucciones de control de índices, no por memoria.

### 3.2 `Softmax` del DFL: un eje no contiguo cae al camino genérico

**Matemática.** `pₖ = exp(zₖ − m) / Σⱼ exp(zⱼ − m)`, con m el máximo de los 4 bins, para 1 344 distribuciones: 5 376 exponenciales.

**Algoritmo** (`tract-core-0.21.20/src/ops/nn/softmax/mod.rs:142-180` y `:295-308`):

- El tensor `[4,4,336]` se normaliza en el eje 1, cuyos elementos están separados por un stride de 336. La vista no es contigua, así que `as_slice_mut()` devuelve `None`.
- Tract usa entonces `softmax_inner` genérico. Por cada distribución construye una vista `IxDyn`, colapsa dos ejes y recorre 4 elementos **cuatro veces**: máximo, `exp`, suma y división.
- El camino vectorizado (`softmax2_fastcompact_f32`) solo se usa con datos contiguos.

**Evidencia.** `expf` de `ucrtbase` es solo ~3 % de las muestras del operador. El resto son iteradores `IxDyn` (`Iter::next`, `Baseiter::new`, `into_dimension`).

**Resultado.** 110 ns por elemento: el coste lo pone la creación de vistas y la iteración genérica, no la exponencial.

### 3.3 `Pad`: tres escrituras y fallos de página

**Matemática.** Incrusta x en un tensor relleno con la constante: una escritura de la salida bastaría.

**Algoritmo** (`tract-core-0.21.20/src/ops/array/pad.rs:23-84`):

1. `ArrayD::from_elem` escribe toda la salida con la constante (memset).
2. `slice_mut(...).assign(&input)` copia el interior con `Zip` sobre carriles `IxDyn`.
3. `into_tensor()` → `Tensor::from_datum` copia la salida completa a un búfer alineado (`memcpy`).

Por inferencia escribe 2·salida + entrada = **3,65 MB** en los 39 `Pad`.

**Evidencia ETW** (reparto de las muestras de `Pad`):

| Hoja | Parte de `Pad` |
|---|---:|
| `Zip` (copia del interior) | 19 % |
| `memcpy_repmovs` (segunda copia) | 16 % |
| `memset` AVX | 8 % |
| **Kernel de Windows** | **37 %** |

El tiempo de kernel se reparte en `KiPageFault`, `MiInitializePfn`, `KeZeroPages` y `MiGetPageChain`, provocados por `memcpy` y memset al tocar páginas recién confirmadas (sección 5).

**Propuesta, pendiente de aprobación.** Hay que distinguir dos cambios:

- **B:** escribir directamente en el `Tensor` alineado. Elimina una copia y una reserva por `Pad`.
- **C:** generar el relleno dentro de `LazyIm2col`. Elimina el `Pad` y su tensor.

Las condiciones de equivalencia y las pruebas están en [Auditoría de políticas de memoria](auditoria-politicas-memoria.md).

### 3.4 SiLU: la copia que impone el recuento de referencias

**Matemática.** `y = x·σ(x)`. Tract la descompone en `Sigmoid` y `OptMulUnicast`, y ambos leen x.

**Algoritmo.** `ElementWiseOp::eval` llama a `TValue::into_tensor()`, que hace `Rc::try_unwrap(...).unwrap_or_else(|t| t.clone())` (`tract-core-0.21.20/src/value.rs:69-74`). Como `Mul` también retiene x, el desempaquetado falla y el Sigmoid **copia el tensor completo** antes de calcular σ en su sitio. Son 66 copias por inferencia (1,32 MB).

**Evidencia** (reparto de las muestras del Sigmoid):

| Hoja | Parte del Sigmoid |
|---|---:|
| `fma_sigmoid_f32` (aproximación racional con 36 FMA en su bucle) | 47 % |
| `memcpy` | 17 % |
| Kernel de Windows (fallos de página) | 19 % |

Una SiLU fusionada evitaría la copia. Sería un cambio del motor, así que queda solo como propuesta.

### 3.5 `OptMatMulPack`: el asignador pesa más que el empaquetado

En las proyecciones 1×1, el 43 % de las muestras de `OptMatMulPack` está en `RtlpLowFragHeapAllocFromContext`, el asignador de bloques pequeños de Windows. Lo llama `PackedFormat::pack_tensor_view`, que reserva el panel empaquetado en cada evaluación. La copia de empaquetado es una fracción menor.

### 3.6 `OptMatMul`: los kernels AVX2/FMA y su eficiencia

`OptMatMul` (50,9 %) se reparte entre los kernels y la preparación de datos:

| Hoja | Parte de `OptMatMul` |
|---|---:|
| `fma_mmm_f32_16x6` | 26,7 % |
| `fma_mmm_f32_8x8` | 18,6 % |
| `fma_mmm_f32_24x4` | 17,1 % |
| `LazyIm2colInput::panel_bytes` (im2col diferido) | 16,4 % |

**Desensamblado.** Capstone, con recorrido recursivo desde las direcciones muestreadas, da el bucle interno del kernel 16×6. Concentra el 69 % de las muestras del kernel. La columna central es el número de muestras ETW en cada instrucción:

```text
00c77ca7    133  vbroadcastss ymm14, [rcx]        ; B[k,0]
00c77cac     94  vmovaps      ymm12, [rax]        ; A[0:8,k]
00c77cb0    458  vmovaps      ymm13, [rax+0x20]   ; A[8:16,k]
00c77cb5    471  vbroadcastss ymm15, [rcx+4]      ; B[k,1]
00c77cbb    139  vfmadd231ps  ymm0, ymm12, ymm14  ; C[0:8,0]  += A·B
00c77cc0    500  vfmadd231ps  ymm1, ymm13, ymm14  ; C[8:16,0] += A·B
...             (12 FMA en total, 6 difusiones de B)
00c77d0f    207  add rax, 0x40                    ; avanza 16 floats de A
00c77d13     77  add rcx, 0x18                    ; avanza 6 floats de B
00c77d17    123  dec rbx                          ; k -= 1
00c77d1a      0  jne 0xc77ca7
```

**Microkernel.** Es un producto externo por rango 1 sobre un bloque de C de 16×6 en 12 registros `ymm`:

- Por cada k carga 2 vectores de A y difunde 6 escalares de B.
- Ejecuta 12 FMA, que equivalen a 96 MAC.
- Mueve 88 B por cada 96 MAC.

| Kernel | Instrucciones del bucle | FMA | Difusiones | Cargas | Muestras del kernel en el bucle |
|---|---:|---:|---:|---:|---:|
| 16×6 | 24 | 12 | 6 | 2 | 69 % |
| 24×4 | 23 | 12 | 4 | 3 | 68 % |
| 8×8 | 21 | 8 | 8 | 1 | 51 % |

**Límite teórico.** Con 2 unidades FMA de 256 bits por ciclo, el pico de un núcleo P es 16 MAC/ciclo.

- 16×6 y 24×4 necesitan 6 ciclos de FMA por iteración. Con 12 acumuladores independientes superan latencia × caudal (4 × 2 = 8), así que pueden ir a pleno caudal.
- 8×8 tiene justo 8 acumuladores, uno por FMA. La iteración no puede bajar de 4 ciclos, y cualquier retardo de carga la alarga. En su bucle, las muestras se acumulan en la difusión que sigue a cada FMA (204–369 por instrucción) y no en las FMA (1–56). Es compatible con FMA a la espera de su acumulador, pero el *skid* impide afirmarlo sin contadores de hardware.

**Contraste independiente con Ghidra.** Ghidra 12.2 (vía REA) decompiló el kernel 16×6 (`results/runtime/perfil-muestreo/v8-r1/ghidra/`) y reconstruyó dos niveles:

- **Despacho exterior.** Un `do { switch (...) } while (true)` de 29 casos. Coincide con las 29 variantes del enum `FusedKerSpec` de `tract-linalg` (`src/frame/mmm/fuse.rs:73-111`):
    - `Done` (caso 0) devuelve 0.
    - `Clear` (caso 1) pone a cero los registros (`vzeroall`).
    - Los casos `0x16`–`0x18` (`QScale`, `RoundingShiftRight`, `ShiftLeft`, solo enteros) están vacíos en este kernel `f32`.
    - `AddMatMul` es el caso `0x1c`.
    - El kernel es, por tanto, un pequeño intérprete: Tract le pasa una lista de operaciones de 40 bytes cada una (`size_of::<FusedKerSpec<f32>>() == 5 * size_of::<usize>()`), y así fusiona el epílogo (sesgo, activación y almacenamiento) sin volver a recorrer C.
- **Bucle `AddMatMul`.** Un `for` sobre k que:
    - lee dos vectores de 32 B de A (el puntero avanza 64 B) y seis `float` de B (el puntero avanza 24 B);
    - actualiza 12 acumuladores (`ZMM0`–`ZMM11`), con las difusiones de B en `ZMM14`/`ZMM15`.

Es la misma estructura que dio Capstone, obtenida con otro desensamblador y otro método. Limitaciones:

- Ghidra no creó una función en el símbolo (`0x140c77b50`), porque el kernel no tiene `.pdata` y solo se referencia desde datos. Decompiló al vuelo desde una entrada inferida (`0x140ae7560`), que no es fiable.
- Su pseudocódigo representa cada FMA como producto y suma separados, sin el redondeo único de `vfmadd231ps`.
- Para tener suficiente memoria, el análisis necesitó un heap de Java de 8 GB y 9,3 minutos.

**Rendimiento estimado.**

- Los kernels suman el 31,8 % de las muestras de inferencia, unos 1,53 ms. Para los 44 901 120 MAC nominales del PR #44 eso da **29 GMAC/s**.
- Solo en los bucles internos (20,3 %, unos 0,97 ms) da **46 GMAC/s**.
- No medí la frecuencia, porque no hay acceso a los contadores de rendimiento. **Supuesto:** si el núcleo P trabajó entre 4,0 GHz y 4,9 GHz (turbo máximo de la especificación), el pico 16·f es de 64–78 GMAC/s; los bucles internos rendirían un 59–72 % y el kernel completo un 38–46 %. Con una frecuencia menor, la eficiencia sería mayor.
- La diferencia sale de las operaciones fusionadas del prólogo y el epílogo de cada bloque, de los bloques parciales y de `panel_bytes`.

## 4. Movimiento de datos y localidad

Por inferencia, `Pad` y la SiLU escriben 6,3 MB en copias que la matemática no requiere: 3,65 MB los `Pad` y 2,64 MB los Sigmoid. Las activaciones más grandes de V8 son de 278 784 B (`[1,16,66,66]` en FP32). Caben en la L2 de 2 MiB de un núcleo P, pero cada copia va a un búfer recién reservado, cuyas páginas el sistema debe confirmar y poner a cero (sección 5). Los microkernels leen A y B empaquetados en paneles contiguos, que es el acceso favorable para la caché.

## 5. Gestión de memoria del host: un coste del sistema operativo, no del modelo

Recuentos exactos por inferencia (ETW `VIRT_ALLOC`, ventana delimitada por las pausas de `bucle_inferencia`):

| Modelo | Fallos de página/inferencia | `COMMIT`/inferencia | `DECOMMIT`/inferencia | Bloques grandes `RESERVE+COMMIT`/`RELEASE` |
|---|---:|---:|---:|---|
| V8 | 312 | 12,7 (1 559 KiB) | 12,5 (1 719 KiB) | — |
| V5 | 336 | 12,6 (1 601 KiB) | 12,4 (1 609 KiB) | — |
| V1 | 1 300 | 3,5 (1 043 KiB) | 7,4 (1 111 KiB) | 2 por inferencia (4 173 KiB) |
| V1-small | 683 | 3,6 (727 KiB) | 7,5 (795 KiB) | 2 por inferencia (2 124 KiB) |

**Interpretación.** El heap de Windows **devuelve al sistema** páginas de los bloques liberados (`DECOMMIT`) y las vuelve a pedir en la inferencia siguiente. Cada página nueva provoca un fallo de página y su puesta a cero (`KeZeroPages`). En V1 los dos bloques mayores (~2 MiB) se reservan y se liberan enteros con `VirtualAlloc`.

**Control.** El mismo binario con el asignador `mimalloc` (`--features mimalloc`) sirve de comparación. Son tres réplicas alternadas de 1 000 inferencias con núcleos P (`results/runtime/perfil-muestreo/asignador.csv`):

| Modelo | Heap de Windows | mimalloc | Diferencia | Fallos/inferencia |
|---|---:|---:|---:|---|
| V8 | 4,81 ms | 4,25 ms | −11,6 % | 333 → 0,9 |
| V1 | 9,73 ms | 8,08 ms | −17,0 % | 1 420 → 7,9 |

Estas réplicas coincidieron con un análisis de Ghidra en segundo plano; la alternancia controla la deriva, pero no la carga. **Conclusión.** Entre el 12 % y el 17 % de la latencia de host es gestión de memoria virtual del sistema operativo. El ESP32-S3 no tiene paginación por demanda, así que esta parte no se traslada al MCU. Allí el coste equivalente sería el del asignador (`heap_caps_malloc`) y la fragmentación, que hay que medir en el dispositivo.

## 6. Generalización a V1, V1-small y V5

Se usó el mismo procedimiento (`scripts/vision/perfilar_modelo.sh`), con 3 000 inferencias, núcleos P y ETW:

| Modelo | Latencia sin perfilador | Operadores principales (ETW, sobre muestras de inferencia) | Kernel dominante (sobre todas las muestras) |
|---|---:|---|---|
| V8 | 4,80 ms | `OptMatMul` 50,9 %, `Resize` 15,4 %, `Softmax` 12,4 %, `Pad` 7,0 % | 16×6 (13,1 %) |
| V5 | 4,83 ms | `OptMatMul` 53,7 %, `Resize` 12,9 %, `Softmax` 12,4 %, `Pad` 6,8 % | 16×6 (14,1 %) |
| V1 | 9,72 ms | `OptMatMul` 73,4 %, `OptMaxPool` 9,7 %, Sigmoid 8,3 %, `Pad` 3,8 % | 8×8 (34,9 %) |
| V1-small | 4,14 ms | `OptMatMul` 67,2 %, Sigmoid 10,7 %, `OptMaxPool` 10,2 %, `Pad` 5,6 % | 8×8 (26,0 %) |

- V5 comparte la cabeza DFL de V8, así que reproduce sus cuellos de botella de `Resize` y `Softmax`.
- V1 y V1-small no tienen DFL. En ellos manda la multiplicación de matrices, sobre todo el kernel 8×8, el de menor holgura de latencia.
- En V1, el `MaxPool` y la SiLU pasan del 20 % de tiempo de kernel por los fallos de página de sus salidas grandes.

## 7. Herramientas y reproducción

| Herramienta | Uso |
|---|---|
| `firmware/muestreador-cpu` | Muestreo sin administrador: `SuspendThread`, copia de pila de 64 KiB y `StackWalk64` fuera de la pausa |
| xperf (WPT 10.0.19041) | ETW con el registrador del kernel (`PROC_THREAD+LOADER+PROFILE+VIRT_ALLOC`). El xperf instalado no lee las trazas de WPR 10.0.26100 (`0x80070032`) |
| `llvm-symbolizer` y PDB | Símbolos de Tract; PDB públicos de Microsoft para `ntdll`, `vcruntime140` y `ntoskrnl` |
| Capstone 5.0.7 | Desensamblado por recorrido recursivo. El barrido lineal de `llvm-objdump` se desalinea por las tablas de salto incrustadas |
| REA 7.0.0 + Ghidra 12.2 | `inspect-pe-unwind-ranges` (cobertura `.pdata`) y `decompile` del kernel 16×6. El análisis completo del binario de 16 MB superó primero el plazo de arranque (330 s) y después el heap de Java por defecto (2 GB). Funcionó con `GHIDRA_HEADLESS_MAXMEM=8G` en 9,3 min (`results/runtime/perfil-muestreo/v8-r1/ghidra/LEEME.txt`) |
| LLDB 23.1.7 | Recuento de llamadas al sistema. Bajo el depurador, Windows activa el *debug heap* y cambia la gestión de memoria: en una ejecución con una inferencia (carga del modelo incluida) hubo 548 llamadas a `NtAllocateVirtualMemory` con el *debug heap* y 212 con `_NO_DEBUG_HEAP=1`. Con 1, 3 y 5 inferencias los recuentos no crecieron de forma monótona y algunas sesiones perdieron la conexión, así que se sustituyeron por los eventos ETW |

```text
NEUROYAMS_AFINIDAD=0xFFF sh scripts/vision/perfilar_modelo.sh v8 <tinyissimo-v8.onnx> <input.f32> results/runtime/perfil-muestreo/v8-r1
```

Cada directorio de resultados guarda el SHA-256 del ejecutable y su `.pdb`, porque las direcciones de las muestras solo valen para ese binario.

## 8. Limitaciones

- Solo host x86-64, núcleo P de Raptor Lake; pesos sin entrenar; una entrada fija.
- Muestreo estadístico: fracciones con IC aproximado, sin corregir la autocorrelación. El *skid* desplaza las muestras a la instrucción siguiente, así que la distribución dentro de un bucle no identifica la instrucción que espera.
- Las pilas de los kernels de ensamblador se atribuyen por la hoja.
- Los bytes movidos son un modelo derivado del código fuente, no una medición del tráfico de memoria. No hubo acceso a contadores de hardware (fallos de caché, frecuencia).
- Hubo carga ajena en segundo plano; las latencias absolutas no son comparables entre sesiones.

## 9. Propuestas (no implementadas; requieren aprobación del equipo)

1. **`Pad` B o C** (sección 3.3), con el diseño experimental ya documentado.
2. **SiLU fusionada**, para evitar la copia de 1,32 MB por inferencia.
3. **`Softmax` sobre un eje contiguo** (transponer antes del DFL) o un kernel con stride. **`Resize` ×2** como copia por bloques, sin índices dinámicos.
4. **En el ESP32-S3:** arena estática (PR #47) en lugar de reservas por inferencia, y medir allí el asignador, no extrapolar desde Windows.

Son técnicas conocidas, no contribuciones propias. Cualquier cambio de Tract debe validarse con los 8 064 valores de salida y las 128 comparaciones intermedias.
