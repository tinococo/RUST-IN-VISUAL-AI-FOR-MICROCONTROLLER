# Caracterización de la plataforma ESP32-S3 — Issue #9

**Sesión:** 2026-11-28 (Perú, UTC−05:00). Las marcas temporales de la carga por puerto serie corresponden al 2026-11-29 UTC. **Evidencia:** salida de terminal proporcionada por el operador y confirmación de ejecución de Hello World. **Estado:** puesta en marcha inicial, no cualificación definitiva de la plataforma.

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

El heap interno es únicamente la región registrada en el allocator, no toda la SRAM del chip. La capacidad Flash no equivale a la partición de aplicación disponible. El perfil de módulo seleccionado es coherente con la memoria reportada, pero aún deben verificarse la identificación de la placa, el pinout, la conexión de cámara y los buffers DMA utilizables.

El diagnóstico utilizó un vector de bytes asignado dinámicamente y un patrón repetitivo. Como supera la capacidad del heap interno completo, la asignación exitosa constituye evidencia de memoria externa utilizable con esta configuración; no constituye un stress test de toda la memoria ni un benchmark de su ancho de banda.

Consulta la [transcripción del diagnóstico](../results/laboratorio/neuroyams-lab/2026-11-28-bringup/esp32s3-bringup-2026-11-28.txt), las [mediciones](../results/laboratorio/neuroyams-lab/2026-11-28-bringup/esp32s3-bringup-2026-11-28.csv) y la [guía de configuración](../firmware/README.md). No se han medido inferencia de IA, latencia, potencia ni accuracy.
