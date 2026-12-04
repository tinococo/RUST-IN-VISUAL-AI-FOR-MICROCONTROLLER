"""Compara dos ejecutables PE32+ byte a byte y atribuye cada diferencia a su estructura.

Uso: python comparar_pe.py <historico.exe> <reconstruido.exe> [salida.txt]

Objetivo: decidir si la reconstrucción del ejecutable Rust reproduce el código
máquina del binario histórico aunque el SHA-256 del archivo completo difiera.
Solo usa la biblioteca estándar: el formato PE se decodifica manualmente.
"""
import hashlib
import struct
import sys
from pathlib import Path

TIPOS_DEBUG = {2: "CODEVIEW", 12: "VC_FEATURE", 13: "POGO", 14: "ILTCG",
               16: "REPRO", 20: "EX_DLLCHARACTERISTICS"}


def leer_pe(datos):
    """Devuelve cabeceras, secciones y entradas del directorio de depuración."""
    pe = struct.unpack_from("<I", datos, 0x3C)[0]
    assert datos[pe:pe + 4] == b"PE\0\0", "firma PE ausente"
    n_secciones, = struct.unpack_from("<H", datos, pe + 6)
    marca_tiempo, = struct.unpack_from("<I", datos, pe + 8)
    tam_opcional, = struct.unpack_from("<H", datos, pe + 20)
    opcional = pe + 24
    assert struct.unpack_from("<H", datos, opcional)[0] == 0x20B, "se esperaba PE32+"
    checksum_off = opcional + 64
    rva_debug, tam_debug = struct.unpack_from("<II", datos, opcional + 112 + 6 * 8)
    secciones = []
    for i in range(n_secciones):
        base = opcional + tam_opcional + 40 * i
        nombre = datos[base:base + 8].rstrip(b"\0").decode("ascii", "replace")
        vtam, vdir, tam_crudo, ptr_crudo = struct.unpack_from("<IIII", datos, base + 8)
        secciones.append(dict(nombre=nombre, vdir=vdir, vtam=vtam, ini=ptr_crudo, fin=ptr_crudo + tam_crudo))

    def rva_a_offset(rva):
        for s in secciones:
            if s["vdir"] <= rva < s["vdir"] + max(s["vtam"], s["fin"] - s["ini"]):
                return s["ini"] + rva - s["vdir"]
        raise ValueError(hex(rva))

    regiones = [("cabecera.COFF.TimeDateStamp", pe + 8, pe + 12),
                ("cabecera.Optional.CheckSum", checksum_off, checksum_off + 4)]
    entradas = []
    if tam_debug:
        dir_off = rva_a_offset(rva_debug)
        regiones.append(("directorio_debug", dir_off, dir_off + tam_debug))
        for k in range(tam_debug // 28):
            (_, ts, _, _, tipo, tam, _, ptr) = struct.unpack_from("<IIHHIIII", datos, dir_off + 28 * k)
            nombre = TIPOS_DEBUG.get(tipo, f"tipo_{tipo}")
            entrada = dict(tipo=nombre, timestamp=ts, tam=tam, ptr=ptr)
            if nombre == "CODEVIEW" and datos[ptr:ptr + 4] == b"RSDS":
                entrada["guid"] = datos[ptr + 4:ptr + 20].hex()
                entrada["age"] = struct.unpack_from("<I", datos, ptr + 20)[0]
                entrada["pdb"] = datos[ptr + 24:ptr + tam].split(b"\0")[0].decode("utf-8", "replace")
            entradas.append(entrada)
            regiones.append((f"datos_debug.{nombre}", ptr, ptr + tam))
    return dict(marca_tiempo=marca_tiempo, secciones=secciones, debug=entradas, regiones=regiones)


def rangos_distintos(a, b, union=8):
    """Agrupa los offsets distintos en rangos; une huecos menores que `union` bytes."""
    rangos = []
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y:
            if rangos and i - rangos[-1][1] <= union:
                rangos[-1][1] = i + 1
            else:
                rangos.append([i, i + 1])
    return rangos


def clasificar(offset, pe):
    for nombre, ini, fin in pe["regiones"]:
        if ini <= offset < fin:
            return nombre
    for s in pe["secciones"]:
        if s["ini"] <= offset < s["fin"]:
            return f"seccion{s['nombre']}"
    return "fuera_de_secciones"


def principal():
    ruta_a, ruta_b = Path(sys.argv[1]), Path(sys.argv[2])
    a, b = ruta_a.read_bytes(), ruta_b.read_bytes()
    pa, pb = leer_pe(a), leer_pe(b)
    lineas = [f"A (histórico):    {ruta_a.name} {len(a)} B sha256={hashlib.sha256(a).hexdigest()}",
              f"B (reconstruido): {ruta_b.name} {len(b)} B sha256={hashlib.sha256(b).hexdigest()}",
              f"MISMO_TAMANO: {len(a) == len(b)}"]
    if len(a) != len(b):
        lineas.append("Tamaños distintos: no se compara byte a byte.")
    else:
        lineas.append("")
        lineas.append("seccion,tamano_B,sha256_A,sha256_B,identica")
        for sa, sb in zip(pa["secciones"], pb["secciones"]):
            ha = hashlib.sha256(a[sa["ini"]:sa["fin"]]).hexdigest()
            hb = hashlib.sha256(b[sb["ini"]:sb["fin"]]).hexdigest()
            lineas.append(f"{sa['nombre']},{sa['fin'] - sa['ini']},{ha[:16]},{hb[:16]},{ha == hb}")
        rangos = rangos_distintos(a, b)
        total = sum(1 for x, y in zip(a, b) if x != y)
        por_clase = {}
        for ini, fin in rangos:
            clase = clasificar(ini, pa)
            por_clase.setdefault(clase, [0, 0])
            por_clase[clase][0] += 1
            por_clase[clase][1] += sum(1 for i in range(ini, fin) if a[i] != b[i])
        lineas += ["", f"BYTES_DISTINTOS: {total}", f"RANGOS_DISTINTOS: {len(rangos)}",
                   "clase,rangos,bytes_distintos"]
        lineas += [f"{c},{n},{bts}" for c, (n, bts) in sorted(por_clase.items())]
        lineas.append("")
        lineas.append("Primeros rangos (offset_inicio,offset_fin,clase):")
        lineas += [f"0x{i:08x},0x{f:08x},{clasificar(i, pa)}" for i, f in rangos[:20]]
    lineas.append("")
    for etiqueta, pe in (("A", pa), ("B", pb)):
        lineas.append(f"{etiqueta}.COFF.TimeDateStamp=0x{pe['marca_tiempo']:08x}")
        for e in pe["debug"]:
            extra = "".join(f" {k}={e[k]}" for k in ("guid", "age", "pdb") if k in e)
            lineas.append(f"{etiqueta}.debug {e['tipo']} timestamp=0x{e['timestamp']:08x} tam={e['tam']}{extra}")
    texto = "\n".join(lineas) + "\n"
    if len(sys.argv) > 3:
        Path(sys.argv[3]).write_text(texto, encoding="utf-8")
    print(texto)


if __name__ == "__main__":
    principal()
