"""Extrae los símbolos públicos CodeView del PDB de MSVC y cruza el GUID con el PE."""
from pathlib import Path
from struct import unpack_from
import argparse
import csv
import hashlib

def simbolos(exe, pdb):
    pe, data = exe.read_bytes(), pdb.read_bytes()
    u32 = lambda b, i: unpack_from("<I", b, i)[0]
    page, _, _, size, _, root = unpack_from("<6I", data, 32)
    paginas = lambda n: (n + page - 1) // page
    def stream(indices, n):
        return b"".join(data[i*page:(i+1)*page] for i in indices)[:n]
    def indices(b, i, n):
        return unpack_from(f"<{n}I", b, i)
    directorio = stream(indices(data, root*page, paginas(size)), size)
    cantidad = u32(directorio, 0)
    tamanos = indices(directorio, 4, cantidad)
    pos = 4 + 4*cantidad
    lista = []
    for tam in tamanos:
        n = 0 if tam == 0xffffffff else paginas(tam)
        lista.append(indices(directorio, pos, n))
        pos += 4*n
    def obtener(i):
        return stream(lista[i], tamanos[i])
    info = obtener(1)
    assert b"RSDS"+info[12:28]+info[8:12] in pe, "El PDB no corresponde al PE"
    dbi = obtener(3)
    registros = obtener(unpack_from("<H", dbi, 20)[0])
    hdr = u32(pe, 60)
    nsec = unpack_from("<H", pe, hdr+6)[0]
    opt = unpack_from("<H", pe, hdr+20)[0]
    sec = hdr+24+opt
    rvas = [u32(pe, sec+40*j+12) for j in range(nsec)]
    base = unpack_from("<Q", pe, hdr+24+24)[0]
    pos = 0
    while pos < len(registros):
        largo, tipo = unpack_from("<HH", registros, pos)
        if tipo == 0x110e:
            _, off, seg = unpack_from("<IIH", registros, pos+4)
            nombre = registros[pos+14:pos+2+largo].split(b"\0")[0].decode(errors="replace")
            if nombre.startswith(("fma_", "avx512_", "tract_fma_", "tract_avx512_")):
                yield nombre, hex(base+rvas[seg-1]+off)
        pos += largo+2

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("release", type=Path)
    p.add_argument("salida", type=Path)
    args = p.parse_args()
    exe = args.release / "tinyissimo-tract.exe"
    pdb = args.release / "tinyissimo_tract.pdb"
    pares = sorted(simbolos(exe, pdb))
    assert pares, "Sin símbolos SIMD"
    with args.salida.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["simbolo", "direccion_preferida"])
        w.writerows(pares)
    for path in (exe,pdb):
        print(path.name, hashlib.sha256(path.read_bytes()).hexdigest())
