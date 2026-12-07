"""Captura íntegra de un arranque del ESP32-S3 (USB-Serial-JTAG) con marcas de tiempo del host.

Uso (medición del motor de los autores de Nano-U, 2026-12-07):
    python captura_arranque_esp32s3.py --puerto COM12 --salida A3 --segundos 150 --rts-lab
    python captura_arranque_esp32s3.py --puerto COM12 --salida A1 --segundos 150 --wdt

- Abre el puerto con dtr=False y rts=False fijados antes de open(); el timeout solo se fija al
  abrir (y una vez tras usar el cargador de la ROM con --wdt), nunca dentro del bucle.
- Reinicio (uno a elegir):
    --rts-lab   secuencia de lab/neuroyams_lab/transporte.py:35-50 (reasigna DTR tras RTS). Captura
                el arranque completo, con la cabecera de la ROM y del bootloader. Es la que funcionó.
    --wdt       desde el cargador de la ROM ("waiting for download"): watchdog RTC por write_reg
                (esptool). El USB se reenumera: se pierden ~1,4 s iniciales de salida.
    (por defecto) pulso de RTS sin reasignar DTR: en esta placa dejó el chip en modo descarga.
    --sin-reinicio  solo escucha.
- Escribe los bytes tal cual (<salida>.raw.txt) y, por cada lectura no vacía, una fila
  t_host_utc,t_rel_s,offset,nbytes (<salida>.marcas.csv).
- Termina al ver POWER_MEASUREMENT_START (antes del bucle de potencia) o al vencer --segundos.
"""
import argparse
import datetime as dt
import time

import serial


def abrir(puerto):
    s = serial.Serial()
    s.port = puerto
    s.baudrate = 115200
    s.timeout = 0.05
    s.dtr = False
    s.rts = False
    s.open()
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--puerto", default="COM12")
    ap.add_argument("--salida", required=True)
    ap.add_argument("--segundos", type=float, default=150)
    ap.add_argument("--pulso", type=float, default=0.2)
    ap.add_argument("--sin-reinicio", action="store_true")
    ap.add_argument("--limpiar-dtr", action="store_true")
    ap.add_argument("--rts-lab", action="store_true")
    ap.add_argument("--wdt", action="store_true", help="reinicio por watchdog RTC mediante el cargador de la ROM (esptool, sin RTS)")
    a = ap.parse_args()

    s = abrir(a.puerto)
    t_reset = dt.datetime.now(dt.timezone.utc)
    # Secuencia de reinicio de esptool (HardReset con uses_usb): RTS alto 0,2 s y bajo,
    # con DTR=False fijado antes (en Windows DTR solo se propaga al fijar RTS).
    if a.limpiar_dtr:
        # Fuerza transiciones explícitas de DTR (propagadas al fijar RTS) antes del reinicio.
        s.dtr = True
        s.rts = False
        time.sleep(0.1)
        s.dtr = False
        s.rts = False
        time.sleep(0.1)
    if a.wdt:
        # El chip está en el cargador de la ROM ("waiting for download"): se sincroniza sin
        # tocar DTR/RTS y se provoca un reinicio por el watchdog RTC (como espflash
        # --after watchdog-reset y esptool watchdog_reset). El puerto sigue abierto.
        from esptool.targets.esp32s3 import ESP32S3ROM
        ld = ESP32S3ROM(s)
        ld.connect("no-reset")
        ld.write_reg(ld.RTC_CNTL_WDTWPROTECT_REG, ld.RTC_CNTL_WDT_WKEY)
        ld.write_reg(ld.RTC_CNTL_WDTCONFIG1_REG, 2000)
        ld.write_reg(ld.RTC_CNTL_WDTCONFIG0_REG, (1 << 31) | (5 << 28) | (1 << 8) | 2)
        ld.write_reg(ld.RTC_CNTL_WDTWPROTECT_REG, 0)
        s.timeout = 0.05
    elif a.rts_lab:
        # Secuencia de lab/neuroyams_lab/transporte.py:35-50 (reiniciar_chip_rts): en Windows,
        # usbser.sys solo envía SET_CONTROL_LINE_STATE al cambiar DTR; se reasigna DTR tras RTS.
        s.dtr = False
        s.rts = True
        s.dtr = False
        time.sleep(a.pulso)
        s.rts = False
        s.dtr = False
    elif not a.sin_reinicio:
        s.dtr = False
        s.rts = True
        time.sleep(a.pulso)
        s.dtr = False
        s.rts = False
    t0 = time.perf_counter()
    datos = bytearray()
    motivo = "tiempo"
    with open(a.salida + ".raw.txt", "wb") as f, open(a.salida + ".marcas.csv", "w") as m:
        modo = "wdt" if a.wdt else "rts_lab" if a.rts_lab else ("ninguno" if a.sin_reinicio else f"rts_{a.pulso}s")
        m.write(f"# apertura_utc={t_reset.isoformat()} reinicio={modo} limpiar_dtr={a.limpiar_dtr}\n")
        m.write("t_host_utc,t_rel_s,offset,nbytes\n")
        while time.perf_counter() - t0 < a.segundos:
            try:
                b = s.read(4096)
            except serial.SerialException:
                s.close()
                m.write(f"# puerto_perdido t_rel_s={time.perf_counter() - t0:.4f}\n")
                while True:
                    try:
                        s = abrir(a.puerto)
                        break
                    except serial.SerialException:
                        time.sleep(0.2)
                m.write(f"# puerto_reabierto t_rel_s={time.perf_counter() - t0:.4f}\n")
                continue
            if not b:
                if b"waiting for download" in datos and time.perf_counter() - t0 > 5:
                    motivo = "modo_descarga"
                    break
                if not datos and time.perf_counter() - t0 > 8:
                    motivo = "sin_datos_8s"
                    break
                continue
            tr = time.perf_counter() - t0
            m.write(f"{dt.datetime.now(dt.timezone.utc).isoformat()},{tr:.4f},{len(datos)},{len(b)}\n")
            f.write(b)
            datos += b
            if b"POWER_MEASUREMENT_START" in datos[-(len(b) + 32):]:
                motivo = "POWER_MEASUREMENT_START"
                break
    s.close()
    print(f"fin={motivo} bytes={len(datos)} segundos={time.perf_counter() - t0:.1f} reinicio={t_reset.isoformat()}")


if __name__ == "__main__":
    main()
