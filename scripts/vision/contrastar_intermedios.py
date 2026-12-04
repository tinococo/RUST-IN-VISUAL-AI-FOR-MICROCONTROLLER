"""Compara valores FP32 observables en ambos grafos, incluidos los extremos RGB."""
import argparse
import csv
import hashlib
import io
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import onnx
import onnxruntime as ort


def ejecutar(modelo, fixture, grafo, ejecutable, destino):
    red = onnx.shape_inference.infer_shapes(onnx.load(modelo))
    hechos = {v.name: v for v in [*red.graph.value_info, *red.graph.output]}
    originales = {v.name for v in red.graph.output}
    with grafo.open(encoding="utf-8") as f:
        etiquetas = {e for n in csv.DictReader(f) if n["operador"] != "Const" for e in n["etiquetas"].split("|")
                     if e in hechos and hechos[e].type.tensor_type.elem_type == onnx.TensorProto.FLOAT}
    assert originales <= etiquetas
    for e in sorted(etiquetas - originales):
        red.graph.output.append(hechos[e])
    opciones = ort.SessionOptions()
    opciones.graph_optimization_level = ort.GraphOptimizationLevel.ORT_DISABLE_ALL
    opciones.inter_op_num_threads = opciones.intra_op_num_threads = 1
    sesion = ort.InferenceSession(red.SerializeToString(), opciones, providers=["CPUExecutionProvider"])
    entrada = sesion.get_inputs()[0]
    x = np.fromfile(fixture, dtype="<f4").reshape(entrada.shape)
    rejilla = (np.indices(x.shape[-2:]).sum(axis=0) % 2).astype("<f4")
    casos = dict(archivado=x, ceros=np.zeros_like(x), unos=np.ones_like(x),
                 ajedrez=np.broadcast_to(rejilla, x.shape).copy())
    etiquetas = sorted(etiquetas)
    with destino.open("w", newline="", encoding="utf-8") as f, tempfile.TemporaryDirectory() as temp:
        dir_temp = Path(temp)
        tabla = csv.writer(f)
        tabla.writerow(["fixture", "sha256_entrada", "etiqueta", "elementos", "error_maximo", "fuera_tolerancia"])
        for nombre, imagen in casos.items():
            imagen.tofile(dir_temp / "input.f32")
            valores = sesion.run(etiquetas, {entrada.name: imagen})
            with (dir_temp / "etiquetas.tsv").open("w", encoding="utf-8") as indice:
                for i, (e, valor) in enumerate(zip(etiquetas, valores)):
                    valor.astype("<f4").tofile(dir_temp / f"{i}.f32")
                    indice.write(f"{e}\t{i}.f32\t{','.join(map(str,valor.shape))}\n")
            proceso = subprocess.run([ejecutable, modelo, dir_temp], capture_output=True, text=True)
            for r in csv.DictReader(io.StringIO(proceso.stdout)):
                tabla.writerow([nombre, hashlib.sha256(imagen.tobytes()).hexdigest(), *r.values()])
            if proceso.returncode:
                raise RuntimeError(proceso.stderr)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for campo in ("modelo", "fixture", "grafo", "ejecutable", "destino"):
        p.add_argument(campo, type=Path)
    ejecutar(**vars(p.parse_args()))
