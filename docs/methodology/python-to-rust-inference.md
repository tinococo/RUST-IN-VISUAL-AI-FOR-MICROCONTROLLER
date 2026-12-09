# De Python a Rust: entrenamiento, compilación e inferencia TinyML

Fecha del primer resultado host: 2026-11-29. Refs #12, #14, #16, #17 y #18.

## 1. Objetivo y alcance

Validar el flujo de despliegue de un clasificador visual pequeño antes de seleccionar arquitecturas competitivas. No traducimos Python línea por línea ni entrenamos en Rust: exportamos el grafo y parámetros entrenados a TFLite, y MicroFlow genera código Rust especializado en el modelo durante la compilación (ahead-of-time). Este es un smoke test de ingeniería, no una demostración de superioridad de Rust ni un modelo médico válido.

~~~mermaid
flowchart TD
    A["BloodMNIST: train y validation"] --> B["Python / Keras: entrenamiento FLOAT32"]
    B --> C["TFLite Converter: calibración y cuantización"]
    C --> D["model.tflite: grafo, parámetros y cuantización"]
    D --> E["MicroFlow procedural macro: generación Rust"]
    E --> F["rustc + kernels MicroFlow"]
    F --> G["Ejecutable Windows: validado"]
    F --> H["ELF Xtensa ESP32-S3: pendiente"]
    C --> I["TFLite reference interpreter"]
    I --> J["fixtures.rs: entradas y salidas esperadas"]
    J --> G
~~~

El entrenamiento aprende parámetros; la conversión representa esos parámetros en otro formato; la inferencia calcula la salida usando parámetros fijos. El runtime no necesita Python ni el intérprete TFLite.

## 2. Datos, preprocesamiento y aprendizaje

Código: [prepare_baseline.py](https://github.com/tinococo/RUST-IN-VISUAL-AI-FOR-MICROCONTROLLER/blob/main/scripts/vision/prepare_baseline.py). BloodMNIST, imágenes RGB 28×28, ocho clases, 11 959 imágenes de train y 1 712 de validation. El script no abre el split test. Verifica el MD5 del NPZ oficial antes de usarlo. Cada pixel uint8 se convierte a float32 y se divide entre 255. NumPy reshape conserva el orden HWC del arreglo original (canales RGB consecutivos); no hay convolución, resize adicional ni extracción de características.

~~~python
DIMS = 28 * 28 * 3
CLASSES = 8
model = tf.keras.Sequential([
    tf.keras.Input(shape=(DIMS,), name="pixels"),
    tf.keras.layers.Dense(CLASSES, name="logits"),
])
model.compile(optimizer="adam",
              loss=tf.keras.losses.SparseCategoricalCrossentropy(from_logits=True),
              metrics=["accuracy"])
model.fit(x, y, validation_data=(xv, yv), epochs=args.epochs, batch_size=64)
~~~

La matriz de Keras tiene forma 2352×8; usando una entrada fila:

$$
\mathbf y=\mathbf x\mathbf W+\mathbf b,\quad
y_j=\sum_{i=0}^{2351}x_i W_{ij}+b_j .
$$

Cada imagen produce ocho logits, no probabilidades. Para entrenar, la pérdida de una etiqueta $c$ es $-\log(\exp(y_c)/\sum_j\exp(y_j))$. El gradiente respecto al logit $j$ es $p_j-\mathbf 1[j=c]$, con $p_j$ la probabilidad softmax; backpropagation y Adam actualizan pesos y bias. No se añade una capa softmax al grafo de inferencia: argmax de los logits es suficiente para elegir una clase.

| Concepto | Valor teórico |
| --- | ---: |
| Entrada | 2352 valores |
| Pesos | 18 816 |
| Bias | 8 |
| Parámetros | 18 824 |
| MACs del producto matricial | 18 816 por imagen |
| Pesos FLOAT32 | 75 264 bytes |
| Pesos INT8 | 18 816 bytes |
| Bias INT32 | 32 bytes |

Son tamaños de los parámetros, no medidas de RAM, flash ni latencia. El script fija semilla 42, entrenamiento determinista solicitado, CPU, diez epochs por defecto y batch 64; la configuración realmente usada debe confirmarse en manifest.json. No tenemos aún el log de entrenamiento ni el valor medido de accuracy de validation completo.

## 3. Cuantización post-training

El convertidor transforma el modelo Keras a un FlatBuffer TFLite con operaciones cuantizadas. La calibración usa 256 imágenes de train elegidas sin reemplazo con semilla 42; validation no participa en esa calibración.

~~~python
converter = tf.lite.TFLiteConverter.from_keras_model(model)
converter.optimizations = [tf.lite.Optimize.DEFAULT]
converter.representative_dataset = representative
converter.target_spec.supported_ops = [tf.lite.OpsSet.TFLITE_BUILTINS_INT8]
converter.inference_input_type = tf.int8
converter.inference_output_type = tf.int8
blob = converter.convert()
~~~

Para un tensor con escala positiva $s$ y zero point entero $z$:

$$
q=\operatorname{clip}_{[-128,127]}(\operatorname{round}(x/s)+z),\qquad
\hat x=s(q-z).
$$

La escala representa la distancia real entre niveles; el zero point representa el entero asociado al cero real. Ejemplo ilustrativo, no parámetros reales: $x=0.73$, $s=0.02$, $z=-10$, con redondeo de mitades hacia arriba se obtiene $q=27$, $\hat x=0.74$. NumPy rint usa redondeo de mitades al par; las reglas de redondeo y saturación de cada kernel deben estudiarse por separado. Sin saturación, el error ideal por elemento no excede medio paso. La cuantización del modelo completo puede alterar decisiones de clasificación; no implica conservar accuracy.

Para FullyConnected INT8, el bias normalmente se almacena como INT32 con escala $s_b=s_xs_w$ y zero point 0. Los productos INT8 se acumulan en INT32; no cabrían en INT8. El script comprueba shape de entrada (1,2352), salida (1,8), tipos INT8 y rechaza tensores con más de una escala (cuantización por eje) para este control. No demuestra que todo modelo INT8 sea compatible con MicroFlow.

## 4. Qué se guarda en TFLite

El archivo model.tflite es una representación serializada mediante FlatBuffers, no código Python, código Rust ni código máquina. Esquema conceptual:

- Model: versión, subgraphs, operator codes y buffers.
- Subgraph: tensores, índices de entradas y salidas, secuencia de operadores.
- Tensor: shape, tipo numérico, índice de buffer, escala y zero point.
- Operator: índice del tipo de operación, tensores de entrada/salida y opciones (incluida fused activation).
- Buffer: bytes de parámetros constantes.

Para el control esperamos FULLY_CONNECTED, entrada INT8 (1,2352), pesos INT8, bias INT32 y salida INT8 (1,8). El archivo local reportó 20 072 bytes; no se inspeccionó directamente su contenido binario desde el chat. El script asegura shapes, tipos y escalas, pero el inventario concreto de operadores y tensores puede inspeccionarse en la computadora:

~~~powershell
neurorepo
.\.vision-venv\Scripts\python.exe -c "import tensorflow as tf; tf.lite.experimental.Analyzer.analyze(model_path='firmware/host-smoke/generated/model.tflite')"
~~~

Consultar el [esquema TFLite](https://github.com/tensorflow/tensorflow/blob/v2.15.1/tensorflow/lite/schema/schema.fbs). La orientación física de pesos puede diferir entre Keras, TFLite y los buffers del runtime; no confundir un reshape con una transposición.

## 5. MicroFlow: compilador y runtime

Versión utilizada: git commit [89ad16ddab98913126909965151127d744a92572](https://github.com/matteocarnelos/microflow-rs/tree/89ad16ddab98913126909965151127d744a92572). Consultamos el código fuente de ese commit.

En vision_smoke.rs:

~~~rust
use microflow::{buffer::Buffer2D, model};

#[model("generated/model.tflite")]
struct Classifier;
~~~

La macro de atributo es una procedural macro: rustc ejecuta su función en el host de compilación, antes de generar código máquina. Recibe tokens del atributo y de la estructura, y retorna tokens Rust que sustituyen/amplían la declaración. No se ejecuta el compilador de modelos en el ESP32.

La [implementación de model](https://github.com/matteocarnelos/microflow-rs/blob/89ad16ddab98913126909965151127d744a92572/microflow-macros/src/lib.rs) usa syn para analizar el atributo y ItemStruct, fs::read para leer el archivo, root_as_model para deserializar/verificar FlatBuffers, y quote/ToTokens para emitir Rust. Lee el primer subgraph, tensores, buffers, shapes, tipos y parámetros de cuantización. Recorre operadores y selecciona su parser. La versión inspeccionada reconoce FULLY_CONNECTED, CONV_2D, DEPTHWISE_CONV_2D, AVERAGE_POOL_2D, SOFTMAX, RESHAPE y TRANSPOSE; un operador no soportado aborta la macro. El hecho de reconocer un operador no garantiza compatibilidad con todas sus opciones y formas.

La macro genera impl Classifier con tres métodos: predict (entrada f32, cuantiza), predict_quantized (entrada ya cuantizada) y predict_inner (opera con tensores cuantizados y ejecuta las capas). Ambos métodos públicos dequantizan la salida a f32. En el host usamos predict_quantized para alimentar exactamente los mismos enteros que la referencia.

Esquema de expansión (ilustrativo, no copiar como implementación compilable):

~~~rust
struct Classifier;
impl Classifier {
    pub fn predict_quantized(input: Buffer2D<i8, 1, 2352>)
        -> Buffer2D<f32, 1, 8>
    {
        // Construir Tensor2D con input, scale y zero_point.
        // predict_inner: pesos constantes + llamada a fully_connected.
        // Dequantizar el tensor de salida.
        todo!()
    }
}
~~~

El [parser FullyConnected](https://github.com/matteocarnelos/microflow-rs/blob/89ad16ddab98913126909965151127d744a92572/microflow-macros/src/ops/fully_connected.rs) prepara las constantes y emite un tensor constante de pesos y una llamada a microflow::ops::fully_connected. El [runtime](https://github.com/matteocarnelos/microflow-rs/blob/89ad16ddab98913126909965151127d744a92572/src/ops/fully_connected.rs) contiene el algoritmo real: la macro no inventa un kernel nuevo para cada modelo. Rustc compila ambos para el target elegido; las dimensiones se conocen mediante const generics. Buffer2D utiliza matrices estáticas de nalgebra. No se garantiza que todo quede en registros, stack, flash o PSRAM: depende del código, linker y optimización.

## 6. Matemática interna del kernel cuantizado

Escribimos la salida real aproximada del clasificador:

$$
y_j\approx s_xs_w\sum_i(q_{x_i}-z_x)(q_{w_{ij}}-z_w)+b_j .
$$

Desarrollamos:

$$
A_j=\underbrace{\sum_i q_{x_i}q_{w_{ij}}}_{P_j}
-\underbrace{z_w\sum_i q_{x_i}}_{R}
-\underbrace{z_x\sum_i q_{w_{ij}}}_{C_j}
+\underbrace{N z_xz_w}_{D}.
$$

$N=2352$. P y R dependen de la imagen; C y D son constantes del modelo. El parser upstream calcula además $B_j=s_b(q_{b_j}-z_b)/s_y$ y $M=s_xs_w/s_y$ en compile time. El kernel combina estos términos y redondea:

$$
q_{y_j}\approx\operatorname{round}(z_y+B_j+M(P_j-R-C_j+D)).
$$

Después convierte al tipo de salida y aplica la fused activation si corresponde. No asumimos una saturación explícita idéntica a TFLite: la implementación inspeccionada llama roundf y T::from_superset_unchecked. La política de conversión fuera de rango requiere pruebas específicas. En los pesos simétricos habituales INT8, $z_w=0$, con lo que R y D se anulan algebraicamente. No afirmamos que rustc elimine todos esos cálculos sin inspección del ensamblado.

El producto escalar en upstream usa iteradores row/column, zip y fold; el acumulador se inicializa en 0i32 y suma cada producto convertido a i32. Para 2352 productos de enteros int8, la cota del producto escalar bruto es $2352\cdot 128^2=38\,535\,168$, menor que el máximo de i32; la cota no generaliza sin revisar correcciones y otros modelos.

Ejemplo ilustrativo con tres entradas: $q_x=(3,5,7)$, $q_w=(2,-1,4)$, $z_x=1$, $z_w=0$. $P=6-5+28=29$, $C=2-1+4=5$, $A=24$. La suma directa de productos centrados da $2\cdot2+4\cdot(-1)+6\cdot4=24$. Si $s_x=0.1$, $s_w=0.2$ y $b=0.1$, la salida aproximada es $0.58$ antes de cuantizar la salida.

Este diseño reduce operaciones invariantes de la imagen mediante precomputación. No es un pipeline exclusivamente entero: usa FLOAT32 en las constantes y la reescalación/roundf, además de dequantizar la salida. No se ha medido el ahorro real de tiempo ni energía.

## 7. Validación independiente en Python y Rust

El script genera tres artefactos locales:

| Archivo | Contenido |
| --- | --- |
| model.tflite | Grafo y parámetros cuantizados |
| fixtures.rs | Ocho entradas de 2352 enteros, ocho vectores esperados de ocho enteros, escala y zero point de salida |
| manifest.json | SHA256, origen, configuración, índices de calibración/validación, etiquetas y referencia |

Elige la primera imagen de validation de cada clase, por orden 0–7. Cuantiza con np.rint y np.clip; las alimenta al intérprete TFLite BUILTIN_REF de un hilo y guarda sus salidas INT8. Esta referencia no es TensorFlow Lite Micro en ESP32.

En Rust:

~~~rust
include!("../generated/fixtures.rs");

let input = Buffer2D::<i8, 1, 2352>::from_row_slice(&INPUTS[index]);
let output = Classifier::predict_quantized(input);
~~~

include! incorpora código fuente durante compilación. Los fixtures incluyen imágenes cuantizadas en arreglos de Rust; no se necesita decodificar imágenes ni ejecutar Python en runtime. Rust ejecuta el modelo, no consulta EXPECTED para generar su predicción. EXPECTED se usa después como referencia para comparar.

La prueba convierte cada salida esperada a f32 con $s_y(q-z_y)$, exige valores finitos y un error absoluto por logit de hasta $2.0001s_y$ (margen para redondeo float). Además compara argmax usando la primera posición en caso de empate. main.rs repite las ocho inferencias, imprime los resultados y devuelve código de error si alguna falla.

## 8. Incidente E0433 y solución

El operador reportó E0433 en #[model("generated/model.tflite")]: unresolved module or unlinked crate nalgebra. La macro emite referencias a nalgebra en el crate consumidor. Una dependencia transitiva no basta para resolver ese nombre en el código del consumidor. Se añadió una dependencia directa compatible con el manifiesto upstream:

~~~toml
nalgebra = { version = "0.32", default-features = false, features = ["macros"] }
~~~

default-features = false evita solicitar las features por defecto de nalgebra; Cargo unifica features de dependencias, por lo que esto no garantiza no_std para el grafo completo. macros habilita las macros de matrices. El commit upstream fija MicroFlow, pero Cargo.lock es necesario para registrar las versiones transitivas resueltas. No se ha recuperado aún el Cargo.lock local.

~~~powershell
neurorepo
cd firmware/host-smoke
cargo +stable add nalgebra@0.32 --no-default-features --features macros
cargo +stable run --release
~~~

cargo resuelve dependencias, compila procedural macros para el host, expande las macros, verifica tipos y compila el binario. +stable usa el toolchain estable de Rust; --release usa el perfil release (opt-level = "s" en este proyecto). No es un benchmark de velocidad.

## 9. Resultados reales del host

Fuente: salida PowerShell enviada por el operador el 29 de noviembre de 2026. El binario compiló en 2.59 s y se ejecutó en Windows. Los tiempos corresponden a compilación, no inferencia.

| Muestra | Etiqueta según selección del script | Argmax MicroFlow | Argmax TFLite | Estado |
| ---: | ---: | ---: | ---: | --- |
| 0 | 0 | 0 | 0 | PASS |
| 1 | 1 | 1 | 1 | PASS |
| 2 | 2 | 2 | 2 | PASS |
| 3 | 3 | 3 | 3 | PASS |
| 4 | 4 | 4 | 4 | PASS |
| 5 | 5 | 3 | 3 | PASS |
| 6 | 6 | 3 | 3 | PASS |
| 7 | 7 | 7 | 7 | PASS |

En la muestra 0 hay empate de máximos entre 0 y 4; la regla de argmax selecciona el primero. Las etiquetas 0–7 fueron confirmadas por el manifest aportado por el operador. Concordancia 8/8; las muestras 5 y 6 no coinciden con su etiqueta esperada, por lo que el acierto descriptivo es 6/8 en esos fixtures, no una estimación válida de accuracy global. No se usó el test set.

Ejemplo de la muestra 2: TFLite devuelve [-5,-14,71,27,66,-25,47,15]. El manifest aportado confirma $s_y=0.13229292631149292$ y $z_y=39$. Para la clase 2, $0.13229293(71-39)\approx4.23337376$, frente a 4.2333736 de Rust. La diferencia aproximada procede de la representación/redondeo float. Con esa escala y zero point inferidos, los 64 valores impresos reconstruyen los mismos enteros que la referencia por redondeo; no constituye una verificación bit a bit del tensor interno ni del archivo original. La tolerancia predefinida sigue siendo dos pasos de cuantización, no se modifica después de observar los resultados.

El registro textual de la terminal se conserva en results/laboratorio/neuroyams-lab/2026-11-29-vision-control/host-smoke-2026-11-29.txt. No se han publicado pesos, datos, fixtures completos ni rutas de perfil personal.

## 10. Inspección y reproducibilidad

La macro intenta escribir target/microflow-expansion.rs mediante fs::write(...).ok(); si falla, lo ignora. Verificar:

~~~powershell
neurorepo
cd firmware/host-smoke
Get-Item target/microflow-expansion.rs
notepad target/microflow-expansion.rs
~~~

El archivo puede contener parámetros aprendidos y será largo. No subirlo sin revisar licencias y autorización. Si no existe, comprobar el directorio de compilación antes de reconstruir. Revisar la expansión buscando impl Classifier, weights_0, predict_inner, fully_connected y los parámetros de cuantización. Comparar con el código fuente fijado en esta documentación.

Para preservar la evidencia (desde la raíz del repo):

~~~powershell
Get-FileHash firmware/host-smoke/generated/model.tflite -Algorithm SHA256
Get-FileHash firmware/host-smoke/generated/fixtures.rs -Algorithm SHA256
Get-Content firmware/host-smoke/generated/manifest.json
cargo +stable -V
rustc +stable -Vv
~~~

Guardar localmente manifest y hashes, log de entrenamiento, Cargo.lock y la revisión Git. Revisar antes de publicar. Mantener .vision-data, .vision-venv y generated fuera de Git. El 29 de noviembre se migró el proyecto a D:\investigacion\NEUROYAMS-LAB. Los dos git fsck --full no reportaron corrupción; NEUROYAM no tenía commits. No eliminar los originales hasta comprobar los archivos y el build del firmware.

## 11. Evaluación ampliada de validation (pendiente de ejecutar)

Antes del ESP32-S3, ejecutar desde la raíz `.\.vision-venv\Scripts\python.exe scripts/vision/evaluate_validation.py`. Se preservan los artefactos originales y se comprueban sus SHA256 contra el manifest. Se evalúan 1712 imágenes con la misma entrada INT8 y TFLite BUILTIN_REF frente a MicroFlow; se registran accuracy, precision/recall/F1 macro, matriz de confusión (filas reales y columnas predichas), métricas por clase y concordancia de argmax y logits. Se usa la tolerancia original y no se ocultan discrepancias. El modo Rust host transmite logits f32 little-endian mediante stdout; no es un benchmark ni forma parte del firmware. El reporte JSON queda en generated/ y no se abre test.

El FLOAT32 original no se guardó. No es posible medir la pérdida de cuantización de ese entrenamiento exacto sin recuperar o reproducir sus pesos. Una nueva corrida deberá guardar FLOAT32 e INT8 del mismo entrenamiento en una carpeta separada, comparar ambos y registrar su nuevo hash; no sustituir el baseline actual ni asumir igualdad por usar semilla 42.

## 12. Próxima fase (no ejecutada)

Compilar exactamente el mismo control para Xtensa ESP32-S3 con el toolchain esp, manteniendo el programa de diagnóstico y usando un binario vision separado. Verificar configuración de target, dependencias, stack, tamaño de ELF y app; después ejecutar y comparar ocho salidas seriales con la referencia. La macro se ejecuta en la laptop incluso durante cross-compilation. El MCU recibe código máquina y constantes, no Python ni el compilador. No asumir que 8 MB PSRAM se usan automáticamente. No se ha compilado ni flasheado esta IA en la placa en esta actividad.

Para el paper, comparar con TFLM C++ usando los mismos pesos, entradas, precisión, target, clock, flags, warm-up y mediciones; separar memoria pico, flash, latencia, captura/preprocesamiento y energía medida. Un resultado diferente entre motores no identifica por sí mismo un efecto del lenguaje: los kernels, la estrategia de compilación y optimizaciones son factores de confusión. Un modelo competitivo o la futura visión bioinspirada exige otra selección, implementación y evaluación; este control no representa esas arquitecturas.
