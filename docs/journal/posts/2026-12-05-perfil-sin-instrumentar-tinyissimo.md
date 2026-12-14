---
date: 2026-12-05
---

# Ingeniería inversa sin instrumentar de TinyissimoYOLO V8, V1, V1-small y V5

**Objetivo.** Explicar por qué cada operador de TinyissimoYOLO cuesta lo que cuesta en host, sin modificar el runtime: matemática del operador, algoritmo de Tract, instrucciones ejecutadas, movimiento de datos y gestión de memoria. Después, generalizar las herramientas a V1, V1-small y V5. El trabajo es del agente de apoyo, el 5 de diciembre de 2026 (Issues #14, #15 y #18). El análisis completo está en [Por qué cuesta cada operador](../../model-analysis/tinyissimo-perfil-sin-instrumentar.md).

<!-- more -->

## Qué se hizo

1. **Muestreador propio sin administrador** (`firmware/muestreador-cpu`).
    - Primer intento: suspender el hilo y recorrer la pila con `StackWalk64` mientras seguía detenido. Costaba 490 µs por muestra.
    - Versión final: copia 64 KiB de la pila durante la pausa y la recorre después, con una `ReadMemoryRoutine` que lee de la copia. La pausa bajó a 29 µs.
2. **ETW con xperf**, tras obtener permisos de administrador.
    - Se usó el registrador del kernel con muestreo a 4 kHz y eventos `VIRT_ALLOC`. El xperf instalado (10.0.19041) no lee las trazas de WPR 10.0.26100.
    - Los PDB públicos de Microsoft (`ntdll`, `vcruntime140`, `ntoskrnl`) se descargaron del servidor de símbolos para nombrar las funciones del sistema.
3. **Atribución por operador** (`scripts/vision/atribuir_operadores.py`).
    - REA (`inspect-pe-unwind-ranges`) mostró que los kernels de ensamblador de `tract-linalg` no tienen entradas `.pdata`, así que sus pilas se truncan.
    - Esas muestras se atribuyen por la hoja, con una regla justificada en el código fuente de Tract.
4. **Desensamblado** con Capstone por recorrido recursivo (`scripts/vision/desensamblar_kernels.py`). El barrido lineal de `llvm-objdump` se desalineaba por las tablas de salto incrustadas en el código.
5. **Generalización**: `volcar_grafo` (grafo optimizado de cualquier ONNX) y `perfilar_modelo.sh`, que encadena todo el procedimiento para un modelo.

## Explicación técnica en Rust

**`TValue` y la copia de la SiLU.** Tract pasa los tensores entre nodos como `TValue`, que envuelve un `Rc<Tensor>`. Un operador que quiere escribir en su entrada llama a `into_tensor()`:

- Si el `Rc` tiene un único dueño, `Rc::try_unwrap` devuelve el tensor sin copiarlo.
- Si no, `unwrap_or_else(|t| t.clone())` hace una copia profunda.

En la SiLU (`x·σ(x)`) el `Mul` conserva una referencia a x, así que cada Sigmoid copia su entrada: 66 copias y 1,32 MB por inferencia. La semántica de propiedad de Rust garantiza que la copia sea correcta, pero la impone en este patrón del grafo.

**`ArrayD` e `IxDyn`.** `ndarray` admite dimensiones estáticas (`Ix4`) o dinámicas (`IxDyn`). Tract usa `IxDyn` porque el rango de los tensores solo se conoce al cargar el modelo. Cada índice dinámico es un vector pequeño, y avanzarlo, compararlo y multiplicarlo por los strides son bucles que el compilador no puede desenrollar. Por eso `Resize` (26,8 ns por elemento) y el `Softmax` del DFL (110 ns por elemento) gastan casi todo su tiempo en iteradores y en comprobaciones de límites, no en aritmética.

**Asignador global.** `#[global_allocator]` sustituye el asignador de todo el programa. Se usó `mimalloc` solo como control experimental (`--features mimalloc`), no como propuesta para el MCU.

## Resultados

| Modelo | Latencia (núcleo P) | `OptMatMul` | Siguiente operador | Fallos de página por inferencia |
|---|---:|---:|---|---:|
| V8 | 4,80 ms | 50,9 % | `Resize` 15,4 % | 312 |
| V5 | 4,83 ms | 53,7 % | `Resize` 12,9 % | 336 |
| V1 | 9,72 ms | 73,4 % | `OptMaxPool` 9,7 % | 1 300 |
| V1-small | 4,14 ms | 67,2 % | Sigmoid 10,7 % | 683 |

**Kernels.** Los bucles internos AVX2/FMA ejecutan 12 FMA por iteración en los kernels 16×6 y 24×4, y 8 en el 8×8. Los bucles internos rinden unos 46 GMAC/s y las funciones de kernel completas unos 29 GMAC/s; la frecuencia no se midió.

**Memoria del sistema.** El heap de Windows devuelve y vuelve a pedir páginas en cada inferencia: unos 12,6 `COMMIT` y 12,5 `DECOMMIT` en V8, con 1,5 MiB de páginas puestas a cero. Con `mimalloc` la latencia baja entre un 12 % y un 17 %. Ese coste es del sistema operativo de host y no se traslada al ESP32-S3.

**Núcleos P y E.** Sin fijar la afinidad, el hilo corrió el 76,5 % del tiempo en núcleos E y tardó 7,11 ms.

## Errores y soluciones

- **Pilas truncadas en los kernels**: se atribuyen por la hoja.
- **Desensamblado desalineado**: recorrido recursivo con Capstone.
- **Binario recompilado después de la traza**: el script copia ahora el `.exe` y su `.pdb`, y guarda sus SHA-256 en cada ejecución.
- **LLDB**: el *debug heap* alteraba los recuentos y algunas sesiones perdieron la conexión; se sustituyó por los eventos ETW exactos.
- **Ghidra (vía REA)**: el análisis completo del binario de 16 MB superó primero el plazo de arranque (330 s) y después agotó el heap de Java por defecto de REA, de 2 GB (`OutOfMemoryError`). Con `GHIDRA_HEADLESS_MAXMEM=8G` terminó en 9,3 minutos. Decompiló el kernel 16×6 como un intérprete de las 29 operaciones `FusedKerSpec`, con un bucle `AddMatMul` de 12 acumuladores, lo que confirma el desensamblado de Capstone.
- **Rutas locales con el nombre de usuario**: se eliminaron de los resultados antes de publicarlos.

## Limitaciones y próximos pasos

- Todo es host x86-64, con pesos sin entrenar y una sola entrada.
- Las fracciones son estadísticas.
- No hubo acceso a contadores de hardware.
- Hubo carga ajena en segundo plano durante las mediciones.

Las propuestas de optimización (`Pad` B o C, SiLU fusionada, `Softmax` contiguo y `Resize` por bloques) **no se implementaron**: requieren aprobación del equipo. El siguiente bloque aprobado es la compatibilidad y la recuantización de los modelos TFLite.
