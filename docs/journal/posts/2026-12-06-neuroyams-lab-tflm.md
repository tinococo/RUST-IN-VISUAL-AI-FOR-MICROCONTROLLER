---
date: 2026-12-06
---

# NEUROYAMS LAB ejecuta TFLite Micro y ESP-NN en el ESP32-S3

**Objetivo.** El equipo autorizó la integración de TFLite Micro y ESP-NN. La meta era que, desde la laptop, se pudiera cargar una imagen, enviarla por USB al ESP32-S3, ejecutar allí la inferencia y ver los resultados en la aplicación de escritorio, sin la OV2640 y sin escribir un intérprete INT8 propio. Lo hizo 3chan, coordinando la placa con 1chan.

<!-- more -->

## Qué se hizo

1. **PR #67 rebasado sobre `main`**, sin conflictos pendientes y sin perder funcionalidad.
2. **Lector de registros `NY,1`** (`lab/neuroyams_lab/registros_ny.py`), probado con los registros reales del PR #68 en `lab/pruebas/fixtures/registros-ny/`:
    - los `DATOS` reproducen el SHA-256 de la salida;
    - la suma de las líneas `OP` es igual a `OP_TOTAL` en los 18 casos.
3. **Contratos `mcunet-in0`, `micronets-vww2-oficial` y `person-detect-tflm`:**
    - hashes, formas y cuantización leídos del modelo;
    - etiquetas con su procedencia;
    - validación numérica de 1chan citada aparte de la semántica, que queda pendiente;
    - en `person-detect-tflm`, la copia reparada del modelo para el host (`ruta_host`).
4. **Preprocesado investigado en el código del autor de cada modelo**, con su nivel de evidencia ([página](../../lab/preprocesado-modelos.md)). Nada se dedujo de la cuantización. El de VWW2 queda en hipótesis.
5. **Firmware.**
    - **Núcleo común:** el protocolo y la sesión del firmware esp-hal se movieron, con `git mv`, a un crate Rust `no_std` sin hardware, `nucleo`, que tiene pruebas de host.
    - **Firmware ESP-IDF nuevo:** enlaza ese núcleo como biblioteca estática y añade el motor `tflm-esp-nn` detrás de una interfaz C aislada.
    - **Reutilización de lo validado por 1chan en el PR #68:** las versiones, el resolver, la arena y el `sdkconfig`.
6. **Aplicación.**
    - `MotorDispositivo` comprueba el SHA-256 del modelo en la placa y los tensores que prepara TFLM.
    - La GUI elige solo entre los modelos del dispositivo y muestra la imagen original, el tensor preprocesado, la clasificación, las métricas CCOUNT y la comparación byte a byte con el host. La GUI se encargó al subagente `programador`, con revisión y prueba en la placa por 3chan.
7. **Validación física, numérica y semántica**, con imágenes reales y la webcam (`validacion_modelos.py`), y **prueba de recuperación** (`prueba_reconexion.py`).

## Explicación técnica: Rust como lenguaje principal con TFLM en C++

- **Crate `nucleo`.** Es `#![no_std]` con `alloc`: no depende de ningún HAL. El trait `Plataforma` abstrae leer y escribir en USB, el reloj, CCOUNT y la memoria libre. `Sesion<P: Plataforma>` es genérica, así que el mismo código de sesión compila:
    - en el host, para las pruebas, con una plataforma falsa;
    - con esp-hal (`PlataformaEspHal`);
    - dentro de ESP-IDF.
- **`nucleo-ffi`.** Es un `staticlib` para `xtensa-esp32s3-none-elf`, compilado con `build-std = ["core", "alloc"]`. Exporta una sola función, `#[unsafe(no_mangle)] extern "C" fn ny_nucleo_ejecutar(p: *const NyPlataformaC)`.
    - C le pasa una tabla de punteros a función, de modo que Rust no enlaza contra ningún símbolo de C por nombre.
    - El asignador global de Rust (`GlobalAlloc`) llama a `heap_caps_aligned_alloc` a través de esa tabla.
    - El `panic_handler` escribe el mensaje en un búfer fijo y llama a `abort()` de ESP-IDF.
- **`MotorTflm`.** Es Rust e implementa el trait `Motor`. Valida dtype, forma y bytes antes de cruzar a C. `ny_tflm.cc` solo crea y usa el `MicroInterpreter`. En modo inspección le pasa un `MicroProfilerInterface` que anota CCOUNT por operador.

## Comandos principales

```powershell
cd firmware/neuroyams-lab-fw/idf; .\herramientas\compilar.ps1 -Build D:\investigacion\NEUROYAMS-LAB\tmp-lab\b-idf
espflash read-flash --chip esp32s3 --port COM12 0 0x1000000 flash-antes-tflm.bin   # respaldo, sha256 b0adebb9…
python -m esptool --chip esp32s3 -p COM12 -b 460800 --before default_reset --after hard_reset write_flash "@flash_args"
cd lab; ..\..\.lab-venv\Scripts\python.exe -m neuroyams_lab.validacion_modelos --puerto COM12 --salida <dir> --webcam 3 --repeticiones 20
..\..\.lab-venv\Scripts\python.exe -m neuroyams_lab.prueba_reconexion --puerto COM12 --salida <dir> --modo rts --ciclos 5
```

Pruebas: `pytest` (82), `cargo test` en `protocolo` y `nucleo` (7 de sesión), y compilación de los dos firmwares.

## Errores y soluciones

- **CMake no encontraba `third_party/flatbuffers`.** `upstream/esp-tflite-micro` no trae `third_party/`, y además `dependencies.lock` guardaba la ruta antigua. Se usan los clones completos de `tmp-mcu`, con los que compiló 1chan, y se borró la caché.
- **`internal compiler error: Segmentation fault`** en `svdf_common.cc` en la primera compilación. Desapareció al relanzar la compilación incremental, sin cambiar nada. Se registra sin explicación.
- **`schema_generated.h`.** En esp-tflite-micro está en `tensorflow/lite/micro/schema/`.
- **`compilar.ps1` terminaba sin mensaje.** `$ErrorActionPreference = "Stop"` abortaba al cargar el perfil de ESP-IDF.
- **Primera validación semántica: `person.bmp` salió como `notperson`** (0,52), con dispositivo y host idénticos. Ver hallazgo 1.
- **Primera prueba de reinicio: el host no detectó nada.** Ver hallazgo 2.

## Hallazgos

1. **`person.bmp` y `no_person.bmp` de tflite-micro tienen codificaciones distintas.**
    - `person.bmp` guarda el tensor int8 (píxel XOR 0x80).
    - `no_person.bmp` guarda píxeles uint8.
    - Su prueba upstream copia los dos con `memcpy` sin convertir.
    - El manifiesto de imágenes declara ahora la `codificacion` de cada archivo. Se avisó a 1chan, que lo aplicó en el PR #71.
2. **Un reinicio del ESP32-S3 no retira el puerto USB-Serial-JTAG.** La placa perdió la sesión sin que el transporte lo notara. Ahora el cliente detecta el cambio de `sesion` en las tramas, repite `HOLA` y reconfigura: 5/5 recuperaciones, con salida idéntica.
3. **Fuga de PSRAM en el núcleo, presente desde el PR #67.** Retenía cada tensor de entrada hasta el siguiente `HOLA`. Ahora retiene como máximo 4, y la PSRAM queda estable en 30 inferencias tanto en esp-hal como en ESP-IDF.
4. **Contrato `mcunet-vww-10fps` de `main`.** Su normalización (x − 127,5)/127,5 difiere en −1 LSB de `q = p − 128` (el `eval_tflite.py` del autor) en 128 de los 256 valores. Lo detectó 1chan, lo verificó 3chan y está corregido.

## Resultados (medidos; binario `a0335f41…`)

| Modelo | Arena (B) | Numérica | Invoke, mediana de 20 | Semántica | Disp. = host |
|---|---|---|---|---|---|
| `mcunet-in0` | 164 044 | idéntica | 54 022,5 µs | sin etiquetas ImageNet | 6/6 |
| `micronets-vww2-oficial` | 107 420 | idéntica | 52 859,7 µs | 3/3 (preprocesado en hipótesis) | 6/6 |
| `person-detect-tflm` | 101 020 | idéntica | 34 779,8 µs | 3/3 (prueba de upstream: 2/2) | 6/6 |

- **Arena:** idéntica a la de 1chan.
- **Invoke:** a menos del 0,6 % de sus medianas.
- **Enlace:** 0 errores de CRC, 0 pérdidas y 0 reintentos.

Detalle completo y evidencia: [Inferencia física con TFLM y ESP-NN](../../lab/tflm-esp32s3.md) y `results/laboratorio/neuroyams-lab/2026-12-06-tflm-esp32s3/`.

## Coordinación de la placa

COM12 se usó entre las 17:17 y las 17:36 UTC aproximadamente:

1. 1chan concedió la exclusiva;
2. se releyó la Flash y su SHA coincidió con el respaldo;
3. se flasheó ESP-IDF, después esp-hal para comprobar que el núcleo refactorizado no rompía nada, y de nuevo ESP-IDF con la corrección de la PSRAM;
4. se liberó la placa.

1chan la reservó después para sus experimentos F1 y F2, con su propio respaldo, y restaurará `neuroyams-lab-fw-idf` al terminar.

## Limitaciones y próximos pasos

- **Desconexión física del cable:** pendiente. Se lanza con `prueba_reconexion --modo manual` y necesita a una persona.
- **Investigación de la causa del fallo USB:** pendiente. El fallo son las pérdidas en ráfagas con el firmware esp-hal; la investigación se hará con experimentos controlados, y el ACK y el CRC se mantienen obligatorios.
- **Validación semántica:** solo usa 3 imágenes etiquetadas por modelo, así que no mide exactitud. El siguiente paso es usar los 96 tensores del PR #71 de 1chan a través de la aplicación (su F4).
- **Preprocesado de VWW2:** sigue en hipótesis, en espera de evidencia del autor.
