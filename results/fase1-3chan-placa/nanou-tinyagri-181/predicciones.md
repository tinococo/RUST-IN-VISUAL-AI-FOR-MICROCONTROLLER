# Predicciones: Nano-U con las 181 imágenes de test de TinyAgri en el ESP32-S3

Registradas antes de medir, el 2026-12-07. Esta medición reutiliza el firmware de la configuración `nanou` (fuentes de `ebc9e18`), sin cambios. Solo cambian los lotes de F1:

- **Antes:** 6 fixtures por modelo.
- **Ahora:** las 181 imágenes de test de TinyAgri, como tensores INT8 que generó `evaluar_nanou_tinyagri.py` (PR #80, `9ace2be`).
- Los lotes se reverificaron en host con `BUILTIN_REF` (`lotes.json`).

| Id | Predicción | Base |
|---|---|---|
| P-N1 | Las 181 salidas de cada modelo (`nanou-tinyagri` y `nanou-botanicgarden`) son **idénticas byte a byte** a `BUILTIN_REF`, en las 3 repeticiones, con la arena normal (196 608 B) y con la mínima, en los 2 arranques | F1 24/24 del PR #79; TFLM con ESP-NN reproduce `BUILTIN_REF` en todos los casos medidos hasta ahora |
| P-N2 | Por tanto, la exactitud en placa de `nanou-tinyagri` en TinyAgri test es la de host con `BUILTIN_REF`: **mIoU 0,8935** y F1 0,9430 (conteos tp 403 986, fp 28 595, fn 20 271 y tn 415 948) | `exactitud-tinyagri.json` del PR #80 |
| P-N3 | La arena usada (161 756 B) y la mínima (161 760 B) no cambian | mismo modelo y mismo firmware |
| P-N4 | El `Invoke()` de la fase TIEMPO (fixture) da 106,09 ms ± 0,5 % | medición del PR #79 |

`nanou-botanicgarden` con imágenes de TinyAgri solo sirve como prueba de equivalencia: su exactitud en ese dataset no tiene sentido.

**Si P-N1 falla en algún caso,** las líneas `DATOS` del registro contienen la salida de la placa, y la exactitud se recalcula con ellas. No se reutiliza la de host.
