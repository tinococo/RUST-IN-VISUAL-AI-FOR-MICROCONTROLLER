# MobileNet V1: detector de presencia de personas

Análisis preliminar para revisión del equipo (Refs #5, #6, #7, #8 y #14). Evidencia del operador: salida de TensorFlow Lite Analyzer del 29 de noviembre de 2026, a las 23:35:42, hora local. Candidato no aprobado definitivamente. No se ha ejecutado este modelo en Rust ni en ESP32-S3.

## Identificación

El archivo person_detect.tflite de MicroFlow (commit [89ad16ddab98913126909965151127d744a92572](https://github.com/matteocarnelos/microflow-rs/tree/89ad16ddab98913126909965151127d744a92572)) se propone como candidato. El Analyzer reportó 300568 bytes, un subgraph, 89 tensores, 31 operadores, entrada [1,96,96,1] INT8 y salida [1,2] INT8. La identidad binaria aún requiere comprobar el hash Git esperado 8159d01e5b5971605fbd2d8a22d16a74b4ec178b. Según el ejemplo upstream, clase 0 = no persona y clase 1 = persona. El modelo presenta 14 DEPTHWISE_CONV_2D, 14 CONV_2D con kernel 1x1, un AVERAGE_POOL_2D, un RESHAPE y un SOFTMAX. Los nombres de tensores intermedios indican Relu6; las opciones exactas de los operadores (stride, padding, activación fusionada) y los parámetros de cuantización requieren inspección adicional. La primera capa depthwise usa multiplicador 8, las demás multiplicador 1. Es una variante concreta, no la MobileNet V1 estándar.

## Derivación

Para cada convolución, los pesos se calculan multiplicando las dimensiones del tensor de pesos, los bias por su longitud, y los MACs nominales por pesos × altura de salida × anchura de salida (batch 1). Incluye posiciones de padding en el conteo nominal; no equivale a instrucciones ejecutadas. Para depthwise con multiplicador d, pesos = K_h K_w C_in d; para pointwise, pesos = C_in C_out. En el bloque separable con d=1, MACs = H_out W_out (K_h K_w C_in + C_in C_out) cuando ambos operadores tienen la misma resolución de salida. No se incluyen las operaciones adicionales de bias, cuantización, pooling, softmax, activación o gestión de buffers en los MACs.

| Op. | Tipo | Salida | Pesos | Bias | Parámetros | MACs nominales | Activación (B) |
|---:|---|---|---:|---:|---:|---:|---:|
| 0 | DEPTHWISE_CONV_2D | 1x48x48x8 | 72 | 8 | 80 | 165888 | 18432 |
| 1 | DEPTHWISE_CONV_2D | 1x48x48x8 | 72 | 8 | 80 | 165888 | 18432 |
| 2 | CONV_2D | 1x48x48x16 | 128 | 16 | 144 | 294912 | 36864 |
| 3 | DEPTHWISE_CONV_2D | 1x24x24x16 | 144 | 16 | 160 | 82944 | 9216 |
| 4 | CONV_2D | 1x24x24x32 | 512 | 32 | 544 | 294912 | 18432 |
| 5 | DEPTHWISE_CONV_2D | 1x24x24x32 | 288 | 32 | 320 | 165888 | 18432 |
| 6 | CONV_2D | 1x24x24x32 | 1024 | 32 | 1056 | 589824 | 18432 |
| 7 | DEPTHWISE_CONV_2D | 1x12x12x32 | 288 | 32 | 320 | 41472 | 4608 |
| 8 | CONV_2D | 1x12x12x64 | 2048 | 64 | 2112 | 294912 | 9216 |
| 9 | DEPTHWISE_CONV_2D | 1x12x12x64 | 576 | 64 | 640 | 82944 | 9216 |
| 10 | CONV_2D | 1x12x12x64 | 4096 | 64 | 4160 | 589824 | 9216 |
| 11 | DEPTHWISE_CONV_2D | 1x6x6x64 | 576 | 64 | 640 | 20736 | 2304 |
| 12 | CONV_2D | 1x6x6x128 | 8192 | 128 | 8320 | 294912 | 4608 |
| 13 | DEPTHWISE_CONV_2D | 1x6x6x128 | 1152 | 128 | 1280 | 41472 | 4608 |
| 14 | CONV_2D | 1x6x6x128 | 16384 | 128 | 16512 | 589824 | 4608 |
| 15 | DEPTHWISE_CONV_2D | 1x6x6x128 | 1152 | 128 | 1280 | 41472 | 4608 |
| 16 | CONV_2D | 1x6x6x128 | 16384 | 128 | 16512 | 589824 | 4608 |
| 17 | DEPTHWISE_CONV_2D | 1x6x6x128 | 1152 | 128 | 1280 | 41472 | 4608 |
| 18 | CONV_2D | 1x6x6x128 | 16384 | 128 | 16512 | 589824 | 4608 |
| 19 | DEPTHWISE_CONV_2D | 1x6x6x128 | 1152 | 128 | 1280 | 41472 | 4608 |
| 20 | CONV_2D | 1x6x6x128 | 16384 | 128 | 16512 | 589824 | 4608 |
| 21 | DEPTHWISE_CONV_2D | 1x6x6x128 | 1152 | 128 | 1280 | 41472 | 4608 |
| 22 | CONV_2D | 1x6x6x128 | 16384 | 128 | 16512 | 589824 | 4608 |
| 23 | DEPTHWISE_CONV_2D | 1x3x3x128 | 1152 | 128 | 1280 | 10368 | 1152 |
| 24 | CONV_2D | 1x3x3x256 | 32768 | 256 | 33024 | 294912 | 2304 |
| 25 | DEPTHWISE_CONV_2D | 1x3x3x256 | 2304 | 256 | 2560 | 20736 | 2304 |
| 26 | CONV_2D | 1x3x3x256 | 65536 | 256 | 65792 | 589824 | 2304 |
| 27 | AVERAGE_POOL_2D | 1x1x1x256 | 0 | 0 | 0 | 0 | 256 |
| 28 | CONV_2D | 1x1x1x2 | 512 | 2 | 514 | 512 | 2 |
| 29 | RESHAPE | 1x2 | 0 | 0 | 0 | 0 | 2 |
| 30 | SOFTMAX | 1x2 | 0 | 0 | 0 | 0 | 2 |
| Total | | | 207968 | 2738 | 210706 | 7157888 | |

El CSV asociado conserva las derivaciones en formato tabular. Cero MACs para pooling, reshape y softmax significa que no se contabilizan MACs de convolución, no que esas operaciones sean gratuitas.

## Memoria

207968 pesos INT8 = 207968 B; 2738 bias INT32 = 10952 B; tensor shape INT32 de 2 elementos = 8 B. Suma = 218928 B, coincide con el total data buffer del Analyzer. Non-data buffer = 81640 B; total = 300568 B. La activación individual máxima es la salida del Op#2: 48×48×16 = 36864 B. La máxima suma de entrada y salida consecutivas se obtiene también en Op#2: 18432 + 36864 = 55296 B. Es una estimación para buffers INT8 simples, no una cota superior de memoria de MicroFlow; no incluye stack, temporales, representaciones intermedias ni pesos. El control lineal previo tiene 18816 MACs; este candidato tiene aproximadamente 380 veces más MACs nominales, pero no se puede extrapolar latencia directamente entre kernels.

## Próxima comprobación

Desde la raíz del repo:

~~~powershell
git hash-object .vision-data/person_detect.tflite
.\.vision-venv\Scripts\python.exe -c "import tensorflow as tf; m=tf.lite.Interpreter(model_path='.vision-data/person_detect.tflite'); print([(t['name'],t['shape'].tolist(),len(t['quantization_parameters']['scales'])) for t in m.get_tensor_details() if len(t['quantization_parameters']['scales'])>1]); print(m.get_input_details()); print(m.get_output_details())"
~~~

Confirmar hash, tipos, cuantización por tensor o por eje y compatibilidad con el parser del commit fijado. El Analyzer no prueba compatibilidad ni describe la procedencia/licencia de pesos. Verificar origen y autorización antes de redistribuirlos. No subir pesos o imágenes. Primero validar el host con fixtures reproducibles y referencia TFLite; después estudiar layout, stack y RAM del ESP32-S3. Mantener separado el control BloodMNIST.

Fuentes: [MicroFlow](https://doi.org/10.1016/j.iot.2025.101498), [ejemplo upstream](https://github.com/matteocarnelos/microflow-rs/blob/89ad16ddab98913126909965151127d744a92572/examples/person_detect.rs), y salida Analyzer aportada por el operador (resumen estructural en CSV; no se reproducen valores de los pesos). No se ha validado MkDocs en este entorno.
