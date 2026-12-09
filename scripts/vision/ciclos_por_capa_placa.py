"""Ciclos por MAC medidos en el ESP32-S3, por capa y por ruta de ESP-NN (Fase I, 3chan).

Uso (cualquier Python 3 con la biblioteca estándar):
    python -I scripts/vision/ciclos_por_capa_placa.py \
        --operadores results/fases/fase1/fase1-3chan-placa/operadores.csv \
        --rutas results/runtime/kernels-esp-nn/rutas-por-capa.csv \
        --rutas results/fases/fase1/fase1-3chan/kernels-esp-nn/rutas-por-capa.csv \
        --salida results/fases/fase1/fase1-3chan-placa

Une el perfil por operador medido en la placa (mediana en caliente, `ciclos_mediana`)
con el despacho estático del PR #61 (`rutas-por-capa.csv`: ruta, clase y fracción de
MAC en C escalar por capa). El índice del perfil es `paso - 1`; la unión se comprueba
operador a operador y se aborta ante cualquier desajuste.

`results/fases/fase1/fase1-3chan/kernels-esp-nn/rutas-por-capa.csv` (ColabNAS y Wake Vision de la
comunidad) está en el PR #76. Sin ese archivo, esos modelos se omiten y se avisa.

Escribe:
- ciclos-por-capa.csv: una fila por capa con MAC (CONV_2D, DEPTHWISE_CONV_2D,
  FULLY_CONNECTED y ADD con ruta).
- ciclos-por-ruta.csv: por modelo y ruta, capas, MAC, ciclos, ciclos/MAC agregados y
  fracción de los ciclos de todos los operadores del perfil.
Los ciclos son medidos; la ruta y la clase son predicciones de la lectura de código.
"""
import argparse
import csv
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path


def leer(ruta):
    with open(ruta, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--operadores", required=True)
    ap.add_argument("--rutas", action="append", required=True)
    ap.add_argument("--salida", required=True)
    a = ap.parse_args()

    perfil = defaultdict(dict)
    total = defaultdict(float)
    for r in leer(a.operadores):
        perfil[r["modelo"]][int(r["indice"])] = r
        total[r["modelo"]] += float(r["ciclos_mediana"])

    rutas = {}
    for ruta in a.rutas:
        if not Path(ruta).is_file():
            print(f"AVISO: no existe {ruta}; se omiten sus modelos", file=sys.stderr)
            continue
        for r in leer(ruta):
            if r["paso"] == "TOTAL" or not r["MAC"]:
                continue
            rutas.setdefault((r["modelo"], int(r["paso"])), r)

    capas = []
    for (modelo, paso), r in sorted(rutas.items()):
        if modelo not in perfil:
            continue
        p = perfil[modelo].get(paso - 1)
        if p is None or p["op"] != r["operador"]:
            sys.exit(f"{modelo} paso {paso}: el perfil tiene {p and p['op']}, el despacho {r['operador']}")
        mac, ciclos = int(r["MAC"]), float(p["ciclos_mediana"])
        capas.append(dict(modelo=modelo, configuracion=p["configuracion"], paso=paso, operador=r["operador"],
                          entrada=r["entrada"], salida=r["salida"], kernel=r["kernel"], stride=r["stride"],
                          MAC=mac, ruta=r["ruta"], clase=r["clase"],
                          fraccion_mac_c_escalar=r["fraccion_mac_c_escalar"],
                          ciclos_mediana=round(ciclos), ciclos_por_MAC=round(ciclos / mac, 4) if mac else "",
                          fraccion_ciclos_invoke=round(ciclos / total[modelo], 4)))
    sin_unir = sorted(set(perfil) - {c["modelo"] for c in capas})
    if sin_unir:
        print("AVISO: modelos del perfil sin despacho:", ", ".join(sin_unir), file=sys.stderr)

    agregado = defaultdict(lambda: dict(capas=0, MAC=0, ciclos=0.0, cpm=[]))
    for c in capas:
        g = agregado[(c["modelo"], c["configuracion"], c["ruta"], c["clase"])]
        g["capas"] += 1
        g["MAC"] += c["MAC"]
        g["ciclos"] += c["ciclos_mediana"]
        if c["ciclos_por_MAC"] != "":
            g["cpm"].append(c["ciclos_por_MAC"])
    por_ruta = [dict(modelo=m, configuracion=cf, ruta=ru, clase=cl, capas=g["capas"], MAC=g["MAC"],
                     ciclos=round(g["ciclos"]),
                     ciclos_por_MAC_agregado=round(g["ciclos"] / g["MAC"], 4) if g["MAC"] else "",
                     ciclos_por_MAC_mediana_capas=round(st.median(g["cpm"]), 4) if g["cpm"] else "",
                     fraccion_ciclos_invoke=round(g["ciclos"] / total[m], 4))
                for (m, cf, ru, cl), g in sorted(agregado.items())]

    destino = Path(a.salida)
    for nombre, filas in (("ciclos-por-capa.csv", capas), ("ciclos-por-ruta.csv", por_ruta)):
        with open(destino / nombre, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(filas[0]))
            w.writeheader()
            w.writerows(filas)
    print(f"{len(capas)} capas de {len({c['modelo'] for c in capas})} modelos; {len(por_ruta)} filas por ruta")


if __name__ == "__main__":
    main()
