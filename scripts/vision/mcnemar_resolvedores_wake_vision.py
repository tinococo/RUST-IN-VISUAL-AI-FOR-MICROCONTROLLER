"""Prueba de McNemar entre resolvedores de TFLite sobre Wake Vision test (Fase I, 3chan).

Uso (cualquier Python 3, biblioteca estándar):
    python -I scripts/vision/mcnemar_resolvedores_wake_vision.py \
        --resultados results/fases/fase1/fase1-3chan/exactitud-wake-vision-builtin-ref

Lee `exactitud.csv` y `resolvedores.csv` de `evaluar_wake_vision.py --resolvedores` y escribe
`mcnemar.csv`. Por modelo y protocolo da la exactitud con cada resolvedor, su diferencia
y la prueba de McNemar sobre las imágenes en las que la clase cambia: b = la referencia
acierta y el comparado falla; c = al revés. El estadístico es chi² con corrección de
continuidad, (|b - c| - 1)² / (b + c), con 1 grado de libertad, y el p-valor exacto
binomial bilateral con p = 0,5. Es una prueba pareada: compara las dos predicciones sobre
las mismas imágenes, que es más sensible que comparar los intervalos de Wilson.
"""
import argparse
import csv
import math
from pathlib import Path


def p_binomial_bilateral(b, c):
    n, k = b + c, min(b, c)
    if n == 0:
        return 1.0
    # P(X <= k) con X ~ Bin(n, 1/2), en logaritmos para n grande
    logs = [math.lgamma(n + 1) - math.lgamma(i + 1) - math.lgamma(n - i + 1) - n * math.log(2) for i in range(k + 1)]
    m = max(logs)
    cola = math.exp(m) * sum(math.exp(x - m) for x in logs)
    return min(1.0, 2 * cola)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--resultados", required=True, type=Path)
    a = ap.parse_args()
    exa = {(r["modelo"], r["protocolo"], r["resolvedor"]): r
           for r in csv.DictReader(open(a.resultados / "exactitud.csv", encoding="utf-8"))}
    filas = []
    for r in csv.DictReader(open(a.resultados / "resolvedores.csv", encoding="utf-8")):
        m, p, ref, comp = r["modelo"], r["protocolo"], r["referencia"], r["comparado"]
        b, c = int(r["referencia_acierta_comparado_falla"]), int(r["referencia_falla_comparado_acierta"])
        e_ref, e_comp = float(exa[(m, p, ref)]["exactitud"]), float(exa[(m, p, comp)]["exactitud"])
        chi2 = (abs(b - c) - 1) ** 2 / (b + c) if b + c else 0.0
        filas.append(dict(modelo=m, protocolo=p, referencia=ref, comparado=comp, n=r["n_comparables"],
                          exactitud_referencia=f"{e_ref:.6f}", exactitud_comparado=f"{e_comp:.6f}",
                          diferencia_puntos=f"{100 * (e_ref - e_comp):+.3f}", clase_distinta=r["clase_distinta"],
                          b_ref_acierta=b, c_comp_acierta=c, chi2_mcnemar=f"{chi2:.2f}",
                          p_exacto=f"{p_binomial_bilateral(b, c):.3g}",
                          tensor_distinto=r["tensor_distinto"], salida_elementos=r["salida_elementos"]))
    with open(a.resultados / "mcnemar.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(filas)
    for x in filas:
        print(x["modelo"], x["diferencia_puntos"], x["b_ref_acierta"], x["c_comp_acierta"], x["chi2_mcnemar"], x["p_exacto"])


if __name__ == "__main__":
    main()
