"""Cruza el perfil por operador de Nano-U medido en placa por 3chan con los MAC estáticos del PR #52.

Entrada: `results/fases/fase1/fase1-3chan-placa/operadores.csv` del commit e43f226 de la rama
`investigacion/fase1-placa-3chan` (medido en placa por 3chan, sin integrar en main),
extraído con `git show e43f226:results/fase1-3chan-placa/operadores.csv > <archivo>`,
y `results/modelos/tinyai-tflite-auditado/<modelo>/operadores.csv` (PR #52).

Salida: ciclos por MAC y fracción del total por operador, con la ruta de ESP-NN
del PR #61 (`results/runtime/kernels-esp-nn/resumen-rutas.csv` no se usa: la ruta se
deduce de canales y kernel con las reglas documentadas en despacho-esp-nn.md).
Es un cálculo derivado de una medición ajena; no es una medición nueva.

Uso: python -I scripts/vision/derivar_ciclos_nanou.py --placa <operadores.csv de 3chan> --salida <csv>
"""

import argparse
import csv
from pathlib import Path

MODELOS = ("nanou-botanicgarden", "nanou-tinyagri")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--placa", required=True)
    ap.add_argument("--salida", required=True)
    a = ap.parse_args()
    placa = list(csv.DictReader(open(a.placa, encoding="utf-8")))
    filas = []
    for m in MODELOS:
        est = list(csv.DictReader(open(f"results/modelos/tinyai-tflite-auditado/{m}/operadores.csv", encoding="utf-8")))
        pl = [r for r in placa if r["modelo"] == m]
        assert len(est) == len(pl), m
        total = sum(float(r["ciclos_mediana"]) for r in pl)
        for e, p in zip(est, pl):
            assert e["operador"] == p["op"], (m, e["paso"])
            mac = int(e["MAC"])
            ciclos = float(p["ciclos_mediana"])
            canales_in = int(e["entradas"].strip("[]").split(",")[-1])
            filas.append(dict(modelo=m, paso=e["paso"], operador=e["operador"], entrada=e["entradas"],
                              salida=e["salida"], kernel=e["kernel"], canales_entrada=canales_in, MAC=mac,
                              ciclos_mediana=int(ciclos), ciclos_por_MAC=round(ciclos / mac, 3) if mac else "",
                              fraccion_ciclos=round(ciclos / total, 5)))
    with open(a.salida, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)
    for m in MODELOS:
        fs = [f for f in filas if f["modelo"] == m]
        menos8 = [f for f in fs if f["MAC"] and f["canales_entrada"] < 8]
        print(m, "operadores con MAC y C_in < 8:", len(menos8),
              "fracción de ciclos:", round(sum(f["fraccion_ciclos"] for f in menos8), 4),
              "fracción de MAC:", round(sum(f["MAC"] for f in menos8) / sum(f["MAC"] for f in fs), 4),
              "RESIZE:", round(sum(f["fraccion_ciclos"] for f in fs if f["operador"].startswith("RESIZE")), 4),
              "MAX_POOL:", round(sum(f["fraccion_ciclos"] for f in fs if f["operador"] == "MAX_POOL_2D"), 4))


if __name__ == "__main__":
    main()
