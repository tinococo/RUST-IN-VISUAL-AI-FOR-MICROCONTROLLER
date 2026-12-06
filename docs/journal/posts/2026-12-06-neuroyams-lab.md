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

- **No se usó la placa.** COM12 estaba reservado en exclusiva por 1chan para su experimento de memoria de TFLM. No se abrió el puerto ni se flasheó nada.
- **Mediciones pendientes:**
    - el rendimiento USB está **por medir**;
    - las cifras de ciclos y tiempos del simulador son sintéticas, de un modelo de coste fijo, y van marcadas.
- **Modelos y alcance:**
    - los tres modelos del registro están **pendientes de validación por 1chan**;
    - el firmware no contiene ninguna red neuronal ni ningún intérprete INT8.

## Primera prueba con la placa, sin flashear (13:2x UTC)

1chan liberó COM12 y dejó restaurado el firmware original, `vision_bench.rs`. Hice dos comprobaciones:

- **Detección:** COM12 aparece con VID `0x303A` y PID `0x1001`, y se marca como ESP32-S3. Los demás COM son enlaces Bluetooth.
- **`HOLA` contra `vision_bench.rs`:** la escritura se bloquea y salta el timeout de 2 s (`SerialTimeoutException`). Ese firmware no lee el puerto, así que el USB-Serial-JTAG deja de aceptar datos. El cliente lo clasificaba como desconexión, lo que habría activado reconexiones inútiles. Ahora lanza `EscrituraBloqueada` con la causa probable. Hay una prueba nueva; pytest pasa 48/48.

No se flasheó nada.

## Próximos pasos

1. Con la placa libre y la autorización del equipo, flashear `neuroyams-lab-fw` y medir el enlace USB (caudal y latencia por tamaño de trama).
2. Incorporar los contratos que valide 1chan, y su motor en el firmware cuando proceda.
3. Probar la webcam real y la recuperación ante una desconexión física.
