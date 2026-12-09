---
date: 2026-12-03
---

# Reconstrucción de TinyissimoYOLO V8 en Windows

Se auditaron los Issues #6, #14, #15 y #18 sobre la base de investigación `98e56454b40010656fb3af2a83e0557b9a56ce3f`. Se creó la rama `investigacion/ingenieria-inversa-tinyissimo-v8`. Los análisis utilizan el ONNX de 128 × 128. Las dos copias, upstream y Rust, tienen el mismo SHA-256.

<!-- more -->

El upstream corresponde a `19bea4bd1ea1e2c29a6ee6b14bd7494ce8c6ba25`. El repositorio local del ejecutable Rust carecía de commit HEAD. Por ello, `results/modelos/ingenieria-tinyissimo-v8/procedencia.csv` identifica por separado el código disponible, Cargo.lock, el ejecutable, la entrada y las referencias. Estos hashes permiten detectar cambios posteriores. La correspondencia exacta entre fuentes y binario histórico requiere además un registro de compilación.

Para validar la reconstrucción se ejecutó `target/release/tinyissimo-tract.exe` desde una carpeta temporal con copias de `models` y `fixtures`, porque el programa escribe su salida en disco. El registro original de esta ejecución está en `results/modelos/ingenieria-tinyissimo-v8/validacion-host.txt`. Los 8064 valores cumplieron la tolerancia frente a ambas referencias archivadas. Esta prueba cubre una entrada sintética. Los tiempos impresos corresponden a carga y primera inferencia en host. El profiling histórico sigue pendiente de confirmación, al igual que las mediciones de RAM y latencia física para este modelo en ESP32-S3.

## Reproducción desde la raíz de investigación

```powershell
$py = '../upstream/TinyissimoYOLO/.venv/Scripts/python.exe'
$salida = 'results/modelos/ingenieria-tinyissimo-v8'
& $py scripts/vision/reconstruir_bloques_v8.py ../upstream/TinyissimoYOLO "$salida/bloques.csv"
& $py "$salida/analizar_grafo.py" ../tinyissimo-tract/models/tinyissimo-v8.onnx ../tinyissimo-tract/fixtures
# En el entorno de documentación con requirements-docs.txt instalado
python "$salida/compilar_informe.py"
python -m mkdocs build --strict
```

El directorio de resultados conserva el diagrama, los CSV por bloque, nodo y tensor, la traza de memoria y el informe HTML. La reconstrucción por bloques y el análisis ONNX coinciden en 44 901 120 MACs de convolución. La estimación de activaciones alcanza 786 432 B en la primera SiLU. Los registros de breakpoints y el desensamblado corresponden al host x86-64. El diagnóstico recoge las pruebas propuestas para evaluar las hipótesis antes de modificar operadores.
