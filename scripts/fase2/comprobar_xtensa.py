#!/usr/bin/env python
"""Prueba 7 de la §9 del diseño de la Fase II: compilación para xtensa-esp32s3-none-elf y desensamblado.

Compila `neuroyams-modelos-aot` (que arrastra `neuroyams-kernels`) con `cargo +esp build --release
--target xtensa-esp32s3-none-elf -Zbuild-std=core` y comprueba, en los objetos de las dos rlib, que
no hay (a) referencias a rutinas de coma flotante ni a multiplicación/división de 64 bits de
compiler-builtins, ni (b) instrucciones de coma flotante en el código.

Uso: python -I scripts/fase2/comprobar_xtensa.py --ny-aot-dir <NY_AOT_DIR> --objetivo <CARGO_TARGET_DIR> \
         --binutils <dir con xtensa-esp32s3-elf-objdump> [--variante equivalente]
Sale con código distinto de 0 si algo falla.
"""
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
# Rutinas de compiler-builtins prohibidas en el código propio (coma flotante y aritmética de 64 bits).
PROHIBIDOS = re.compile(r"__(?:add|sub|mul|div|neg|eq|ne|lt|le|gt|ge|unord|cmp)[sd]f[23]?\b|"
                        r"__(?:float|fix|floatun|fixuns)[a-z]*[sd][if]\b|__extend[a-z]*|__trunc[a-z]*|"
                        r"__(?:mul|div|udiv|mod|umod|divmod|udivmod|ashl|ashr|lshr)[dt]i[3-4]?\b")
# Mnemónicos de la FPU de precisión simple de Xtensa (opción FP) y registros/transferencias asociados.
MNEMONICOS_FP = re.compile(r"\s(?:add\.s|sub\.s|mul\.s|madd\.s|msub\.s|div0\.s|divn\.s|sqrt0\.s|neg\.s|abs\.s|"
                           r"mov\.s|movf\.s|movt\.s|moveqz\.s|movnez\.s|movgez\.s|movltz\.s|float\.s|ufloat\.s|"
                           r"trunc\.s|utrunc\.s|round\.s|floor\.s|ceil\.s|oeq\.s|olt\.s|ole\.s|ueq\.s|ult\.s|ule\.s|un\.s|"
                           r"lsi|lsip|lsiu|lsx|lsxp|lsxu|ssi|ssip|ssiu|ssx|ssxp|ssxu|rfr|wfr|rur\.fcr|wur\.fcr|rur\.fsr|wur\.fsr)\b")


def ejecutar(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ny-aot-dir", required=True, type=Path)
    ap.add_argument("--objetivo", required=True, type=Path, help="CARGO_TARGET_DIR (fuera del repositorio)")
    ap.add_argument("--binutils", required=True, type=Path)
    ap.add_argument("--salida", type=Path, help="JSON con el resultado (opcional)")
    a = ap.parse_args()
    # Con `lto = true` las rlib solo guardan bitcode; se desactiva el LTO para obtener código máquina
    # desensamblable. La comprobación sobre la imagen final enlazada es la del PT2.3.
    env = dict(os.environ, NY_AOT_DIR=str(a.ny_aot_dir), CARGO_TARGET_DIR=str(a.objetivo),
               CARGO_PROFILE_RELEASE_LTO="false")
    crate = REPO / "firmware/neuroyams-modelos-aot"
    r = ejecutar(["cargo", "+esp", "build", "--release", "--target", "xtensa-esp32s3-none-elf", "-Zbuild-std=core"],
                 cwd=crate, env=env)
    if r.returncode != 0:
        print(r.stderr[-3000:])
        sys.exit("la compilación para xtensa falló")
    rel = a.objetivo / "xtensa-esp32s3-none-elf/release"
    od, nm = (str(a.binutils / f"xtensa-esp32s3-elf-{x}") for x in ("objdump", "nm"))
    res = {"compilacion": "ok", "crates": {}}
    fallos = []
    for lib in ("libneuroyams_kernels.rlib", "libneuroyams_modelos_aot.rlib"):
        ruta = rel / lib
        if not ruta.exists():  # las dependencias solo están en deps/ con hash en el nombre
            ruta = max((rel / "deps").glob(lib.replace(".rlib", "-*.rlib")), key=lambda x: x.stat().st_mtime)
        dis = ejecutar([od, "-dr", str(ruta)]).stdout
        # Solo el código ejecutable (.text*); las constantes en .literal/.rodata no son instrucciones.
        secciones = re.split(r"\nDisassembly of section ", dis)
        texto = "\n".join(s for s in secciones if s.startswith(".text"))
        ins = len(re.findall(r"^\s+[0-9a-f]+:\t", texto, re.M))
        indef = ejecutar([nm, "-u", str(ruta)]).stdout
        hallazgos_sim = sorted(set(PROHIBIDOS.findall(indef) + PROHIBIDOS.findall(dis)))
        hallazgos_fp = sorted(set(m.strip() for m in MNEMONICOS_FP.findall(texto)))
        res["crates"][lib] = {"instrucciones_en_text": ins, "rutinas_prohibidas": hallazgos_sim,
                              "mnemonicos_fp": hallazgos_fp}
        if ins == 0:
            fallos.append(f"{lib}: no se encontró código en .text")
        if hallazgos_sim:
            fallos.append(f"{lib}: referencias prohibidas {hallazgos_sim}")
        if hallazgos_fp:
            fallos.append(f"{lib}: instrucciones de coma flotante {hallazgos_fp}")
    res["resultado"] = "ok" if not fallos else "fallo"
    res["fallos"] = fallos
    print(json.dumps(res, indent=1))
    if a.salida:
        a.salida.write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    sys.exit(1 if fallos else 0)


if __name__ == "__main__":
    main()
