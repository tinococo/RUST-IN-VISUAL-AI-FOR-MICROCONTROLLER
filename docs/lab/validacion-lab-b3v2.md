# Nueva imagen de referencia del LAB con los tres motores (B3-v2)

Validación del 2026-12-09, hecha por 1chan con aprobación del usuario («me parece perfecto, entonces continúa con todas las pruebas que me sugeriste»). Corresponde al PR #88 y al Issue #87.

## Qué cambia

El firmware del LAB que queda grabado en la placa pasa a ser el **build B3-v2** de `neuroyams-lab-fw-idf` 0.2.0 (commit `8c9bdd79`). Además del motor original, **TFLM + ESP-NN** (C/C++), incluye los dos motores Rust de la Fase II, así que desde la aplicación se pueden elegir los tres y compararlos con el mismo modelo y la misma entrada:

| Motor | Implementación |
|---|---|
| `tflm-esp-nn` | Original en C/C++ |
| `rust-equivalente` | Rust, bit a bit igual a `BUILTIN_REF` |
| `rust-optimizado` 2.0.0 | Rust con kernels PIE `conv_accx` y `dw_anillo`, también bit a bit |

**Modelos con los tres motores:** `colabnas-k2-c3`, `wv-anas-benalla` y `wv-benx13`. Los 11 modelos restantes siguen solo con `tflm-esp-nn`.

## Procedimiento

1. **Respaldo** de la imagen anterior, `941c0775…28a8`, en `respaldos-flash/2026-12-09-lab-b3v2/flash-antes.bin`.
2. **Flasheo** con `esptool write_flash --after watchdog_reset` (bootloader, tabla de particiones y aplicación de `D:\nyb\b3v2`, aplicación `2f8379b3…`), con «Hash of data verified» en las tres escrituras.
3. **Lectura de la imagen de referencia** (16 MB): `flash-referencia-lab-b3v2.bin`.
4. **Validación** (`results/laboratorio/neuroyams-lab/2026-12-09-validacion-lab-b3v2/`), lanzada desde `lab/`:
    - `python -m neuroyams_lab.validacion_modelos --puerto COM12 --motor <motor> --modelos colabnas-k2-c3 wv-anas-benalla wv-benx13`, una vez por motor;
    - `python -m neuroyams_lab.validacion_f4 …`: los 96 casos de referencia del PR #71, como prueba de regresión;
    - `python -m neuroyams_lab.prueba_reconexion --modo rts`.
5. **Relectura** de los 16 MB después de todos los arranques de la validación: el SHA-256 es idéntico, así que la imagen es estable y el firmware no escribe en la flash.

**Nueva imagen de referencia del LAB:** SHA-256 `e27b6bd24290b574b41281218479b3a5e9e13b5f1e80b63ab0eb0ca83532fb5c`. Sustituye a `941c0775…28a8`, que queda como respaldo previo.

## Resultados [medido en placa]

| Prueba | Resultado |
|---|---|
| Identidad | Los 3 modelos × 3 motores: el SHA-256 del modelo en el dispositivo coincide con el contrato |
| Semántica (3 imágenes por modelo, `lab/datos/imagenes-validacion.json`) | Dispositivo == host en 3/3 en los tres motores. Frente a la etiqueta, 2/3 aciertos por modelo; es el comportamiento del modelo y es el mismo en el host |
| Numérica de `validacion_modelos` | La herramienta informa «sin fixture disponible» (y por eso el resumen dice «CON DIFERENCIAS»), porque estos contratos no declaran fixture. **No hay bytes distintos:** la numérica amplia se hizo con el arnés de la Fase III a través del mismo protocolo y cliente del LAB, con 0 bytes distintos en 532 entradas × 2 arranques por motor (`results/fases/fase3/2026-12-09/` y `results/fases/fase3/2026-12-09-v2/`) |
| Regresión F4 | **576/576 inferencias idénticas**, `H4 ACEPTADA`: la nueva imagen conserva la función original del LAB |
| Reconexión por RTS | Correcta: el dispositivo se reinicia, se repite HOLA a los ~2,0 s y la salida es igual a la de referencia |

Los contratos `lab/modelos/{colabnas-k2-c3,wv-anas-benalla,wv-benx13}.json` pasan a `validacion.lab.estado = "validado"`, con los tres motores y la evidencia, y `validacion.semantica.estado = "parcial"`. Las 147 pruebas del LAB pasan.

## Limitaciones

- **Interfaz gráfica:** no se ha probado de forma interactiva con los motores Rust. La aplicación toma los motores de `IDENTIDAD`, así que debería ofrecerlos sin cambios, y la prueba de humo de la GUI pasa con el simulador.
- **Semántica:** usa solo 3 imágenes; la exactitud amplia es la de Wake Vision (PR #84 y Fase III).
- **Desconexión física del cable y modo continuo con webcam real:** siguen sin probarse, como antes.
