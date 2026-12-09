"""Compara la máscara binaria de Nano-U entre TFLite (BUILTIN_REF), el resolvedor por defecto y tract-tflite 0.23.11 en imágenes reales.

Reutiliza sin cambios el binario `comparar_intermedios_tflite` (firmware/tflite-validacion,
PR de validación en Rust): para cada imagen crea un volcado mínimo (indice.json
con la entrada y la salida) a partir de los tensores guardados por
`evaluar_nanou_tinyagri.py`, ejecuta tract y lee su salida INT8.

Para cada imagen y modelo informa: valores de salida idénticos, diferencia
máxima en cuantos, píxeles de la máscara (q > zp de salida) que cambian y los
conteos TP/FP/FN/TN de tract frente a la máscara de referencia del dataset.

Uso (.tflite-venv):
    python -I scripts/vision/comparar_mascaras_tract.py --binario <comparar_intermedios_tflite.exe>
        --tensores <dir de evaluar_nanou_tinyagri.py> --datos <dir con test/mask>
        --modelo nombre=ruta.tflite=<indice.json de referencia> [...] --trabajo <dir temporal>
        --salida results/fases/fase1/fase1-nanou
"""

import argparse
import csv
import json
import subprocess
from pathlib import Path

import numpy as np
import tensorflow as tf

EPS = 1e-7


def metricas(tp, fp, fn, tn):
    p, r = tp / (tp + fp + EPS), tp / (tp + fn + EPS)
    return dict(miou=0.5 * (tp / (tp + fp + fn + EPS) + tn / (tn + fp + fn + EPS)),
                precision=p, recall=r, f1=2 * p * r / (p + r + EPS))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--binario", required=True)
    ap.add_argument("--tensores", required=True)
    ap.add_argument("--datos", required=True)
    ap.add_argument("--modelo", action="append", required=True)
    ap.add_argument("--trabajo", required=True)
    ap.add_argument("--salida", required=True)
    a = ap.parse_args()
    filas, resumen = [], {}
    for spec in a.modelo:
        nombre, ruta, ref = spec.split("=", 2)
        indice = json.loads(Path(ref).read_text(encoding="utf-8"))
        ent, sal = indice[0], indice[-1]
        zp = int(sal["zero_point"][0])
        acum_tfl, acum_tr = np.zeros(4), np.zeros(4)
        tot = dict(imagenes=0, valores=0, iguales=0, dif_max=0, pixeles_mascara_distintos=0,
                   imagenes_con_mascara_distinta=0)
        for d in sorted(Path(a.tensores).iterdir()):
            o_tfl = d / f"salida_{nombre}.bin"
            if not o_tfl.exists():
                continue
            w = Path(a.trabajo) / nombre / d.name
            (w / "tfl").mkdir(parents=True, exist_ok=True)
            (w / "tfl" / "indice.json").write_text(json.dumps([ent, sal]), encoding="utf-8")
            (w / "tfl" / f"{ent['indice']}.bin").write_bytes((d / "entrada.bin").read_bytes())
            (w / "tfl" / f"{sal['indice']}.bin").write_bytes(o_tfl.read_bytes())
            subprocess.run([a.binario, ruta, str(w / "tfl"), str(w / "cmp.csv"), str(w / "tract")],
                           check=True, capture_output=True)
            x = np.frombuffer(o_tfl.read_bytes(), np.int8).astype(int)
            y = np.frombuffer((w / "tract" / f"{sal['indice']}.bin").read_bytes(), np.int8).astype(int)
            gt_png = Path(a.datos) / "test" / "mask" / f"{d.name}.png"
            m = tf.image.decode_png(tf.io.read_file(str(gt_png)), channels=1)
            m = tf.image.resize(tf.cast(m, tf.float32) / 255.0, (60, 80), method="nearest").numpy().ravel()
            gt = m > 0.5
            px, py = x > zp, y > zp
            for acum, p in ((acum_tfl, px), (acum_tr, py)):
                acum += [np.sum(gt & p), np.sum(~gt & p), np.sum(gt & ~p), np.sum(~gt & ~p)]
            distintos = int((px != py).sum())
            z = np.frombuffer((d / f"salida_{nombre}_defecto.bin").read_bytes(), np.int8).astype(int)
            tot["tract_igual_a_defecto"] = tot.get("tract_igual_a_defecto", 0) + int((y == z).sum())
            tot["mascara_tract_distinta_de_defecto"] = tot.get("mascara_tract_distinta_de_defecto", 0) + int(
                ((z > zp) != py).sum())
            filas.append(dict(modelo=nombre, imagen=d.name, valores=x.size, iguales=int((x == y).sum()),
                              dif_max=int(np.abs(x - y).max()), pixeles_mascara_distintos=distintos,
                              frente_tflite=int(px.sum()), frente_tract=int(py.sum())))
            tot["imagenes"] += 1
            tot["valores"] += x.size
            tot["iguales"] += int((x == y).sum())
            tot["dif_max"] = max(tot["dif_max"], int(np.abs(x - y).max()))
            tot["pixeles_mascara_distintos"] += distintos
            tot["imagenes_con_mascara_distinta"] += int(distintos > 0)
        tot["metricas_tflite"] = metricas(*acum_tfl)
        tot["metricas_tract"] = metricas(*acum_tr)
        resumen[nombre] = tot
    out = Path(a.salida)
    with open(out / "mascara-tract-tinyagri-por-imagen.csv", "w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=list(filas[0]))
        wr.writeheader()
        wr.writerows(filas)
    (out / "mascara-tract-tinyagri.json").write_text(json.dumps(resumen, indent=1), encoding="utf-8")
    print(json.dumps(resumen, indent=1))


if __name__ == "__main__":
    main()
