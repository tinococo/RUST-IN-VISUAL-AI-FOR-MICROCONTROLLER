import serial, sys, time, datetime
puerto, salida, fin_patron, n_fin, limite = sys.argv[1], sys.argv[2], sys.argv[3].encode(), int(sys.argv[4]), float(sys.argv[5])
s = serial.Serial(); s.port = puerto; s.baudrate = 115200; s.dtr = False; s.rts = False; s.timeout = 0.2
s.open()
t0 = time.time(); n = 0; buf = b""
with open(salida, "wb") as f:
    f.write(f"# captura_inicio_utc={datetime.datetime.now(datetime.timezone.utc).isoformat()}\n".encode())
    while time.time() - t0 < limite:
        d = s.read(4096)
        if d:
            f.write(d); f.flush(); buf += d
            while b"\n" in buf:
                linea, buf = buf.split(b"\n", 1)
                if fin_patron in linea: n += 1
            if n >= n_fin: break
    f.write(f"\n# captura_fin_utc={datetime.datetime.now(datetime.timezone.utc).isoformat()} lineas_fin={n}\n".encode())
s.close(); print("lineas_fin", n)
