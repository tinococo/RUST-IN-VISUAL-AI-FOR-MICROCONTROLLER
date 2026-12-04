"""Benchmark serial y perfil CPU independientes sobre un fixture FP32 archivado."""
import argparse
import csv
import gzip
import hashlib
import json
import platform
from collections import defaultdict
from pathlib import Path
from time import perf_counter_ns

import numpy as np
import onnxruntime as ort


def escribir(ruta, cabecera, filas):
    with ruta.open("w", newline="", encoding="utf-8") as f:
        tabla = csv.writer(f)
        tabla.writerow(cabecera)
        tabla.writerows(filas)


def ejecutar(modelo, entrada, referencia, salida):
    salida.mkdir(parents=True, exist_ok=True)
    opciones = ort.SessionOptions()
    opciones.intra_op_num_threads = opciones.inter_op_num_threads = 1
    opciones.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    x = np.fromfile(entrada, dtype="<f4")
    y = np.fromfile(referencia, dtype="<f4")
    config = dict(providers=["CPUExecutionProvider"], sess_options=opciones)
    inicio = perf_counter_ns()
    sesion = ort.InferenceSession(str(modelo), **config)
    carga = perf_counter_ns() - inicio
    meta = sesion.get_inputs()[0]
    feed = {meta.name: x.reshape(meta.shape)}
    inicio = perf_counter_ns()
    actual = sesion.run(None, feed)[0].ravel()
    primera = perf_counter_ns() - inicio
    np.testing.assert_allclose(actual, y, rtol=1e-3, atol=1e-4)
    for _ in range(30):
        sesion.run(None, feed)
    tiempos = []
    for _ in range(300):
        inicio = perf_counter_ns()
        sesion.run(None, feed)
        tiempos.append(perf_counter_ns() - inicio)
    escribir(salida / "latencias.csv", ["repeticion", "ns"], enumerate(tiempos, 1))
    del sesion
    opciones.enable_profiling = True
    opciones.profile_file_prefix = str(salida.resolve() / "perfil")
    sesion = ort.InferenceSession(str(modelo), **config)
    # El perfil incluye calentamiento. Las últimas 30 ventanas model_run son la muestra.
    for _ in range(60):
        sesion.run(None, feed)
    bruto = Path(sesion.end_profiling())
    eventos = json.loads(bruto.read_bytes())
    ventanas = [e for e in eventos if e["name"] == "model_run"]
    assert len(ventanas) == 60
    por_nodo = defaultdict(list)
    filas = []
    for i, ventana in enumerate(ventanas[30:], 1):
        for e in eventos:
            if e["name"].endswith("_kernel_time") and ventana["ts"] <= e["ts"] and e["ts"] + e["dur"] <= ventana["ts"] + ventana["dur"]:
                clave = (e["args"]["node_index"], e["name"], e["args"]["op_name"])
                por_nodo[clave].append(e["dur"])
                filas.append((i, *clave, e["dur"]))
    assert por_nodo and all(len(v) == 30 for v in por_nodo.values())
    escribir(salida / "operadores.csv", ["iteracion", "id", "nodo", "operador", "us"], filas)
    with gzip.open(salida / "perfil.json.gz", "wb") as f:
        f.write(bruto.read_bytes())
    bruto.unlink()
    resumen = dict(onnxruntime=ort.__version__, numpy=np.__version__, python=platform.python_version(),
                   hilos_intra=1, hilos_inter=1, carga_ns=carga, primera_ns=primera,
                   media_ns=np.mean(tiempos), desviacion_muestral_ns=np.std(tiempos, ddof=1),
                   percentiles_ns=dict(zip(["p50","p95","p99"], np.percentile(tiempos,[50,95,99]))),
                   inferencias_por_s=1e9/np.mean(tiempos), nodos_perfilados=len(por_nodo),
                   error_max=float(np.max(np.abs(actual-y))),
                   sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in [modelo,entrada,referencia]})
    (salida / "resumen.json").write_text(json.dumps(resumen, indent=2), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for nombre in ["modelo", "entrada", "referencia", "salida"]:
        parser.add_argument(nombre, type=Path)
    ejecutar(**vars(parser.parse_args()))
