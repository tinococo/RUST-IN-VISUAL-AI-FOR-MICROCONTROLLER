"""Contrasta el modelo ciego de ciclos de las rutas depthwise con la placa (Fase I, 3chan).

Uso (Python 3, biblioteca estándar), desde la raíz del repositorio:
    git show 56868ce:results/fase1-3chan-placa/ciclos-por-capa.csv > <temporal>/ciclos-por-capa.csv
    python -I scripts/vision/contrastar_modelo_dw.py --medido <temporal>/ciclos-por-capa.csv \
        --modelo results/fases/fase1/fase1-rutas-dw/modelo-ciclos-ciego.csv --salida results/fases/fase1/fase1-rutas-dw

`56868ce` está en la rama del PR #79 (investigacion/fase1-placa-3chan). El modelo se
registró antes del contraste (`157d733`) y aquí no se ajusta ninguna constante. Une por
(modelo, paso), exige que la ruta coincida y escribe contraste-placa.csv (por capa) y
contraste-placa-resumen.csv (por ruta y modelo, ponderado por MAC).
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


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--medido", required=True)
    ap.add_argument("--modelo", required=True)
    ap.add_argument("--salida", required=True, type=Path)
    a = ap.parse_args()
    med = {(r["modelo"], r["paso"]): r for r in csv.DictReader(open(a.medido, encoding="utf-8"))}
    out, agg = [], defaultdict(lambda: [0, 0, 0.0, 0.0, 0.0, 0])
    for m in csv.DictReader(open(a.modelo, encoding="utf-8")):
        r = med[(m["modelo"], m["paso"])]
        assert r["ruta"].split(":")[1] == m["ruta"], (m["modelo"], m["paso"])
        c, lo, hi, mac = float(r["ciclos_mediana"]), float(m["ciclos_min"]), float(m["ciclos_max"]), int(m["MAC"])
        pos = "dentro" if lo <= c <= hi else ("por_debajo" if c < lo else "por_encima")
        out.append(dict(modelo=m["modelo"], paso=m["paso"], ruta=m["ruta"], MAC=mac, ciclos_min=int(lo), ciclos_max=int(hi),
                        ciclos_medidos=int(c), ciclos_por_MAC_min=m["ciclos_por_MAC_min"],
                        ciclos_por_MAC_max=m["ciclos_por_MAC_max"], ciclos_por_MAC_medido=round(c / mac, 3),
                        posicion=pos, error_relativo_al_centro=round((c - (lo + hi) / 2) / ((lo + hi) / 2), 4),
                        componente_dominante=m["componente_dominante"]))
        g = agg[(m["ruta"], m["modelo"])]
        g[0] += 1; g[1] += pos == "dentro"; g[2] += lo; g[3] += hi; g[4] += c; g[5] += mac
    resumen = [dict(ruta=ru, modelo=mo, capas=g[0], capas_dentro=g[1], cpm_min=round(g[2] / g[5], 2),
                    cpm_max=round(g[3] / g[5], 2), cpm_medido=round(g[4] / g[5], 2),
                    posicion="dentro" if g[2] <= g[4] <= g[3] else ("por_debajo" if g[4] < g[2] else "por_encima"),
                    error_centro=round((g[4] - (g[2] + g[3]) / 2) / ((g[2] + g[3]) / 2), 3))
               for (ru, mo), g in sorted(agg.items())]
    escribir(a.salida / "contraste-placa.csv", out)
    escribir(a.salida / "contraste-placa-resumen.csv", resumen)
    print(f"{sum(o['posicion'] == 'dentro' for o in out)} de {len(out)} capas dentro del intervalo")


if __name__ == "__main__":
    main()
