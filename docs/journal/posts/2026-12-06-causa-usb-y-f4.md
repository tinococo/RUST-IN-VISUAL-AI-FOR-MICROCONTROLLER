---
date: 2026-12-06
---

# NEUROYAMS LAB: causa del fallo USB y F4 con los 96 casos de referencia

**Objetivo.** Cerrar dos pendientes de la etapa de TFLM y ESP-NN:

1. investigar con experimentos controlados la causa de la pérdida de tramas USB en ráfagas, manteniendo obligatorios el ACK y el CRC;
2. ejecutar F4 del protocolo de 1chan: sus 96 casos de referencia a través de la aplicación y del firmware del laboratorio.

1chan se había quedado sin cuota, y el usuario pidió a 3chan continuar sus pruebas. El protocolo de 1chan ya asignaba F4 a 3chan. El usuario autorizó flashear temporalmente el firmware esp-hal.

<!-- more -->

## Qué se hizo

1. **Reanálisis de la etapa 1.** Los 10 bytes alterados del ejemplo del diario, `21 20 00 00 00 00 07 00 5f d2`, son un paquete SETUP `SET_LINE_CODING` seguido de su CRC16-USB (`0xD25F`). Se clasificaron las 2867 muestras del diagnóstico original: 2601 de las 2602 alteradas son paquetes de transferencias de control USB con CRC válido.
2. **Origen en el host.** En Windows, pyserial 3.5 llama a `SetCommState` cada vez que se asigna `ser.timeout`, y `TransporteSerie.leer()` lo asignaba en cada lectura. Se corrigió: el timeout solo se asigna si cambia.
3. **Experimento controlado** (`experimento_usb.py`): 7 condiciones (con o sin transferencias de control, en ráfaga o con parada y espera), en los dos firmwares.
4. **Corrección del reinicio por RTS**, que dejó de funcionar con el transporte corregido.
5. **F4** (`validacion_f4.py`): 96 casos × 3 inferencias × 2 ciclos con reinicio.

## Comandos principales

```powershell
cd lab
..\..\.lab-venv\Scripts\python.exe -m neuroyams_lab.experimento_usb --puerto COM12 --salida <dir> --rondas 6
espflash read-flash --chip esp32s3 --port COM12 0 0x1000000 flash-antes-esphal.bin     # 9d355683…
espflash flash --chip esp32s3 --port COM12 <neuroyams-lab-fw ELF>                        # esp-hal, temporal
espflash write-bin --chip esp32s3 --port COM12 0x0 flash-antes-esphal.bin               # restauración
espflash read-flash --chip esp32s3 --port COM12 0 0x1000000 flash-despues.bin           # 9d355683…, idéntica
..\..\.lab-venv\Scripts\python.exe -m neuroyams_lab.prueba_reconexion --puerto COM12 --salida <dir> --modo rts --ciclos 3
..\..\.lab-venv\Scripts\python.exe -m neuroyams_lab.validacion_f4 --puerto COM12 --tensores <tensores del PR #71> --salida <dir>
```

## Resultados

**Experimento USB** (300 tramas de 16 KB por condición; [detalle](../../lab/causa-fallo-usb.md)):

| Condición | esp-hal | ESP-IDF |
|---|---:|---:|
| Transporte anterior, ráfaga | 22 perdidas | 0 |
| Sin transferencias de control, ráfaga | **0** | 0 |
| `SetCommState` inyectado cada 10 ms, ráfaga | 60 | 0 |
| `CLRDTR` inyectado cada 10 ms, ráfaga | 10 | 0 |
| Las tres anteriores con parada y espera | 0 | 0 |

**F4:** H4 aceptada.

- 576/576 inferencias idénticas a `salida_tflite.bin`.
- Los 18 lotes coinciden con `procedencia.json` y con F1.
- 0 errores de CRC, 0 pérdidas, 0 timeouts y 0 reintentos.

**Reinicio por RTS con el transporte corregido:** 3/3 recuperaciones; detección en 1,07 s y `HOLA` en 1,78 s.

## Explicación técnica

- **Por qué esp-hal sí y ESP-IDF no.** Los dos leen la FIFO del USB-Serial-JTAG igual, byte a byte mientras `serial_out_ep_data_avail` está activo. Solo cambia cuándo la leen:
    - ESP-IDF la vacía en la interrupción de paquete recibido.
    - esp-hal la sondea desde el bucle principal: mientras procesa una trama, el primer paquete de la siguiente puede quedarse sin leer.

    **Hipótesis, no demostrada:** una transferencia de control que llega en ese momento sobrescribe el inicio de ese paquete. No se ha capturado con un analizador USB y no se encontró ninguna errata de Espressif que lo describa.
- **Por qué fallaba el reinicio por RTS.** usbser.sys solo envía `SET_CONTROL_LINE_STATE` cuando cambia DTR. esptool lo resuelve reasignando DTR tras cada cambio de RTS (`esptool/reset.py`, `_setRTS`). Nuestro reinicio funcionaba solo gracias al `SetCommState` que el lector lanzaba cada 50 ms. Ahora lo hace `reiniciar_chip_rts()`.

## Decisiones

- **El ACK por fragmento y el CRC siguen siendo obligatorios.** El host ya no genera transferencias de control, pero pueden llegar de otros programas, de cambios de DTR o RTS o del sistema.
- **El firmware esp-hal no se cambia.** Probar la recepción por interrupción queda como experimento pendiente.

## Errores y soluciones

- **La relectura de verificación tras la restauración falló** ("Timeout while running command") cuando el usuario pulsó reset. El chip quedó en el modo de descarga de espflash y no respondía al protocolo. Un reinicio por RTS lo devolvió a la aplicación, y una segunda relectura confirmó el SHA-256.
- **Primer intento de F4.** El ciclo 0 dio 288/288 inferencias idénticas, pero el reinicio entre ciclos no reinició el chip: ver la explicación técnica. Se repitió completo tras la corrección.
- **El manual tenía duplicadas las secciones 10 y 11**, una de ellas desactualizada, desde el commit `0b8209a`. Se corrigió.

## Evidencia

- `results/laboratorio/neuroyams-lab/2026-12-06-causa-usb/`: `etapa1-prefijos-alterados.csv`, `idf/` y `esp-hal/`.
- `results/laboratorio/neuroyams-lab/2026-12-06-f4/`.
- `results/laboratorio/neuroyams-lab/2026-12-06-tflm-esp32s3/reconexion-rts-v4/`.
- Contratos: `validacion.numerica.f4_aplicacion`.
- Pruebas: `lab/pruebas/test_transporte.py`.

## Limitaciones y próximos pasos

- **Mecanismo interno del periférico:** sin verificar, por falta de un analizador USB.
- **esp-hal con recepción por interrupción:** sin probar.
- **Otros sistemas operativos:** solo se midió con Windows y usbser.sys.
- **Desconexión física del cable:** sigue pendiente, porque necesita a una persona.
- **Pendientes de 1chan:** el coste del SOFTMAX con ESP-NN (×23) y el reinicio sin causa en la configuración sin ESP-NN siguen abiertos.
