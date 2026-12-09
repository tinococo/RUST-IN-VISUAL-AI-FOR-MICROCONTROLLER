#!/usr/bin/env python
"""PT3, prueba 7 de la §9 para la variante optimizada: compila `neuroyams-modelos-aot` con las características
`pie` (y por tanto `optimizado`) para xtensa-esp32s3-none-elf y aplica a las dos rlib los mismos criterios que
`comprobar_xtensa.py` (sin rutinas de coma flotante ni de multiplicación/división de 64 bits, sin instrucciones
de la FPU en .text). Además cuenta las instrucciones PIE (`ee.*`) en .text, por función, para mostrar que los
kernels de carriles usan PIE.

Uso: python -I scripts/fase2/comprobar_xtensa_optimizada.py --ny-aot-dir <NY_AOT_DIR> --objetivo <CARGO_TARGET_DIR>
         --binutils <dir con xtensa-esp32s3-elf-objdump> [--salida results/fases/fase2/optimizada/xtensa-pie.json]
"""
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comprobar_xtensa import MNEMONICOS_FP, PROHIBIDOS  # noqa: E402

REPO = Path(__file__).resolve().parents[2]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ny-aot-dir", required=True, type=Path)
    ap.add_argument("--objetivo", required=True, type=Path)
    ap.add_argument("--binutils", required=True, type=Path)
    ap.add_argument("--salida", type=Path)
    a = ap.parse_args()
    env = dict(os.environ, NY_AOT_DIR=str(a.ny_aot_dir), CARGO_TARGET_DIR=str(a.objetivo),
               CARGO_PROFILE_RELEASE_LTO="false")
    cmd = ["cargo", "+esp", "build", "--release", "--target", "xtensa-esp32s3-none-elf", "-Zbuild-std=core",
           "--features", "pie"]
    r = subprocess.run(cmd, cwd=REPO / "firmware/neuroyams-modelos-aot", env=env, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stderr[-3000:])
        sys.exit("la compilación para xtensa con `pie` falló")
    rel = a.objetivo / "xtensa-esp32s3-none-elf/release"
    od, nm = (str(a.binutils / f"xtensa-esp32s3-elf-{x}") for x in ("objdump", "nm"))
    res = {"comando": " ".join(cmd) + " (CARGO_PROFILE_RELEASE_LTO=false para desensamblar las rlib)",
           "compilacion": "ok", "crates": {}}
    fallos = []
    for lib in ("libneuroyams_kernels.rlib", "libneuroyams_modelos_aot.rlib"):
        ruta = rel / lib
        if not ruta.exists():
            ruta = max((rel / "deps").glob(lib.replace(".rlib", "-*.rlib")), key=lambda x: x.stat().st_mtime)
        dis = subprocess.run([od, "-dr", str(ruta)], capture_output=True, text=True).stdout
        secciones = re.split(r"\nDisassembly of section ", dis)
        texto_secs = [s for s in secciones if s.startswith(".text")]
        texto = "\n".join(texto_secs)
        ins = len(re.findall(r"^\s+[0-9a-f]+:\t", texto, re.M))
        pie_por_funcion = {}
        for s in texto_secs:
            n = len(re.findall(r"^\s+[0-9a-f]+:\t[0-9a-f]+\s+ee\.", s, re.M))
            if n:
                nombre = s.split(":", 1)[0].strip()
                pie_por_funcion[nombre] = n
        indef = subprocess.run([nm, "-u", str(ruta)], capture_output=True, text=True).stdout
        sim = sorted(set(PROHIBIDOS.findall(indef) + PROHIBIDOS.findall(dis)))
        fp = sorted(set(m.strip() for m in MNEMONICOS_FP.findall(texto)))
        res["crates"][lib] = {"instrucciones_en_text": ins, "rutinas_prohibidas": sim, "mnemonicos_fp": fp,
                              "instrucciones_pie_en_text": sum(pie_por_funcion.values()),
                              "funciones_con_pie": pie_por_funcion}
        if ins == 0:
            fallos.append(f"{lib}: sin código en .text")
        if sim:
            fallos.append(f"{lib}: referencias prohibidas {sim}")
        if fp:
            fallos.append(f"{lib}: instrucciones de coma flotante {fp}")
    if sum(c["instrucciones_pie_en_text"] for c in res["crates"].values()) == 0:
        fallos.append("no hay instrucciones PIE en .text")
    res["resultado"] = "ok" if not fallos else "fallo"
    res["fallos"] = fallos
    print(json.dumps(res, indent=1, ensure_ascii=False))
    if a.salida:
        a.salida.parent.mkdir(parents=True, exist_ok=True)
        a.salida.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    sys.exit(1 if fallos else 0)


if __name__ == "__main__":
    main()
