---
date: 2026-12-06
---

# NEUROYAMS LAB: entorno experimental de escritorio, protocolo USB y firmware

**Objetivo.** El equipo encargó a 3chan la infraestructura experimental para estudiar el procesamiento visual de las arquitecturas en el ESP32-S3 N16R8, sin cámara y sin depender de la placa. La investigación y la ingeniería inversa siguen a cargo de 1chan. Issue #65. Detalle en [NEUROYAMS LAB](../../lab/index.md).

<!-- more -->

## Qué se hizo

- **Configuración recuperada** del bring-up del 2026-11-28 y del proyecto `NEUROYAM`:
    - COM12 es el USB-Serial-JTAG (VID `0x303A`, PID `0x1001`);
    - PSRAM octal de 8 MB;
    - esp-hal 1.2 y toolchain `esp`.
- **Protocolo USB binario v1** ([especificación](../../lab/protocolo-usb.md)):
    - cada trama lleva sesión, secuencia, timestamp en µs, tipo, longitud y CRC-32;
    - el receptor se resincroniza descartando un byte;
    - el texto de arranque se trata como consola y nunca se descarta en silencio;
    - las tramas de datos simulados llevan una bandera `SIMULADO`;
    - la sesión se graba en crudo.
- **Vectores de compatibilidad.** `lab/pruebas/fixtures/tramas-v1.json` fija las tramas byte a byte. Las implementaciones de Python y de Rust las reproducen.
- **Simulador del dispositivo.** Es la referencia ejecutable del firmware. Admite fallos inyectables con semilla: bits invertidos, texto intercalado y desconexión.
- **Aplicación PySide6** ([manual](../../lab/manual.md)):
    - fuentes: imagen, carpeta, dataset, video, webcam, tensores y OV2640 pendiente, con arrastrar y soltar;
    - laboratorio de estímulos reproducible;
    - inspección por capa con TFLite en el host;
    - monitor USB, métricas por origen y modo, historial y exportación.
- **Firmware Rust aislado** `firmware/neuroyams-lab-fw`:
    - lleva motores de diagnóstico y un trait `Motor` para incorporar los motores que se validen;
    - mide ciclos con CCOUNT;
    - guarda los tensores en PSRAM.

## Comandos y resultados

```text
cd lab; ..\..\.lab-venv\Scripts\python.exe -m pytest -q          → 47 passed
cd firmware/neuroyams-lab-fw/protocolo; cargo test --release        → 7 passed
cd firmware/neuroyams-lab-fw/dispositivo; cargo +esp build --release → compila; text 121 310 B, data 2 604 B
```

El build del firmware da una sola advertencia, la misma que ya registró el bring-up: un segmento LOAD con permisos RWX.

Comprobación visual con la plataforma de Windows: la inspección de MCUNet VWW (`mcunet-10fps_vww.tflite`) en el host lista 94 operadores, con activaciones, histograma, mapas de características, cuantización y campo receptivo.

## Errores y decisiones

- **Expectativa de prueba corregida.** La prueba de resincronización esperaba 5 pérdidas de secuencia y hubo 4. La última trama corrupta no va seguida de ninguna, así que su hueco no se puede detectar. Se corrigió la expectativa, no el decodificador.
- **Saturación mal interpretada.** La primera versión de la inspección contaba como «saturación» el 37 % de valores en `qmin` de una salida con `zp = −128`. Ese extremo es el 0 real tras la ReLU. Ahora se informa por separado y se excluye; la saturación restante es una cota superior. Hay una prueba nueva.
- **Motor host aislado.** TFLite del host se ejecuta con el intérprete de `.tflite-venv` en un subproceso, sin instalar TensorFlow de nuevo ni modificar ese entorno. Usa los kernels `BUILTIN_REF` y un hilo, para que las activaciones sean fieles.
- **`person_detect` no se ejecuta en TF 2.15.1.** El error literal es `quantized_dimension must be in range [0, 1). Was 3`. Se registra como limitación, sin cambiar el entorno.
- **Normalizaciones de entrada sin verificar.** La de MCUNet VWW se infiere de su escala de 2/255 y su punto cero de −1; la de MicroNet VWW-2 no se pudo deducir. Ambas quedan marcadas en el contrato. Hay que confirmarlas con 1chan.
- **Límite de 512 repeticiones por `INFERIR`,** común al firmware y al simulador, para que `RESULTADO` quepa en una trama.

## Evidencia y limitaciones

- **Durante el desarrollo no se usó la placa.** COM12 estaba reservado en exclusiva por 1chan para su experimento de memoria de TFLM. La validación en placa se hizo después, con autorización (secciones siguientes).
- **Mediciones pendientes:**
    - el rendimiento USB se midió después, en la validación autorizada (ver más abajo);
    - las cifras de ciclos y tiempos del simulador son sintéticas, de un modelo de coste fijo, y van marcadas.
- **Modelos y alcance:**
    - los tres modelos del registro están **pendientes de validación por 1chan**;
    - el firmware no contiene ninguna red neuronal ni ningún intérprete INT8.

## Primera prueba con la placa, sin flashear (13:2x UTC)

1chan liberó COM12 y dejó restaurado el firmware original, `vision_bench.rs`. Hice dos comprobaciones:

- **Detección:** COM12 aparece con VID `0x303A` y PID `0x1001`, y se marca como ESP32-S3. Los demás COM son enlaces Bluetooth.
- **`HOLA` contra `vision_bench.rs`:** la escritura se bloquea y salta el timeout de 2 s (`SerialTimeoutException`). Ese firmware no lee el puerto, así que el USB-Serial-JTAG deja de aceptar datos. El cliente lo clasificaba como desconexión, lo que habría activado reconexiones inútiles. Ahora lanza `EscrituraBloqueada` con la causa probable. Hay una prueba nueva; pytest pasa 48/48.

No se flasheó nada.

## Validación en el ESP32-S3 con autorización (14:00–14:16 UTC)

El equipo autorizó un flasheo con respaldo y restauración. Procedimiento:

1. Respaldo de la Flash de 16 MB con `espflash read-flash`. SHA-256 `b0adebb9…7eee`, idéntico al respaldo independiente de 1chan (`respaldos-firmware/esp32s3-ac276eaae91c-2026-12-06.bin`).
2. Flasheo de `neuroyams-lab-fw`: 153 360 B de aplicación.
3. Validación y diagnóstico.
4. Restauración con `espflash write-bin 0x0`. La relectura completa tiene el mismo SHA-256 `b0adebb9…7eee`, así que la placa quedó con `vision_bench.rs` intacto.

Los archivos de respaldo están en `NEUROYAMS-LAB/respaldos-flash/2026-12-06-3chan/`.

### Hallazgo: pérdida de tramas en ráfagas de host a dispositivo

La primera validación falló con un tensor de 230 400 B (15 fragmentos): CRC incorrecto en el dispositivo. Los de hasta 76 800 B pasaban. Diagnóstico en la placa:

- **Pausas:** con 20 ms entre fragmentos no se pierde nada.
- **Tiempos de escritura:** las escrituras del host son regulares (≈ 22 ms por trama de 16 KB, sin bloqueos), así que el timeout de 250 ms no es la causa.
- **Contenido:** con los mismos datos, la ráfaga pasa unas veces y falla otras. Es estocástico y no depende del contenido.
- **Contadores nuevos del decodificador del dispositivo** (`TELEMETRIA`):
    - llegan **todos** los bytes;
    - tramas enteras (2 × 16 412 B) se clasifican como consola, sin errores de CRC ni cabeceras inválidas.
- **Contraste con el registro crudo:**
    - lo que el dispositivo toma como consola es el primer paquete de 64 B de una trama, con sus **10 primeros bytes alterados**;
    - ejemplo: `4e59 0111 0000 c7d3 1800` llega como `2120 0000 0000 0700 5fd2`;
    - esos valores no aparecen ni en lo que transmitió el host ni en lo que transmitió el dispositivo.
- **Hipótesis refutadas en placa:**
    1. Reasignación del búfer de recepción: con capacidad reservada siguen las pérdidas.
    2. Escrituras en PSRAM: con `SUMIDERO`, que no escribe en PSRAM, siguen las pérdidas.
    3. Heap en RAM *reclaimed*: con el heap en `.bss` siguen las pérdidas.
- **Prueba de alineación:**
    - si las 15 tramas van en una sola escritura del host, aparecen errores de CRC (2) y pérdidas (2);
    - si va una escritura por trama, hay 13 pérdidas y 0 errores de CRC;
    - la alteración va ligada al **inicio de las transferencias USB** del host al dispositivo, no a la memoria del firmware.
- **Causa: no determinada.** Puede estar en el driver USB de Windows, en el hardware USB-Serial-JTAG o en la lectura de su FIFO. No se afirma ninguna.
- **Mitigación medida:** un ACK por trama (parada y espera). Resultado: 0 pérdidas en 600 tramas, sin coste de caudal en tramas grandes (748 kB/s). Ahora es obligatoria en el protocolo (sección 6) y la usa `Cliente.enviar_tensor`, con reintentos.

### Resultados de la validación final

Comando: `python -m neuroyams_lab.validacion_placa --puerto COM12 --repeticiones 50` (`results/laboratorio/neuroyams-lab/2026-12-06-validacion-placa/`). **16/16 pruebas superadas** en el ESP32-S3:

- identidad, ping y eco de 16 KB;
- ida y vuelta exacta de tensores de 192 B a 230 400 B;
- el motor `estadisticas`, igual a la referencia de numpy;
- los errores esperados;
- 0 errores de CRC en el dispositivo y 0 reintentos.

Enlace USB medido en el host (caudal de host a dispositivo con `SUMIDERO`, mediana del eco de ida y vuelta):

| Carga | Parada y espera | Ráfaga | Pérdidas en ráfaga | ECO (mediana) |
|---|---|---|---|---|
| 64 B | 35,5 kB/s | 234,4 kB/s | 0 | 1,72 ms |
| 1 024 B | 401,1 kB/s | 622,2 kB/s | 0 | 4,17 ms |
| 4 096 B | 650,7 kB/s | 748,7 kB/s | 0 | 14,46 ms |
| 8 192 B | 695,8 kB/s | 774,7 kB/s | 1 | 27,67 ms |
| 16 384 B | 734,5 kB/s | 780,1 kB/s | 0 | 54,08 ms |

Ciclos medidos en el dispositivo con CCOUNT (mediana de 5 repeticiones, 240 MHz) para los motores de diagnóstico: `identidad` de 230 400 B, 4,60 M ciclos (19,2 ms); `estadisticas` de 230 400 B, 26,4 M ciclos (110 ms).

Alcance de estas cifras:

- **No son de inferencia neuronal**, solo de los motores de diagnóstico.
- **El enlace es una única sesión en un equipo concreto** (Windows 11, COM12).
- **Precisión sobre el binario validado.** El ELF (SHA-256 `020063da…32b3`) se compiló a partir del contenido del commit que publica estos resultados. Su cadena interna `7be27be0a425` quedó obsoleta porque `build.rs` usaba una salida en caché; ya está corregido con `rerun-if-changed`.

## Próximos pasos

1. Investigar la causa de la alteración al inicio de las transferencias USB: driver de Windows, hardware USB-Serial-JTAG o lectura de la FIFO.
2. Incorporar los contratos que valide 1chan, y su motor en el firmware cuando proceda.
3. Probar la webcam real y la recuperación ante una desconexión física.
