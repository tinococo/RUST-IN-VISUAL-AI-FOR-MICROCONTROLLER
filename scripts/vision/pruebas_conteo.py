"""Pruebas adicionales de conteo: acierto con tolerancia, por densidad y barrido de umbral.

Uso (.tflite-venv): python -I scripts/vision/pruebas_conteo.py <cache> <dir_conteo>
El barrido usa 1 de cada 10 fotogramas; el umbral se elige en las secuencias de
calibración (02, 04, 05) y se evalúa en las de prueba (09, 10, 11, 13).
"""
import csv, json, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
import conteo_personas_host as c
import postproceso_detectores as pp

cache, out = Path(sys.argv[1]), Path(sys.argv[2])
filas = list(csv.DictReader(open(out / "conteo-por-fotograma.csv")))
tramos = [(0, 0), (1, 3), (4, 8), (9, 15), (16, 30), (31, 999)]

def metr(p, g):
    p, g = np.asarray(p, float), np.asarray(g, float); e = np.abs(p - g)
    return {"n": int(len(g)), "gt_medio": float(g.mean()), "pred_medio": float(p.mean()), "mae": float(e.mean()),
            "exacto_pct": float(100 * (e == 0).mean()), "mas_menos_1_pct": float(100 * (e <= 1).mean()),
            "mas_menos_2_pct": float(100 * (e <= 2).mean()),
            "conteo_acierto_pct": float(100 * np.minimum(p, g).sum() / max(g.sum(), 1)),
            "presencia_pct": float(100 * ((p > 0) == (g > 0)).mean())}

res = []
for m, v in sorted({(f["modelo"], f["variante"]) for f in filas}):
    sub = [f for f in filas if (f["modelo"], f["variante"]) == (m, v)]
    for ref, col in (("todas_anotadas", "gt_evaluables"), ("visibles_50", "gt_vis05")):
        p = [int(f["pred"]) for f in sub]; g = [int(f[col]) for f in sub]
        res.append({"modelo": m, "variante": v, "gt": ref, "grupo": "total", **metr(p, g)})
        for lo, hi in tramos:
            i = [k for k, x in enumerate(g) if lo <= x <= hi]
            if i:
                res.append({"modelo": m, "variante": v, "gt": ref, "grupo": f"{lo}-{hi}",
                            **metr([p[k] for k in i], [g[k] for k in i])})

# barrido de umbral
man = json.loads((cache / "manifiesto-preprocesado.json").read_text())
inf = json.loads((cache / "manifiesto-inferencia.json").read_text())
umbrales = {"swift-yolo-person-192": [.02, .05, .10, .15, .20, .25, .35, .50],
            "tinyengine-detection": [.02, .05, .10, .15, .20, .30, .40, .50]}
barrido = []
for m, us in umbrales.items():
    cuentas = {u: {"cal": ([], []), "prueba": ([], [])} for u in us}
    for seq in c.SECUENCIAS:
        info = man["secuencias"][seq]; gt = c.leer_gt(cache / f"{seq}_gt.txt")
        z = np.load(cache / f"{seq}_{m}_salidas.npz"); sal = [z[f"arr_{j}"] for j in range(len(z.files))]
        q = next(e["cuantizacion_salidas"] for e in inf["ejecuciones"] if e["secuencia"] == seq and e["modelo"] == m)
        parte = "cal" if seq in ("MOT17-02", "MOT17-04", "MOT17-05") else "prueba"
        for k in range(0, info["fotogramas"], 10):
            g = gt[gt[:, 0] == k + 1]; n = int(np.sum((g[:, 7] == 1) & (g[:, 6] != 0)))
            if m.startswith("swift"):
                pred = {u: len(pp.swift_postproceso(sal[0][k], q[0][0], q[0][1], 192, 192, u, 0.45)) for u in us}
            else:
                s = pp.mcunet_nms(pp.mcunet_decodificar([x[k][None] for x in sal]))[:, 1]
                pred = {u: int(np.sum(s > u)) for u in us}
            for u in us:
                cuentas[u][parte][0].append(pred[u]); cuentas[u][parte][1].append(n)
    for u in us:
        for parte in ("cal", "prueba"):
            barrido.append({"modelo": m, "umbral": u, "parte": parte, **metr(*cuentas[u][parte])})

for nombre, datos in (("pruebas-conteo.csv", res), ("barrido-umbral.csv", barrido)):
    with open(out / nombre, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(datos[0]), lineterminator="\n"); w.writeheader(); w.writerows(datos)
for r in res:
    print("R", r["modelo"][:5], r["variante"][:6], r["gt"][:5], r["grupo"], r["n"], "gt %.1f pred %.1f mae %.1f ex %.1f pm1 %.1f pm2 %.1f acc %.1f pres %.1f" % tuple(r[k] for k in ("gt_medio","pred_medio","mae","exacto_pct","mas_menos_1_pct","mas_menos_2_pct","conteo_acierto_pct","presencia_pct")))
for m in umbrales:
    mejor = min((b for b in barrido if b["modelo"] == m and b["parte"] == "cal"), key=lambda b: b["mae"])
    pr = next(b for b in barrido if b["modelo"] == m and b["parte"] == "prueba" and b["umbral"] == mejor["umbral"])
    print("U", m, mejor["umbral"], "cal mae %.1f" % mejor["mae"], "prueba", pr)
