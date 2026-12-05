"""Desensambla funciones de un ejecutable PE con su PDB y superpone las muestras de CPU.

Pasos:
1. `llvm-pdbutil dump --publics` da la dirección de cada símbolo público; el final de una
   función se toma como el inicio del siguiente símbolo de la misma sección (cota superior: puede
   incluir relleno de alineación).
2. Capstone (entorno .reverse-venv) desensambla ese rango por recorrido recursivo: parte de la
   entrada, de cada dirección muestreada (el contador de programa siempre es un límite de
   instrucción) y de los destinos de salto directos, y sigue el flujo hasta un salto
   incondicional o un `ret`. Un barrido lineal (`llvm-objdump`) se desalinea en estos kernels
   porque contienen tablas de salto incrustadas en `.text`. Resultado en <dir>/<función>.s.
3. Se clasifican las instrucciones (FMA, difusiones, cargas y almacenamientos vectoriales,
   prefetch, saltos) y se identifican los bucles por los saltos hacia atrás.
4. Si se da un muestras.tsv, se cuentan las muestras cuya hoja cae en cada instrucción. En un
   muestreo por interrupción la dirección registrada es la de la instrucción que iba a retirarse
   (sesgo o «skid»): las muestras se acumulan en la instrucción siguiente a la que espera.

Uso: python -I scripts/vision/desensamblar_kernels.py <exe> <pdb> <dir> <muestras.tsv|-> <símbolo>...
"""
import collections
import csv
import pathlib
import re
import subprocess
import sys

CLASES = [
    ("fma", re.compile(r"^vfn?m(add|sub)\d+[ps][sd]")),
    ("difusion", re.compile(r"^vbroadcast|^vpbroadcast")),
    ("carga_vec", re.compile(r"^vmov(aps|ups|apd|upd|dqa|dqu)\s+[xyz]mm\d+, ")),
    ("almacen_vec", re.compile(r"^vmov(aps|ups|apd|upd|dqa|dqu)\s+(xmmword|ymmword|zmmword) ptr")),
    ("aritmetica_vec", re.compile(r"^v(add|sub|mul|div|max|min|and|or|xor|blend|cmp|round|cvt|sqrt|rcp|perm|shuf|unpck|insert|extract)")),
    ("prefetch", re.compile(r"^prefetch")),
    ("salto", re.compile(r"^j[a-z]+\s")),
    ("llamada", re.compile(r"^call")),
]


def publicos(pdb):
    out = subprocess.run(["llvm-pdbutil", "dump", "--publics", pdb], capture_output=True, text=True).stdout
    res, nombre = [], None
    for l in out.splitlines():
        m = re.search(r"S_PUB32 \[size = \d+\] `(.+)`", l)
        if m:
            nombre = m.group(1)
            continue
        m = re.search(r"addr = (\d{4}):(\d+)", l)
        if m and nombre:
            res.append((int(m.group(1)), int(m.group(2)), nombre))
            nombre = None
    return res


def secciones(pdb):
    out = subprocess.run(["llvm-pdbutil", "dump", "--section-headers", pdb], capture_output=True, text=True).stdout
    va = {}
    for bloque in out.split("SECTION HEADER #")[1:]:
        n = int(bloque.split()[0])
        m = re.search(r"\n\s*([0-9A-F]+) virtual address", bloque)
        va[n] = int(m.group(1), 16)
    return va


def bytes_rva(exe, rva, n):
    """Lee n bytes del archivo PE a partir de una RVA (tabla de secciones)."""
    d = pathlib.Path(exe).read_bytes()
    pe = int.from_bytes(d[0x3C:0x40], "little")
    nsec = int.from_bytes(d[pe + 6:pe + 8], "little")
    tam_opt = int.from_bytes(d[pe + 20:pe + 22], "little")
    for i in range(nsec):
        o = pe + 24 + tam_opt + 40 * i
        va, tam, raw = (int.from_bytes(d[o + k:o + k + 4], "little") for k in (12, 8, 20))
        if va <= rva < va + tam:
            return d[raw + rva - va:raw + rva - va + n]
    raise ValueError(hex(rva))


def recorrido_recursivo(exe, a, fin, semillas):
    """Desensamblado por recorrido recursivo con Capstone; devuelve [(rva, texto)] ordenado."""
    import capstone
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    codigo = bytes_rva(exe, a, fin - a)
    vistas, pendientes = {}, [a] + sorted(semillas)
    while pendientes:
        pc = pendientes.pop()
        while a <= pc < fin and pc not in vistas:
            ins = next(md.disasm(codigo[pc - a:pc - a + 16], pc), None)
            if ins is None:
                break
            texto = f"{ins.mnemonic}	{ins.op_str}".strip()
            vistas[pc] = texto
            if ins.mnemonic.startswith("j") or ins.mnemonic == "call":
                try:
                    destino = int(ins.op_str, 16)
                    if a <= destino < fin and ins.mnemonic != "call":
                        pendientes.append(destino)
                except ValueError:
                    pass  # salto indirecto (tabla de saltos): lo cubren las semillas muestreadas
            if ins.mnemonic in ("jmp", "ret", "int3", "ud2"):
                break
            pc += ins.size
    return sorted(vistas.items())


def base_imagen(exe):
    d = pathlib.Path(exe).read_bytes()[:4096]
    pe = int.from_bytes(d[0x3C:0x40], "little")
    return int.from_bytes(d[pe + 48:pe + 56], "little")


def main():
    exe, pdb, dir_salida, tsv = sys.argv[1:5]
    simbolos = sys.argv[5:]
    salida = pathlib.Path(dir_salida)
    salida.mkdir(parents=True, exist_ok=True)
    va = secciones(pdb)
    pubs = sorted((va[s] + o, n) for s, o, n in publicos(pdb) if s in va)
    inicio = {n: a for a, n in pubs}
    base = base_imagen(exe)
    nombre_exe = pathlib.Path(exe).name
    hojas = collections.Counter()
    total = 0
    if tsv != "-":
        for l in open(tsv, encoding="utf-8"):
            if l.startswith("#"):
                continue
            partes = l.rstrip("\n").split("\t")
            total += 1
            if len(partes) == 3 and partes[2].startswith(nombre_exe + "!"):
                hojas[int(partes[2].split(";")[0].split("!")[1], 16)] += 1
    filas = []
    for s in simbolos:
        a = inicio[s]
        fin = next(x for x, _ in pubs if x > a)
        instr = recorrido_recursivo(exe, a, fin, [r for r in hojas if a <= r < fin])
        clases = collections.Counter()
        for _, t in instr:
            clases[next((c for c, r in CLASES if r.match(t)), "otra")] += 1
        bucles = []
        for d, t in instr:
            m = re.match(r"^j[a-z]+\s+0x([0-9a-f]+)$", t)
            if m and int(m.group(1), 16) <= d:
                bucles.append((int(m.group(1), 16), d))
        muestras_f = sum(c for r, c in hojas.items() if a <= r < fin)
        with open(salida / f"{s}.s", "w", encoding="utf-8") as fh:
            for d, t in instr:
                fh.write(f"{d:08x} {hojas.get(d, 0):6d}  {t}\n")
        # Bucle más caliente: el de mayor densidad de muestras (muestras por byte), que en
        # bucles anidados selecciona el más interno con trabajo real.
        def densidad(b):
            return sum(c for r, c in hojas.items() if b[0] <= r <= b[1]) / (b[1] - b[0] + 1)
        mejor = max(bucles, key=densidad, default=None)
        info = {}
        if mejor:
            cuerpo = [(d, t) for d, t in instr if mejor[0] <= d <= mejor[1]]
            cc = collections.Counter(next((c for c, r in CLASES if r.match(t)), "otra") for _, t in cuerpo)
            info = dict(bucle_caliente=f"{mejor[0]:x}-{mejor[1]:x}", bucle_instr=len(cuerpo),
                        bucle_fma=cc["fma"], bucle_difusion=cc["difusion"], bucle_carga_vec=cc["carga_vec"],
                        bucle_almacen_vec=cc["almacen_vec"], bucle_prefetch=cc["prefetch"],
                        bucle_muestras=sum(c for r, c in hojas.items() if mejor[0] <= r <= mejor[1]))
        filas.append(dict(funcion=s, rva=f"{a:x}", bytes=fin - a, instrucciones=len(instr),
                          muestras=muestras_f, fraccion=f"{muestras_f / total:.4f}" if total else "",
                          bucles=len(bucles), **{f"n_{c}": clases[c] for c, _ in CLASES}, **info))
        print(filas[-1])
    campos = sorted({k for f in filas for k in f}, key=lambda k: list(filas[0]).index(k) if k in filas[0] else 99)
    with open(salida / "kernels.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=campos)
        w.writeheader()
        w.writerows(filas)


if __name__ == "__main__":
    main()
