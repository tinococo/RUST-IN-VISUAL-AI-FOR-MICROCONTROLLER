"""Ejecuta el firmware en QEMU (máquina esp32s3) y guarda la UART0 en un archivo.

Uso (con el entorno de ESP-IDF activo, para tener esptool y qemu-system-xtensa):
    python qemu_ejecutar.py --build <dir_build> --salida <log.txt> [--ciclos 2] [--timeout 1800]

Reproduce los argumentos de `idf.py qemu` de ESP-IDF v5.5.4
(tools/idf_py_actions/qemu_ext.py:107-142 y 288-311): imagen de flash fusionada
con esptool merge_bin, eFuse por defecto del ESP32-S3 (revisión 0.3), watchdog
de TIMG desactivado y PSRAM octal. A diferencia de `idf.py qemu`, no es
interactivo: la UART se escribe en un archivo y QEMU se detiene cuando aparecen
`--ciclos` líneas FIN, una excepción (Guru Meditation) o vence el tiempo.

En Windows, el qemu-system-xtensa.exe de EIM (esp_develop_9.2.2_20250817)
importa libiconv-2.dll, que no se distribuye con él (sin ella termina con
0xC0000135, STATUS_DLL_NOT_FOUND). --ruta-dll antepone un directorio que la
contenga (p. ej., el mingw64/bin de Git para Windows) al PATH solo del proceso
de QEMU; no se modifica la instalación.
"""
import argparse
import os
import re
import subprocess
import sys
import time
from pathlib import Path

IDF = Path(os.environ["IDF_PATH"])
sys.path.insert(0, str(IDF / "tools"))
from idf_py_actions.qemu_ext import QEMU_TARGETS  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", required=True, type=Path)
    ap.add_argument("--salida", required=True, type=Path)
    ap.add_argument("--ciclos", type=int, default=2)
    ap.add_argument("--timeout", type=int, default=1800)
    ap.add_argument("--ruta-dll", type=Path, default=None)
    a = ap.parse_args()

    destino = QEMU_TARGETS["esp32s3"]
    flash = a.build / "qemu_flash.bin"
    subprocess.check_call([sys.executable, "-m", "esptool", "--chip=esp32s3", "merge_bin",
                           f"--output={flash}", "--fill-flash-size=16MB", "@flash_args"], cwd=a.build)
    efuse = a.build / "qemu_efuse.bin"
    efuse.write_bytes(destino.default_efuse)

    a.salida.parent.mkdir(parents=True, exist_ok=True)
    if a.salida.exists():
        a.salida.unlink()
    args = [destino.qemu_prog, *destino.qemu_args.split(" "),
            "-drive", f"file={flash},if=mtd,format=raw",
            "-drive", f"file={efuse},if=none,format=raw,id=efuse",
            "-global", "driver=nvram.esp32s3.efuse,property=drive,value=efuse",
            "-global", "driver=timer.esp32s3.timg,property=wdt_disable,value=true",
            "-global", "driver=ssi_psram,property=is_octal,value=true",
            "-nic", "user,model=open_eth",
            "-nographic", "-monitor", "none",
            "-serial", f"file:{a.salida}"]
    print("QEMU:", " ".join(args), flush=True)
    t0 = time.time()
    entorno = dict(os.environ)
    if a.ruta_dll:
        entorno["PATH"] = str(a.ruta_dll) + os.pathsep + entorno["PATH"]
    proc = subprocess.Popen(args, stdin=subprocess.DEVNULL, env=entorno)
    motivo = "timeout"
    try:
        while time.time() - t0 < a.timeout:
            time.sleep(5)
            if proc.poll() is not None:
                motivo = f"qemu_termino_codigo_{proc.returncode}"
                break
            texto = a.salida.read_text(encoding="utf-8", errors="replace") if a.salida.exists() else ""
            if len(re.findall(r"^NY,1,FIN,", texto, re.M)) >= a.ciclos:
                motivo = f"{a.ciclos}_ciclos_FIN"
                break
            if "Guru Meditation" in texto or "abort()" in texto:
                time.sleep(3)
                motivo = "excepcion_en_firmware_o_emulador"
                break
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
    print(f"fin={motivo} segundos={time.time() - t0:.0f}", flush=True)
    with open(a.salida, "a", encoding="utf-8") as f:
        f.write(f"\n# qemu_ejecutar.py: fin={motivo} segundos_reloj_host={time.time() - t0:.0f}\n")


if __name__ == "__main__":
    main()
