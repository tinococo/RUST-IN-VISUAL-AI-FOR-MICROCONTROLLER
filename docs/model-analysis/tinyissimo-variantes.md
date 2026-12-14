# TinyissimoYOLO V1, V1-small y V5 frente a V8

Este análisis aplica a las otras tres configuraciones del repositorio oficial `ETH-PBL/TinyissimoYOLO` (commit `19bea4bd1ea1e2c29a6ee6b14bd7494ce8c6ba25`) el mismo procedimiento que la [reconstrucción de V8](tinyissimo-v8-reconstruccion.md). Cada modelo se construye desde su YAML (`ultralytics/cfg/models/tinyissimo/tinyissimo-<variante>.yaml`) con `torch.manual_seed(42)`, es decir, **con pesos sin entrenar**. Después se exporta a ONNX FP32 con una entrada de 1×3×128×128 y se valida en PyTorch, ONNX Runtime y Rust (Tract). La resolución de 128×128 es una elección experimental de NEUROYAMS para comparar con V8; no es la resolución de las publicaciones originales. Las mediciones son de Codex (Astra), del 3 y 4 de diciembre de 2026. El agente de apoyo redactó esta página.

## Resultados (host x86-64, una entrada sintética)

| Variante | Parámetros | MAC de convolución | Nodos ONNX | Pico lógico de activaciones FP32 | Salida |
|---|---:|---:|---:|---:|---|
| V1 | 910 840 | 226 860 800 | 101 | 6 291 456 B | [1, 24, 16] |
| V1-small | 353 512 | 64 020 224 | 102 | 3 145 728 B | [1, 24, 16] |
| V5 | 888 784 | 54 244 096 | 350 | 786 432 B | [1, 24, 336] |
| V8 (PR #44) | 839 392 | 44 901 120 | 313 | 786 432 B | [1, 24, 336] |

El pico lógico supone ejecución serial en el orden del archivo, salidas independientes y que cada intervalo de vida llega hasta el último consumidor. En las cuatro variantes cae en el `Mul` de la primera SiLU, donde coexisten la Conv, su sigmoide y el producto:

- **V1:** la primera Conv mantiene la resolución completa con 32 canales. Tres mapas [1,32,128,128] FP32 de 2 097 152 B dan 6 291 456 B, ocho veces el pico de V8.
- **V1-small:** la misma estructura con 16 canales da 3 145 728 B.
- **V5 y V8:** la primera Conv usa stride 2 y produce [1,16,64,64]. Tres mapas de 262 144 B dan 786 432 B.

En los YAML de V1 la reducción espacial ocurre en `MaxPool2d` **después** de la primera Conv a 128×128. Por eso V1 tiene más MAC que V8 con un número de parámetros parecido. La salida de V1 y V1-small tiene 16 posiciones, frente a 336 en V5 y V8, porque usa una sola escala de detección. La activación SiLU procede del módulo `Conv` de ultralytics que usa el YAML. No se ha comprobado si coincide con la activación de cada publicación original.

## Validación numérica

| Variante | Referencia | Valores | Error máximo | Fuera de tolerancia |
|---|---|---:|---:|---:|
| V1 | PyTorch / ONNX Runtime | 384 | 1,25e-8 / 2,98e-8 | 0 |
| V1-small | PyTorch / ONNX Runtime | 384 | 1,25e-8 / 2,98e-8 | 0 |
| V5 | PyTorch / ONNX Runtime | 8064 | 3,97e-8 / 3,81e-6 | 0 |

Tolerancias: `atol=1e-4` y `rtol=1e-3`. Al repetir la exportación y el análisis se obtuvo el mismo SHA-256 del resumen (`repeticion.txt`). Los hashes del YAML, el ONNX, la entrada y las referencias están en `results/modelos/variantes-tinyissimo/comparacion.csv`.

## Interpretación para el ESP32-S3 (hipótesis, sin medir)

Solo la escala relativa es fiable. En INT8, el pico de V1 bajaría proporcionalmente a 1 572 864 B, por encima de la SRAM interna de 512 KiB que indica la hoja de datos del ESP32-S3 (la placa del laboratorio dispone además de 8 MiB de PSRAM, ver Hardware). Además, la cuantización añade acumuladores y escalas. El tamaño de entrada y la fusión de la primera Conv con su activación cambiarían el resultado. Hasta medirlo en el dispositivo, V1 solo debe considerarse con PSRAM o con otra resolución. V5 y V8 comparten el mismo cuello de botella lógico en la primera SiLU.

## Reproducción

```powershell
$py = '../upstream/TinyissimoYOLO/.venv/Scripts/python.exe'
& $py scripts/vision/validar_variantes.py ../upstream/TinyissimoYOLO ../tinyissimo-tract/fixtures/input.f32 $env:TEMP/neuroyams-variantes results/modelos/variantes-tinyissimo
cargo run --manifest-path firmware/tinyissimo-tract/Cargo.toml --release --locked --bin validar_variantes -- $env:TEMP/neuroyams-variantes
```

Los ONNX generados no se versionan, porque contienen pesos aleatorios reproducibles con la semilla. Pendientes: perfil del runtime de Tract por variante (como en el [runtime de V8](tinyissimo-v8-diagnostico.md)), pesos entrenados y mAP, y mediciones en el ESP32-S3.
