"""Atribuye tiempos observados a los bloques C2f mediante identidad de nodo y aristas."""
import csv
import re
from collections import defaultdict
from pathlib import Path
from statistics import median

SALIDA = Path(__file__).resolve().parent
TRACT = SALIDA.parent / "tract"
EMPAQUETADORES = {"Im2col", "OptMatMulPack", "LazyIm2col"}


def leer(ruta):
    with ruta.open(encoding="utf-8-sig", newline="") as archivo:
        return list(csv.DictReader(archivo))


def guardar(nombre, filas):
    with (SALIDA / nombre).open("w", encoding="utf-8", newline="") as archivo:
        tabla = csv.DictWriter(archivo, fieldnames=list(filas[0]))
        tabla.writeheader()
        tabla.writerows(filas)


def bloque(nombre):
    caso = re.search(r"(?:^|/)model\.(4|6)(?:/|\.|$)", nombre)
    return int(caso.group(1)) if caso else None


def principal():
    nodos = {int(n["id"]): n for n in leer(TRACT / "grafo.csv")}
    medidas = defaultdict(dict)
    for fila in leer(TRACT / "tiempos.csv"):
        rep, nodo, ns = (int(fila[k]) for k in ("repeticion", "id", "ns"))
        if nodo in medidas[rep]:
            raise ValueError(f"Nodo {nodo} repetido en pasada {rep}")
        medidas[rep][nodo] = ns

    asignacion = {}
    detalles = []
    for i, n in nodos.items():
        b = bloque(n["nombre"])
        if not b or n["operador"] != "OptMatMul":
            continue
        asignacion[i] = (b, "multiplicacion")
        padres = [int(ref.split(".")[0]) for ref in n["entradas_id_slot"].split("|")]
        empaques = [p for p in padres if nodos[p]["operador"] in EMPAQUETADORES]
        if len(empaques) != 1:
            raise ValueError(f"Revisar ruta de empaquetado de {n['nombre']}: {padres}")
        p = empaques[0]
        if p in asignacion and asignacion[p] != (b, "empaquetado"):
            raise ValueError(f"Productor compartido entre bloques {p}")
        asignacion[p] = (b, "empaquetado")
        info = n["implementacion"]
        kernels = set(re.findall(r"(?:fma|avx512|generic)_mmm_\w+", info))
        if len(kernels) != 1:
            raise ValueError(f"Resolver despacho para {i}: {info}")
        detalles.append(dict(bloque=b, id_mmm=i, capa=n["nombre"], kernel=kernels.pop(),
                             id_pack=p, preparacion=nodos[p]["operador"],
                             otros_productores="|".join(f"{j}:{nodos[j]['operador']}" for j in padres if j != p),
                             mediana_pack_ns=median(m[p] for m in medidas.values()),
                             mediana_mmm_ns=median(m[i] for m in medidas.values())))
    for b in (4, 6):
        originales = {d["capa"].split("/Conv.")[0] for d in detalles if d["bloque"] == b}
        if len(originales) != 6:
            raise ValueError(f"Se esperaban seis convoluciones de origen para C2f {b}")
    filas = []
    for rep, tiempos in sorted(medidas.items()):
        total = sum(tiempos.values())
        for b in (4, 6):
            ids = {i for i in tiempos if bloque(nodos[i]["nombre"]) == b or asignacion.get(i, (None,))[0] == b}
            def suma(tipo):
                return sum(tiempos[i] for i in ids if asignacion.get(i) == (b, tipo))
            pack, mmm = suma("empaquetado"), suma("multiplicacion")
            subtotal = sum(tiempos[i] for i in ids)
            filas.append(dict(repeticion=rep, bloque=b, pack_ns=pack, mmm_ns=mmm,
                              resto_ns=subtotal-pack-mmm, subtotal_ns=subtotal, grafo_ns=total,
                              porcentaje_pack_en_bloque=round(100*pack/subtotal, 4),
                              porcentaje_bloque_en_grafo=round(100*subtotal/total, 4)))
    guardar("convoluciones.csv", detalles)
    guardar("muestras.csv", filas)
    resumen = []
    for b in (4, 6):
        grupo = [f for f in filas if f["bloque"] == b]
        fila = dict(bloque=b, repeticiones=len(grupo))
        for columna in list(grupo[0])[2:]:
            fila["mediana_"+columna] = median(f[columna] for f in grupo)
        resumen.append(fila)
    guardar("resumen.csv", resumen)


if __name__ == "__main__":
    principal()
