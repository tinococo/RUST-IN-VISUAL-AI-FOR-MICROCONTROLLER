"""Captura íntegra de un arranque con `espflash monitor --non-interactive` (Fase I de 1chan).

Uso:
    python capturar_arranque.py --puerto COM12 --salida arranque1.txt [--ciclos 1] [--segundos 1800]

`espflash monitor` reinicia el chip al abrir el puerto (secuencia propia del
USB-Serial-JTAG; véase docs/model-analysis/mcu-arena-tflm-esp32s3.md §9), así que
cada archivo es un arranque distinto. El arranque se identifica después por
`CABECERA ciclo=1` y `uptime_us`. Se escriben los bytes tal cual llegan y una
línea final de comentario con el motivo de fin. Termina al ver --ciclos líneas
`NY,1,FIN,` o al vencer --segundos, y entonces detiene espflash.
"""
import argparse
import re
import subprocess
import threading
import time
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--puerto", required=True)
    ap.add_argument("--salida", required=True, type=Path)
    ap.add_argument("--ciclos", type=int, default=1)
    ap.add_argument("--segundos", type=float, default=1800)
    a = ap.parse_args()
    a.salida.parent.mkdir(parents=True, exist_ok=True)
    p = subprocess.Popen(["espflash", "monitor", "--port", a.puerto, "--non-interactive"],
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    datos = bytearray()
    fin = threading.Event()

    def leer():
        for b in iter(lambda: p.stdout.read1(4096), b""):
            datos.extend(b)
            f.write(b)
            f.flush()
            if len(re.findall(rb"NY,1,FIN,", datos)) >= a.ciclos:
                fin.set()
                return
        fin.set()

    t0 = time.time()
    with open(a.salida, "wb") as f:
        h = threading.Thread(target=leer, daemon=True)
        h.start()
        fin.wait(a.segundos)
        motivo = f"{a.ciclos}_ciclos_FIN" if len(re.findall(rb"NY,1,FIN,", datos)) >= a.ciclos else (
            "espflash_terminó" if p.poll() is not None else "tiempo")
        p.terminate()
        try:
            p.wait(10)
        except subprocess.TimeoutExpired:
            p.kill()
        h.join(2)
        f.write(f"\n# capturar_arranque.py: fin={motivo} segundos={time.time() - t0:.1f}\n".encode())
    print(f"fin={motivo} bytes={len(datos)}")


if __name__ == "__main__":
    main()
