"""Reconstrucción reproducible de TinyissimoYOLO V8 sobre un fixture local FP32."""
import argparse
import csv
import hashlib
import html
import json
import math
import platform
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import onnx
import onnxruntime as ort
from onnx import helper, numpy_helper
from informe_grafo import render


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


def attribute(value):
    if isinstance(value, onnx.TensorProto):
        array = numpy_helper.to_array(value)
        if array.size <= 20:
            return array.tolist()
        return {"forma": list(array.shape), "sha256": hashlib.sha256(array.tobytes()).hexdigest()}
    return value.decode() if isinstance(value, bytes) else value


def diagram(nodes, tensors, path):
    """Un carril por intervalo activo con ramificaciones hacia todos sus consumidores."""
    gap, origin = 29, 225
    y = lambda step: 55 + gap * step
    lanes = []
    edges, boxes, external = [], [], []
    for name, t in tensors.items():
        start, uses = t["productor"], t["consumidores"]
        if start < 1 or not uses:
            continue
        lane = next((i for i, end in enumerate(lanes) if end < start), len(lanes))
        if lane == len(lanes):
            lanes.append(0)
        lanes[lane] = max(uses)
        x = origin + 12 + lane * 7
        color = ["#00778a", "#bb5900", "#72469b", "#366d21"][lane % 4]
        title = html.escape(f"{name} {t['forma']} → {uses}")
        edges.append(f'<g stroke="{color}"><title>{title}</title><path d="M{origin},{y(start)+4} H{x} V{y(max(uses))-4}"/>')
        for end in uses:
            edges.append(f'<path d="M{x},{y(end)-4} H{origin}"/><circle cx="{x}" cy="{y(end)-4}" r="1.8"/></g>' if end == uses[-1] else f'<path d="M{x},{y(end)-4} H{origin}"/>')
    for row in nodes:
        i = row["paso"]
        sources = [name for name in json.loads(row["entradas"]) if name and tensors[name]["productor"] == 0]
        if sources:
            label = " + ".join(sources)
            external.append(f'<g><title>{html.escape(label)}</title><text x="255" y="{y(i)+4}" text-anchor="end">{html.escape(label[:33])}</text><path d="M258,{y(i)} h18" stroke="#486576"/></g>')
        boxes.append(f'<g id="n{i}"><title>{html.escape(row["nombre"])}</title><rect x="6" y="{y(i)-11}" width="219" height="22" rx="3" fill="#eaf2f3" stroke="#7e9599"/><text x="12" y="{y(i)+4}">{i} · {row["operador"]} · {html.escape(row["formas_salida"][:23])}</text></g>')
    path.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{origin+305+7*len(lanes)}" height="{y(len(nodes))+35}"><style>text{{font:12px monospace}}path{{fill:none;stroke-width:1}}</style><text x="8" y="23">Entrada o inicializadores</text>' + "".join(external) + '<g transform="translate(270,0)"><text x="8" y="23">Nodo · operador · dimensiones de salida</text>' + "".join(edges + boxes) + "</g></svg>", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--nombre", default="TinyissimoYOLO V8")
    parser.add_argument("modelo", type=Path)
    parser.add_argument("fixtures", type=Path)
    parser.add_argument("--salida", type=Path, default=Path(__file__).parent)
    args = parser.parse_args()
    dest = args.salida
    dest.mkdir(parents=True, exist_ok=True)
    model = onnx.load(args.modelo)
    onnx.checker.check_model(model, full_check=True)
    inferred = onnx.shape_inference.infer_shapes(model, strict_mode=True, data_prop=True)
    graph = inferred.graph
    inputs, final = list(graph.input), list(graph.output)
    assert len(inputs) == len(final) == 1
    static = {v.name: v for v in [*inputs, *graph.value_info, *final]}
    names = [name for node in graph.node for name in node.output if name]
    assert len(set(names)) == len(names)
    # Instrumentar exclusivamente una copia en memoria. La salida intermedia se usa para
    # verificar forma y dtype, nunca para inferir consumo de RAM ni latencia del runtime.
    del graph.output[:]
    for name in names:
        info = graph.output.add()
        if name in static:
            info.CopyFrom(static[name])
        else:
            info.name = name
    options = ort.SessionOptions()
    options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_DISABLE_ALL
    options.intra_op_num_threads = 1
    session = ort.InferenceSession(inferred.SerializeToString(), options, providers=["CPUExecutionProvider"])
    fixture = args.fixtures / "input.f32"
    reference = args.fixtures / "reference_onnx.f32"
    pixels = np.fromfile(fixture, dtype="<f4").reshape(session.get_inputs()[0].shape)
    arrays = dict(zip(names, session.run(names, {inputs[0].name: pixels})))
    arrays[inputs[0].name] = pixels
    for weight in graph.initializer:
        arrays[weight.name] = numpy_helper.to_array(weight)
    expected = np.fromfile(reference, dtype="<f4").reshape(arrays[final[0].name].shape)
    actual = arrays[final[0].name]
    np.testing.assert_allclose(actual, expected, atol=1e-4, rtol=1e-4)
    consumers = defaultdict(list)
    tensors = {}
    shapes_checked = 0
    for name, a in arrays.items():
        if name in static:
            typ = static[name].type.tensor_type
            assert helper.tensor_dtype_to_np_dtype(typ.elem_type) == a.dtype
            if typ.HasField("shape"):
                assert len(typ.shape.dim) == a.ndim
                for dim, size in zip(typ.shape.dim, a.shape):
                    if dim.HasField("dim_value"):
                        assert dim.dim_value == size, name
                if all(d.HasField("dim_value") for d in typ.shape.dim):
                    shapes_checked += 1
        tensors[name] = dict(tensor=name, forma=list(a.shape), tipo=str(a.dtype), bytes=a.nbytes,
                             clase="inicializador", productor=0, ultimo_uso=0, consumidores=[])
    tensors[inputs[0].name]["clase"] = "entrada"
    rows = []
    for i, node in enumerate(graph.node, 1):
        args_in = [name for name in node.input if name]
        outputs = [name for name in node.output if name]
        parents = [tensors[name]["productor"] for name in args_in]
        assert all(p < i for p in parents)
        for name in dict.fromkeys(args_in):
            consumers[name].append(i)
        kind = "activación"
        if node.op_type == "Constant" or (node.op_type == "Identity" and tensors[args_in[0]]["clase"] in {"inicializador", "constante"}):
            kind = "constante"
        for name in outputs:
            tensors[name].update(productor=i, clase=kind)
        macs = coefficients = 0
        if node.op_type == "Conv":
            w = arrays[args_in[1]]
            macs = int(arrays[outputs[0]].size * math.prod(w.shape[1:]))
            coefficients = w.size + sum(arrays[n].size for n in args_in[2:])
        rows.append(dict(paso=i, nombre=node.name, operador=node.op_type,
                         entradas=json.dumps(list(node.input)), productores=json.dumps(parents),
                         salidas=json.dumps(outputs), formas_salida=" | ".join(str(list(arrays[n].shape)) for n in outputs),
                         atributos=json.dumps({a.name: attribute(helper.get_attribute_value(a)) for a in node.attribute}),
                         coeficientes_conv=coefficients, MAC_conv=macs,
                         elementos_salida=sum(arrays[n].size for n in outputs)))
    for name, tensor in tensors.items():
        tensor["consumidores"] = consumers[name]
        tensor["ultimo_uso"] = max([tensor["productor"], *consumers[name]])
    tensors[final[0].name]["ultimo_uso"] = len(rows) + 1
    activation = [t for t in tensors.values() if t["clase"] in {"entrada", "activación"}]
    memory = []
    for row in rows:
        step = row["paso"]
        alive = [t for t in activation if t["productor"] <= step <= t["ultimo_uso"]]
        memory.append(dict(paso=step, operador=row["operador"], bytes_simultaneos=sum(t["bytes"] for t in alive),
                           vivos=json.dumps([t["tensor"] for t in alive])))
    # Segunda contabilidad incremental. Se reserva salida antes de liberar entradas.
    changes = Counter()
    for t in activation:
        changes[t["productor"]] += t["bytes"]
        changes[t["ultimo_uso"] + 1] -= t["bytes"]
    current = changes[0]
    for point in memory:
        current += changes[point["paso"]]
        assert point["bytes_simultaneos"] == current
    peak = max(memory, key=lambda record: record["bytes_simultaneos"])
    summary = dict(sha256_modelo=digest(args.modelo), sha256_entrada=digest(fixture), sha256_referencia=digest(reference),
                   python=sys.version.split()[0], plataforma=platform.machine(), onnx=onnx.__version__,
                   onnxruntime=ort.__version__, numpy=np.__version__, opset={o.domain or "ai.onnx":o.version for o in model.opset_import},
                   nodos=len(rows), operadores=dict(Counter(n.op_type for n in graph.node)), tensores=len(tensors),
                   formas_estaticas_completas_contrastadas=shapes_checked, MAC_conv=sum(r["MAC_conv"] for r in rows),
                   coeficientes_conv_con_sesgos=sum(r["coeficientes_conv"] for r in rows),
                   bytes_inicializadores=sum(t["bytes"] for t in tensors.values() if t["clase"] == "inicializador"),
                   pico_activaciones_B=peak["bytes_simultaneos"], pasos_pico=[m["paso"] for m in memory if m["bytes_simultaneos"]==peak["bytes_simultaneos"]],
                   error_maximo_absoluto_fixture=float(np.max(np.abs(expected - actual))))
    write_csv(dest / "nodos.csv", rows)
    write_csv(dest / "tensores.csv", list(tensors.values()))
    write_csv(dest / "memoria.csv", memory)
    reuse = []
    for row in rows:
        step = row["paso"]
        for name in json.loads(row["salidas"]):
            t = tensors[name]
            if t["clase"] != "activación":
                continue
            # Emparejamiento ilustrativo independiente por destino, sin asignar una arena.
            available = [a for a in activation if a["ultimo_uso"] < step and a["bytes"] >= t["bytes"] and a["clase"] != "entrada"]
            if available:
                best = min(available, key=lambda a: (a["bytes"], -a["ultimo_uso"]))
                reuse.append(dict(paso=step, salida=name, candidato=best["tensor"], ultimo_uso=best["ultimo_uso"],
                                  capacidad_B=best["bytes"], necesarios_B=t["bytes"], modalidad="intervalos disjuntos"))
            if row["operador"] in {"Mul","Add","Sub","Div","Sigmoid"}:
                for source in dict.fromkeys(json.loads(row["entradas"])):
                    a = tensors[source]
                    if a["clase"] == "activación" and a["ultimo_uso"] == step and a["forma"] == t["forma"] and a["tipo"] == t["tipo"]:
                        reuse.append(dict(paso=step, salida=name, candidato=source, ultimo_uso=step,
                                          capacidad_B=a["bytes"], necesarios_B=t["bytes"], modalidad="in-place elemental condicional"))
    write_csv(dest / "reutilizacion.csv", reuse)
    diagram(rows, tensors, dest / "grafo.svg")
    render(dest, rows, list(tensors.values()), memory, reuse, summary, args.nombre, actual.shape[-1])
    (dest / "resumen.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False)+"\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
