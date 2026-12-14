# Runtime medido de TinyissimoYOLO V8 en host

Esta página continúa el [diagnóstico](tinyissimo-v8-diagnostico.md), que partía de la [reconstrucción](tinyissimo-v8-reconstruccion.md) del PR #44. Las mediciones son de **host x86-64** y se hicieron entre el 3 y el 4 de diciembre de 2026 (Windows 11 Home 26300, `rustc 1.100.1`, LLVM 23.1.5, `tract-onnx 0.21.18` con `tract-core` y `tract-linalg 0.21.20`). Se usó el ONNX FP32 de 128 × 128 con pesos sin entrenar (SHA-256 `a88d3385…`). Ningún dato de esta página describe el ESP32-S3 ni el Xtensa LX7. La evidencia está en `results/runtime/runtime-v8/` y el informe HTML local se genera con `results/runtime/runtime-v8/informar.py`.

Autoría: Codex (Astra) diseñó y ejecutó los binarios instrumentados, los perfiles, la atribución de kernels y la validación intermedia. El agente de apoyo añadió la comparación PE del punto 1, el desglose por reserva del pico de memoria, la explicación en el código fuente de `Pad`, el saneamiento de logs y esta documentación.

## 1. Reconstrucción reproducible del ejecutable

El código histórico (`../tinyissimo-tract`, el mismo `Cargo.lock` registrado en `procedencia.csv`) se recompiló en un `CARGO_TARGET_DIR` aislado. El resultado tiene los mismos 16 109 568 B que el ejecutable histórico, pero otro SHA-256 (`a73dc0bb…` frente a `118d86ba…`). `compilacion/comparar_pe.py` decodifica las cabeceras PE32+ y compara los archivos sección por sección:

| Resultado | Valor |
|---|---|
| `.text` (13 255 168 B), `.data`, `.pdata`, `.reloc` | idénticas byte a byte |
| Bytes distintos en todo el archivo | 28, en 5 rangos |
| Atribución | `TimeDateStamp` de COFF (3 B), sellos del directorio de depuración (9 B), GUID de CodeView/PDB (16 B) |

**Conclusión medida:** la reconstrucción reproduce el código máquina. El hash del archivo difiere solo por metadatos de enlace. La opción `/Brepro` del enlazador MSVC podría hacer idéntico el archivo completo, pero no se ha probado. Los logs de Cargo se publican como `.log.gz` sin el valor de `PATH` del equipo (`compilacion/sanear_logs.py`). `logs-sha256.csv` enlaza cada original local con su versión publicada.

## 2–3. Grafo optimizado de Tract frente al ONNX

Los 313 nodos ONNX generan 547 nodos en Tract. El evaluador ejecuta 435 por inferencia y los otros 112 son constantes. Cada convolución se descompone en `Pad` → `LazyIm2col` → `OptMatMul`, con `OptMatMulPack` en las proyecciones 1×1 divididas. En total hay 39 `Pad`, 39 `LazyIm2col`, 102 `OptMatMul` y 51 `OptMatMulPack`. Las correspondencias por nombre (`tract/correspondencias.csv`) son indicios de procedencia, no una prueba formal de equivalencia. La **validación intermedia** comparó 32 salidas FP32 observables en 4 entradas (128 comparaciones) con `atol=1e-4` y `rtol=1e-3`, sin ningún valor fuera de tolerancia. La salida final reprodujo los 8064 valores, con un error máximo de 7,63e-6 frente a ONNX Runtime.

## 4–5. Memoria: asignaciones reales y SiLU

Un `GlobalAlloc` envolvente cuenta los bytes solicitados al asignador del sistema (`memoria/LEEME.md`). No incluye encabezados del asignador, stack ni código. Son cuatro magnitudes distintas que no deben mezclarse:

| Magnitud (host) | Bytes |
|---|---:|
| Pico lógico del ONNX con salidas independientes (PR #44, teórico) | 786 432 |
| Heap vivo al iniciar la inferencia: plan, pesos, entrada y estado | 5 303 944 |
| Heap máximo durante la inferencia | 6 125 948 |
| Crecimiento transitorio del heap en la inferencia | **822 004** |
| Working set del proceso al terminar la inferencia (Windows) | 18 403 328 |

**SiLU (punto 5, medido):** Tract escribe el `Mul` sobre la reserva de la `Conv` y calcula `Sigmoid` en otra reserva. Las interfaces de la primera SiLU exponen dos direcciones (524 288 B), no tres. Por eso el pico ya no está en la SiLU.

**Dónde está el pico (medido y verificado en el código fuente):** el máximo se alcanza dentro de `/model.1/conv/Conv.pad`. `memoria/vivos_en_pico.py` reproduce exactamente el contador global y enumera las 13 reservas vivas creadas durante la inferencia:

| Reserva | Bytes | Destino |
|---|---:|---|
| `ArrayD` temporal creado por `Pad` | 278 784 | se libera dentro del mismo `Pad` y nunca se expone |
| `Tensor` de salida de `Pad`, F32 [1,16,66,66] | 278 784 | lo consume `OptMatMul` |
| Salida de la SiLU del bloque 0 (entrada de `Pad`) | 262 144 | se libera dentro de `Pad` |
| Otras 10 reservas (metadatos, scratch MMM) | 2 292 | — |

En `tract-core 0.21.20`, `Pad::eval_t` crea `ArrayD::from_elem(forma_con_padding)`, copia la entrada en la región interior y llama a `into_tensor()`. `Tensor::from_datum` reserva entonces un `Tensor` alineado y copia el contenido con `copy_nonoverlapping`. Durante cada `Pad` existen por tanto dos copias del tensor con padding.

**Simulación (no medición):** si se repite la misma traza sin las 117 reservas temporales de los 39 `Pad`, el crecimiento máximo baja a 543 252 B y sigue en el mismo nodo. Un runtime modificado podría cambiar el orden de las asignaciones, así que la cifra debe confirmarse midiendo.

## 6–8. Tiempo por operador y bloques C2f 4 y 6

Latencia externa en host, con 30 calentamientos, 300 observaciones, un hilo y sin profiler:

| Motor | Media (ms) | P50 | P95 | P99 |
|---|---:|---:|---:|---:|
| Tract | 4,750 | 4,644 | 5,817 | 6,359 |
| ONNX Runtime CPU 1.18.1 | 2,158 | 2,007 | 3,825 | 4,089 |

El perfil instrumentado de Tract (30 pasadas) suma 7,44 ms de medianas, más que la latencia externa, porque la instrumentación añade coste en cada uno de los 435 nodos. Por eso las fracciones siguientes son indicativas. `OptMatMul` acumula el 51,7 %, los dos `Resize` el 13,3 %, el `Softmax` del DFL el 10,6 %, `OptMatMulPack` el 7,8 % y `Pad` el 7,7 %. Ese `Softmax` tarda 789,6 µs en Tract y 80,5 µs en ONNX Runtime, pero las fronteras de medición de ambos perfiles difieren.

En los C2f, `kernels/atribuir.py` enlaza los 10 productos `OptMatMul` de cada bloque con sus 6 convoluciones de origen y su kernel candidato. El bloque 4 suma una mediana de 730,7 µs (9,3 % del grafo instrumentado; el empaquetado explícito es el 11,1 % del bloque). El bloque 6 suma 501,3 µs (6,4 %; empaquetado del 8,0 %). Ambos tienen la misma carga nominal de MAC. Un barrido de paneles aislado da 43 paneles con 5 216 B de scratch en el bloque 4 (≈ 7,9 µs) y 11 paneles con 10 400 B en el bloque 6 (≈ 4,2 µs).

## 9. Estado de los cuellos de botella

| Cuello de botella | Evidencia | Estado |
|---|---|---|
| Doble materialización en `Pad` (RAM) | traza medida + código fuente + simulación | **hipótesis cuantificada**, pendiente de un `Pad` parcheado que escriba directamente en un `Tensor` y de remedir |
| `Pad` explícito antes de `LazyIm2col` (RAM y tiempo) | grafo optimizado | hipótesis: el padding implícito en im2col eliminaría el `Tensor` de 278 784 B |
| `Softmax` del DFL y `Resize` (tiempo) | perfil instrumentado | por confirmar con muestreo sin instrumentar (WPR/WPA) |
| Empaquetado en los C2f 4 y 6 (tiempo) | atribución por bloque y barrido de paneles | medido en host; falta relacionarlo con la caché |

Cualquier cambio del runtime debe validarse por separado de la arquitectura, con los mismos 8064 valores y las 128 comparaciones intermedias. Siguen pendientes la exactitud de detección (pesos entrenados y mAP), la RAM física del ESP32-S3 y los ciclos en Xtensa LX7.
