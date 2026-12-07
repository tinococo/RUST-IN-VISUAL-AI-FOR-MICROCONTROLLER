"""Contraste P1-P6 a partir del resumen JSON de analizar_capturas.py.

Uso: python contraste_prediccion_motor_autores.py resumen-capturas.json contraste-p1-p6.csv
Definiciones de prediccion-placa.json (commit 43164ae):
  X = mediana de las iteraciones 2 a 50 de 'Inference done in X ms'.
  Se evalúa por arranque y con la mediana de las iteraciones 2-50 de los dos arranques juntos.
"""
import csv
import json
import statistics as st
import sys

r = json.load(open(sys.argv[1], encoding="utf-8"))


def conj(cfg):
    v = []
    for k, x in r.items():
        if k.startswith(cfg):
            v += x["latencias_ms"][1:50]
    return v


filas = []
XA = st.median(conj("A"))
XB = st.median(conj("B")) if conj("B") else None
INSTR = 95.332998e6


def fila(i, enun, val, ok):
    filas.append({"id": i, "prediccion": enun, "valor_medido": val, "veredicto": "se confirma" if ok else "se refuta"})


fila("P1", "X_A en [523, 639] ms", f"X_A = {XA} ms", 523 <= XA <= 639)
if XB is not None:
    d = XA - XB
    fila("P2", "X_A - X_B en [60, 140] ms (H2 refutada si < 20 ms)", f"Delta = {d} ms", 60 <= d <= 140)
    disp = {k: x["dispersion_rel"] for k, x in r.items()}
    fila("P3", "(max - min)/mediana <= 2 % en cada configuración (iteraciones 2-50)",
         "; ".join(f"{k}: {100 * v:.2f} %" for k, v in disp.items()), all(v <= 0.02 for v in disp.values()))
    pk = sorted({p for x in r.values() for p in x["stack_peak"]})
    fila("P4", "STACK_PEAK en [150 172, 152 220] B en todas las iteraciones",
         f"valores distintos: {pk}", all(150172 <= p <= 152220 for p in pk))
    fila("P5", "X_B >= 380 ms", f"X_B = {XB} ms ({XB / 106.09:.2f} x TFLM 106,09 ms)", XB >= 380)
    cpi = XB * 1e-3 * 240e6 / INSTR
    fila("P6", "CPI efectivo B = X_B*240e6/95,33e6 en [0,95; 1,55]", f"CPI = {cpi:.3f}", 0.95 <= cpi <= 1.55)

with open(sys.argv[2], "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(filas[0]))
    w.writeheader()
    w.writerows(filas)
for x in filas:
    print(x)
