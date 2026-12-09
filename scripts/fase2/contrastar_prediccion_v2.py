"""Contrasta la predicción PT3.0-bis (`results/fases/fase2/prediccion-fase3-v2.json`) con la Fase III de la v2.

Uso: python -I scripts/fase2/contrastar_prediccion_v2.py <dir_arranque1> [<dir_arranque2> ...] --salida <dir>
Regla registrada: la predicción se refuta para un modelo si la mediana de `ciclos_motor` del
optimizado v2 cae fuera de [min, max]. También se informa la posición frente a TFLM y, por paso,
si los ciclos en `inspeccion` caen dentro del intervalo predicho para ese paso.
"""
import argparse
import csv
import json
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("dirs", nargs="+", type=Path)
ap.add_argument("--salida", type=Path, required=True)
ap.add_argument("--prediccion", type=Path, default=Path("results/fases/fase2/prediccion-fase3-v2.json"))
a = ap.parse_args()
pred = json.load(open(a.prediccion, encoding="utf-8"))["modelos"]
filas, pasos_f = [], []
for d in a.dirs:
    res = list(csv.DictReader(open(d / "resumen.csv", encoding="utf-8")))
    pp = list(csv.DictReader(open(d / "por_paso.csv", encoding="utf-8")))
    for m, p in pred.items():
        opt = next(x for x in res if x["modelo"] == m and x["motor"] == "rust-optimizado")
        tfl = next(x for x in res if x["modelo"] == m and x["motor"] == "tflm-esp-nn")
        c, t = float(opt["ciclos_mediana"]), float(tfl["ciclos_mediana"])
        lo, hi = p["ciclos_motor_v2"]["min"], p["ciclos_motor_v2"]["max"]
        filas.append({"arranque": opt["arranque"], "modelo": m, "v2_medido": c, "pred_min": lo, "pred_central": p["ciclos_motor_v2"]["central"],
                      "pred_max": hi, "veredicto": "se confirma" if lo <= c <= hi else "se refuta", "tflm_medido": t,
                      "v2_sobre_tflm": round(c / t, 4), "posicion": "por debajo de TFLM" if c < t else "por encima de TFLM"})
        med = {x["paso"]: int(x["ciclos"]) for x in pp if x["modelo"] == m and x["motor"] == "rust-optimizado"}
        for s in p["pasos"]:
            v = med.get(str(s["paso"]))
            if v is None:
                continue
            pasos_f.append({"arranque": opt["arranque"], "modelo": m, "paso": s["paso"], "operador": s["operador"], "ruta": s.get("ruta", ""),
                            "medido": v, "pred_min": s["ciclos_v2_min"], "pred_max": s["ciclos_v2_max"],
                            "dentro": s["ciclos_v2_min"] <= v <= s["ciclos_v2_max"]})
a.salida.mkdir(parents=True, exist_ok=True)
for nombre, datos in (("contraste-prediccion-v2.csv", filas), ("contraste-prediccion-v2-por-paso.csv", pasos_f)):
    with open(a.salida / nombre, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(datos[0]), lineterminator="\n")
        w.writeheader(); w.writerows(datos)
for f in filas:
    print(f["arranque"], f["modelo"], int(f["v2_medido"]), f["pred_min"], f["pred_max"], f["veredicto"], f["v2_sobre_tflm"])
for arr in sorted({x["arranque"] for x in pasos_f}):
    sub = [x for x in pasos_f if x["arranque"] == arr]
    print("arranque", arr, "pasos dentro:", sum(x["dentro"] for x in sub), "de", len(sub))
