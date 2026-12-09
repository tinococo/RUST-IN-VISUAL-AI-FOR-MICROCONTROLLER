"""Lectura estática de un modelo .espdl de ESP-DL (sin ejecutarlo).

Uso:
    python -I scripts/vision/leer_espdl.py <modelo.espdl> [--salida <dir>]

El formato .espdl (cabecera «EDL2» + FlatBuffer) sigue el esquema público
esp-dl/fbs_loader/espdl.fbs de espressif/esp-dl (commit 28b6fa8 copiado en
upstream/esp-dl-pedestrian-detect/espdl.fbs). El script no usa código
generado por flatc: lee las tablas con la API genérica `flatbuffers.Table`,
con los índices de campo del esquema (vtable = 4 + 2 * índice; un campo
union ocupa dos índices, tipo y valor).

Salida: histograma de operadores, entradas y salidas con su forma, número de
parámetros (producto de las dimensiones de los inicializadores) y bytes de
raw_data. Para los nodos Conv con forma de salida conocida en value_info se
calculan MAC nominales = elementos de salida * (Cin/grupo * kh * kw), usando
el número de elementos del peso y Cout = última dimensión de la salida NHWC; si la forma no se puede
interpretar, el MAC del nodo queda vacío y se cuenta aparte.
Es lectura del archivo, no medición en la placa.
"""
import argparse
import collections
import csv
import hashlib
import json
import struct
import sys
from pathlib import Path

import flatbuffers
from flatbuffers.table import Table

TIPOS = {0: "UNDEFINED", 1: "FLOAT", 2: "UINT8", 3: "INT8", 4: "UINT16", 5: "INT16", 6: "INT32",
         7: "INT64", 9: "BOOL", 10: "FLOAT16", 11: "DOUBLE", 12: "UINT32", 13: "UINT64"}


def vt(i):
    return 4 + 2 * i


class T:
    """Envoltorio mínimo de una tabla FlatBuffers."""

    def __init__(self, buf, pos):
        self.t = Table(buf, pos)

    def _off(self, i):
        return self.t.Offset(vt(i))

    def cadena(self, i):
        o = self._off(i)
        return self.t.String(o + self.t.Pos).decode("utf-8", "replace") if o else None

    def escalar(self, i, fmt, defecto=0):
        o = self._off(i)
        if not o:
            return defecto
        return struct.unpack_from("<" + fmt, self.t.Bytes, self.t.Pos + o)[0]

    def tabla(self, i):
        o = self._off(i)
        return T(self.t.Bytes, self.t.Indirect(o + self.t.Pos)) if o else None

    def struct_pos(self, i):
        o = self._off(i)
        return self.t.Pos + o if o else None

    def _vec(self, i):
        o = self._off(i)
        if not o:
            return None, 0
        return self.t.Vector(o), self.t.VectorLen(o)

    def tablas(self, i):
        ini, n = self._vec(i)
        return [T(self.t.Bytes, self.t.Indirect(ini + 4 * k)) for k in range(n)] if ini is not None else []

    def cadenas(self, i):
        ini, n = self._vec(i)
        return [self.t.String(ini + 4 * k).decode("utf-8", "replace") for k in range(n)] if ini is not None else []

    def escalares(self, i, fmt, tam):
        ini, n = self._vec(i)
        return [struct.unpack_from("<" + fmt, self.t.Bytes, ini + tam * k)[0] for k in range(n)] if ini is not None else []

    def longitud(self, i):
        return self._vec(i)[1]


def forma_valueinfo(vi):
    ti = vi.tabla(1)  # value_info_type
    if ti is None or ti.escalar(0, "B") != 1:  # union TypeInfoValue: 1 = tensor_type
        return None, None
    tts = ti.tabla(1)
    tipo = TIPOS.get(tts.escalar(0, "i"), "?")
    forma = tts.tabla(1)
    dims = [] if forma is None else [d.tabla(0).escalar(1, "q") if d.tabla(0) else None for d in forma.tablas(0)]
    return tipo, dims


def principal():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("modelo", type=Path)
    p.add_argument("--salida", type=Path)
    a = p.parse_args()
    datos = a.modelo.read_bytes()
    if datos[:4] != b"EDL2":
        sys.exit("cabecera distinta de EDL2: archivo cifrado o de otra versión")
    cifrado, tam = struct.unpack_from("<II", datos, 4)
    if cifrado:
        sys.exit(f"modelo cifrado (campo={cifrado}); no se puede leer")
    buf = bytearray(datos[16:16 + tam])
    raiz = flatbuffers.encode.Get(flatbuffers.packer.uoffset, buf, 0)
    modelo = T(buf, raiz)
    grafo = modelo.tabla(7)
    nodos = grafo.tablas(0)
    inits = grafo.tablas(2)
    formas = {}
    for k in (4, 5, 6):  # input, output, value_info
        for vi in grafo.tablas(k):
            formas[vi.cadena(0)] = forma_valueinfo(vi)
    pesos = {}
    params = 0
    bytes_raw = 0
    tipos_pesos = collections.Counter()
    for t in inits:
        dims = t.escalares(0, "q", 8)
        n = 1
        for d in dims:
            n *= d
        params += n
        bytes_raw += 16 * t.longitud(8)
        tipos_pesos[TIPOS.get(t.escalar(1, "i"), "?")] += 1
        pesos[t.cadena(6)] = dims
    hist = collections.Counter()
    filas = []
    mac_total, conv_sin_mac = 0, 0
    for idx, n in enumerate(nodos):
        op = n.cadena(3)
        hist[op] += 1
        ent, sal = n.cadenas(0), n.cadenas(1)
        attrs = {}
        for at in n.tablas(5):
            nombre, tipo = at.cadena(0), at.escalar(3, "i")
            if tipo == 2:
                pos = at.struct_pos(5)
                attrs[nombre] = struct.unpack_from("<q", at.t.Bytes, pos)[0] if pos is not None else None
            elif tipo == 7:
                attrs[nombre] = at.escalares(11, "q", 8)
            elif tipo == 1:
                pos = at.struct_pos(4)
                attrs[nombre] = struct.unpack_from("<f", at.t.Bytes, pos)[0] if pos is not None else None
            elif tipo == 3:
                ini, ln = at._vec(6)
                attrs[nombre] = bytes(at.t.Bytes[ini:ini + ln]).decode("utf-8", "replace") if ini else ""
        forma_sal = formas.get(sal[0], (None, None))[1] if sal else None
        mac = None
        if op == "Conv" and len(ent) > 1 and ent[1] in pesos and forma_sal and None not in forma_sal:
            w = pesos[ent[1]]
            ks = attrs.get("kernel_shape")
            if ks and len(w) == 4:
                # ESP-DL guarda las activaciones en NHWC (la entrada es [1, 224, 224, 3]): Cout es la
                # última dimensión de la salida. La disposición del peso no se supone: Cin/g se obtiene
                # como producto(w) / (Cout * kh * kw).
                cout = forma_sal[-1] if len(forma_sal) == 4 else None
                if cout:
                    cin_por_grupo = (w[0] * w[1] * w[2] * w[3]) // (cout * ks[0] * ks[1])
                    elems = 1
                    for d in forma_sal:
                        elems *= d
                    mac = elems * cin_por_grupo * ks[0] * ks[1]
        if op == "Conv":
            if mac is None:
                conv_sin_mac += 1
            else:
                mac_total += mac
        filas.append(dict(paso=idx + 1, operador=op, nombre=n.cadena(2), entradas=";".join(ent), salidas=";".join(sal),
                          forma_salida=forma_sal, atributos=json.dumps(attrs, ensure_ascii=False), MAC=mac))
    resumen = dict(
        archivo=str(a.modelo), sha256=hashlib.sha256(datos).hexdigest(), bytes_archivo=len(datos),
        productor=modelo.cadena(2), version_productor=modelo.cadena(3), ir_version=modelo.escalar(0, "i"),
        nodos=len(nodos), histograma=dict(hist.most_common()),
        entradas={vi.cadena(0): forma_valueinfo(vi) for vi in grafo.tablas(4)},
        salidas={vi.cadena(0): forma_valueinfo(vi) for vi in grafo.tablas(5)},
        inicializadores=len(inits), parametros=params, bytes_raw_data=bytes_raw, tipos_inicializadores=dict(tipos_pesos),
        MAC_conv=mac_total, conv_sin_MAC=conv_sin_mac,
        metadatos={e.cadena(0): e.cadena(1) for e in modelo.tablas(8)},
    )
    print(json.dumps(resumen, indent=2, ensure_ascii=False))
    if a.salida:
        a.salida.mkdir(parents=True, exist_ok=True)
        (a.salida / "resumen.json").write_text(json.dumps(resumen, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        with open(a.salida / "nodos.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(filas[0]))
            w.writeheader()
            w.writerows(filas)


if __name__ == "__main__":
    principal()
