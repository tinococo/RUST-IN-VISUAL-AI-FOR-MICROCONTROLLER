# Validación host de MobileNet V1

> **Protocolo histórico** (noviembre de 2026), anterior a la Fase I. Se conserva como registro; el método final está en [Estado de las Fases II y III](../../fase2/estado-fase2-fase3.md).

El 29/11/2026 a las 23:43 el primer script de reparación no superó un assert (no se confirmó la causa exacta). A las 23:44 el operador confirmó MODEL_VALIDATION=PASS tras corregir directamente los 14 índices bias de Depthwise Conv2D de eje 3 a 0 en una copia local. TensorFlow Lite 2.15.1 era la versión previa del entorno; se registra la versión efectiva durante la preparación. SHA256 original: 808cfdfc0cf3a6fa6f6fa26bfa379ea97c16d5db7334637766e39c3408502e9d; reparado: 77cac99d46416295fc3ec9cf752dec8e0c8aafd9421475da6c86439aee22e1c4. Entrada INT8 [1,96,96,1], escala 0.007843137718737125, zero point -1; salida INT8 [1,2], escala 1/256, zero point -128. La creación y asignación de tensores no prueba aún inferencia.

## Procedimiento propuesto

Desde la raíz, después de integrar el PR:

~~~powershell
neurorepo
git pull origin main
.\.vision-venv\Scripts\python.exe scripts/vision/prepare_person_detect.py
Set-Location firmware/host-smoke
cargo +stable run --release --example person_smoke
~~~

El script verifica SHA256 y hash Git del original fijado, reproduce la reparación, exige el SHA256 corregido del operador, descarga los fixtures cuantizados del mismo commit de MicroFlow y verifica su hash Git. Extrae exactamente 9216 valores INT8 por muestra; usa TFLite BUILTIN_REF con un hilo. Genera modelo y archivos Rust locales, ignorados por Git, además de un manifiesto. El ejemplo Rust ejecuta predict_quantized mediante la procedural macro de MicroFlow, compara los dos valores de salida de cada entrada dequantizados con la referencia y verifica argmax con tolerancia de dos pasos de cuantización. No se ha ejecutado todavía este script ni compilado el ejemplo desde el chat. Las dos muestras no representan accuracy. El tiempo de una sola inferencia host es orientativo; no es un benchmark comparable. Se usa un hilo host con stack de 32 MiB para evitar interpretar éxito en Windows como prueba de viabilidad en ESP32-S3.

No se distribuyen pesos, imágenes ni fixtures; falta comprobar su licencia y origen para redistribución. Antes de ejecutar en ESP32-S3, verificar stack, temporales y layout. Refs #14, #17.
