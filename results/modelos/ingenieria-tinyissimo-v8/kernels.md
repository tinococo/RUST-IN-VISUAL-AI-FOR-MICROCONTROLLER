# Fase 4. Del operador al código ejecutado

## Cadena Rust

El ejecutable examinado es el PE AMD64 de release de Windows. Su SHA-256 es `118d86ba7f78a797b0b350d48de03828a558c4e995ceb5422343d225fdcd7f42`. El PDB asociado tiene SHA-256 `570be81a360af9b5307fea547ec4e1289f7a3671ce3cc95e85ac6894e0fc3a7c`. El extractor comprueba que GUID y edad del PDB coincidan con el registro CodeView del PE. El nombre versionado de los símbolos confirma tract-linalg 0.21.20. El Cargo.lock local (SHA-256 `4ee5e36f0eaf28c69af2af672c958d90daa7f80427224919ee938b7a4d66d640`) resuelve tract-onnx 0.21.18 y tract-core/tract-linalg 0.21.20. No se reconstruyeron los flags originales ni se atribuye el binario a un commit del directorio Rust.

En `src/main.rs`, Rust construye un tensor de f32 en orden NCHW, carga el ONNX y aplica `into_optimized()?.into_runnable()?`. El ejecutor recibe el tensor mediante `model.run`. El lector de fixtures crea un Vec de f32 a partir de bytes little-endian. La validación conserva los umbrales del programa. El grafo exportado y el plan optimizado tienen granularidades diferentes.

| Familia ONNX | Implementación para inspección en el registro Cargo local | Consecuencia al ejecutar |
|---|---|---|
| Conv | tract-core/src/ops/cnn/conv, im2col y tract-core/src/ops/matmul/optimized.rs. Selección x86 en tract-linalg/src/x86_64_fma/mmm.rs | Las convoluciones pueden transformarse en multiplicaciones de paneles. La elección del microkernel depende de ISA disponible y dimensiones. El empaquetado y los bordes añaden trabajo al MAC nominal. |
| Mul, Add, Sub, Div y Sigmoid | tract-onnx/src/ops/math.rs y tract-core/src/ops/math. Ruta SIMD de sigmoid registrada en tract-linalg | Los binarios aplican broadcasting. En SiLU el valor de entrada vuelve a intervenir en el producto con la sigmoide. |
| MaxPool y Softmax | tract-core/src/ops/cnn/maxpool.rs y tract-core/src/ops/nn/softmax | La ventana espacial reduce máximos y DFL normaliza sobre los bins. |
| Resize | tract-onnx/src/ops/resize.rs | Los parámetros del exportador seleccionan el muestreo nearest. |
| Identity, Constant, Shape, Gather, Split, Concat, Slice, Reshape, Transpose | Registro de operadores de tract-onnx y módulos array de tract-core, incluidos concat, gather y slice | Identity y consultas de forma pueden desaparecer durante la optimización. Los cambios de layout pueden requerir materialización. La tabla de tensores describe el ONNX previo a esas transformaciones. |

## Depuración del ejecutable original

El 3 de diciembre de 2026 se copiaron las fixtures y el modelo a un directorio temporal por ejecución para preservar el archivo de salida existente. LLDB lanzó el PE original, resolvió las direcciones del módulo después de ASLR y colocó puntos de interrupción de un solo uso en las 19 entradas FMA/AVX-512 de la tabla. Dos ejecuciones independientes encontraron la misma secuencia. Los índices corresponden al orden del CSV, contando desde 1. Los identificadores 17, 18, 11, 12 y 16 corresponden respectivamente a **fma_mmm_f32_8x8**, **fma_sigmoid_f32**, **fma_mmm_f32_16x6**, **fma_mmm_f32_24x4** y **fma_mmm_f32_64x1**, con sufijo `_0_21_20`. La salida del proceso fue 0 y el f32 generado en la primera corrida dio SHA-256 `001109b819b3066ffc1c9a998aa12d6b354eb7e27d353ab299a1b1928619e162`, igual a la fixture Rust previa. Los puntos cubren carga, optimización e inferencia. La atribución a llamadas o nodos individuales requiere instrumentación adicional. La depuración no proporciona latencias ni frecuencias de uso. [Símbolos](simbolos-x64.csv), [paradas](paradas-x64.txt) y [registro original](depuracion-x64.txt).

## Bucle FMA de 16 × 6

La función reserva 160 bytes para preservar las mitades XMM6–XMM15 según el convenio de llamada y guarda registros generales en el prólogo. En la rama de multiplicación, RAX apunta a un panel A, RCX a un panel B y RBX contiene la longitud restante de la reducción. En 0x140C77CD7 se cargan dos vectores alineados de ocho f32 y se difunden seis escalares de B. Doce instrucciones vfmadd231ps acumulan 96 MAC en YMM0–YMM11 por vuelta. Los incrementos son 64 y 24 bytes respectivamente. DEC y JNE repiten el bucle manteniendo los acumuladores en registros. La rama cuenta 88 bytes de lecturas de operandos por vuelta, antes de considerar cachés, preparación de paneles, escrituras de salida y bordes. Las escrituras del prólogo preservan registros y no prueban spills dentro de la reducción. La presión de empaquetado y los bloques parciales son hipótesis de coste. [Desensamblado del rango completo](bucle-16x6-x64.txt).

## Referencias C++ y Xtensa LX7

En la distribución de PyTorch 2.0.1+cu118, commit e9ebda29d87ce0916ab08c06ab26fd3766a870e5, el archivo local ATen/native/UpSample.h implementa nearest_idx. Para un eje de salida del doble de longitud devuelve output_index >> 1, así que dos posiciones consecutivas reutilizan la misma fuente. ATen/native/Pool.h implementa pooling_output_shape_pad_lr con tamaño de kernel efectivo que incorpora la dilatación y una corrección de la última ventana en modo ceil. Ambas referencias están en .venv/Lib/site-packages/torch/include del upstream. ONNX Runtime 1.18.1 declara commit 387127404e y compilación RelWithDebInfo; la recuperación de conv.cc para ese commit no estuvo disponible. Las paradas registradas pertenecen exclusivamente al proceso Tract.

No se localizó un ELF de TinyissimoYOLO V8 para Xtensa LX7 en los directorios del modelo. No se asignan kernels FMA x86, registros YMM, anchos de vector, tráfico de caché ni tiempos a ESP32-S3. El contraste físico requiere ELF y mapa de enlace del firmware exacto, configuración de memoria y toolchain, más una ejecución con la misma fixture.

## Reproducción en PowerShell desde la raíz

~~~powershell
python scripts/vision/simbolos_tract_v8.py ../tinyissimo-tract/target/release results/modelos/ingenieria-tinyissimo-v8/simbolos-x64.csv
./scripts/vision/observar_kernels_v8.ps1 -Lldb 'C:/Program Files/JetBrains/CLion 2026.2.1/bin/lldb/win/x64/bin/lldb.exe'
dumpbin /nologo /disasm:nobytes /range:0x140c77b80,0x140c78aaf ../tinyissimo-tract/target/release/tinyissimo-tract.exe
~~~

Ejecutar dumpbin desde Developer PowerShell de Visual Studio. El rango corresponde exclusivamente al binario identificado arriba. La utilidad LLDB conserva su registro en el directorio temporal que imprime.
