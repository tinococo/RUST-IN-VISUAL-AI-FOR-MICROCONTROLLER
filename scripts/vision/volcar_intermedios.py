"""Vuelca todos los tensores intermedios del intérprete de TFLite (kernels de referencia).

Usa experimental_preserve_all_tensors=True y BUILTIN_REF (sin XNNPACK), con una
entrada binaria dada. Escribe <salida>/<indice>.bin y indice.json con nombre,
forma, dtype, escala, zero point, productor y orden de ejecución, para comparar
capa a capa con otros runtimes.

Uso (.tflite-venv): python -I scripts/vision/volcar_intermedios.py --modelo m.tflite --entrada e.bin --salida <dir>
"""
import argparse
import json
import pathlib

import numpy as np
import tensorflow as tf


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--modelo", required=True)
    ap.add_argument("--entrada", required=True)
    ap.add_argument("--salida", required=True)
    a = ap.parse_args()
    it = tf.lite.Interpreter(model_path=a.modelo, experimental_preserve_all_tensors=True,
                             experimental_op_resolver_type=tf.lite.experimental.OpResolverType.BUILTIN_REF)
    it.allocate_tensors()
    d = it.get_input_details()[0]
    x = np.frombuffer(pathlib.Path(a.entrada).read_bytes(), dtype=d["dtype"]).reshape(d["shape"])
    it.set_tensor(d["index"], x)
    it.invoke()
    sal = pathlib.Path(a.salida)
    sal.mkdir(parents=True, exist_ok=True)
    productor = {}
    for o in it._get_ops_details():
        for t in o["outputs"]:
            productor[int(t)] = (int(o["index"]), o["op_name"])
    indice = []
    for t in it.get_tensor_details():
        i = t["index"]
        if i not in productor and i != d["index"]:
            continue  # constantes (pesos, sesgos, formas)
        v = it.get_tensor(i)
        (sal / f"{i}.bin").write_bytes(np.ascontiguousarray(v).tobytes())
        q = t["quantization_parameters"]
        indice.append(dict(indice=i, nombre=t["name"], forma=list(map(int, v.shape)), dtype=str(v.dtype),
                           escala=[float(s) for s in q["scales"]], zero_point=[int(z) for z in q["zero_points"]],
                           paso=productor.get(i, (-1, "ENTRADA"))[0], operador=productor.get(i, (-1, "ENTRADA"))[1]))
    indice.sort(key=lambda r: r["paso"])
    (sal / "indice.json").write_text(json.dumps(indice, ensure_ascii=False, indent=1), encoding="utf-8")
    print(len(indice), "tensores")


if __name__ == "__main__":
    main()
