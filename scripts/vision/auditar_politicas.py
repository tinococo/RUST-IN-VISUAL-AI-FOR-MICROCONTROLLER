"""Auditoría de las políticas «PAD fusionado» y «depthwise in situ» (punto 10 de la etapa 2).

Parte A, condiciones en los grafos reales (TFLite). Para cada PAD/PADV2 comprueba:
  relleno leído del tensor `paddings`, simetría, igualdad con floor(k/2) del consumidor
  (supuesto de TinyEngine, conv2d.py:89-93), kernel cuadrado, número de consumidores,
  que el consumidor sea el operador siguiente, cuantización igual en entrada y salida y
  valor de relleno (PAD rellena con el zero point de la salida; PADV2 con su constante).
  Para cada DEPTHWISE_CONV_2D: stride, dilation, depth_multiplier, si la entrada es una
  entrada del modelo, número de consumidores de la entrada y si la DW es su último lector.
Parte B, casos numéricos pequeños (NumPy, semántica de referencia de TFLite en INT8)
  que demuestran cuándo cada política es equivalente y cuándo falla.

Uso (.reverse-venv): python -I scripts/vision/auditar_politicas.py --salida <dir> nombre=ruta.tflite ...
"""
import argparse
import csv
import json
import pathlib

import numpy as np
import tflite

OPS = {getattr(tflite.BuiltinOperator, n): n for n in dir(tflite.BuiltinOperator) if n.isupper()}
NP_TIPO = {tflite.TensorType.INT32: np.int32, tflite.TensorType.INT64: np.int64}


def leer(ruta):
    m = tflite.Model.GetRootAsModel(open(ruta, "rb").read(), 0)
    g = m.Subgraphs(0)
    ops = []
    for i in range(g.OperatorsLength()):
        op = g.Operators(i)
        c = m.OperatorCodes(op.OpcodeIndex())
        ops.append(dict(i=i, tipo=OPS.get(max(c.BuiltinCode(), c.DeprecatedBuiltinCode()), "CUSTOM"), op=op,
                        ent=[op.Inputs(k) for k in range(op.InputsLength())],
                        sal=[op.Outputs(k) for k in range(op.OutputsLength())]))
    return m, g, ops


def cuant(t):
    q = t.Quantization()
    if q is None or q.ScaleLength() == 0:
        return None
    return (tuple(np.round(q.ScaleAsNumpy(), 12)), tuple(q.ZeroPointAsNumpy()))


def constante(m, g, idx):
    t = g.Tensors(idx)
    buf = m.Buffers(t.Buffer()).DataAsNumpy()
    forma = [t.Shape(k) for k in range(t.ShapeLength())]
    return np.frombuffer(buf.tobytes(), dtype=NP_TIPO[t.Type()]).reshape(forma)


def opciones_conv(op):
    o = op["op"].BuiltinOptions()
    if op["tipo"] == "CONV_2D":
        x = tflite.Conv2DOptions()
        x.Init(o.Bytes, o.Pos)
        return dict(sh=x.StrideH(), sw=x.StrideW(), dh=x.DilationHFactor(), dw=x.DilationWFactor(), mult=1,
                    padding=x.Padding())
    x = tflite.DepthwiseConv2DOptions()
    x.Init(o.Bytes, o.Pos)
    return dict(sh=x.StrideH(), sw=x.StrideW(), dh=x.DilationHFactor(), dw=x.DilationWFactor(),
                mult=x.DepthMultiplier(), padding=x.Padding())


def auditar_grafo(nombre, ruta):
    m, g, ops = leer(ruta)
    consumidores = {}
    for op in ops:
        for t in op["ent"]:
            consumidores.setdefault(t, []).append(op["i"])
    entradas = {g.Inputs(k) for k in range(g.InputsLength())}
    pads, dws = [], []
    for op in ops:
        if op["tipo"] in ("PAD", "PADV2"):
            p = constante(m, g, op["ent"][1])
            cons = consumidores.get(op["sal"][0], [])
            c0 = ops[cons[0]] if cons else None
            kh = kw = None
            if c0 is not None and c0["tipo"] in ("CONV_2D", "DEPTHWISE_CONV_2D"):
                w = g.Tensors(c0["ent"][1])
                kh, kw = w.Shape(1), w.Shape(2)
            q_in, q_out = cuant(g.Tensors(op["ent"][0])), cuant(g.Tensors(op["sal"][0]))
            relleno = "zero point de la salida"
            if op["tipo"] == "PADV2":
                v = constante(m, g, op["ent"][2]) if len(op["ent"]) > 2 else None
                relleno = f"constante {v.ravel().tolist() if v is not None else '?'}"
            ph, pw = p[1].tolist(), p[2].tolist()
            pads.append(dict(
                modelo=nombre, paso=op["i"] + 1, tipo=op["tipo"], pad_h=ph, pad_w=pw, pad_n=p[0].tolist(), pad_c=p[3].tolist(),
                simetrico=ph[0] == ph[1] and pw[0] == pw[1],
                consumidores=len(cons), consumidor=c0["tipo"] if c0 else "", consumidor_es_siguiente=bool(cons) and cons == [op["i"] + 1],
                kernel=f"{kh}x{kw}" if kh else "", kernel_cuadrado=kh == kw if kh else "",
                cumple_supuesto_tinyengine=bool(kh) and ph == [kh // 2] * 2 and pw == [kh // 2] * 2 and kh == kw and cons == [op["i"] + 1],
                padding_consumidor=("VALID" if c0 and opciones_conv(c0)["padding"] == 1 else "SAME") if kh else "",
                cuantizacion_igual=q_in == q_out, zero_point=(q_out[1][0] if q_out else ""), relleno=relleno))
        if op["tipo"] == "DEPTHWISE_CONV_2D":
            o = opciones_conv(op)
            t_in = op["ent"][0]
            cons = consumidores.get(t_in, [])
            dws.append(dict(
                modelo=nombre, paso=op["i"] + 1, stride=f"{o['sh']}x{o['sw']}", dilation=f"{o['dh']}x{o['dw']}",
                depth_multiplier=o["mult"], entrada_del_modelo=t_in in entradas, lectores_entrada=len(cons),
                dw_es_ultimo_lector=bool(cons) and max(cons) == op["i"],
                admite_in_situ=(o["mult"] == 1 and t_in not in entradas and bool(cons) and max(cons) == op["i"])))
    return pads, dws


# ---------- Parte B: casos numéricos ----------

def conv_ref(x, w, b, zp_in, s, pad, mult=1, dw=False):
    """Conv/DW INT8 de referencia: sum((x - zp_in) * w), sin recuantizar (acumulador INT32).
    Las posiciones fuera de la imagen no contribuyen (padding implícito, como TFLite)."""
    h, wd, c = x.shape
    kh, kw = w.shape[:2]
    (pt, pb), (pl, pr) = pad
    oh = (h + pt + pb - kh) // s + 1
    ow = (wd + pl + pr - kw) // s + 1
    co = c * mult if dw else w.shape[3]
    y = np.zeros((oh, ow, co), np.int64)
    for i in range(oh):
        for j in range(ow):
            for a in range(kh):
                for bb in range(kw):
                    yi, xj = i * s + a - pt, j * s + bb - pl
                    if 0 <= yi < h and 0 <= xj < wd:
                        v = x[yi, xj].astype(np.int64) - zp_in
                        if dw:
                            y[i, j] += np.repeat(v, mult) * w[a, bb].astype(np.int64)
                        else:
                            y[i, j] += v @ w[a, bb].astype(np.int64)
    return y + b


def pad_explicito(x, pad, valor):
    (pt, pb), (pl, pr) = pad
    return np.pad(x, ((pt, pb), (pl, pr), (0, 0)), constant_values=valor)


def dw_in_situ(buf, w, b, zp_in, s, pad):
    """DW in situ al estilo TinyEngine (MCUNet, Fig. 6): canal a canal, la salida del canal c
    se calcula en un temporal de un canal y se escribe sobre el canal c de la entrada."""
    h, wd, c = buf.shape
    for ch in range(c):
        tmp = conv_ref(buf[:, :, ch:ch + 1], w[:, :, ch:ch + 1], b[ch:ch + 1], zp_in, s, pad, dw=True)
        oh, ow = tmp.shape[:2]
        buf[:oh, :ow, ch] = tmp[:, :, 0]  # la región restante queda sin uso (stride 2)
    return buf[:oh, :ow, :]


def casos():
    rng = np.random.default_rng(20261204)
    res = []
    x = rng.integers(-128, 128, (7, 7, 3)).astype(np.int8)
    w = rng.integers(-127, 128, (3, 3, 3, 4)).astype(np.int8)
    b = rng.integers(-500, 500, 4)
    zp = -5
    sim = ((1, 1), (1, 1))
    # 1. PAD explícito con zero point + conv VALID == conv con padding implícito.
    a = conv_ref(pad_explicito(x, sim, zp), w, b, zp, 1, ((0, 0), (0, 0)))
    c = conv_ref(x, w, b, zp, 1, sim)
    res.append(("1 PAD(zp) + VALID frente a padding implícito, simétrico", np.array_equal(a, c), "equivalente"))
    # 2. Si el PAD rellena con 0 y zp != 0, la fusión no es equivalente.
    a = conv_ref(pad_explicito(x, sim, 0), w, b, zp, 1, ((0, 0), (0, 0)))
    res.append(("2 PAD con 0 cuando zp=-5 frente a padding implícito", np.array_equal(a, c), "NO equivalente: el relleno debe ser el zero point"))
    # 3. Padding asimétrico (0,1) fusionado con el supuesto simétrico de TinyEngine: cambia la forma o los valores.
    asim = ((0, 1), (0, 1))
    a = conv_ref(pad_explicito(x, asim, zp), w, b, zp, 2, ((0, 0), (0, 0)))
    c = conv_ref(x, w, b, zp, 2, sim)
    res.append(("3 PAD asimétrico (0,1) stride 2 frente a fusión simétrica k//2",
                a.shape == c.shape and np.array_equal(a, c), f"NO equivalente: formas {a.shape} y {c.shape}"))
    c = conv_ref(x, w, b, zp, 2, asim)
    res.append(("4 PAD asimétrico (0,1) frente a fusión con el relleno real", np.array_equal(a, c), "equivalente si el kernel admite padding asimétrico"))
    # 5-6. DW in situ, stride 1 y 2, multiplicador 1.
    wd = rng.integers(-127, 128, (3, 3, 3)).astype(np.int8)
    bd = rng.integers(-500, 500, 3)
    for s in (1, 2):
        ref = conv_ref(x, wd, bd, zp, s, sim, dw=True)
        buf = x.astype(np.int64).copy()
        out = dw_in_situ(buf, wd, bd, zp, s, sim)
        res.append((f"{4 + s} DW in situ por canales, stride {s}, multiplicador 1", np.array_equal(ref, out), "equivalente"))
    # 7. Si otro operador lee la entrada después de la DW (p. ej., un residual), el in situ la destruye.
    buf = x.astype(np.int64).copy()
    dw_in_situ(buf, wd, bd, zp, 1, sim)
    res.append(("7 Lector posterior de la entrada tras DW in situ", np.array_equal(buf, x.astype(np.int64)),
                "NO seguro: la DW debe ser el último lector de su entrada"))
    # 8. Multiplicador 2: la salida tiene más canales que la entrada; el in situ canal a canal no cabe.
    w2 = rng.integers(-127, 128, (3, 3, 6)).astype(np.int8)
    ref = conv_ref(x, w2, np.zeros(6, np.int64), zp, 1, sim, mult=2, dw=True)
    res.append(("8 DW con multiplicador 2", ref.shape[2] <= x.shape[2], f"NO aplicable: {x.shape[2]} canales de entrada, {ref.shape[2]} de salida"))
    # 9. In situ con el canal temporal: el pico es N + un canal (MCUNet, Fig. 6), no N.
    n = x.size
    res.append(("9 Memoria de la DW in situ", True, f"N + H*W = {n} + {x.shape[0] * x.shape[1]} B frente a 2N = {2 * n} B"))
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", required=True)
    ap.add_argument("modelos", nargs="+")
    a = ap.parse_args()
    sal = pathlib.Path(a.salida)
    sal.mkdir(parents=True, exist_ok=True)
    pads, dws = [], []
    for item in a.modelos:
        nombre, ruta = item.split("=", 1)
        p, d = auditar_grafo(nombre, ruta)
        pads += p
        dws += d
    for nombre_f, filas in (("pads.csv", pads), ("depthwise.csv", dws)):
        with open(sal / nombre_f, "w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=filas[0])
            w.writeheader()
            w.writerows(filas)
    rc = casos()
    with open(sal / "casos.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["caso", "resultado_igual", "conclusion"])
        w.writerows(rc)
    resumen = dict(
        pads=len(pads), pads_simetricos=sum(p["simetrico"] for p in pads),
        pads_cumplen_supuesto_tinyengine=sum(p["cumple_supuesto_tinyengine"] for p in pads),
        pads_un_consumidor_siguiente=sum(p["consumidor_es_siguiente"] for p in pads),
        pads_cuantizacion_igual=sum(bool(p["cuantizacion_igual"]) for p in pads),
        pads_tipos=sorted({p["tipo"] for p in pads}),
        dw=len(dws), dw_multiplicador_1=sum(d["depth_multiplier"] == 1 for d in dws),
        dw_admite_in_situ=sum(d["admite_in_situ"] for d in dws),
        dw_con_lector_posterior=sum(not d["dw_es_ultimo_lector"] for d in dws),
        dw_sobre_entrada_del_modelo=sum(d["entrada_del_modelo"] for d in dws),
        casos={c[0]: bool(c[1]) for c in rc})
    (sal / "resumen.json").write_text(json.dumps(resumen, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(resumen, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
