# Nueva imagen de referencia del LAB con el Rust optimizado v5 (B3-v5)

Validación del 2026-12-14, con aprobación del usuario («apurate en usar la placa»). Cierra la Fase III con la versión final del motor Rust. Sigue el mismo procedimiento que la validación de B3-v2 (`validacion-lab-b3v2.md`).

## Qué cambia

El firmware del LAB que queda grabado en la placa pasa a ser el **build B3-v5** de `neuroyams-lab-fw-idf` 0.2.0 (identidad `e8a84f08cd86-dirty`). Contiene los mismos tres motores que B3-v2, pero `rust-optimizado` lleva los kernels de la v5 (PR #107):

- recuantización intercalada;
- MAC de la depthwise desenrollado;
- copia de columnas del anillo;
- 1×1 con canalización, alineada y por parejas.

| Motor | Implementación |
|---|---|
| `tflm-esp-nn` | Original en C/C++, sin cambios |
| `rust-equivalente` | Rust, bit a bit igual a `BUILTIN_REF`, sin cambios |
| `rust-optimizado` v5 | Rust con kernels PIE, también bit a bit |

La marca `-dirty` de la identidad indica que, al compilar, el árbol de trabajo tenía cambios sin confirmar. El código de `firmware/` de esa rama no difiere de `main` tras el PR #107; se comprobó con `git diff origin/main -- firmware/`, que sale vacío.

**Modelos con los tres motores:** `colabnas-k2-c3`, `wv-anas-benalla` y `wv-benx13`. Los demás siguen solo con `tflm-esp-nn`.

## Procedimiento

1. **Estado previo:** la placa tenía B3-v2 (`e27b6bd2…`), restaurada y verificada esa misma tarde. El respaldo es `respaldos-flash/2026-12-09-lab-b3v2/flash-referencia-lab-b3v2.bin`. Una primera lectura con `esptool` (unos 25 minutos por lectura) se interrumpió sin escribir nada en la placa, y se cambió a `espflash`.
2. **Flasheo** con `espflash write-bin` de `D:\nyb\b3v5g`: bootloader `397ee351…`, tabla de particiones `fabcbebf…` y aplicación `d9467d6a…`.
3. **Lectura de la imagen de referencia** (16 MB): `respaldos-flash/2026-12-14-lab-b3v5/flash-referencia-lab-b3v5.bin`. Los bytes del bootloader, de la tabla y de la aplicación dentro de la imagen coinciden con los del build.
4. **Validación** (`results/laboratorio/neuroyams-lab/2026-12-14-validacion-lab-b3v5/`), lanzada desde `lab/` con `.lab-venv`:
    - `python -m neuroyams_lab.validacion_modelos --puerto COM12 --motor <motor> --modelos colabnas-k2-c3 wv-anas-benalla wv-benx13`, una vez por motor;
    - `python -m neuroyams_lab.validacion_f4 … --inferencias 3 --ciclos 2`: los 96 casos de referencia del PR #71;
    - `python -m neuroyams_lab.prueba_reconexion --modo rts`.
5. **Relectura** de los 16 MB después de todos los arranques de la validación: el SHA-256 es idéntico.

**Nueva imagen de referencia del LAB:** SHA-256 `82436cf0f978c605e126b320c1e82ce7247e2cc64efc49e848c9ef1b6ef28939`. Sustituye a B3-v2 (`e27b6bd2…`), que queda como respaldo previo. Después de cada sesión en la placa se restaura esta imagen.

## Resultados [medido en placa]

| Prueba | Resultado |
|---|---|
| Identidad | 3 modelos × 3 motores: el SHA-256 del modelo en el dispositivo coincide con el contrato |
| Semántica (3 imágenes por modelo) | Dispositivo == host en 3/3 en los tres motores; 2/3 aciertos frente a la etiqueta, igual que en el host y que con B3-v2 |
| Numérica de `validacion_modelos` | «sin fixture disponible», como con B3-v2, porque los contratos no declaran fixture. La numérica amplia es la del arnés de la Fase III v5: 0 bytes distintos en 532 entradas × 2 arranques (`results/fases/fase3/2026-12-14-v5/`) |
| Regresión F4 | **576/576 inferencias idénticas**, `H4 ACEPTADA`, sin errores de CRC, tramas perdidas ni timeouts |
| Reconexión por RTS | 3/3 correctas: HOLA a los ~2,0 s y salida igual a la de referencia |
| Estabilidad | Relectura de 16 MB idéntica (`82436cf0…`) |

La GUI se probó en vivo con este mismo build el mismo día, con capturas en `respaldos-flash/2026-12-14-lab-v5-vivo/`:

- en la pestaña «Comparación C++ vs Rust», 20,22 ms frente a 19,17 ms, con 100/100 salidas idénticas;
- en «Proceso del modelo», las salidas son idénticas;
- en la expo, 110/110 fotogramas coinciden.

## Limitaciones

- La semántica usa solo 3 imágenes; la exactitud amplia es la de Wake Vision (PR #84 y Fase III).
- Siguen sin probarse la desconexión física del cable y el modo continuo con una webcam real.
