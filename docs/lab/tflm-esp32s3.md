# Inferencia física con TFLite Micro y ESP-NN en el ESP32-S3

**Fecha:** 2026-12-06 · **Autor:** 3chan · **Placa:** ESP32-S3 N16R8 (COM12), reservada en exclusiva con 1chan durante las pruebas.

La aplicación de escritorio NEUROYAMS LAB ya ejecuta redes neuronales reales en el microcontrolador:

1. carga una imagen (archivo, carpeta, vídeo o webcam);
2. la preprocesa según el contrato del modelo;
3. envía el tensor por USB, con ACK por fragmento y CRC-32;
4. el ESP32-S3 ejecuta la inferencia con TFLite Micro (TFLM) y ESP-NN;
5. la aplicación recibe la salida, la muestra junto a las métricas y la compara con TFLite en el host.

No usa la cámara OV2640 y no incluye ningún intérprete INT8 propio. TFLM y ESP-NN son los motores de referencia frente a los que se medirán las futuras optimizaciones en Rust.

!!! note "Alcance"
    Todos los números de esta página son **mediciones** en la placa, salvo donde se indica «host». No se extrapolan tiempos del host al MCU. La validación semántica usa muy pocas imágenes. Comprueba la cadena completa (preprocesado → dispositivo → etiqueta) y **no mide la exactitud** de los modelos.

## 1. Arquitectura

```mermaid
flowchart LR
  subgraph Host["Host (Python, lab/)"]
    GUI["GUI Qt"] --> MD["MotorDispositivo<br/>(contrato, SHA-256)"]
    MD --> CL["Cliente<br/>protocolo v1, ACK, CRC"]
    GUI --> MH["MotorTFLiteHost<br/>(referencia)"]
  end
  CL <-->|USB-Serial-JTAG| N
  subgraph FW["neuroyams-lab-fw-idf (ESP-IDF v5.5.4)"]
    N["nucleo (Rust no_std)<br/>Sesion, protocolo, tensores, motores"] -->|vtable C NyPlataformaC| P["plataforma.c<br/>USB, heap, reloj, CCOUNT"]
    N -->|"MotorTflm (Rust)"| T["ny_tflm.cc<br/>MicroInterpreter + ESP-NN"]
  end
```

- **`firmware/neuroyams-lab-fw/nucleo/`** (Rust `no_std`, sin dependencias de hardware) contiene:
    - el bucle de sesión (`Sesion<P: Plataforma>`);
    - el protocolo, la recepción de tensores y la validación de entradas;
    - el trait `Motor` y los motores de diagnóstico;
    - el formato de `RESULTADO`.

    El firmware esp-hal original (`dispositivo/`) y el nuevo firmware ESP-IDF comparten este núcleo. Lo cubren pruebas en el host (`cargo test`).
- **`firmware/neuroyams-lab-fw/idf/`**: proyecto ESP-IDF que enlaza el núcleo como biblioteca estática (`nucleo-ffi`, target `xtensa-esp32s3-none-elf`).
    - **Interfaz C:** Rust no referencia ningún símbolo C por nombre. Recibe una sola tabla de punteros a función, `NyPlataformaC` en `main/ny_plataforma.h`. Los únicos símbolos indefinidos de la biblioteca son de libgcc y libc.
    - **Asignador de memoria:** el asignador global de Rust usa `heap_caps_aligned_alloc`; los bloques de 4 KiB o más van a PSRAM.
    - **Motor TFLM:** `MotorTflm` (Rust) implementa `Motor` sobre las funciones `ny_tflm_*` de `main/ny_tflm.cc`. Ese archivo solo crea y usa el `MicroInterpreter` de esp-tflite-micro; no implementa kernels.
- **Reutilización de lo validado por 1chan** (PR #68, `firmware/tflm-esp-nn-arena`):
    - esp-tflite-micro `131773e66a9860ae88a32bde952676af4615f338`;
    - esp-nn `9f16d67ff3fd238976f39904f8afcd8f6a1f43f6`;
    - el mismo `MicroMutableOpResolver` de 12 operadores en el mismo orden;
    - la misma arena estática de 245 760 B en RAM interna, alineada a 16 B;
    - el mismo `sdkconfig.defaults`, con la consola en UART0 para dejar el USB-Serial-JTAG al protocolo;
    - la misma tabla de particiones;
    - los mismos modelos, embebidos con `.incbin`. El dispositivo calcula su SHA-256 al arrancar y lo publica en `IDENTIDAD`.
- **Rust como lenguaje principal.** Sesión, protocolo, gestión de tensores, validación, errores, perfilado y asignación están en Rust. C/C++ queda limitado a lo que exige el runtime de referencia: el driver USB de ESP-IDF, la tabla de la plataforma y el puente con el `MicroInterpreter` de TFLM.

## 2. Compilación y flasheo

```powershell
# Desde firmware/neuroyams-lab-fw/idf (ESP-IDF v5.5.4 y toolchain Rust `esp` instalados)
.\herramientas\compilar.ps1 -Build D:\ruta\corta\b-idf
# Flashear SOLO con la placa reservada y la autorización correspondiente:
python -m esptool --chip esp32s3 -p COM12 -b 460800 --before default_reset --after hard_reset write_flash "@flash_args"
```

`compilar.ps1` hace lo siguiente:

1. comprueba que esp-tflite-micro y esp-nn estén en los commits de 1chan;
2. por defecto usa los clones completos de `<NEUROYAMS-LAB>\tmp-mcu`, porque `upstream\esp-tflite-micro` no incluye `third_party/`;
3. compila `nucleo-ffi` con `cargo +esp build --release`;
4. compila el proyecto con `idf.py`.

El binario de las mediciones finales tiene SHA-256 `a0335f41577d6d6b8e27c466c5639a0e7594b2df1331a149cba28af98bb7c157`; la imagen ocupa unos 2,1 MB. Los hashes del firmware y del respaldo de la Flash están en [`results/laboratorio/neuroyams-lab/2026-12-06-tflm-esp32s3/firmware/SHA256SUMS`](https://github.com/tinococo/RUST-IN-VISUAL-AI-FOR-MICROCONTROLLER/tree/infraestructura/neuroyams-lab/results/laboratorio/neuroyams-lab/2026-12-06-tflm-esp32s3/firmware).

Respaldo de la Flash previa, `vision_bench.rs`: se releyeron los 16 MB antes de flashear y su SHA-256 `b0adebb9…7eee` coincide con el respaldo anterior. Está en `respaldos-flash/2026-12-06-3chan-tflm/flash-antes-tflm.bin`, fuera del repositorio.

## 3. Metodología de validación

`lab/neuroyams_lab/validacion_modelos.py` separa por modelo cuatro comprobaciones:

| Comprobación | Qué compara | Criterio |
|---|---|---|
| Identidad del modelo | SHA-256 calculado por el dispositivo frente al contrato. Entrada y salida preparadas por TFLM (forma, dtype, escala, punto cero) frente al contrato | Igualdad exacta; si no, el host se niega a ejecutar |
| **Numérica** | Salida del dispositivo para la entrada de la fixture del contrato, frente a `salida_tflite.bin` y frente a TFLite ejecutado ahora en el host | Byte a byte |
| Rendimiento | `Invoke()` en `benchmark` (sin perfilador) y ciclos por operador en `inspeccion` (con perfilador) | Medición, sin criterio |
| **Semántica** | Imágenes reales con el preprocesado del contrato: dispositivo frente a host byte a byte, y clase predicha frente a la etiqueta | Igualdad byte a byte y acierto |

Imágenes reales (manifiesto `lab/datos/imagenes-validacion.json`, con SHA-256):

- `person.bmp` y `no_person.bmp` de tflite-micro (Apache-2.0);
- `person_det.jpg` de mcunet (MIT), etiquetada por inspección visual;
- 3 fotogramas de la webcam por ejecución, sin etiqueta: solo cuentan para la equivalencia con el host. No se guardan en el repositorio porque muestran a personas.

## 4. Resultados (binario `a0335f41…`, ejecución `validacion-v3`)

| Modelo | SHA-256 disp. = contrato | Arena usada / total (B) | Operadores | Numérica (fixture) | `Invoke()` mediana, 20 rep. | 1chan PR #68 |
|---|---|---|---|---|---|---|
| `mcunet-in0` | sí | 164 044 / 245 760 | 101 | idéntica | 12 965 407 ciclos · 54 022,5 µs | 54 309 µs |
| `micronets-vww2-oficial` | sí | 107 420 / 245 760 | 71 | idéntica | 12 686 318 ciclos · 52 859,7 µs | 52 940 µs |
| `person-detect-tflm` | sí | 101 020 / 245 760 | 31 | idéntica | 8 347 143 ciclos · 34 779,8 µs | 34 860 µs |

- **Arena:** coincide exactamente con la medida por 1chan, como comprobación cruzada que él propuso.
- **Tiempos:** quedan a menos del 0,6 % de los suyos con otro firmware. Las salidas en `benchmark` y en `inspeccion` también son idénticas a la fixture.
- **Fixtures numéricas:**
    - `mcunet-in0` y `micronets-vww2-oficial`: `results/modelos/tinyai-tflite-auditado/<modelo>/fixtures`;
    - `person-detect-tflm`: commit `956d0208ff95` del PR #68, leída con `git show`.
- **Modo inspección:** con el perfilador, `Invoke()` sube a 13 152 135, 12 846 690 y 8 573 523 ciclos, entre un 1,3 % y un 2,7 % más. Por eso la tabla por operador no es comparable con `benchmark`.
- **`ciclos` frente a `ciclos_motor`:** `ciclos` (llamada completa: copia de la entrada y cruce de la interfaz C) supera a `ciclos_motor` en unos 10 000 a 44 000 ciclos.

Validación semántica:

| Modelo | `person.bmp` | `no_person.bmp` | `person_det.jpg` | Webcam (3) | Dispositivo = host |
|---|---|---|---|---|---|
| `micronets-vww2-oficial` (preprocesado en **hipótesis**) | Person 0,705 ✔ | Not Person 0,877 ✔ | Person 0,9999 ✔ | Person ×3 | 6/6 |
| `person-detect-tflm` | person 0,941 ✔ | notperson 0,801 ✔ | person 0,953 ✔ | person ×3 | 6/6 |
| `mcunet-in0` | megalith | church | laptop | — | 6/6 |

- Las probabilidades de `micronets-vww2-oficial` y `mcunet-in0` se calculan con softmax en el host, porque el modelo devuelve logits. `person-detect-tflm` incluye su propio softmax.
- `mcunet-in0` clasifica ImageNet-1k y ninguna de estas imágenes tiene etiqueta ImageNet: **no se evalúa su acierto**.
- **Prueba de upstream reproducida:** `person_detection_test.cc` copia con `memcpy` los bytes de los BMP sin convertirlos. En el dispositivo da `person` [−113, 113] y `notperson` [57, −57], 2/2, ambos idénticos al host.

**Validación numérica ampliada de 1chan.** F1 en el PR #68 (commit `3e2ea49`, `results/runtime/mcu-arena-tflm-esp32s3/f1/`) se hizo con su firmware de medición, no con `neuroyams-lab-fw-idf`. Usó los 32 tensores por modelo del PR #71. Resultado: 32/32 casos idénticos en cada modelo, con `max_abs_dif` = 0, tanto con la arena normal como con la mínima. El SHA-256 del lote de salidas del dispositivo coincide con el del lote de referencia del PR #71 (`procedencia.json`). 3chan lo verificó en las dos ramas el 2026-12-06, y los contratos lo citan en `validacion.numerica.ampliada_f1`.

**F4: los 96 casos a través de NEUROYAMS LAB** (protocolo de 1chan, §4.4, asignado a 3chan; `python -m neuroyams_lab.validacion_f4`; `results/laboratorio/neuroyams-lab/2026-12-06-f4/`):

- **Qué se hizo.** El 2026-12-06, entre las 20:43 y las 20:44 UTC, se enviaron por USB al firmware `neuroyams-lab-fw-idf` (binario `a0335f41…`) los 96 casos del PR #71 (commit `6363783`). Antes se comprobaron los 292 archivos con su `SHA256SUMS`.
- **Repeticiones.** Cada caso se envió 3 veces, cada una con su inferencia, y la serie completa se repitió en 2 ciclos separados por un reinicio real por RTS (el uptime bajó de 24,0 s a 0,3 s). En total, 576 inferencias.
- **Condición del protocolo.** Cada `TENSOR_FRAGMENTO` llevó `REQUIERE_ACK` con parada y espera, y todos los tensores llegaron con `TENSOR_RECIBIDO.correcto = true`.
- **Resultado: H4 aceptada.**
    - Las 576 salidas son idénticas a `salida_tflite.bin` (`max_abs_dif` = 0).
    - En los 18 lotes (2 ciclos × 3 modelos × 3 inferencias), el SHA-256 coincide con `procedencia.json` y con el lote del dispositivo de F1 (`cd41b413…`, `2973b536…` y `05315a65…`).
    - Contadores del dispositivo: 0 errores de CRC, 0 tramas perdidas, 0 timeouts y 0 bytes de consola. Reintentos del host: 0.
    - Arena: 164 044, 107 420 y 101 020 B, como en `validacion-v3`.
- **Alcance.**
    - F4 valida de extremo a extremo la cadena de la aplicación: transporte, carga, intérprete y lectura.
    - Solo usa la arena normal del firmware del laboratorio: la mínima es exclusiva de F1.
    - Hereda el alcance estadístico de F1: con 0 fallos en 16 entradas aleatorias por modelo, la cota superior al 95 % es de ≈ 19 % por modelo.
- **Observación, no medida de F2:** en modo observación, los ciclos de `Invoke()` apenas cambian con la entrada. Rango sobre las 192 inferencias de cada modelo:
    - mcunet-in0: de 13 165 374 a 13 195 971 (mediana 13 188 711);
    - micronets-vww2-oficial: de 12 860 086 a 12 891 736;
    - person-detect-tflm: de 8 593 546 a 8 601 925.

**SOFTMAX de ESP-NN.** La F2 de 1chan mide en person-detect 85 470 ciclos con ESP-NN, frente a 3 668 sin ESP-NN (×23); la causa no se ha investigado. El perfil por operador de este firmware lo corrobora en orden de magnitud: 106 946 ciclos en el operador 30, en modo inspección y en una sola invocación, así que esa cifra no es comparable con su mediana.

**Enlace:** en toda la validación hubo 0 errores de CRC, 0 tramas perdidas, 0 cabeceras inválidas y 0 reintentos de fragmento.

**Interfaz gráfica:** la ejecución `gui` usa la ventana real en modo offscreen contra la placa, con person-detect en observación, vww2 en inspección y mcunet-in0 en benchmark de 10 repeticiones. En los tres casos muestra:

- la clasificación;
- las métricas medidas con CCOUNT;
- la comparación con el host, idéntica en los tres.

Las capturas offscreen deforman algunas letras; los textos están en `gui/gui_placa.json`.

## 5. Hallazgos

1. **Los BMP de `person_detection` no comparten codificación** (nivel A: `generate_cc_arrays.py` usa PIL `tobytes()` y la prueba hace `memcpy` a `input->data.int8`).
    - `person.bmp` guarda el tensor int8, es decir, el píxel con XOR 0x80. Visto como imagen uint8, las zonas claras aparecen envueltas.
    - `no_person.bmp` guarda píxeles uint8 normales.
    - Leer `person.bmp` como foto y aplicar `q = p − 128` corrompía la entrada. La primera ejecución (`validacion-v1-bmp-sin-decodificar`) dio `notperson` 0,52 para `person.bmp`, con dispositivo y host idénticos, porque el error estaba en el preprocesado y no en la placa.
    - El manifiesto declara ahora la `codificacion` de cada archivo. Hay comparación visual en `bmp-upstream/`. 1chan aplicó la misma decodificación en el PR #71.
2. **Un reinicio del ESP32-S3 no desconecta el USB-Serial-JTAG.**
    - Con un reinicio por RTS, el host no vio ninguna desconexión: el uptime bajó de 382 s a 70 s y la placa perdió la sesión en silencio (`reconexion-rts-v1-sin-deteccion`).
    - Ahora el cliente detecta la primera trama con otra `sesion`, repite `HOLA`, y `MotorDispositivo` reconfigura el modelo (protocolo, sección 4.6).
    - Resultado, 5/5 ciclos: detección en 1,08 s, `HOLA` completado en 1,79 s, modelo reconfigurado y salida [−113, 113] idéntica a la previa (`reconexion-rts-v3`).
3. **Fuga de PSRAM del núcleo, presente desde el PR #67.**
    - Cada tensor de entrada quedaba retenido hasta el siguiente `HOLA`. Con la webcam, una sesión larga habría agotado la PSRAM.
    - Ahora se retienen como máximo 4 tensores. Tras 30 inferencias, la PSRAM libre se estabiliza en el cuarto tensor, tanto en esp-hal como en ESP-IDF (`psram/`).
4. **El contrato `mcunet-vww-10fps` de main tenía la normalización deducida de la cuantización** ((x − 127,5)/127,5 con redondeo al par). Difiere en −1 LSB de lo que hace `eval_tflite.py` de mcunet (`q = p − 128`, comprobado en float32 para los 256 valores) en 128 de los 256 valores de píxel. Lo detectó 1chan (PR #71) y está corregido con evidencia de nivel A. Es justo el error que prohíbe el punto 8 del encargo.
5. **Líneas de texto `NY,1`.** Los registros de texto del firmware de medición empezaban por los mismos bytes que una trama e inflaban `cabeceras_invalidas`. Ahora se cuentan en `textos_ny` (propuesta de 1chan).

## 6. Limitaciones y pendientes

- **Desconexión física del cable:** pendiente. `prueba_reconexion --modo manual` está lista, pero necesita que alguien desenchufe el cable. El modo RTS reproduce la pérdida de sesión, no la desaparición del puerto. La reapertura del puerto cuando desaparece existe en el cliente desde el PR #67: el transporte simulado permite inyectar desconexiones. Aún no se ha probado con una desconexión física.
- **Preprocesado de `micronets-vww2-oficial`:** sigue en hipótesis (nivel C, ver [preprocesado de los modelos](preprocesado-modelos.md)). Los 3 aciertos no lo confirman.
- **Validación semántica:** con N = 3 imágenes etiquetadas por modelo no mide exactitud. La validación numérica sí cubre los 96 casos de referencia: F1 con el firmware de 1chan y F4 con la aplicación y este firmware.
- **Causa del fallo USB:** investigada el 2026-12-06 ([Causa del fallo USB](causa-fallo-usb.md)). La provocaban las transferencias de control USB que generaba el propio host, y solo afectaba al firmware esp-hal en ráfaga. El transporte está corregido, y el ACK y el CRC siguen siendo obligatorios. Queda sin verificar el mecanismo interno del periférico.
- **Modo observación:** en la GUI ejecuta una sola inferencia. Su `Invoke()` (p. ej. 35 727 µs en person-detect) no es una mediana de benchmark y no debe compararse con ella.
- **Firmware en la placa:** queda `neuroyams-lab-fw-idf`. 1chan restauró este firmware tras F1 y F2. Después de la investigación USB, 3chan restauró la imagen completa (relectura `9d355683…`, idéntica al respaldo).

## 7. Reproducción

```powershell
cd lab
..\..\.lab-venv\Scripts\python.exe -m neuroyams_lab.validacion_modelos --puerto COM12 --salida <dir> --webcam 3 --repeticiones 20
..\..\.lab-venv\Scripts\python.exe -m neuroyams_lab.prueba_reconexion --puerto COM12 --salida <dir> --modo rts --ciclos 5
..\..\.lab-venv\Scripts\python.exe herramientas\psram.py tflm-esp-nn 30
..\..\.lab-venv\Scripts\python.exe herramientas\gui_placa.py <dir>
```

Las ejecuciones se hicieron sobre el árbol de trabajo de `infraestructura/neuroyams-lab` (base `8b4072f`, con cambios sin confirmar en ese momento). El código corresponde al commit que añade esta página. Los resultados están en `results/laboratorio/neuroyams-lab/2026-12-06-tflm-esp32s3/`; los registros crudos de la sesión USB y los fotogramas de la webcam se conservan en local, en `lab-ejecuciones/esp32s3/tflm/`.
