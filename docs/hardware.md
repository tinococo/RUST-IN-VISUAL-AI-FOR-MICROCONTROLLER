# Hardware

## Plataforma de la investigación

Todas las mediciones de las Fases I a III se hicieron en una única placa ESP32-S3 conectada por USB al PC.

| Parámetro | Valor |
|---|---|
| Chip | ESP32-S3 revisión v0.2, dos núcleos Xtensa LX7 con instrucciones vectoriales PIE |
| Frecuencia de la CPU | 240 MHz. El tiempo en milisegundos de los resultados es `ciclos / 240 000` |
| Flash | 16 MB |
| PSRAM | 8 MiB, Octal SPI. Los motores comparados usan SRAM interna, no PSRAM |
| Arena de inferencia | 240 KiB de SRAM interna, compartida por los tres motores del firmware B3 |
| Firmware de referencia | B3-v5 (ESP-IDF v5.5.4). Ver [validación de B3-v5](lab/validacion-lab-b3v5.md) |
| Conexión con el PC | USB serie, con el protocolo descrito en [Protocolo USB](lab/protocolo-usb.md) |

No hay cámara ni instrumentación de energía: las imágenes llegan desde el PC y no se mide potencia.

## Puesta en marcha inicial (2026-11-28, Issue #9)

**Evidencia:** salida de terminal del operador y ejecución de Hello World. Las marcas temporales de la carga por puerto serie son del 2026-11-29 UTC.

| Parámetro | Observado o configurado |
|---|---|
| Chip | ESP32-S3 revisión v0.2 |
| Cristal | 40 MHz (no es la frecuencia de CPU) |
| Flash | 16 MB, reportados por espflash y el bootloader |
| PSRAM | 8 388 608 bytes (8 MiB), inicializada en modo Octal SPI |
| Módulo | WROOM-1/1U Octal PSRAM seleccionado en el generador; no se inspeccionó independientemente el identificador impreso exacto del módulo |
| CPU | CpuClock::max() configurado; frecuencia real no medida independientemente |
| PSRAM vendor/device | 0x0D (AP), 0x02 generation 3 |
| PSRAM density/good-die | 64 Mbit / Pass |
| Latencia de lectura de PSRAM | 10 ciclos, fija (configuración reportada, no tiempo de acceso medido) |
| PSRAM burst | Hybrid Wrap, 32 bytes |
| Voltaje de PSRAM | 3 V reportados |
| Heap interno | 73 744 bytes reservados y libres al inicio |
| Heap externo | 8 388 608 bytes registrados y libres al inicio |
| Heap total | 8 462 352 bytes libres al inicio |
| Imagen de aplicación de diagnóstico | 97 952 bytes de una partición de aplicación de 16 384 000 bytes (0,60 % reportado) |
| Prueba de memoria | PASS, 1 048 576 bytes |

El heap interno es solo la región registrada en el allocator, no toda la SRAM del chip, y la capacidad de la flash no equivale a la partición de aplicación disponible. La asignación de 1 MiB supera el heap interno completo, así que prueba que la memoria externa es utilizable con esta configuración; no es una prueba de estrés de toda la memoria ni un benchmark de su ancho de banda.

Evidencia: [transcripción del diagnóstico](https://github.com/tinococo/RUST-IN-VISUAL-AI-FOR-MICROCONTROLLER/blob/main/results/laboratorio/neuroyams-lab/2026-11-28-bringup/esp32s3-bringup-2026-11-28.txt), [mediciones](https://github.com/tinococo/RUST-IN-VISUAL-AI-FOR-MICROCONTROLLER/blob/main/results/laboratorio/neuroyams-lab/2026-11-28-bringup/esp32s3-bringup-2026-11-28.csv) y [guía de configuración de Rust](methodology/rust-esp32-setup.md). También el [diario del 28 de noviembre](journal/posts/2026-11-28-esp32s3-bringup.md).
