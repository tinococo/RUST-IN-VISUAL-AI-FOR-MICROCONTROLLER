# NEUROYAMS LAB

Entorno experimental de escritorio para estudiar el procesamiento visual de las arquitecturas neuronales en nuestro ESP32-S3 N16R8. Responde al Issue #65.

!!! warning "Qué es y qué no es"
    Es **infraestructura experimental**, no un resultado. No selecciona arquitecturas, no incluye un intérprete INT8 y no modifica ningún runtime original. Las arquitecturas entran en el registro cuando 1chan las valida. Con autorización del equipo, el 2026-12-06 se flasheó el firmware, se validó el protocolo en la placa (16/16 pruebas) y se midió el enlace USB; después se restauró el firmware original, verificado por SHA-256. Los resultados están en `results/laboratorio/neuroyams-lab/2026-12-06-validacion-placa/`. **No hay todavía ningún motor neuronal en el firmware.**

## Componentes

| Componente | Ubicación | Documento |
|---|---|---|
| Aplicación de escritorio | `lab/neuroyams_lab/` | [Manual de utilización](manual.md) |
| Protocolo USB v1 | `lab/neuroyams_lab/protocolo.py` y `firmware/neuroyams-lab-fw/protocolo/` | [Protocolo USB](protocolo-usb.md) |
| Simulador del dispositivo | `lab/neuroyams_lab/simulador.py` | [Protocolo USB](protocolo-usb.md), sección 5 |
| Firmware experimental | `firmware/neuroyams-lab-fw/dispositivo/` | `firmware/neuroyams-lab-fw/README.md` |
| Contratos de módulos | — | [Arquitectura](arquitectura.md) |

## Dependencias y su justificación

| Dependencia | Versión | Por qué |
|---|---|---|
| Python | 3.11.9 | Es la versión de los entornos del proyecto (`ENVIRONMENT.md`). Vive en un venv propio, `NEUROYAMS-LAB\.lab-venv`, aislado de los entornos de Astra |
| PySide6 | 6.8.3 | Qt oficial con licencia LGPL. Aplicación nativa de escritorio sin HTML: vistas de imagen, docks, hilos de trabajo y arrastrar y soltar |
| opencv-python-headless | 4.10.0.84 | Video, webcam (`VideoCapture`), redimensión y transformaciones. La variante *headless* no trae su propio Qt, así que no entra en conflicto con PySide6 |
| pyserial | 3.5 | Puertos COM, detección por VID/PID y control de DTR/RTS antes de `open()`, para no reiniciar la placa |
| numpy | 1.26.4 | Tensores. Es la misma versión que los demás entornos del proyecto |
| pyqtgraph | 0.13.7 | Gráficas e histogramas rápidos dentro de Qt, sin navegador |
| pytest | 8.4.2 | Pruebas automatizadas |
| TensorFlow Lite (host) | 2.15.1, de `.tflite-venv` | **No se instala de nuevo.** El motor host ejecuta el intérprete existente en un subproceso, sin modificar ese entorno |

En el firmware, la configuración y las versiones de esp-hal 1.2, esp-alloc 0.11, esp-backtrace 0.20 y esp-println 0.18 son las del proyecto `NEUROYAM`, ya probado en esta placa el 2026-11-28 y el 2026-11-29 (`docs/methodology/rust-esp32-setup.md`).

## Configuración recuperada del ESP32-S3

Datos del bring-up del 2026-11-28 (`results/laboratorio/neuroyams-lab/2026-11-28-bringup/esp32s3-bringup-2026-11-28.txt`) y de la lectura pasiva de 1chan del 2026-12-06:

- Chip ESP32-S3 revisión v0.2, cristal de 40 MHz, Flash de 16 MB y PSRAM octal de 8 MB.
- Puerto `COM12`: el USB-Serial-JTAG nativo, VID `0x303A`, PID `0x1001`.
- Toolchain `esp` (Rust 1.97.0-nightly), target `xtensa-esp32s3-none-elf` y `espflash 4.7.0`.
- El firmware cargado el 2026-12-06 era `vision_bench.rs` del 2026-11-29.

## Instalación y lanzamiento (PowerShell)

```powershell
cd D:\investigacion\NEUROYAMS-LAB\neuroyams-lab-app\lab
.\instalar.ps1            # crea o actualiza solo NEUROYAMS-LAB\.lab-venv
.\lanzar.ps1              # abre la aplicación
.\lanzar.ps1 -Pruebas     # ejecuta las pruebas automatizadas
```
