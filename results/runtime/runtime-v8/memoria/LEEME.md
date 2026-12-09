# Medición de memoria de Tract en Windows x86-64

Desde la raíz de investigación, ejecutar las dos modalidades en procesos independientes. El primer proceso utiliza el camino normal de ejecución de SimpleState. El segundo llama al evaluador de Tract a través de su callback y registra asignaciones, liberaciones y direcciones de las salidas FP32. Ambos validan 8064 valores frente al fixture de ONNX Runtime con tolerancias absolutas y relativas de 1e-4 y 1e-3, respectivamente.

```powershell
$env:CARGO_TARGET_DIR = Join-Path $env:TEMP 'neuroyams-runtime-target'
cargo build --manifest-path firmware/tinyissimo-tract/Cargo.toml --release --locked --bin memoria_runtime
$exe = Join-Path $env:CARGO_TARGET_DIR 'release/memoria_runtime.exe'
$destino = 'results/runtime/runtime-v8/memoria'
& $exe ../tinyissimo-tract $destino fases
& $exe ../tinyissimo-tract $destino traza
python "$destino/atribuir.py" $destino
```

El wrapper de GlobalAlloc delega en System y cuenta tamaños solicitados mediante contadores atómicos. En una realocación exitosa contabiliza el reemplazo lógico de la reserva anterior por la nueva. Los temporales privados del asignador, encabezados, alineamiento interno, páginas de código y stack quedan fuera de esta métrica. La entrada se carga antes de importar el modelo. El ejecutable instrumentado construye SimpleState por separado para distinguir el coste del estado de ejecución. Caja de resultados y vectores de registro se preparan fuera de la inferencia. El log de eventos utiliza un arreglo estático y se escribe en disco tras validar la salida.

Las columnas del heap muestran bytes vivos al inicio, máximo absoluto dentro de la fase y bytes vivos al final. La resta entre máximo e inicio expresa crecimiento sobre la base. Los límites se sitúan antes de leer el ONNX, después de la importación, tras la optimización, al crear el plan y tras crear el estado. En inferencia se incluyen el despacho, todos los nodos y la producción de la salida. Windows entrega working set al final de cada fase, máximo de working set desde el arranque y bytes privados comprometidos al final mediante K32GetProcessMemoryInfo. El máximo residente es acumulativo y depende también del sistema operativo. La traza toca páginas del arreglo estático y puede elevar este contador. Para informar residencia debe usarse el proceso en modo fases.

## Atribución y límites

El tipo 1 del log abre una reserva, el 2 la libera y el 3 indica que una salida FP32 abarca ese intervalo de direcciones. Una generación comienza en cada nueva asignación. El script clasifica una reserva como salida FP32 cuando contiene la dirección y extensión de un tensor devuelto por un nodo. Incluye la capacidad de esa reserva y conserva su identidad si una salida posterior reutiliza el almacenamiento. La clase previo contiene la memoria que ya existía al comenzar la inferencia, incluida la entrada. Los objetos que la traza libera desde esa base se descuentan cronológicamente.

Para identificar el scratch de MMM que permanece en caché se destruye exclusivamente cached_mmm_scratch_space después de obtener la salida. Las asignaciones liberadas en ese instante se identifican retrospectivamente. La clase resto incluye metadatos, buffers opacos de empaquetado, temporales liberados durante el nodo y workspace de otras operaciones que no se pudieron clasificar por su dirección. Esta separación constituye una atribución parcial de activaciones y scratch. Un buffer puede cambiar de función a lo largo de su vida; la etiqueta salida FP32 indica que el runtime expuso esa reserva como tensor. El CSV de atribución informa las cuatro clases en el mismo instante del pico, además de sus máximos individuales. El análisis verifica que la suma reproduce el pico del contador global y que la caché identificada concuerda con lo liberado al destruirla.
