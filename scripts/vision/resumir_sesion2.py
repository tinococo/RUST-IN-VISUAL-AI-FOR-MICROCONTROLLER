"""Cocientes por modelo y por operador de la sesión 2 de F2 (3chan), cada factor frente
a su control con el mismo código.

Uso (después de scripts/vision/resumir_f1_f2.py):
    python scripts/vision/resumir_sesion2.py

Controles:
- 7-cpu1 (H2d) y 8-ansi-c (H2f) frente a 6-base-s2: el binario de la base de 1chan
  (da4f8b79…), con el mismo main/ (git diff cb2f3d0 da1040b -- firmware/…/main vacío).
- 10-psram (H2e) y 11-doble-nucleo (H2h) frente a 9-base-f3: las tres imágenes salen
  del commit 54db4d7, con el bloque F3.
- 9-base-f3 frente a 6-base-s2: efecto de cambiar solo el binario (instrumentación F3
  fuera del bucle de medición). Es el umbral para interpretar efectos pequeños.
- 12-base-fin-s2 frente a 6-base-s2: deriva de la sesión.

Lee f2/operadores.csv y f2/tiempos.csv. Escribe f2/sesion2-modelos.csv (cociente
de la mediana de ciclos en caliente) y f2/sesion2-operadores.csv (cociente por
operador, con la fracción de ciclos del operador en el control).
"""
import csv
import statistics as st
from collections import defaultdict
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
F2 = RAIZ / "results/runtime/mcu-arena-tflm-esp32s3/f2"
PARES = [
    ("7-cpu1", "6-base-s2", "H2d"),
    ("8-ansi-c", "6-base-s2", "H2f"),
    ("9-base-f3", "6-base-s2", "binario"),
    ("10-psram", "9-base-f3", "H2e"),
    ("11-doble-nucleo", "9-base-f3", "H2h"),
    ("12-base-fin-s2", "6-base-s2", "deriva"),
]


def main():
    tiempos = defaultdict(list)
    for f in csv.DictReader(open(F2 / "tiempos.csv", encoding="utf-8")):
        tiempos[(f["config"], f["modelo"])].append(int(f["ciclos_mediana"]))
    ops = {}
    for f in csv.DictReader(open(F2 / "operadores.csv", encoding="utf-8")):
        ops[(f["config"], f["modelo"], int(f["indice"]))] = f
    modelos = sorted({m for (_, m) in tiempos})
    filas_m, filas_o = [], []
    for cfg, ctl, hip in PARES:
        for m in modelos:
            a, b = tiempos.get((cfg, m)), tiempos.get((ctl, m))
            if not a or not b:
                continue
            ma, mb = st.median(a), st.median(b)
            filas_m.append(dict(hipotesis=hip, config=cfg, control=ctl, modelo=m, ciclos_config=ma,
                                ciclos_control=mb, cociente=round(ma / mb, 6),
                                rango_control=max(b) - min(b), rango_config=max(a) - min(a)))
            idx = sorted(i for (c, mm, i) in ops if c == ctl and mm == m)
            total = sum(float(ops[(ctl, m, i)]["mediana_de_medianas"]) for i in idx)
            for i in idx:
                o_b, o_a = ops[(ctl, m, i)], ops.get((cfg, m, i))
                if o_a is None:
                    continue
                cb, ca = float(o_b["mediana_de_medianas"]), float(o_a["mediana_de_medianas"])
                filas_o.append(dict(hipotesis=hip, config=cfg, control=ctl, modelo=m, indice=i, op=o_b["op"],
                                    ciclos_control=cb, ciclos_config=ca,
                                    cociente=round(ca / cb, 5) if cb else "",
                                    fraccion_ciclos_control=round(cb / total, 5) if total else "",
                                    cv_control=o_b["cv_entre_ciclos"], cv_config=o_a["cv_entre_ciclos"]))
    for nombre, filas in (("sesion2-modelos.csv", filas_m), ("sesion2-operadores.csv", filas_o)):
        with open(F2 / nombre, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(filas[0]))
            w.writeheader()
            w.writerows(filas)
    for f in filas_m:
        print(f"{f['hipotesis']:8} {f['config']:16} {f['modelo']:24} {f['cociente']:.6f}"
              f"  rango ctl={f['rango_control']} cfg={f['rango_config']}")
    # Operadores que suman >= 1 % de los ciclos del control: rango del cociente.
    for cfg, ctl, hip in PARES:
        for m in modelos:
            sel = [f for f in filas_o if f["config"] == cfg and f["modelo"] == m
                   and f["fraccion_ciclos_control"] != "" and f["fraccion_ciclos_control"] >= 0.01]
            if sel:
                c = sorted(f["cociente"] for f in sel)
                print(f"  {hip:8} {m:24} ops>=1%: {len(sel)}  cociente min {c[0]:.4f} "
                      f"mediana {st.median(c):.4f} max {c[-1]:.4f}")


if __name__ == "__main__":
    main()
