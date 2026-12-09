#!/usr/bin/env python
"""Tabla de tamaños de los builds diferenciales B0-B3 (diseño de la Fase II, §7.7).

Lee los `tamanos-secciones-<B>.txt` (salida de `xtensa-esp32s3-elf-size -A`, que escribe
`idf/herramientas/compilar.ps1`) y agrupa las secciones:
  .text   = secciones de código (.iram0.text, .iram0.vectors, .flash.text)
  .rodata = datos de solo lectura en flash (.flash.rodata, .flash.appdesc, .flash.rodata_noload no cuenta)
  .data   = .dram0.data
  .bss    = .dram0.bss
Con -d añade los deltas respecto al build anterior (B1-B0, B2-B1, B3-B2): flash = .text + .rodata
y DRAM = .data + .bss. Es una medición de tamaño del ELF, no de tiempo.

Uso: python -I scripts/fase2/tabla_tamanos.py B0=<dir0>/tamanos-secciones-B0.txt B1=... [--json salida.json]
"""
import argparse
import json
import re

GRUPOS = {
    ".text": (".iram0.text", ".iram0.vectors", ".flash.text"),
    ".rodata": (".flash.rodata", ".flash.appdesc"),
    ".data": (".dram0.data",),
    ".bss": (".dram0.bss",),
}


def leer(ruta):
    sec = {}
    for l in open(ruta, encoding="utf-8", errors="replace"):
        m = re.match(r"^(\.\S+)\s+(\d+)\s+(\d+)", l)
        if m:
            sec[m.group(1)] = int(m.group(2))
    return sec


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("entradas", nargs="+", help="B0=ruta ... en orden")
    ap.add_argument("--json")
    a = ap.parse_args()
    filas, previo = {}, None
    print(f"{'build':6} {'.text':>9} {'.rodata':>9} {'.data':>8} {'.bss':>8} {'flash':>9} {'DRAM':>8}  | delta flash / DRAM")
    for e in a.entradas:
        nombre, ruta = e.split("=", 1)
        sec = leer(ruta)
        f = {g: sum(sec.get(s, 0) for s in ss) for g, ss in GRUPOS.items()}
        f["flash"] = f[".text"] + f[".rodata"]
        f["dram"] = f[".data"] + f[".bss"]
        d = "" if previo is None else f"{f['flash'] - previo['flash']:+d} / {f['dram'] - previo['dram']:+d}"
        print(f"{nombre:6} {f['.text']:9d} {f['.rodata']:9d} {f['.data']:8d} {f['.bss']:8d} {f['flash']:9d} {f['dram']:8d}  | {d}")
        f["secciones_sin_agrupar"] = {k: v for k, v in sec.items() if k.startswith(".") and not any(k in ss for ss in GRUPOS.values())}
        filas[nombre] = f
        previo = f
    if a.json:
        json.dump(filas, open(a.json, "w", encoding="utf-8", newline="\n"), indent=1)


if __name__ == "__main__":
    main()
