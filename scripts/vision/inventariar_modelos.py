"""Inventario físico de modelos de NEUROYAMS.

Lee el registro curado (results/modelos/inventario-modelos/registro.csv), localiza cada
archivo bajo la raíz del laboratorio y comprueba su contenido real: tamaño,
SHA-256 recalculado, firma binaria (TFLite «TFL3», ONNX protobuf o puntero Git
LFS), dtypes y formas de entrada/salida, dtypes internos y tipo de cuantización
de los pesos. Contrasta el SHA-256 con procedencia.csv del PR #48 cuando existe.

Uso (entorno .reverse-venv, que contiene `tflite` y `onnx`):
    python -I scripts/vision/inventariar_modelos.py --lab D:/investigacion/NEUROYAMS-LAB \
        --registro results/modelos/inventario-modelos/registro.csv \
        --pr48 <evidencia>/results/tinyai-tflite/procedencia.csv \
        --salida results/modelos/inventario-modelos/manifiesto.csv
"""
import argparse
import collections
import csv
import hashlib
import json
import pathlib

import onnx
import tflite

TIPOS_TFLITE = {getattr(tflite.TensorType, n): n for n in dir(tflite.TensorType) if n.isupper()}
OPS_TFLITE = {getattr(tflite.BuiltinOperator, n): n for n in dir(tflite.BuiltinOperator) if n.isupper()}


def sha256(ruta):
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def firma(ruta):
    cab = open(ruta, "rb").read(200)
    if cab.startswith(b"version https://git-lfs"):
        return "puntero-lfs"
    if cab[4:8] == b"TFL3":
        return "tflite"
    if ruta.suffix == ".onnx" and cab[:1] == b"\x08":  # campo 1 (ir_version) de ModelProto
        return "onnx"
    return "desconocida"


def forma(t):
    return "x".join(str(t.Shape(i)) for i in range(t.ShapeLength())) or "escalar"


def inspeccionar_tflite(ruta):
    m = tflite.Model.GetRootAsModel(open(ruta, "rb").read(), 0)
    g = m.Subgraphs(0)
    tensores = [g.Tensors(i) for i in range(g.TensorsLength())]
    es = lambda idx: ";".join(f"{TIPOS_TFLITE[tensores[i].Type()]}[{forma(tensores[i])}]" for i in idx)
    ops = collections.Counter()
    for i in range(g.OperatorsLength()):
        op = g.Operators(i)
        cod = m.OperatorCodes(op.OpcodeIndex())
        ops[OPS_TFLITE.get(max(cod.BuiltinCode(), cod.DeprecatedBuiltinCode()), "CUSTOM")] += 1
    # Pesos: tensores con buffer no vacío. Cuantización por canal si hay más de una escala.
    tipos_pesos, por_canal, por_tensor = collections.Counter(), 0, 0
    tipos_act = collections.Counter()
    for t in tensores:
        con_datos = m.Buffers(t.Buffer()).DataLength() > 0
        (tipos_pesos if con_datos else tipos_act)[TIPOS_TFLITE[t.Type()]] += 1
        q = t.Quantization()
        if con_datos and q is not None and q.ScaleLength() > 0:
            if q.ScaleLength() > 1:
                por_canal += 1
            else:
                por_tensor += 1
    return dict(
        entrada=es([g.Inputs(i) for i in range(g.InputsLength())]),
        salida=es([g.Outputs(i) for i in range(g.OutputsLength())]),
        operadores=g.OperatorsLength(),
        tipos_operador=";".join(f"{k}:{v}" for k, v in sorted(ops.items())),
        dtypes_pesos=";".join(f"{k}:{v}" for k, v in sorted(tipos_pesos.items())),
        dtypes_activaciones=";".join(f"{k}:{v}" for k, v in sorted(tipos_act.items())),
        cuantizacion_pesos=f"por_canal:{por_canal};por_tensor:{por_tensor}",
        subgrafos=m.SubgraphsLength(),
    )


def inspeccionar_onnx(ruta):
    m = onnx.load(str(ruta), load_external_data=False)
    nombre_tipo = {v: k for k, v in onnx.TensorProto.DataType.items()}
    def es(vals):
        out = []
        for v in vals:
            tt = v.type.tensor_type
            dims = "x".join(str(d.dim_value or d.dim_param) for d in tt.shape.dim)
            out.append(f"{nombre_tipo[tt.elem_type]}[{dims}]")
        return ";".join(out)
    iniciales = {i.name for i in m.graph.initializer}
    ops = collections.Counter(n.op_type for n in m.graph.node)
    return dict(
        entrada=es([i for i in m.graph.input if i.name not in iniciales]),
        salida=es(m.graph.output),
        operadores=len(m.graph.node),
        tipos_operador=";".join(f"{k}:{v}" for k, v in sorted(ops.items())),
        dtypes_pesos=";".join(f"{k}:{v}" for k, v in sorted(collections.Counter(nombre_tipo[i.data_type] for i in m.graph.initializer).items())),
        dtypes_activaciones="",
        cuantizacion_pesos="no aplica (FP32)" if not any(o in ops for o in ("QuantizeLinear", "QLinearConv")) else "QDQ",
        subgrafos=1,
        opset=";".join(f"{o.domain or 'ai.onnx'}:{o.version}" for o in m.opset_import),
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lab", required=True)
    ap.add_argument("--registro", required=True)
    ap.add_argument("--pr48")
    ap.add_argument("--salida", required=True)
    a = ap.parse_args()
    lab = pathlib.Path(a.lab)
    pr48 = {}
    if a.pr48:
        for r in csv.DictReader(open(a.pr48, encoding="utf-8")):
            pr48[r["modelo"]] = r
    filas = []
    for r in csv.DictReader(open(a.registro, encoding="utf-8")):
        f = dict(r)
        f.update(ruta_absoluta="", bytes="", sha256="", formato="", disponibilidad_local="",
                 sha256_pr48="", coincide_pr48="", entrada="", salida="", precision_interfaz="",
                 operadores="", tipos_operador="", dtypes_pesos="", dtypes_activaciones="",
                 cuantizacion_pesos="", subgrafos="", opset="")
        if not r["ruta"]:
            f["disponibilidad_local"] = "sin artefacto (" + r["notas"] + ")"
            filas.append(f)
            continue
        ruta = lab / r["ruta"]
        f["ruta_absoluta"] = str(ruta).replace("\\", "/")
        if not ruta.is_file():
            f["disponibilidad_local"] = "ausente"
            filas.append(f)
            continue
        f["bytes"] = ruta.stat().st_size
        f["sha256"] = sha256(ruta)
        f["formato"] = firma(ruta)
        if f["formato"] == "tflite":
            f.update(inspeccionar_tflite(ruta))
        elif f["formato"] == "onnx":
            f.update(inspeccionar_onnx(ruta))
        f["disponibilidad_local"] = {"tflite": "archivo real", "onnx": "archivo real",
                                     "puntero-lfs": "solo puntero LFS"}.get(f["formato"], "contenido no reconocido")
        tipos = {x.split("[")[0] for x in (f["entrada"] + ";" + f["salida"]).split(";") if x}
        f["precision_interfaz"] = "/".join(sorted(tipos))
        if r["nombre"] in pr48:
            f["sha256_pr48"] = pr48[r["nombre"]]["sha256"]
            f["coincide_pr48"] = "sí" if f["sha256_pr48"] == f["sha256"] else "NO"
        filas.append(f)
    campos = list(filas[0].keys())
    with open(a.salida, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=campos)
        w.writeheader()
        w.writerows(filas)
    resumen = collections.Counter(f["disponibilidad_local"].split(" (")[0] for f in filas)
    discrep = [f["nombre"] for f in filas if f["coincide_pr48"] == "NO"]
    sin_pr48 = sorted(set(pr48) - {f["nombre"] for f in filas})
    print(json.dumps(dict(modelos=len(filas), disponibilidad=resumen, discrepancias_sha_pr48=discrep,
                          en_pr48_sin_registro=sin_pr48,
                          precision=collections.Counter(f["precision_interfaz"] for f in filas if f["precision_interfaz"])),
                     ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
