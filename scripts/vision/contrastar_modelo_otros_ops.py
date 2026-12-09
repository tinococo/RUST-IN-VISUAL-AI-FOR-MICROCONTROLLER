"""Contrasta el modelo ciego de los operadores no convolucionales de ESP-NN con la placa (Fase I, 3chan).

Uso (Python 3, biblioteca estándar), desde la raíz del repositorio:
    python -I scripts/vision/contrastar_modelo_otros_ops.py \
        --medido results/fases/fase1/fase1-3chan-placa/operadores.csv \
        --modelo results/fases/fase1/fase1-rutas-dw/modelo-ciclos-ciego-otros-ops.csv --salida results/fases/fase1/fase1-rutas-dw

El modelo se registró antes del contraste (commit 02bdb28) y aquí no se ajusta ninguna constante.
Une por (configuracion, modelo, indice), exige que el operador coincida y compara la mediana
caliente medida (`ciclos_mediana`) con [ciclos_min, ciclos_max]. Escribe
contraste-placa-otros-ops.csv (por operador) y contraste-placa-otros-ops-resumen.csv
(por operador, ruta y configuración, sumando ciclos).
"""
import argparse
import csv
from collections import defaultdict
from pathlib import Path


def escribir(ruta, filas):
    with open(ruta, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)


def posicion(c, lo, hi):
    return "dentro" if lo <= c <= hi else ("por_debajo" if c < lo else "por_encima")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--medido", required=True)
    ap.add_argument("--modelo", required=True)
    ap.add_argument("--salida", required=True, type=Path)
    a = ap.parse_args()
    med = {(r["configuracion"], r["modelo"], r["indice"]): r
           for r in csv.DictReader(open(a.medido, encoding="utf-8"))}
    out = []
    agg = defaultdict(lambda: [0, 0, 0.0, 0.0, 0.0, 0.0, 0])
    for m in csv.DictReader(open(a.modelo, encoding="utf-8")):
        r = med[(m["configuracion"], m["modelo"], m["indice_operador"])]
        assert r["op"] == m["op"], (m["modelo"], m["indice_operador"], r["op"], m["op"])
        c, lo, hi = float(r["ciclos_mediana"]), float(m["ciclos_min"]), float(m["ciclos_max"])
        lo_sm = float(m["ciclos_min_sin_memoria"])
        n = int(m["elementos"])
        pos = posicion(c, lo, hi)
        centro = (lo + hi) / 2
        out.append(dict(
            configuracion=m["configuracion"], modelo=m["modelo"], indice=m["indice_operador"], op=m["op"],
            ruta=m["ruta"], elementos=n, ciclos_min=int(lo), ciclos_max=int(hi),
            ciclos_min_sin_memoria=int(lo_sm), ciclos_medidos=int(c),
            ciclos_medidos_min=r["ciclos_min"], ciclos_medidos_max=r["ciclos_max"],
            ciclos_fria_mediana=r["ciclos_fria_mediana"],
            ciclos_por_elemento_min=m["ciclos_por_elemento_min"], ciclos_por_elemento_max=m["ciclos_por_elemento_max"],
            ciclos_por_elemento_medido=round(c / n, 3), posicion=pos,
            sobre_minimo_sin_memoria=c >= lo_sm,
            error_relativo_al_centro=round((c - centro) / centro, 4),
            excursion_fuera=round(0.0 if pos == "dentro" else ((lo - c) / lo if c < lo else (c - hi) / hi), 4),
            componente_dominante=m["componente_dominante"]))
        g = agg[(m["op"], m["ruta"], m["configuracion"])]
        g[0] += 1; g[1] += pos == "dentro"; g[2] += lo; g[3] += hi; g[4] += c; g[5] += lo_sm; g[6] += n
    resumen = []
    for (op, ru, cf), g in sorted(agg.items()):
        resumen.append(dict(
            op=op, ruta=ru, configuracion=cf, operadores=g[0], operadores_dentro=g[1],
            ciclos_min=int(g[2]), ciclos_max=int(g[3]), ciclos_medidos=int(g[4]),
            ciclos_min_sin_memoria=int(g[5]), cpe_min=round(g[2] / g[6], 2), cpe_max=round(g[3] / g[6], 2),
            cpe_medido=round(g[4] / g[6], 2), posicion=posicion(g[4], g[2], g[3]),
            error_centro=round((g[4] - (g[2] + g[3]) / 2) / ((g[2] + g[3]) / 2), 3)))
    escribir(a.salida / "contraste-placa-otros-ops.csv", out)
    escribir(a.salida / "contraste-placa-otros-ops-resumen.csv", resumen)
    print(f"{sum(o['posicion'] == 'dentro' for o in out)} de {len(out)} operadores dentro del intervalo")
    for o in sorted({(x['op'], x['configuracion']) for x in out}):
        sub = [x for x in out if (x['op'], x['configuracion']) == o]
        cuenta = defaultdict(int)
        for x in sub:
            cuenta[x["posicion"]] += 1
        print(f"  {o[0]:16s} {o[1]:7s} n={len(sub):3d} " + " ".join(f"{k}={v}" for k, v in sorted(cuenta.items())))


if __name__ == "__main__":
    main()
