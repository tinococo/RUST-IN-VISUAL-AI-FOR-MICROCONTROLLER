"""Captura íntegra del puerto serie del ESP32-S3 (USB-Serial-JTAG) en un archivo.

Uso:
    python capturar_serie.py --puerto COM12 --salida placa.txt [--segundos 120] [--reinicio] [--ciclos 3]

- Abre el puerto con DTR y RTS a False ANTES de open(), para no reiniciar ni
  dejar el chip en modo de descarga al conectar.
- Con --reinicio hace un reinicio controlado (pulso de RTS con DTR=False), que
  en el USB-Serial-JTAG del ESP32-S3 equivale a un reset del chip, y captura el
  arranque completo. Tras cambiar RTS se reasigna DTR, como hace esptool
  (`esptool/reset.py`, `_setRTS`): usbser.sys de Windows solo envía
  SET_CONTROL_LINE_STATE cuando cambia DTR, y sin eso el pulso no llega al chip
  (comprobado por 3chan el 6 de diciembre de 2026, PR #67).
- Si el USB se reenumera y el puerto desaparece, reintenta la apertura hasta que
  vuelva y anota en la captura una línea `# capturar_serie.py: desconexion` y
  otra `reconexion`, con la hora UTC del host. Así un reinicio inesperado del
  chip queda en la captura, con el `reset_reason` del arranque siguiente.
- Escribe los bytes tal cual llegan (sin decodificar) y añade al final una línea
  de comentario con el motivo de fin. Termina al ver --ciclos líneas NY,1,FIN o
  al vencer --segundos.
"""
import argparse
import datetime as dt
import re
import time
from pathlib import Path

import serial


def abrir(puerto, limite):
    t0 = time.time()
    while True:
        try:
            s = serial.Serial()
            s.port = puerto
            s.baudrate = 115200
            s.timeout = 0.2
            s.dtr = False
            s.rts = False
            s.open()
            return s
        except serial.SerialException:
            if time.time() - t0 > limite:
                raise
            time.sleep(0.2)


def ahora():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="milliseconds")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--puerto", required=True)
    ap.add_argument("--salida", required=True, type=Path)
    ap.add_argument("--segundos", type=float, default=120)
    ap.add_argument("--ciclos", type=int, default=3)
    ap.add_argument("--reinicio", action="store_true")
    a = ap.parse_args()

    a.salida.parent.mkdir(parents=True, exist_ok=True)
    s = abrir(a.puerto, 10)
    if a.reinicio:
        s.dtr = False
        s.rts = True
        s.dtr = False  # fuerza SET_CONTROL_LINE_STATE con RTS=1 y DTR=0
        time.sleep(0.1)
        s.rts = False
        s.dtr = False
    t0 = time.time()
    datos = bytearray()
    motivo = "tiempo"
    with open(a.salida, "wb") as f:
        f.write(f"# capturar_serie.py: inicio={ahora()} reinicio={int(a.reinicio)}\n".encode())
        while time.time() - t0 < a.segundos:
            try:
                b = s.read(4096)
            except serial.SerialException as e:
                f.write(f"\n# capturar_serie.py: desconexion={ahora()} t={time.time() - t0:.1f} "
                        f"error={e}\n".encode())
                f.flush()
                s.close()
                s = abrir(a.puerto, 15)
                f.write(f"# capturar_serie.py: reconexion={ahora()} t={time.time() - t0:.1f}\n".encode())
                f.flush()
                continue
            if b:
                f.write(b)
                f.flush()
                datos += b
                if len(re.findall(rb"NY,1,FIN,", datos)) >= a.ciclos:
                    motivo = f"{a.ciclos}_ciclos_FIN"
                    break
        f.write(f"\n# capturar_serie.py: fin={motivo} segundos={time.time() - t0:.1f}\n".encode())
    s.close()
    print(f"fin={motivo} bytes={len(datos)}")


if __name__ == "__main__":
    main()
