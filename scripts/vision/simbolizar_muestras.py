"""Simboliza las muestras de `firmware/muestreador-cpu` con llvm-symbolizer y el .pdb.

Entrada: muestras.tsv (t_ns, detenido_ns, pila hoja→raíz como `modulo!rva`).
Salida en <dir>:
- simbolos.csv.gz: cada dirección única del ejecutable con función y archivo:línea.
- pilas.txt.gz: pilas plegadas (formato flamegraph, raíz→hoja; recuento al final).
- hojas.csv: muestras por función hoja (tiempo propio) y su intervalo de confianza del 95 %.
- inclusivo.csv: muestras en las que la función aparece en cualquier marco (tiempo inclusivo).
- calidad.json: muestras, profundidad, pilas truncadas y su hoja, coste del muestreador.

La proporción de muestras estima la fracción de tiempo de CPU del hilo. El error estándar es
sqrt(p(1-p)/n) suponiendo muestras independientes (intervalos aleatorios); no corrige la
autocorrelación ni el sesgo de suspensión, descritos en el informe.

Las DLL del sistema se simbolizan con sus PDB públicos del servidor de símbolos de Microsoft
si están en <simbolos>/<dll>/ (copia de la DLL y su .pdb, ver ENVIRONMENT.md); si no, con la
exportación anterior más cercana, marcada con «~» porque es aproximada.

Uso: python -I scripts/vision/simbolizar_muestras.py <muestras.tsv> <ejecutable.exe> <dir> [<simbolos>]
"""
import bisect
import collections
import csv
import gzip
import json
import math
import pathlib
import re
import subprocess
import sys

SIMBOLIZADOR = "llvm-symbolizer"


def base_imagen(exe):
    """ImageBase del encabezado opcional PE32+ (offset 24 desde la firma PE)."""
    datos = pathlib.Path(exe).read_bytes()[:4096]
    pe = int.from_bytes(datos[0x3C:0x40], "little")
    assert datos[pe:pe + 4] == b"PE\0\0"
    return int.from_bytes(datos[pe + 24 + 24:pe + 24 + 32], "little")


def neutra(ruta):
    """Quita del archivo fuente las partes propias del equipo (usuario, registro de Cargo)."""
    ruta = re.sub(r"^.*[\\/]registry[\\/]src[\\/][^\\/]+[\\/]", "cargo-registry/", ruta)
    return re.sub(r"^[A-Za-z]:[\\/]+Users[\\/]+[^\\/]+[\\/]+", "~/", ruta)


def simbolizar(exe, rvas):
    base = base_imagen(exe)
    entrada = "".join(f"0x{base + r:x}\n" for r in rvas)
    out = subprocess.run([SIMBOLIZADOR, f"--obj={exe}", "--output-style=JSON", "--demangle",
                          "--no-inlines"], input=entrada, capture_output=True, text=True,
                         check=True).stdout
    res = {}
    for r, linea in zip(rvas, out.splitlines()):
        j = json.loads(linea)
        s = j["Symbol"][0] if j.get("Symbol") else {}
        res[r] = (s.get("FunctionName", "?") or "?", f'{neutra(s.get("FileName", ""))}:{s.get("Line", 0)}')
    return res


def exportaciones(dll):
    """Tabla de exportaciones de una DLL del sistema: lista ordenada (rva, nombre).

    Una dirección se atribuye a la exportación inmediatamente anterior. Es aproximado: las
    funciones internas no exportadas (p. ej. RtlpAllocateHeapInternal) quedan con el nombre
    de la exportación previa, por eso se marca con «~».
    """
    d = pathlib.Path(dll).read_bytes()
    pe = int.from_bytes(d[0x3C:0x40], "little")
    nsec = int.from_bytes(d[pe + 6:pe + 8], "little")
    opt = pe + 24
    tam_opt = int.from_bytes(d[pe + 20:pe + 22], "little")
    exp_rva = int.from_bytes(d[opt + 112:opt + 116], "little")
    secs = []
    for i in range(nsec):
        o = opt + tam_opt + 40 * i
        va, tam, raw = (int.from_bytes(d[o + k:o + k + 4], "little") for k in (12, 8, 20))
        secs.append((va, max(tam, int.from_bytes(d[o + 16:o + 20], "little")), raw))

    def off(rva):
        for va, tam, raw in secs:
            if va <= rva < va + tam:
                return rva - va + raw
        raise ValueError(rva)

    e = off(exp_rva)
    n_nom = int.from_bytes(d[e + 24:e + 28], "little")
    f_tab, n_tab, o_tab = (off(int.from_bytes(d[e + k:e + k + 4], "little")) for k in (28, 32, 36))
    res = []
    for i in range(n_nom):
        nombre_off = off(int.from_bytes(d[n_tab + 4 * i:n_tab + 4 * i + 4], "little"))
        nombre = d[nombre_off:d.index(bytes(1), nombre_off)].decode()
        ordinal = int.from_bytes(d[o_tab + 2 * i:o_tab + 2 * i + 2], "little")
        res.append((int.from_bytes(d[f_tab + 4 * ordinal:f_tab + 4 * ordinal + 4], "little"), nombre))
    return sorted(res)


def limpiar(nombre):
    """Quita el sufijo de hash de Rust (::h0123456789abcdef) para agrupar."""
    return re.sub(r"::h[0-9a-f]{16}$", "", nombre)


def main():
    tsv, exe, dir_salida = sys.argv[1:4]
    dir_simbolos = pathlib.Path(sys.argv[4]) if len(sys.argv) > 4 else None
    salida = pathlib.Path(dir_salida)
    salida.mkdir(parents=True, exist_ok=True)
    muestras, cab, pie = [], "", ""
    for l in open(tsv, encoding="utf-8"):
        if l.startswith("# muestras"):
            pie = l.strip()
        elif l.startswith("#"):
            cab = l.strip()
        else:
            t, det, pila = l.rstrip("\n").split("\t")
            muestras.append((int(t), int(det), pila.split(";") if pila else []))
    nombre_exe = pathlib.Path(exe).name
    rvas = sorted({int(m.split("!")[1], 16) for _, _, p in muestras for m in p
                   if m.startswith(nombre_exe + "!")})
    sim = simbolizar(exe, rvas)
    with gzip.open(salida / "simbolos.csv.gz", "wt", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["rva", "funcion", "linea"])
        for r in rvas:
            w.writerow([f"{r:x}", limpiar(sim[r][0]), sim[r][1]])

    tablas = {}
    # PDB oficiales de las DLL del sistema: simbolización exacta de sus funciones públicas.
    sim_dll = {}
    if dir_simbolos:
        for mod in sorted({m.split("!")[0] for _, _, p in muestras for m in p} - {nombre_exe}):
            obj = dir_simbolos / mod.lower() / mod.lower()
            if obj.exists():
                rv = sorted({int(m.split("!")[1], 16) for _, _, p in muestras for m in p
                             if m.split("!")[0] == mod})
                sim_dll[mod] = simbolizar(str(obj), rv)

    def marco(m):
        mod, rva = m.split("!")
        if mod == nombre_exe:
            return limpiar(sim[int(rva, 16)][0])
        if mod in sim_dll and sim_dll[mod][int(rva, 16)][0] not in ("?", "??"):
            return f"[{mod}]{sim_dll[mod][int(rva, 16)][0]}"
        if mod not in tablas:
            ruta = pathlib.Path("C:/Windows/System32") / mod
            try:
                tablas[mod] = exportaciones(ruta) if ruta.exists() else []
            except (ValueError, IndexError):
                tablas[mod] = []
        t = tablas[mod]
        r = int(rva, 16)
        i = bisect.bisect_right([x for x, _ in t], r) - 1
        return f"[{mod}]~{t[i][1]}" if i >= 0 else f"[{mod}]"

    n = len(muestras)
    hojas, incl, plegadas = collections.Counter(), collections.Counter(), collections.Counter()
    truncadas = collections.Counter()
    for _, _, p in muestras:
        fs = [marco(m) for m in p]
        if not fs:
            continue
        hojas[fs[0]] += 1
        for f in set(fs):
            incl[f] += 1
        if not p[-1].lower().startswith("ntdll.dll!"):
            truncadas[fs[0]] += 1
        plegadas[";".join(reversed(fs))] += 1

    def escribir(nombre, cont):
        with open(salida / nombre, "w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["funcion", "muestras", "fraccion", "ic95_inf", "ic95_sup"])
            for f, c in cont.most_common():
                p = c / n
                e = 1.96 * math.sqrt(p * (1 - p) / n)
                w.writerow([f, c, f"{p:.5f}", f"{max(0, p - e):.5f}", f"{p + e:.5f}"])

    escribir("hojas.csv", hojas)
    escribir("inclusivo.csv", incl)
    with gzip.open(salida / "pilas.txt.gz", "wt", encoding="utf-8") as fh:
        for k, c in plegadas.most_common():
            fh.write(f"{k} {c}\n")
    det = sorted(d for _, d, _ in muestras)
    prof = [len(p) for _, _, p in muestras]
    calidad = dict(cabecera=cab, pie=pie, muestras=n,
                   detenido_mediana_us=det[n // 2] / 1e3, detenido_p95_us=det[int(0.95 * n)] / 1e3,
                   profundidad_mediana=sorted(prof)[n // 2],
                   pilas_truncadas=sum(truncadas.values()),
                   hojas_de_pilas_truncadas=truncadas.most_common(10))
    (salida / "calidad.json").write_text(json.dumps(calidad, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in calidad.items() if k != "hojas_de_pilas_truncadas"}, ensure_ascii=False))
    for f, c in truncadas.most_common(6):
        print("truncada", c, f[:120])


if __name__ == "__main__":
    main()
