# Protocolo de primera inferencia — Issues #12, #16 y #17

> **Protocolo histórico** (noviembre de 2026), anterior a la Fase I. Se conserva como registro; el método final está en [Estado de las Fases II y III](../../fase2/estado-fase2-fase3.md).

## Hipótesis y alcance

El ESP32-S3 puede ejecutar el mismo clasificador lineal INT8 que el host Rust con logits próximos a la referencia TFLite. La prueba no demuestra superioridad de Rust ni accuracy final, y no necesita cámara. Tolerancia provisional: error absoluto de cada logit de hasta dos unidades de cuantización de salida y mismo argmax; conservar discrepancias, no modificar la tolerancia a posteriori sin nueva revisión. Ocho imágenes de validation, una por clase. Test permanece reservado.

## Pasos

1. Importar el proyecto original NEUROYAM y Cargo.lock mediante una rama/PR; reproducir Hello World/PSRAM. No borrar ni sustituir el binario previo.
2. Desde la raíz del repositorio en Windows PowerShell, con Python 3.11 instalado:

    py -3.11 -m venv .vision-venv
    .\.vision-venv\Scripts\python.exe -m pip install -r scripts/vision/requirements.txt
    .\.vision-venv\Scripts\python.exe scripts/vision/prepare_baseline.py

El script descarga BloodMNIST desde Zenodo y comprueba el MD5 publicado. Entrena solo con train, evalúa validation, calibra con 256 ejemplos de train y genera el modelo, ocho fixtures y un manifest local. No usa test. Los datos y archivos derivados se mantienen locales. Conservar hashes, logs y Cargo.lock.

3. Host Rust (desde la raíz del repositorio):

    Push-Location firmware/host-smoke
    cargo +stable run --release
    Pop-Location

El 29 de noviembre de 2026 se observó el error E0433: la macro `#[model]` genera código que referencia directamente `nalgebra`. El manifiesto debe declarar `nalgebra` 0.32 con `default-features = false` y `features = ["macros"]`; no basta con la dependencia transitiva de MicroFlow. La corrección fue probada por el operador en Windows: compilación exitosa y ocho PASS. Véase results/laboratorio/neuroyams-lab/2026-11-29-vision-control/host-smoke-2026-11-29.txt y docs/methodology/python-to-rust-inference.md.

MicroFlow está fijado a un commit; Cargo.lock debe registrarse tras el primer build exitoso. Si el host falla, investigar antes de cargar en la placa. Los valores de salida son logits, no probabilidades.

4. Integración ESP32-S3, solo después de validar host. Usar la configuración esp-hal 1.2.3 del proyecto local ya probado, no la del ejemplo ESP32 original upstream. Desde la raíz del repositorio (ruta local del operador, adaptar en otros equipos):

    $fw = "D:\investigacion\NEUROYAMS-LAB\NEUROYAM"
    New-Item -ItemType Directory -Force "$fw\generated" | Out-Null
    Copy-Item firmware/host-smoke/generated/model.tflite "$fw\generated\model.tflite"
    Copy-Item firmware/host-smoke/generated/fixtures.rs "$fw\generated\fixtures.rs"
    Copy-Item firmware/host-smoke/generated/manifest.json "$fw\generated\manifest.json"
    Copy-Item firmware/host-smoke/src/vision_smoke.rs "$fw\src\vision_smoke.rs"
    Copy-Item firmware/esp32-integration/vision.rs "$fw\src\bin\vision.rs"
    Push-Location $fw
    cargo add microflow --git https://github.com/matteocarnelos/microflow-rs --rev 89ad16ddab98913126909965151127d744a92572
    cargo add nalgebra@0.32 --no-default-features --features macros
    cargo build --release --bin vision

La plantilla incluye esp_bootloader_esp_idf::esp_app_desc!() y requiere que el proyecto local declare esp-bootloader-esp-idf. El operador reportó un fallo de espflash por ausencia del descriptor y lo resolvió añadiendo la macro; no es un fallo de inferencia.

Revisar el ELF, tamaño de aplicación y stack antes de cargar. El binario nuevo no inicializa PSRAM; la prueba pequeña no presupone que MicroFlow la use. Si falta espacio o hay overflow, documentar el fallo y revisar layout/stack. Confirmar puerto (COM12 fue el previo) y aceptar que el flash sustituye la aplicación existente:

    cargo run --release --bin vision -- --port COM12
    Pop-Location

5. Guardar salida serial autorizada, commit, Cargo.lock y hashes en el registro experimental. Si aparecen ocho resultados PASS y SMOKE_TEST=PASS, tenemos evidencia preliminar de paridad en las muestras; no es validación de todo el dataset. Para Issue #18 definir después warm-up, 100 repeticiones por imagen sin impresión dentro de la región temporizada, frecuencia, tiempos, stack/heap y tamaño flash. Para accuracy reservar test y comparar con mismo modelo, misma precisión y mismos inputs en los dos runtimes.

## Pendiente

El operador generó los artefactos locales y ejecutó satisfactoriamente la inferencia host. Faltan manifest, hashes, Cargo.lock y log de entrenamiento; el operador reportó ocho PASS en ESP32-S3 el 29 de noviembre; véase results/laboratorio/neuroyams-lab/2026-11-29-vision-control/esp32s3-vision-2026-11-29.txt. La comparación textual con el host coincide para las ocho líneas. No se ha medido latencia ni memoria pico. El proyecto local original y el hardware no son accesibles desde este chat. No cerrar Issues #16–#18 sin evidencia real.

La evaluación completa de validation se pospone por decisión del operador; no se utiliza el test set. No cerrar las Issues sin revisar la reproducibilidad y los criterios restantes.
