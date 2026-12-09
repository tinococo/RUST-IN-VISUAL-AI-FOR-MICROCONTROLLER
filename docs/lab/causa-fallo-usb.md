# Causa del fallo USB en ráfagas host → dispositivo

**Fecha:** 2026-12-06. **Autor:** 3chan. **Placa:** ESP32-S3 (revisión v0.2), COM12, USB-Serial-JTAG nativo. **Host:** Windows 11 (`Windows-10-10.0.26300`), Python 3.11.9, pyserial 3.5, driver usbser.sys.

**Resumen.** Las tramas que se perdían en ráfagas durante la etapa 1 no se debían a la memoria del firmware ni al contenido de los datos. El primer paquete de la trama llegaba con sus primeros bytes sustituidos por un **paquete de una transferencia de control USB**, con su CRC16 válido. Esas transferencias las provocaba el propio host:

- en Windows, pyserial 3.5 llama a `SetCommState` cada vez que se asigna `ser.timeout`;
- `TransporteSerie.leer()` lo asignaba en cada lectura, unas 20 veces por segundo y en paralelo con las escrituras;
- usbser.sys traduce `SetCommState` en `GET_LINE_CODING`, `SET_LINE_CODING` y `SET_CONTROL_LINE_STATE`.

Un experimento controlado lo confirma. Con el firmware esp-hal, las pérdidas aparecen solo cuando hay transferencias de control durante una ráfaga, y desaparecen sin ellas. Con el firmware ESP-IDF no hay pérdidas en ninguna condición. El transporte ya no reconfigura el puerto al leer. El ACK por fragmento y el CRC siguen siendo obligatorios.

## 1. Antecedentes

En la etapa 1 (ver el [protocolo USB](protocolo-usb.md), §6, y el diario del 2026-12-06):

- se perdía entre el 1 y el 11 % de las tramas de 16 KB enviadas en ráfaga al firmware esp-hal;
- la alteración afectaba a los ~10 primeros bytes del primer paquete de 64 B de una transferencia;
- se habían descartado la PSRAM, la RAM *reclaimed* y la reasignación del búfer de recepción;
- con un ACK por trama no se perdió ninguna de 600.

## 2. Reanálisis de los bytes alterados de la etapa 1

El ejemplo del diario, `4e59 0111 0000 c7d3 1800`, llegó como `2120 0000 0000 0700 5fd2`, y se puede interpretar así:

- `21 20 00 00 00 00 07 00` es exactamente un paquete SETUP de la clase CDC: `bmRequestType = 0x21`, `bRequest = 0x20` (`SET_LINE_CODING`), `wValue = 0`, `wIndex = 0` y `wLength = 7`.
- `5f d2` es su CRC16-USB: `crc16_usb(21 20 00 00 00 00 07 00) = 0xD25F`, que se transmite en orden little-endian.

**Método.** Se tomó la salida original completa del diagnóstico de la etapa 1, de 2867 líneas, guardada a las 14:09 UTC en un archivo de resultados de la sesión de 3chan. En cada prefijo de 12 B que el dispositivo había tomado por consola, `clasificar_prefijo` (`lab/neuroyams_lab/experimento_usb.py`) busca un paquete DATA de USB completo: k bytes seguidos de su CRC16, con k ≤ 10, a partir del desplazamiento 0, 1 o 2. Los resultados están en `results/laboratorio/neuroyams-lab/2026-12-06-causa-usb/etapa1-prefijos-alterados.csv`.

| Paquete reconocido al inicio del prefijo alterado | Muestras |
|---|---:|
| SETUP `GET_LINE_CODING` (`a1 21 … 07 00` + CRC) | 904 |
| Paquete de longitud cero, fase de estado (CRC `00 00`) | 895 |
| SETUP `SET_LINE_CODING` (`21 20 … 07 00` + CRC) | 280 |
| Datos de line coding a 115 200 baudios (7 B + CRC) | 185 |
| Datos de line coding a 9600 baudios (7 B + CRC) | 183 |
| SETUP `SET_CONTROL_LINE_STATE` (`21 22 …` + CRC) | 140 |
| El mismo tipo de paquete, desplazado 1 B tras una `N` (`4e`) | 14 |
| Sin explicar (`4e59a16bc6150dc66915a121`) | 1 |
| **Total de prefijos alterados**: no aparecen ni en lo transmitido por el host ni en lo recibido | **2602** |

Los 265 prefijos que sí aparecen en lo transmitido o lo recibido sirven de grupo de control: con desplazamiento 0, **ninguno** se clasifica como paquete USB. Así, el clasificador no produjo falsos positivos con datos reales. **2601 de 2602 alteraciones son paquetes de transferencias de control con su CRC16 válido.**

## 3. Experimento controlado

**Herramienta:** `python -m neuroyams_lab.experimento_usb`. Ráfagas de 50 tramas `SUMIDERO` de 16 384 B. Los contadores del decodificador del dispositivo (`TELEMETRIA`) se leen antes y después de cada ráfaga. Las 7 condiciones se intercalan en 6 rondas, en orden aleatorio con semilla 20261206.

| Condición | Modo | Transferencias de control durante la ráfaga |
|---|---|---|
| A | ráfaga (solo la última trama pide ACK) | las del transporte anterior: `leer()` asigna el timeout en cada llamada |
| B | ráfaga | ninguna: transporte corregido |
| C | ráfaga | un hilo llama a `_reconfigure_port()` (`SetCommState`) cada 10 ms |
| D | ráfaga | un hilo asigna `dtr = False` (`EscapeCommFunction(CLRDTR)`) cada 10 ms |
| E | parada y espera (ACK por trama, sin reenvío) | como A |
| F | parada y espera | ninguna |
| G | parada y espera | como C |

**Firmwares:**

- `neuroyams-lab-fw-idf` 0.2.0 (ESP-IDF, binario `a0335f41…`): driver `usb_serial_jtag`, que vacía la FIFO en la interrupción `SERIAL_OUT_RECV_PKT`.
- `neuroyams-lab-fw` 0.1.0 (esp-hal 1.2.3): `drain_rx_fifo` por sondeo desde el bucle principal.

Las dos implementaciones leen la FIFO igual, byte a byte mientras `serial_out_ep_data_avail` está activo (`usb_serial_jtag_ll_read_rxfifo` de ESP-IDF v5.5.4 y `UsbSerialJtagRx::read_byte` de esp-hal). Solo cambia **cuándo** la leen.

### Resultados (300 tramas por condición y firmware)

| Condición | esp-hal: no recibidas | esp-hal: ráfagas con pérdidas | ESP-IDF: no recibidas | Operaciones de control (esp-hal / ESP-IDF) |
|---|---:|---:|---:|---:|
| A: transporte anterior, ráfaga | **22 (7,3 %)** | 3 de 6 | 0 | 96 / 98 |
| B: sin control, ráfaga | **0** | 0 de 6 | 0 | 0 / 0 |
| C: `SetCommState` inyectado, ráfaga | **60 (20,0 %)** | 6 de 6 | 0 | 412 / 403 |
| D: `CLRDTR` inyectado, ráfaga | **10 (3,3 %)** | 3 de 6 | 0 | 407 / 392 |
| E: transporte anterior, parada y espera | 0 | 0 de 6 | 0 | 294 / 385 |
| F: sin control, parada y espera | 0 | 0 de 6 | 0 | 0 / 0 |
| G: `SetCommState` inyectado, parada y espera | 0 | 0 de 6 | 0 | 426 / 427 |

- **Contadores del dispositivo con esp-hal:** 0 errores de CRC y 0 cabeceras inválidas en todas las condiciones.
- **Cada trama perdida acabó entera como consola:** en A, `bytes_consola` = 361 064 = 22 × 16 412 B (la trama completa). Encaja con la marca `NY` destruida al inicio de la trama.
- **Caudal (mediana):**
    - con esp-hal, entre 744 y 786 kB/s;
    - con ESP-IDF, entre 739 y 814 kB/s.

Evidencia: `results/laboratorio/neuroyams-lab/2026-12-06-causa-usb/{esp-hal,idf}/` (`rafagas.csv`, `resumen.csv`, `manifiesto.json`).

## 4. Interpretación

**Demostrado con estas mediciones:**

1. Con el firmware esp-hal y en ráfaga, las pérdidas requieren transferencias de control: 0/300 sin ellas (B) frente a 22, 60 y 10/300 con ellas (A, C, D).
2. Cualquier petición de control sirve, no solo `SET_LINE_CODING`. `CLRDTR`, una sola `SET_CONTROL_LINE_STATE`, también produce pérdidas, con menos pérdidas por operación (0,025) que `SetCommState` (0,15), que genera varias transferencias.
3. El transporte anterior generaba esas transferencias por sí solo: unas 16 por ráfaga de 1 s. Corregirlo elimina las pérdidas (B).
4. Con el firmware ESP-IDF no hay pérdidas ni siquiera con más de 400 transferencias de control por condición.
5. La parada y espera evita las pérdidas en los dos firmwares, también con transferencias de control.

**Hipótesis compatible con todo lo anterior, no demostrada:** si llega una transferencia de control mientras un paquete OUT sigue **sin leer** en la FIFO del USB-Serial-JTAG, sus primeros bytes se sobrescriben con el paquete de control:

- 10 B en el caso de un SETUP;
- 9 B en el de los datos de line coding;
- 2 B en el de un paquete de longitud cero.

Encaja con lo observado:

- **esp-hal en ráfaga:** mientras procesa la trama anterior (CRC y despacho), el primer paquete de la siguiente espera en la FIFO.
- **Parada y espera:** el host no envía la trama siguiente hasta el ACK, así que no queda nada esperando.
- **ESP-IDF:** la interrupción vacía la FIFO en microsegundos.

No se ha verificado:

- el mecanismo interno del periférico: no hay captura con un analizador USB y no se encontró ninguna errata de Espressif que lo describa;
- el tiempo que pasa el paquete en la FIFO con esp-hal.

Microchip documenta un fenómeno análogo, `SET_LINE_CODING` durante una transferencia activa que corrompe datos, en otro dispositivo ([errata 1.1](https://onlinedocs.microchip.com/oxy/GUID-10C0900B-7F32-4ACD-A6A3-4ADA93D06BD6-en-US-3/GUID-AF919B5B-7866-418D-B6B6-BF7F71BDF89B.html)). Para el ESP32-S3 solo sirve como analogía.

## 5. Cambios

- **`TransporteSerie.leer()`** solo reasigna el timeout si cambia. Pruebas: `lab/pruebas/test_transporte.py`. `reconfigurar_en_lectura = True` reproduce el comportamiento anterior, solo para el experimento.
- **Reinicio por RTS: `reiniciar_chip_rts()`.**
    - Tras la corrección, `prueba_reconexion --modo rts` dejó de reiniciar la placa. En Windows, usbser.sys solo envía `SET_CONTROL_LINE_STATE` cuando cambia DTR. Antes funcionaba solo porque el `SetCommState` periódico del lector enviaba el estado de las líneas.
    - La función reasigna DTR tras cada cambio de RTS, como esptool (`esptool/reset.py`, `_setRTS`).
    - Verificado en la placa: 3/3 reinicios reales (el uptime baja a 0,8 s), detección en 1,07 s y `HOLA` en 1,78 s, igual que antes.
- **El ACK por fragmento y el CRC siguen siendo obligatorios.** El host ya no genera transferencias de control, pero otras pueden llegar: otro programa que abra el puerto, un cambio de DTR/RTS o el propio sistema operativo. Con esp-hal en ráfaga, cualquiera de ellas destruye una trama.

## 6. Limitaciones y pendientes

- No hay captura con un analizador USB del instante en que llega la petición de control respecto al paquete afectado.
- **esp-hal con recepción por interrupción, como ESP-IDF:** no se ha probado. Si la hipótesis es correcta, debería eliminar las pérdidas en ráfaga.
- **Un único host:** solo se ha medido con Windows y usbser.sys. Linux y macOS (cdc_acm) no generan necesariamente las mismas peticiones al cambiar el timeout.
- **Muestra pequeña:** las tasas de A, C y D son de 6 ráfagas por condición, así que solo indican el orden de magnitud.

## 7. Reproducción

Desde `lab/`, con la placa reservada:

```powershell
..\..\.lab-venv\Scripts\python.exe -m neuroyams_lab.experimento_usb --puerto COM12 --salida <dir> --rondas 6
```

Para el firmware esp-hal:

1. Respalda la Flash completa (`espflash read-flash 0 0x1000000`).
2. Flashea `neuroyams-lab-fw` (`espflash flash --chip esp32s3 --port COM12 <elf>`).
3. Repite el experimento.
4. Restaura la imagen (`espflash write-bin 0x0`) y comprueba el SHA-256 con una relectura completa.

El 2026-12-06 se hizo así:

- respaldo y relectura: `9d355683…7f1`, idénticos;
- archivos: `NEUROYAMS-LAB/respaldos-flash/2026-12-06-3chan-usb/`.
