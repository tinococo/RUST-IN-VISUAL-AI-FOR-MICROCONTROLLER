"""Proceso auxiliar de TFLite para el host. Se ejecuta con el intérprete de `.tflite-venv`.

Solo importa tensorflow, numpy y la biblioteca estándar. Protocolo: una orden JSON por
línea en stdin, una respuesta JSON por línea en stdout. Los arrays viajan en archivos
`.npy` / `.npz` dentro de un directorio indicado por la orden. Los mensajes de
TensorFlow salen por stderr; stdout queda reservado para las respuestas.

Órdenes: `cargar`, `inferir`, `salir`.
"""
import json
import os
import sys
import time

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")

_interpretes = {}


def _lista(a):
    return [] if a is None else a.tolist()


def _opciones(op, esquema):
    o = op.builtinOptions
    if o is None:
        return {}
    res = {}
    for campo, clave in [("strideH", "stride_h"), ("strideW", "stride_w"),
                         ("dilationHFactor", "dilatacion_h"), ("dilationWFactor", "dilatacion_w"),
                         ("filterHeight", "filtro_h"), ("filterWidth", "filtro_w"),
                         ("depthMultiplier", "multiplicador")]:
        if hasattr(o, campo):
            res[clave] = int(getattr(o, campo))
    if hasattr(o, "padding"):
        res["padding"] = {0: "SAME", 1: "VALID"}.get(o.padding, int(o.padding))
    return res


def _opciones_flatbuffer(ruta):
    """Opciones de cada operador desde el flatbuffer; (lista | None, motivo | None)."""
    try:
        from tensorflow.lite.python import schema_py_generated as esquema
        from tensorflow.lite.tools import flatbuffer_utils
        modelo = flatbuffer_utils.read_model(ruta)
        nombres = {v: k for k, v in vars(esquema.BuiltinOperator).items() if not k.startswith("_")}
        sg = modelo.subgraphs[0]
        res = []
        for op in sg.operators:
            c = modelo.operatorCodes[op.opcodeIndex]
            res.append({"op_name": nombres.get(max(c.builtinCode, c.deprecatedBuiltinCode)),
                        "opciones": _opciones(op, esquema)})
        return res, None
    except Exception as e:  # noqa: BLE001
        return None, f"{type(e).__name__}: {e}"


def _interprete(tf, ruta, preservar):
    clave = (ruta, preservar)
    if clave not in _interpretes:
        it = tf.lite.Interpreter(
            model_path=ruta, num_threads=1,
            experimental_op_resolver_type=tf.lite.experimental.OpResolverType.BUILTIN_REF,
            experimental_preserve_all_tensors=preservar)
        it.allocate_tensors()
        _interpretes[clave] = it
    return _interpretes[clave]


def _grafo_flatbuffer(ruta, np):
    """Descripción del grafo solo con el flatbuffer, cuando el intérprete no puede cargarlo."""
    from tensorflow.lite.python import schema_py_generated as esquema
    from tensorflow.lite.tools import flatbuffer_utils
    tipos = {v: k.lower() for k, v in vars(esquema.TensorType).items() if not k.startswith("_")}
    nombres_op = {v: k for k, v in vars(esquema.BuiltinOperator).items() if not k.startswith("_")}
    modelo = flatbuffer_utils.read_model(ruta)
    sg = modelo.subgraphs[0]
    tensores = []
    for i, t in enumerate(sg.tensors):
        q = t.quantization
        nombre = t.name.decode() if isinstance(t.name, bytes) else t.name
        tensores.append({
            "indice": i, "nombre": nombre, "forma": [int(v) for v in (t.shape if t.shape is not None else [])],
            "dtype": tipos.get(t.type, str(t.type)),
            "escalas": [] if q is None or q.scale is None else [float(v) for v in q.scale],
            "puntos_cero": [] if q is None or q.zeroPoint is None else [int(v) for v in q.zeroPoint],
            "dim_cuantizada": 0 if q is None else int(q.quantizedDimension)})
    ops = []
    for op in sg.operators:
        c = modelo.operatorCodes[op.opcodeIndex]
        ops.append({"op_name": nombres_op.get(max(c.builtinCode, c.deprecatedBuiltinCode)),
                    "entradas": [int(i) for i in op.inputs if i >= 0],
                    "salidas": [int(i) for i in op.outputs],
                    "opciones": _opciones(op, esquema)})
    return tensores, ops, [int(i) for i in sg.inputs], [int(i) for i in sg.outputs]


def cargar(tf, np, cmd):
    ruta = cmd["ruta"]
    versiones = {"tensorflow": tf.__version__, "numpy": np.__version__,
                 "python": sys.version.split()[0]}
    try:
        it = _interprete(tf, ruta, False)
    except Exception as e:  # noqa: BLE001
        # El intérprete rechaza el modelo: se describe el grafo desde el flatbuffer, sin ejecutarlo.
        tensores, ops, ent, sal = _grafo_flatbuffer(ruta, np)
        return {"ok": True, "ejecutable": False, "motivo_ejecucion": f"{type(e).__name__}: {e}"[:400],
                "tensores": tensores, "operadores": ops, "motivo_operadores": None,
                "motivo_opciones": None, "entradas": ent, "salidas": sal, "versiones": versiones}
    tensores = []
    for d in it.get_tensor_details():
        q = d.get("quantization_parameters", {})
        tensores.append({
            "indice": int(d["index"]), "nombre": d["name"], "forma": [int(v) for v in d["shape"]],
            "dtype": np.dtype(d["dtype"]).name,
            "escalas": _lista(q.get("scales")), "puntos_cero": _lista(q.get("zero_points")),
            "dim_cuantizada": int(q.get("quantized_dimension", 0))})
    ops, motivo_ops = None, None
    try:
        ops = [{"op_name": o["op_name"], "entradas": [int(i) for i in o["inputs"] if i >= 0],
                "salidas": [int(i) for i in o["outputs"]]} for o in it._get_ops_details()]
    except Exception as e:  # noqa: BLE001
        motivo_ops = f"_get_ops_details falló: {type(e).__name__}: {e}"
    fb, motivo_fb = _opciones_flatbuffer(ruta)
    if ops is not None and fb is not None:
        if len(fb) == len(ops) and all(a["op_name"] == b["op_name"] for a, b in zip(fb, ops)):
            for o, f in zip(ops, fb):
                o["opciones"] = f["opciones"]
        else:
            motivo_fb = "los operadores del flatbuffer no coinciden con los del intérprete"
    return {"ok": True, "ejecutable": True, "tensores": tensores, "operadores": ops,
            "motivo_operadores": motivo_ops, "motivo_opciones": motivo_fb,
            "entradas": [int(d["index"]) for d in it.get_input_details()],
            "salidas": [int(d["index"]) for d in it.get_output_details()],
            "versiones": versiones}


def inferir(tf, np, cmd):
    ruta, modo, rep = cmd["ruta"], cmd["modo"], max(1, int(cmd.get("repeticiones", 1)))
    inspeccion = modo == "inspeccion"
    it = _interprete(tf, ruta, inspeccion)
    entrada = it.get_input_details()[0]
    x = np.load(cmd["entrada"])
    if x.dtype != np.dtype(entrada["dtype"]) or list(x.shape) != [int(v) for v in entrada["shape"]]:
        return {"ok": False, "error": f"entrada {x.dtype}{list(x.shape)} distinta de la del modelo "
                                      f"{np.dtype(entrada['dtype']).name}{list(entrada['shape'])}"}
    tiempos = []
    for _ in range(rep):
        it.set_tensor(entrada["index"], x)
        t0 = time.perf_counter_ns()
        it.invoke()
        tiempos.append((time.perf_counter_ns() - t0) / 1000.0)
    sal = it.get_output_details()[0]
    d = cmd["dir"]
    np.save(os.path.join(d, "salida.npy"), it.get_tensor(sal["index"]))
    resp = {"ok": True, "tiempos_us": tiempos, "indice_salida": int(sal["index"]),
            "preservo_todos": inspeccion}
    if inspeccion:
        # Activaciones: tensores producidos (entrada del modelo y salidas de operadores).
        producidos = {int(i) for i in cmd.get("producidos", [])} or None
        acts, no_leidos = {}, []
        for det in it.get_tensor_details():
            i = int(det["index"])
            if producidos is not None and i not in producidos:
                continue
            try:
                acts[f"t{i}"] = it.get_tensor(i)
            except Exception:  # noqa: BLE001
                no_leidos.append(i)
        np.savez(os.path.join(d, "activaciones.npz"), **acts)
        resp["no_leidos"] = no_leidos
    return resp


def main():
    salida = sys.stdout
    sys.stdout = sys.stderr
    import numpy as np
    import tensorflow as tf
    salida.write(json.dumps({"ok": True, "listo": True, "tensorflow": tf.__version__}) + "\n")
    salida.flush()
    ordenes = {"cargar": cargar, "inferir": inferir}
    for linea in sys.stdin:
        linea = linea.strip()
        if not linea:
            continue
        try:
            cmd = json.loads(linea)
            if cmd.get("orden") == "salir":
                break
            resp = ordenes[cmd["orden"]](tf, np, cmd)
        except Exception as e:  # noqa: BLE001
            resp = {"ok": False, "error": f"{type(e).__name__}: {e}"}
        salida.write(json.dumps(resp) + "\n")
        salida.flush()


if __name__ == "__main__":
    main()
