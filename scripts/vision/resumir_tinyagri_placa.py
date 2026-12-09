"""Resume la medición en placa de Nano-U con las 181 imágenes de test de TinyAgri (Fase I, 3chan).

Uso (Python 3, biblioteca estándar):
    python -I scripts/vision/resumir_tinyagri_placa.py \
        --registro results/fases/fase1/fase1-3chan-placa/nanou-tinyagri-181/registros/nanou181__arranque1.txt \
        --registro .../nanou181__arranque2.txt \
        --por-imagen <exactitud-tinyagri-por-imagen.csv del PR #80> \
        --salida results/fases/fase1/fase1-3chan-placa/nanou-tinyagri-181

Lee las líneas NY,1 del firmware y contrasta las predicciones P-N1 a P-N4:
- CASO: por arranque, modelo, arena y repetición, comprueba que la entrada cargada es la
  esperada (`entrada_ok`), que la salida es idéntica a la de referencia embebida y que el
  SHA-256 de la salida de la placa (`sha256_disp`) es el de `BUILTIN_REF` en el CSV por
  imagen del PR #80 (comprobación independiente del lote embebido);
- LOTE, ARENA, MINIMA y TIEMPO: recuentos, arena y tiempo de `Invoke()`.
Exactitud en placa: solo si todas las salidas de `nanou-tinyagri` son idénticas byte a
byte a `BUILTIN_REF`, la máscara de la placa es la de host y los recuentos de píxeles por
imagen del CSV son los de la placa. Si alguna difiere, el script no calcula la exactitud y
lo dice (habría que recalcularla con las líneas DATOS).
"""
import argparse
import csv
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

CAMPO = re.compile(r"(\w+)=([^,]*)")


def lineas(ruta, tipo):
    for l in Path(ruta).read_text(encoding="utf-8", errors="replace").splitlines():
        if l.startswith(f"NY,1,{tipo},"):
            yield dict(CAMPO.findall(l))


def metricas(tp, fp, fn, tn):
    iou_f, iou_b = tp / (tp + fp + fn), tn / (tn + fp + fn)
    p, r = tp / (tp + fp), tp / (tp + fn)
    return dict(miou=(iou_f + iou_b) / 2, iou_frente=iou_f, iou_fondo=iou_b, precision=p, recall=r,
                f1=2 * p * r / (p + r))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--registro", action="append", required=True)
    ap.add_argument("--por-imagen", required=True)
    ap.add_argument("--salida", required=True, type=Path)
    a = ap.parse_args()

    ref = {(f["modelo"], Path(f["imagen"]).stem): f for f in csv.DictReader(open(a.por_imagen, encoding="utf-8"))}
    filas, todo_identico, problemas = [], defaultdict(lambda: True), []
    tiempos = []
    for k, reg in enumerate(a.registro, 1):
        g = defaultdict(lambda: dict(lineas=0, casos=set(), entrada_ok=0, identicas=0, sha_csv=0))
        for c in lineas(reg, "CASO"):
            clave = (c["modelo"], c["arena"])
            x = g[clave]
            x["lineas"] += 1
            x["casos"].add(c["caso"])
            esperado = ref[(c["modelo"], c["caso"])]["sha256_salida_int8"]
            ok_sha = c["sha256_disp"] == esperado and c["sha256_ref"] == esperado
            x["entrada_ok"] += c["entrada_ok"] == "1"
            x["identicas"] += c["identica"] == "1"
            x["sha_csv"] += ok_sha
            if not (c["entrada_ok"] == "1" and c["identica"] == "1" and ok_sha):
                todo_identico[c["modelo"]] = False
                problemas.append(f"arranque{k} {c['modelo']} {c['arena']} {c['caso']} rep={c['rep']}")
        lote = {(l["modelo"], l["arena"]): l for l in lineas(reg, "LOTE")}
        arena = {l["modelo"]: l for l in lineas(reg, "ARENA") if l["interprete"] == "MicroInterpreter"}
        minima = {l["modelo"]: l for l in lineas(reg, "MINIMA")}
        fin = list(lineas(reg, "FIN"))
        for l in lineas(reg, "TIEMPO"):
            tiempos.append(dict(arranque=k, modelo=l["modelo"], us_min=l["us_min"], us_mediana=l["us_mediana"],
                                us_max=l["us_max"], ciclos_mediana=l["ciclos_mediana"]))
        for (m, ar), x in sorted(g.items()):
            lo = lote.get((m, ar), {})
            filas.append(dict(arranque=k, modelo=m, arena=ar, arena_B=lo.get("arena_B", ""),
                              casos=len(x["casos"]), lineas_caso=x["lineas"], entrada_ok=x["entrada_ok"],
                              identicas=x["identicas"], sha256_igual_a_builtin_ref_csv=x["sha_csv"],
                              lote_validos=lo.get("validos", ""), lote_identicos=lo.get("identicos", ""),
                              lote_max_abs_dif=lo.get("max_abs_dif_max", ""),
                              arena_used_B=arena.get(m, {}).get("arena_used_bytes", ""),
                              arena_minima_B=minima.get(m, {}).get("arena_minima_B", ""),
                              fin_errores=fin[0]["errores"] if fin else "sin FIN",
                              fin_f1_ok=fin[0]["f1_ok"] if fin else ""))
        if not g:
            problemas.append(f"arranque{k}: sin líneas CASO")

    a.salida.mkdir(parents=True, exist_ok=True)
    for nombre, datos in (("resumen-placa.csv", filas), ("tiempos-placa.csv", tiempos)):
        with open(a.salida / nombre, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(datos[0]))
            w.writeheader()
            w.writerows(datos)

    m = "nanou-tinyagri"
    casos_m = sorted(c for (mm, c) in ref if mm == m)
    # Un arranque es completo para el modelo si cubre los 181 casos con las dos arenas y 3 repeticiones.
    completos, incompletos = [], []
    for k in range(1, len(a.registro) + 1):
        rk = [r for r in filas if r["arranque"] == k and r["modelo"] == m]
        ok = len(rk) == 2 and all(r["casos"] == len(casos_m) and r["lineas_caso"] == 3 * len(casos_m) for r in rk)
        (completos if ok else incompletos).append(k)
    res = dict(modelo=m, imagenes=len(casos_m), registros=[Path(r).name for r in a.registro],
               arranques_completos=completos, arranques_incompletos=incompletos,
               lineas_caso_sin_discrepancia=bool(todo_identico[m]),
               todas_las_salidas_identicas_a_builtin_ref=bool(todo_identico[m] and completos),
               problemas=problemas[:50])
    if res["todas_las_salidas_identicas_a_builtin_ref"]:
        t = [sum(int(ref[(m, c)][k]) for c in casos_m) for k in ("tp", "fp", "fn", "tn")]
        res["conteos"] = dict(zip(("tp", "fp", "fn", "tn"), t))
        res["metricas"] = metricas(*t)
        res["metodo"] = ("salidas de la placa idénticas byte a byte (SHA-256) a BUILTIN_REF en todos los casos, "
                         "repeticiones y arenas de los arranques completos, y en todas las líneas CASO de los "
                         "incompletos: la máscara de la placa es la de host y sus recuentos por imagen son los "
                         "del CSV del PR #80")
    else:
        res["metodo"] = "no calculada: hay salidas distintas o incompletas; recalcular con las líneas DATOS"
    (a.salida / "exactitud-placa.json").write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "problemas"}, indent=1, ensure_ascii=False))
    for r in filas:
        print(r)
    if problemas:
        print(f"{len(problemas)} problemas; primeros: {problemas[:5]}", file=sys.stderr)


if __name__ == "__main__":
    main()
