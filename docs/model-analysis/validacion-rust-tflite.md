# Validación en Rust de los modelos TFLite

**Fecha:** 4 de diciembre de 2026. **Autor:** el agente de apoyo. **Issues:** #17 y #6. **Base:** fixtures regeneradas y verificadas en el [análisis auditado](auditoria-politicas-memoria.md) (70 de 70 con el mismo SHA-256 que el PR #48).

## Motores probados

| Motor | Versión | Resultado con los 35 TFLite |
|---|---|---|
| MicroFlow | `matteocarnelos/microflow-rs@89ad16d` (la usada en `firmware/host-smoke`) | **0 compatibles** por conjunto de operadores |
| tract-tflite | 0.21.20 (la misma versión de `tract-core` que el proyecto) | **0 cargan** |
| tract-tflite | 0.23.11 (la más reciente; crate aislado `firmware/tflite-validacion`) | **2 cargan y se ejecutan** (Nano-U), con diferencias numéricas |

**MicroFlow** solo traduce `AVERAGE_POOL_2D`, `CONV_2D`, `DEPTHWISE_CONV_2D`, `FULLY_CONNECTED`, `RESHAPE`, `SOFTMAX` y `TRANSPOSE` (`microflow-macros/src/lib.rs`). Le faltan `ADD` (27 modelos), `PAD` (24), `QUANTIZE` (20), `MEAN` (12), `MAX_POOL_2D` (9), `PACK`, `STRIDED_SLICE` y `SHAPE` (6 cada uno), `DEQUANTIZE` y `RESIZE_NEAREST_NEIGHBOR` (3) y `MUL` (1).

**tract-tflite** (`results/validaciones/rust-tflite/carga-tract-0.21.20.csv` y `carga-tract-0.23.11.csv`):

| Causa raíz | 0.21.20 | 0.23.11 |
|---|---|---|
| `ADD` cuantizado con escalas distintas en las entradas («No super type»): MCUNet, ProxylessNAS, MobileNetV2 y MicroNets oficiales | 13 | 13 |
| `QUANTIZE` no admitido (interfaz UINT8 del model zoo de Wake Vision) | 17 | 17 |
| `RESIZE_NEAREST_NEIGHBOR` no admitido (Nano-U) | 2 | 0 |
| Archivos de TinyEngine con esquema antiguo: el operador `QUANTIZE` (`deprecated_builtin_code` 114) se muestra como `ADD` porque `builtin_code` no está poblado. La regla del esquema es tomar el máximo de ambos | 3 | 3 |

## Nano-U con tract-tflite 0.23.11: divergencia capa a capa

Salida final frente a TFLite (`BUILTIN_REF`):

| Modelo | Valores idénticos | Diferencia máxima |
|---|---|---|
| nanou-botanicgarden | 3 481 de 4 800 | 11 cuantos |
| nanou-tinyagri | 2 970 de 4 800 | 18 cuantos |

Para localizar el origen:

1. `scripts/vision/volcar_intermedios.py` vuelca los 36 tensores de TFLite (`experimental_preserve_all_tensors`).
2. `comparar_intermedios_tflite` (Rust) localiza los 36 en el grafo de Tract por nombre y los compara.

El resultado está en `intermedios-nanou-botanicgarden.csv`:

- **Primer operador** (`DEPTHWISE_CONV_2D`): 14 364 de 14 400 valores idénticos y diferencia máxima de 1 cuanto.
- **Después** la diferencia crece por acumulación: 8 cuantos en el paso 13, 16 en el 30 y 48 en el 33.

**Causa verificada** (`analizar_recuantizacion.py`, `recuantizacion-nanou-botanicgarden.json`):

| Hipótesis para la primera depthwise | Igual a TFLite | Igual a Tract |
|---|---|---|
| Camino entero de referencia de TFLite: acumulador INT32, `QuantizeMultiplier` Q31, `SaturatingRoundingDoublingHighMul`, `RoundingDivideByPOT` | **14 400 de 14 400** | 14 364 |
| Producto real redondeado al entero más cercano (cuatro variantes en float32 y float64) | 14 364 | **14 400 de 14 400** |

Las 36 discrepancias están a menos de 0,0039 de un empate en ,5. Por ejemplo, un acumulador de 10 931 con escala efectiva da 54,498: Tract redondea a 54 y TFLite a 55, por el doble redondeo de su multiplicador en punto fijo.

**Conclusión:**

- Tract no implementa el contrato de recuantización de TFLite. Sus resultados coinciden con el redondeo exacto del producto real.
- Con el umbral actual de ±1 cuanto, la primera capa pasaría, pero el error acumulado al final (hasta 48 cuantos) no.
- No se ajusta ninguna tolerancia.
- Cualquier kernel propio que deba coincidir bit a bit con TFLite o TFLM necesita la aritmética de punto fijo de referencia. Los casos de prueba son el modelo entero de `analizar_recuantizacion.py`.

## Lo que esto no demuestra

- No hay ningún modelo TFLite entrenado validado en Rust: ninguno coincide con la referencia.
- Nada de esto es evidencia sobre el ESP32-S3. Son ejecuciones en host x86-64 y la compatibilidad con Xtensa no se ha probado.

## Pendiente

1. Casos adicionales para cada modelo: entrada nula (zero point), mínimo y máximo del dtype, constante, patrones espaciales, varias semillas e imagen real con preprocesamiento documentado. La fixture de `mcunet-vww1-oficial` solo produce `[-1, -1]`, así que es poco informativa.
2. Un motor Rust que cubra `ADD` cuantizado, `PAD`, `QUANTIZE`, `MEAN` y `MAX_POOL_2D` con aritmética de referencia. Esa decisión corresponde al equipo, porque supone escribir kernels propios.
3. Repetir la comparación de intermedios en nanou-tinyagri.

## Reproducción

```text
cargo build --release --bin cargar_tflite --bin comparar_intermedios_tflite   (firmware/tflite-validacion; CARGO_TARGET_DIR fuera del repositorio)
cargar_tflite results/modelos/inventario-modelos/manifiesto.csv results/modelos/tinyai-tflite-auditado results/validaciones/rust-tflite/carga-tract-0.23.11.csv
.tflite-venv/Scripts/python.exe -I scripts/vision/volcar_intermedios.py --modelo <nanou.tflite> --entrada <fixtures/entrada.bin> --salida <dir>
comparar_intermedios_tflite <nanou.tflite> <dir> results/validaciones/rust-tflite/intermedios-nanou-botanicgarden.csv <dir tract>
.tflite-venv/Scripts/python.exe -I scripts/vision/analizar_recuantizacion.py --modelo <nanou.tflite> --tflite <dir> --otro <dir tract> --salida <json>
```

La ejecución con 0.21.20 usó el mismo código fijando `tract-tflite = "=0.21.20"`. `Cargo.lock` corresponde a 0.23.11. Los volcados de intermedios (unos 0,6 MB) quedan en `NEUROYAMS-LAB/evidencia/intermedios/`, fuera de git.
