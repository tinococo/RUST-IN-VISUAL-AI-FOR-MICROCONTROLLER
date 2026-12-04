"""Cruza el grafo de Tract con los nombres y salidas del ONNX documentado en el PR 44."""
import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median


def leer(ruta):
    with ruta.open(encoding="utf-8", newline="") as archivo:
        return list(csv.DictReader(archivo))


def escribir(ruta, columnas, filas):
    with ruta.open("w", encoding="utf-8", newline="") as archivo:
        tabla = csv.writer(archivo)
        tabla.writerow(columnas)
        tabla.writerows(filas)


def principal():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("nodos_onnx", type=Path)
    parser.add_argument("directorio_tract", type=Path)
    args = parser.parse_args()
    destino = args.directorio_tract
    onnx = leer(args.nodos_onnx)
    grafo = leer(destino / "grafo.csv")
    referencias = {nombre: n["paso"] for n in onnx for nombre in json.loads(n["salidas"])}
    ordenados = sorted(onnx, key=lambda n: len(n["nombre"]), reverse=True)
    filas = []
    for n in grafo:
        etiqueta = [referencias[x] for x in n["etiquetas"].split("|") if x in referencias]
        # Prefijo delimitado: el nodo puede proceder de una especialización de Tract.
        ancestro = next((o for o in ordenados if n["nombre"] == o["nombre"]
                         or n["nombre"].startswith(o["nombre"] + ".")), None)
        filas.append([n["id"], n["nombre"], n["operador"], "|".join(etiqueta),
                      ancestro["paso"] if ancestro else "", ancestro["nombre"] if ancestro else ""])
    escribir(destino / "correspondencias.csv",
             ["id_tract", "nombre_tract", "op_tract", "pasos_por_etiqueta_onnx",
              "paso_por_prefijo_nombre", "nombre_onnx_por_prefijo"], filas)
    muestras = defaultdict(list)
    for r in leer(destino / "tiempos.csv"):
        muestras[r["id"]].append(int(r["ns"]))
    nodos = {x["id"]: x for x in grafo}
    escribir(destino / "perfil_nodos.csv", ["id", "nombre", "operador", "n", "min_ns", "mediana_ns", "max_ns"],
             ([i, nodos[i]["nombre"], nodos[i]["operador"], len(v), min(v), median(v), max(v)]
              for i, v in muestras.items()))
    buffers = {x["nombre"]: x for x in leer(destino / "buffers.csv")}
    sig = buffers["/model.0/act/Sigmoid"]
    mul = buffers["/model.0/act/Mul"]
    x, s = sig["entradas_direccion_bytes"], sig["salidas_direccion_bytes"]
    y = mul["salidas_direccion_bytes"]
    assert mul["entradas_direccion_bytes"].split("|") == [x, s]
    bytes_accesibles = sum(int(v.split(":")[1]) for v in set((x, s, y)))
    print(f"Nodos ONNX {len(onnx)}, grafo Tract {len(grafo)}, evaluados {len(muestras)}.")
    print(f"Salidas con etiqueta ONNX preservada: {sum(bool(f[3]) for f in filas)} nodos Tract.")
    print(f"Nodos Tract con correspondencia nominal: {sum(bool(f[4]) for f in filas)}.")
    print(f"SiLU, direcciones únicas {len(set((x,s,y)))}, bytes en sus interfaces {bytes_accesibles}, Mul reutiliza Conv: {y == x}.")
    print("Operadores del grafo optimizado:", dict(Counter(n["operador"] for n in grafo)))


if __name__ == "__main__":
    principal()
