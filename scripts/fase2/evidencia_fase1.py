"""Cruza el inventario de la Fase II con los ciclos medidos en la placa en la Fase I.

Uso (Python 3 de la biblioteca estándar; no necesita TensorFlow):
    python -I scripts/fase2/evidencia_fase1.py \
        --inventario results/fases/fase2/inventario/operadores.csv \
        --placa results/fases/fase1/fase1-3chan-placa --salida results/fases/fase2/inventario

Entradas (solo lectura, ya publicadas):
- results/fases/fase1/fase1-3chan-placa/operadores.csv: ciclos calientes por operador (mediana, arena
  interna, 2 arranques), firmware de medición firmware/tflm-esp-nn-arena (PR #79);
- results/fases/fase1/fase1-3chan-placa/ciclos-por-capa.csv: ruta de ESP-NN de cada CONV_2D y
  DEPTHWISE_CONV_2D (columna «paso» = índice del operador + 1).

Salida: ciclos-fase1-por-capa.csv, una fila por operador de los tres modelos, con su ruta,
sus ciclos medidos, la fracción de Invoke() y el identificador de la optimización propuesta
en docs/fase2/diseno-rust.md (§6). Las rutas de los operadores no convolucionales salen de
la tabla de despacho de docs/model-analysis/rutas-dw-esp-nn.md (PR #86). No estima nada:
las columnas de ahorro del documento son hipótesis y no se escriben aquí.
"""
import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

MODELOS = ("colabnas-k2-c3", "wv-anas-benalla", "wv-benx13")


def ruta_no_conv(f):
    op = f["operador"]
    if op == "MAX_POOL_2D":
        c = json.loads(f["entrada"])[-1]
        return "MAX_POOL_2D:ansi" if c % 4 else "MAX_POOL_2D:s3"
    return {"SOFTMAX": "SOFTMAX:esp_nn_s3_tabla_por_llamada", "ADD": "ADD:add_s8",
            "PAD": "PAD:glue_memcpy", "FULLY_CONNECTED": "FULLY_CONNECTED:esp_nn_fc",
            "MEAN": "MEAN:glue_esp_reduce_int8_rapido", "QUANTIZE": "QUANTIZE:referencia_xor80"}.get(op, op)


def optimizacion(f, ruta):
    """Identificador de la optimización de la §6 del documento que ataca este operador."""
    op = f["operador"]
    if op == "SOFTMAX":
        return "O1"
    if op == "MAX_POOL_2D":
        return "O2" if ruta.endswith("ansi") else "O7"
    if ruta == "CONV_2D:1x1_fallback":
        return "O3"
    if ruta == "DEPTHWISE_CONV_2D:dw_s16_chpad":
        return "O4"
    if op == "PAD":
        return "O5"
    if op == "CONV_2D" and ruta in ("CONV_2D:im2col_s3", "CONV_2D:general_asm"):
        cin = json.loads(f["entrada"])[-1]
        return "O6" if cin < 8 else "O7"
    if op == "ADD":
        return "O8"
    if op == "QUANTIZE":
        return "O9"
    return "O7"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--inventario", required=True, type=Path)
    ap.add_argument("--placa", required=True, type=Path)
    ap.add_argument("--salida", required=True, type=Path)
    a = ap.parse_args()

    inv = [f for f in csv.DictReader(open(a.inventario, encoding="utf-8")) if f["modelo"] in MODELOS]
    medidos = {}
    for f in csv.DictReader(open(a.placa / "operadores.csv", encoding="utf-8")):
        if f["configuracion"] == "interna" and f["modelo"] in MODELOS:
            medidos[(f["modelo"], int(f["indice"]))] = (f["op"], float(f["ciclos_mediana"]))
    rutas = {}
    for f in csv.DictReader(open(a.placa / "ciclos-por-capa.csv", encoding="utf-8")):
        if f["configuracion"] == "interna" and f["modelo"] in MODELOS:
            rutas[(f["modelo"], int(f["paso"]) - 1)] = f["ruta"]

    total = defaultdict(float)
    for (m, _), (_, c) in medidos.items():
        total[m] += c
    filas = []
    for f in inv:
        k = (f["modelo"], int(f["indice"]))
        op_med, ciclos = medidos[k]
        assert op_med == f["operador"], (k, op_med, f["operador"])
        ruta = rutas.get(k) or ruta_no_conv(f)
        mac = int(f["MAC"])
        filas.append(dict(modelo=f["modelo"], indice=f["indice"], operador=f["operador"],
                          entrada=f["entrada"], salida=f["salida"], kernel=f["kernel"], stride=f["stride"],
                          MAC=mac, ruta_esp_nn=ruta, ciclos_mediana=int(ciclos),
                          fraccion_suma_ops=round(ciclos / total[f["modelo"]], 4),
                          ciclos_por_MAC=round(ciclos / mac, 3) if mac else "",
                          optimizacion=optimizacion(f, ruta)))
    a.salida.mkdir(parents=True, exist_ok=True)
    with open(a.salida / "ciclos-fase1-por-capa.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(filas[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(filas)

    # Resumen por modelo y optimización (ciclos medidos que caen en cada clase).
    res = defaultdict(lambda: [0, 0.0, 0])
    for f in filas:
        r = res[(f["modelo"], f["optimizacion"])]
        r[0] += 1
        r[1] += f["ciclos_mediana"]
        r[2] += f["MAC"]
    resumen = [dict(modelo=m, optimizacion=o, operadores=n, ciclos=int(c), MAC=mac,
                    fraccion_suma_ops=round(c / total[m], 4), suma_ops_modelo=int(total[m]))
               for (m, o), (n, c, mac) in sorted(res.items())]
    with open(a.salida / "ciclos-fase1-por-optimizacion.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(resumen[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(resumen)
    print(json.dumps({m: int(t) for m, t in total.items()}))


if __name__ == "__main__":
    main()
