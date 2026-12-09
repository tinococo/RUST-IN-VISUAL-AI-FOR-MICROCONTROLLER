"""Compara en host los tres resolvedores de TFLite sobre las 181 imágenes de test de TinyAgri (Fase I).

Uso (.tflite-venv):
    python -I scripts/vision/comparar_resolvedores_nanou.py \
        --tensores <dir de --tensores de evaluar_nanou_tinyagri.py, fuera del repositorio> \
        --por-imagen results/fases/fase1/fase1-nanou/exactitud-tinyagri-por-imagen.csv \
        --modelo nanou-tinyagri=<ruta.tflite> [--modelo nanou-botanicgarden=<ruta.tflite>] \
        --salida results/fases/fase1/fase1-nanou/resolvedores-tinyagri.json

Reutiliza la entrada INT8 que guardó `evaluar_nanou_tinyagri.py` y comprueba su SHA-256
contra el CSV por imagen. Ejecuta cada entrada con:
- `BUILTIN_REF` (kernels de referencia: la aritmética que la placa reproduce bit a bit);
- `BUILTIN_WITHOUT_DEFAULT_DELEGATES` (kernels optimizados de TFLite sin delegado);
- el resolvedor por defecto (`BUILTIN`, con el delegado por defecto).
Todos con num_threads=1. Exige que la salida de `BUILTIN_REF` coincida con el SHA-256
del CSV, y para cada par informa de los valores idénticos, la diferencia máxima, los
píxeles de la máscara distintos (q > zp de salida) y las imágenes con alguna diferencia.
Solo escribe recuentos: ni imágenes ni tensores.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path

import numpy as np
import tensorflow as tf

R = tf.lite.experimental.OpResolverType
RESOLVEDORES = {"builtin_ref": R.BUILTIN_REF, "sin_delegados": R.BUILTIN_WITHOUT_DEFAULT_DELEGATES,
                "defecto": R.AUTO}
PARES = [("sin_delegados", "builtin_ref"), ("defecto", "builtin_ref"), ("defecto", "sin_delegados")]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--tensores", required=True, type=Path)
    ap.add_argument("--por-imagen", required=True, type=Path)
    ap.add_argument("--modelo", action="append", required=True, help="NOMBRE=RUTA")
    ap.add_argument("--salida", required=True, type=Path)
    a = ap.parse_args()

    filas = list(csv.DictReader(open(a.por_imagen, encoding="utf-8")))
    res = {"tensorflow": tf.__version__, "num_threads": 1, "imagenes_por_modelo": None, "modelos": {}}
    for nombre, ruta in (m.split("=", 1) for m in a.modelo):
        casos = [f for f in filas if f["modelo"] == nombre]
        its = {}
        for k, tipo in RESOLVEDORES.items():
            it = tf.lite.Interpreter(ruta, num_threads=1, experimental_op_resolver_type=tipo)
            it.allocate_tensors()
            its[k] = it
        di = its["builtin_ref"].get_input_details()[0]
        do = its["builtin_ref"].get_output_details()[0]
        zp = do["quantization"][1]
        acc = {f"{x}_vs_{y}": dict(valores=0, iguales=0, dif_max=0, pixeles_mascara_distintos=0,
                                   imagenes_con_diferencias=0) for x, y in PARES}
        nodos = {k: len(it._get_ops_details()) for k, it in its.items()}
        for f in casos:
            caso = Path(f["imagen"]).stem
            e = (a.tensores / caso / "entrada.bin").read_bytes()
            assert hashlib.sha256(e).hexdigest() == f["sha256_entrada_int8"], (nombre, caso, "entrada")
            x = np.frombuffer(e, np.int8).reshape(di["shape"])
            out = {}
            for k, it in its.items():
                it.set_tensor(it.get_input_details()[0]["index"], x)
                it.invoke()
                out[k] = it.get_tensor(it.get_output_details()[0]["index"]).copy()
            assert hashlib.sha256(out["builtin_ref"].tobytes()).hexdigest() == f["sha256_salida_int8"], (nombre, caso)
            for xk, yk in PARES:
                g = acc[f"{xk}_vs_{yk}"]
                o1, o2 = out[xk].astype(int), out[yk].astype(int)
                g["valores"] += o1.size
                g["iguales"] += int((o1 == o2).sum())
                g["dif_max"] = max(g["dif_max"], int(np.abs(o1 - o2).max()))
                g["pixeles_mascara_distintos"] += int(((o1 > zp) != (o2 > zp)).sum())
                g["imagenes_con_diferencias"] += int(not np.array_equal(o1, o2))
        res["imagenes_por_modelo"] = len(casos)
        res["modelos"][nombre] = dict(sha256_tflite=hashlib.sha256(Path(ruta).read_bytes()).hexdigest(),
                                      nodos_del_plan=nodos, comparaciones=acc)
    a.salida.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({m: {k: (v["iguales"], v["dif_max"], v["pixeles_mascara_distintos"])
                          for k, v in d["comparaciones"].items()} for m, d in res["modelos"].items()}, indent=1))


if __name__ == "__main__":
    main()
