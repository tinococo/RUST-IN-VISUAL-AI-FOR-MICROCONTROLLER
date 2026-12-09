"""Reconstrucción arquitectónica de modelos TFLite cuantizados.

Para cada modelo:
- segmenta el grafo en unidades: convolución inicial, bloques MBConv (expansión 1×1, depthwise k×k,
  proyección 1×1 y suma residual) y convoluciones separables, cabeza, pooling y clasificador;
- propaga el campo receptivo (RF) y el salto acumulado (producto de strides) por cada tensor;
- agrupa parámetros, MAC y memoria de activaciones por resolución espacial de salida;
- calcula una firma de la secuencia de unidades para comparar modelos;
- contrasta la secuencia con la configuración oficial (JSON de MCUNet) y las cifras publicadas.

Reutiliza el parser auditado de `analizar_tflite.py`: lee el flatbuffer sin el intérprete, por lo que también
admite archivos que TF 2.15 rechaza (p. ej. person_detect, con quantized_dimension=3 en tensores 1-D).

Uso (venv de TFLite):
  python -I scripts/vision/reconstruir_arquitectura.py --salida results/modelos/reconstruccion-arquitecturas
"""
import argparse
import csv
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from analizar_tflite import BYTES_TIPO, NOMBRES_TIPO, codigo_op, flatbuffer_utils, mac, opciones  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
LAB = RAIZ.parent
CONFIGS = LAB / "upstream/mcunet-release/configs"
PERSON_DETECT = RAIZ.parent / "RUST-IN-VISUAL-AI-FOR-MICROCONTROLLER/.vision-data/person_detect.tflite"

# Modelo del manifiesto -> configuración JSON oficial (hanlab18.mit.edu/projects/tinyml/mcunet/release/).
CONFIG_OFICIAL = {
    "mcunet-in0": "mcunet-10fps_imagenet", "mcunet-in1": "mcunet-5fps_imagenet",
    "mcunet-in2": "mcunet-256kb-1mb_imagenet", "mcunet-in3": "mcunet-320kb-1mb_imagenet",
    "mcunet-in4": "mcunet-512kb-2mb_imagenet", "mbv2-w035-r144": "mbv2-w0.35-r144_imagenet",
    "proxyless-w03-r176": "proxyless-w0.3-r176_imagenet", "mcunet-vww0-oficial": "mcunet-10fps_vww",
    "mcunet-vww1-oficial": "mcunet-5fps_vww", "mcunet-vww2-oficial": "mcunet-320kb-1mb_vww",
    # Redundantes: misma configuración que su versión directa.
    "mcunet-10fps-vww": "mcunet-10fps_vww", "mcunet-5fps-vww": "mcunet-5fps_vww",
    "mcunet-320kb-1mb-vww": "mcunet-320kb-1mb_vww", "tinyengine-vww": "mcunet-5fps_vww",
}

# Cifras publicadas. Fuente exacta en la columna `fuente`.
README_MCUNET = "upstream/mcunet README.md@9c164f8 (tabla del model zoo)"
PUBLICADO = [
    # modelo, métrica, valor, unidad, fuente
    ("mbv2-w035-r144", "MAC", 23.5e6, "", README_MCUNET), ("mbv2-w035-r144", "parametros", 0.75e6, "", README_MCUNET),
    ("proxyless-w03-r176", "MAC", 38.3e6, "", README_MCUNET), ("proxyless-w03-r176", "parametros", 0.75e6, "", README_MCUNET),
    ("mcunet-in0", "MAC", 6.4e6, "", README_MCUNET), ("mcunet-in0", "parametros", 0.75e6, "", README_MCUNET),
    ("mcunet-in1", "MAC", 12.8e6, "", README_MCUNET), ("mcunet-in1", "parametros", 0.64e6, "", README_MCUNET),
    ("mcunet-in2", "MAC", 67.3e6, "", README_MCUNET), ("mcunet-in2", "parametros", 0.73e6, "", README_MCUNET),
    ("mcunet-in3", "MAC", 81.8e6, "", README_MCUNET), ("mcunet-in3", "parametros", 0.74e6, "", README_MCUNET),
    ("mcunet-in4", "MAC", 125.9e6, "", README_MCUNET), ("mcunet-in4", "parametros", 1.73e6, "", README_MCUNET),
    ("mcunet-vww0-oficial", "MAC", 6.0e6, "", README_MCUNET), ("mcunet-vww0-oficial", "parametros", 0.37e6, "", README_MCUNET),
    ("mcunet-vww1-oficial", "MAC", 11.6e6, "", README_MCUNET), ("mcunet-vww1-oficial", "parametros", 0.43e6, "", README_MCUNET),
    ("mcunet-vww2-oficial", "MAC", 55.8e6, "", README_MCUNET), ("mcunet-vww2-oficial", "parametros", 0.64e6, "", README_MCUNET),
    ("micronets-vww2-oficial", "Mops", 5.3e6, "", "MicroNets (MLSys 2021), Tabla 4, MicroNet-VWW-2"),
    ("micronets-vww3-oficial", "Mops", 45.2e6, "", "MicroNets (MLSys 2021), Tabla 4, MicroNet-VWW-3"),
    ("micronets-vww4-oficial", "Mops", 37.7e6, "", "MicroNets (MLSys 2021), Tabla 4, MicroNet-VWW-4"),
    ("nanou-botanicgarden", "parametros", 3357, "", "Nano-U, Tabla IV"),
    ("nanou-tinyagri", "parametros", 3357, "", "Nano-U, Tabla IV"),
    ("person-detect-tflm", "parametros", 210708, "", "Nano-U, Tabla IV (MobileNetV1-0.25)"),
    ("person-detect-tflm", "capas", 30, "", "MicroFlow, Tabla 3"),
]

# Contraste manual de la secuencia reconstruida con el código, los presets o las figuras del paper cuando no hay
# configuración legible por máquina: (texto, ¿valida la arquitectura completa?).
CONTRASTE_MANUAL = {
    "nanou-botanicgarden": (
        "Igual a create_nano_u (upstream/Nano-U@db997ca, src/nanou/architectures.py) con el preset del paper "
        "(filters [4, 8, 16], bottleneck 16): dos DW-sep por etapa, MaxPool 2×2, 2×2 y 3×2, UpSampling 3×2, 2 y 2, decoder "
        "16, 8 y 4 y salida 1×1 de 4→1 en logits. La Tabla I del paper difiere en los canales del decoder (16→8, 8→4, 4→1)",
        True),
    "micronets-vww2-oficial": (
        "Igual a la Figura 6(b) de MicroNets (VWW-2, MCU pequeña): conv 3×3×12, 19 IBN con sus filtros de expansión y "
        "compresión, residuales con relleno de canales, conv 1×1×128, AvgPool 2×2 y conv 1×1×2, con todas las dimensiones "
        "de tensor iguales", True),
    "person-detect-tflm": (
        "mobilenet-v1.md: 14 DEPTHWISE_CONV_2D y 14 CONV_2D 1×1; la primera depthwise (multiplicador 8 sobre 1 canal) "
        "equivale a una convolución estándar 3×3 de 1→8", False),
}
CONTRASTE_MANUAL["nanou-tinyagri"] = CONTRASTE_MANUAL["nanou-botanicgarden"]
CONTRASTE_MANUAL["micronets-vww2-50"] = CONTRASTE_MANUAL["micronets-vww2-oficial"]

INTERFAZ = {"QUANTIZE", "DEQUANTIZE"}
POOLS = {"AVERAGE_POOL_2D", "MAX_POOL_2D"}


def cargar(nombre, ruta):
    """Lee el flatbuffer y devuelve la lista de operadores con forma, opciones, parámetros y MAC."""
    m = flatbuffer_utils.read_model(str(ruta))
    sg = m.subgraphs[0]
    formas = {i: [int(d) for d in (t.shape if t.shape is not None else [])] for i, t in enumerate(sg.tensors)}
    tipos = {i: NOMBRES_TIPO.get(t.type, str(t.type)) for i, t in enumerate(sg.tensors)}
    datos = {i: m.buffers[t.buffer].data for i, t in enumerate(sg.tensors)}
    const = {i: d is not None and len(d) > 0 for i, d in datos.items()}
    tam = {i: int(np.prod(formas[i] or [1])) * BYTES_TIPO.get(tipos[i], 4) for i in formas}
    ops = []
    for paso, op in enumerate(sg.operators, start=1):
        nop = codigo_op(m, op)
        ent = [int(x) for x in op.inputs if x >= 0]
        sal = [int(x) for x in op.outputs]
        o = opciones(op)
        d = dict(paso=paso, op=nop, ent=ent, sal=sal, din=[x for x in ent if not const[x]], **o)
        d["forma_ent"] = formas[d["din"][0]] if d["din"] else []
        d["forma_sal"] = formas[sal[0]]
        if nop in ("CONV_2D", "DEPTHWISE_CONV_2D"):
            w = formas[ent[1]]
            d["kh"], d["kw"] = w[1], w[2]
        elif nop in POOLS:
            d["kh"], d["kw"] = o.get("filtro_h", 1), o.get("filtro_w", 1)
        if nop in ("PAD", "PADV2"):
            d["pads"] = np.frombuffer(bytes(datos[ent[1]]), dtype=np.int32).reshape(-1, 2).tolist()
        if nop == "MEAN":
            d["ejes"] = np.frombuffer(bytes(datos[ent[1]]), dtype=np.int32).tolist()
        d["parametros"] = sum(int(np.prod(formas[x] or [1])) for x in ent if const[x]) \
            if nop in ("CONV_2D", "DEPTHWISE_CONV_2D", "FULLY_CONNECTED", "TRANSPOSE_CONV") else 0
        d["MAC"] = mac(nop, ent, sal, formas)
        d["pad_nulo"] = nop in ("PAD", "PADV2") and not any(v for par in d["pads"] for v in par)
        d["bytes_act"] = sum(tam[x] for x in d["din"]) + sum(tam[x] for x in sal)
        ops.append(d)
    extra = sum(int(np.prod(formas[x] or [1])) for d in ops if d["op"] not in
                ("CONV_2D", "DEPTHWISE_CONV_2D", "FULLY_CONNECTED", "TRANSPOSE_CONV") for x in d["ent"] if const[x])
    return dict(nombre=nombre, ruta=str(ruta), ops=ops, formas=formas, entrada=sg.inputs[0], salidas=list(sg.outputs),
                tam=tam, constantes_no_parametro=extra)


def campo_receptivo(g):
    """RF y salto (en píxeles de entrada) por tensor, en H y W. Las ramas se combinan con el máximo."""
    rf = {g["entrada"]: (1, 1)}
    salto = {g["entrada"]: (1.0, 1.0)}
    for d in g["ops"]:
        prev = [x for x in d["din"] if x in rf]
        r = tuple(max(rf[x][i] for x in prev) for i in (0, 1)) if prev else (1, 1)
        j = tuple(max(salto[x][i] for x in prev) for i in (0, 1)) if prev else (1.0, 1.0)
        nop = d["op"]
        if "kh" in d:
            k = (d["kh"], d["kw"])
            dil = (d.get("dilatacion_h", 1) or 1, d.get("dilatacion_w", 1) or 1)
            s = (d.get("stride_h", 1) or 1, d.get("stride_w", 1) or 1)
            r = tuple(r[i] + ((k[i] - 1) * dil[i]) * j[i] for i in (0, 1))
            j = tuple(j[i] * s[i] for i in (0, 1))
        elif nop == "MEAN" and d.get("ejes"):
            # Media sobre H y/o W: el RF del eje reducido abarca toda la extensión del tensor de entrada.
            h, w = d["forma_ent"][1], d["forma_ent"][2]
            r = (r[0] + (h - 1) * j[0] if 1 in d["ejes"] else r[0], r[1] + (w - 1) * j[1] if 2 in d["ejes"] else r[1])
        elif nop in ("RESIZE_NEAREST_NEIGHBOR", "RESIZE_BILINEAR"):
            fh = d["forma_sal"][1] / d["forma_ent"][1]
            fw = d["forma_sal"][2] / d["forma_ent"][2]
            j = (j[0] / fh, j[1] / fw)
        for x in d["sal"]:
            rf[x], salto[x] = r, j
        d["rf"], d["salto"] = r, j
    return rf


def es_1x1(d):
    return d and d["op"] == "CONV_2D" and d.get("kh") == 1 and d.get("kw") == 1


def segmentar(g):
    """Agrupa operadores en unidades arquitectónicas."""
    ops = g["ops"]
    productor = {x: d for d in ops for x in d["sal"]}
    consumidores = defaultdict(list)
    for d in ops:
        for x in d["din"]:
            consumidores[x].append(d)

    def saltar_pad(t):
        """Sube por PAD hasta el tensor que lo alimenta; devuelve (tensor, pads atravesados)."""
        atravesados = []
        while t in productor and productor[t]["op"] in ("PAD", "PADV2"):
            atravesados.append(productor[t])
            t = productor[t]["din"][0]
        return t, atravesados

    def bajar_pad(t):
        """Baja por PAD de consumidor único; devuelve (tensor, pads atravesados)."""
        atravesados = []
        while len(consumidores[t]) == 1 and consumidores[t][0]["op"] in ("PAD", "PADV2"):
            atravesados.append(consumidores[t][0])
            t = consumidores[t][0]["sal"][0]
        return t, atravesados

    asignado, unidades = {}, []
    for d in ops:
        if d["op"] != "DEPTHWISE_CONV_2D" or d["paso"] in asignado:
            continue
        miembros = []
        t_in, pads = saltar_pad(d["din"][0])
        miembros += pads
        expand = productor.get(t_in)
        if es_1x1(expand) and expand["paso"] not in asignado and len(consumidores[expand["sal"][0]]) == 1:
            t_bloque, pads2 = saltar_pad(expand["din"][0])
            miembros += pads2 + [expand]
        else:
            expand, t_bloque = None, t_in
        miembros.append(d)
        t_dw, pads3 = bajar_pad(d["sal"][0])
        cons = consumidores[t_dw]
        se = False
        mul = [c for c in cons if c["op"] == "MUL" and len(c["forma_sal"]) == 4 and c["forma_sal"][1] > 1]
        if len(cons) == 2 and len(mul) == 1 and any(c["op"] in ("MEAN", "AVERAGE_POOL_2D") for c in cons):
            # Squeeze-and-excitation: rama de media global -> 1x1 -> 1x1 -> activación, que escala los canales.
            se, pila, vistos = True, [c for c in cons if c is not mul[0]], []
            while pila:
                x = pila.pop()
                if x is mul[0] or x in vistos:
                    continue
                vistos.append(x)
                pila += consumidores[x["sal"][0]]
            miembros += pads3 + vistos + [mul[0]]
            pads3 = []
            t_dw, pads4 = bajar_pad(mul[0]["sal"][0])
            miembros += pads4
            cons = consumidores[t_dw]
        proj = cons[0] if len(cons) == 1 and es_1x1(cons[0]) else None
        suma = None
        if proj:
            miembros += pads3 + [proj]
            cons_p = consumidores[proj["sal"][0]]
            for c in cons_p:
                if c["op"] == "ADD" and t_bloque in [saltar_pad(x)[0] for x in c["din"]]:
                    suma = c
            if suma:
                miembros.append(suma)
        cin = g["formas"][t_bloque][-1]
        cexp = expand["forma_sal"][-1] if expand else d["forma_sal"][-1]
        cout = proj["forma_sal"][-1] if proj else d["forma_sal"][-1]
        lineal = bool(proj) and proj.get("activacion") in (None, "NONE")
        if expand:
            tipo = "MBConv"
        elif proj:
            tipo = "DW-sep lineal" if lineal else "DW-sep"
        else:
            tipo = "DW"
        u = dict(tipo=tipo + ("+SE" if se else ""), k=d["kh"], s=d.get("stride_h", 1), cin=cin, cexp=cexp, cout=cout,
                 e=round(cexp / cin, 3), residual=bool(suma), act=d.get("activacion"), lineal=lineal,
                 pasos=sorted(x["paso"] for x in miembros), h_sal=(proj or d)["forma_sal"][1],
                 w_sal=(proj or d)["forma_sal"][2])
        for x in miembros:
            asignado[x["paso"]] = len(unidades)
        unidades.append(u)
    # Operadores fuera de bloques
    for d in ops:
        if d["paso"] in asignado:
            continue
        nop = d["op"]
        u = dict(tipo=nop, pasos=[d["paso"]], k=d.get("kh"), kw=d.get("kw"), s=d.get("stride_h"), sw=d.get("stride_w"),
                 cin=(d["forma_ent"] or [0])[-1],
                 cout=d["forma_sal"][-1] if d["forma_sal"] else 0, residual=False, act=d.get("activacion"),
                 h_sal=d["forma_sal"][1] if len(d["forma_sal"]) == 4 else 1,
                 w_sal=d["forma_sal"][2] if len(d["forma_sal"]) == 4 else 1)
        asignado[d["paso"]] = len(unidades)
        unidades.append(u)
    unidades.sort(key=lambda u: u["pasos"][0])
    # Papel de las convoluciones fuera de bloque
    primer_bloque = next((i for i, u in enumerate(unidades) if u["tipo"].split("+")[0] in ("MBConv", "DW-sep", "DW-sep lineal", "DW")), None)
    ultimo_bloque = max((i for i, u in enumerate(unidades) if u["tipo"].split("+")[0] in ("MBConv", "DW-sep", "DW-sep lineal", "DW")),
                        default=None)
    for i, u in enumerate(unidades):
        if u["tipo"] == "CONV_2D":
            if primer_bloque is not None and i < primer_bloque:
                u["papel"] = "convolución inicial"
            elif u["h_sal"] == 1 and u["w_sal"] == 1:
                u["papel"] = "clasificador (1×1 sobre 1×1)"
            elif ultimo_bloque is not None and i > ultimo_bloque:
                u["papel"] = "cabeza (mezcla de canales)"
            else:
                u["papel"] = "convolución intermedia"
        elif u["tipo"] in INTERFAZ:
            u["papel"] = "interfaz de cuantización"
        elif u["tipo"] in ("FULLY_CONNECTED",):
            u["papel"] = "clasificador"
        elif u["tipo"] in POOLS or u["tipo"] == "MEAN":
            u["papel"] = "pooling"
        else:
            u["papel"] = u.get("papel", "")
    return unidades


def etiqueta(u):
    t = u["tipo"]
    if t.startswith("MBConv"):
        return f"MB{u['e']:g}{'+SE' if t.endswith('+SE') else ''} k{u['k']} s{u['s']} c{u['cout']}" + (" +res" if u["residual"] else "")
    if t.startswith("DW"):
        return f"{t} k{u['k']} s{u['s']} c{u['cout']}" + (" +res" if u["residual"] else "")
    if t == "CONV_2D":
        return f"conv{u['k']}x{u['k']} s{u['s']} c{u['cout']}"
    if t in POOLS:
        return f"{t.split('_')[0].lower()}pool{u['k']}x{u['kw']} s{u['s']}x{u['sw']}"
    if t == "FULLY_CONNECTED":
        return f"fc c{u['cout']}"
    return t.lower()


def secuencia_oficial(nombre_config):
    """Secuencia de unidades según la configuración JSON oficial de MCUNet (formato ProxylessNAS/OFA)."""
    c = json.loads((CONFIGS / f"{nombre_config}.json").read_text(encoding="utf-8"))
    fc = c["first_conv"]
    seq = [("conv", fc["kernel_size"], fc["stride"], None, fc["out_channels"], False)]
    for b in c["blocks"]:
        mic = b["mobile_inverted_conv"]
        if mic is None or mic.get("name") == "ZeroLayer":
            continue  # bloque omitido por la búsqueda: el atajo identidad lo sustituye
        mid = mic.get("mid_channels") or round(mic["in_channels"] * mic["expand_ratio"])
        tipo = "MBConv" if mic["expand_ratio"] != 1 else "DW-sep lineal"
        seq.append((tipo, mic["kernel_size"], mic["stride"], round(mid / mic["in_channels"], 3), mic["out_channels"],
                    b.get("shortcut") is not None))
    if c.get("feature_mix_layer"):
        f = c["feature_mix_layer"]
        seq.append(("conv", f["kernel_size"], f.get("stride", 1), None, f["out_channels"], False))
    seq.append(("fc", None, None, None, c["classifier"]["out_features"], False))
    return seq, c.get("resolution")


def coincide_al_redondeo(nuestro, publicado):
    """¿Redondea nuestro valor a la cifra publicada con los decimales con que se publicó (en millones si ≥ 1e5)?"""
    unidad = 1e6 if publicado >= 1e5 else 1
    texto = f"{publicado / unidad:.10g}"
    dec = len(texto.split(".")[1]) if "." in texto else 0
    return round(nuestro / unidad, dec) == round(publicado / unidad, dec)


def parametros_pytorch(nombre_config):
    """Parámetros entrenables del modelo PyTorch descrito por el JSON oficial.

    Convoluciones sin sesgo seguidas de BatchNorm (γ y β por canal) y clasificador lineal con sesgo. Al exportar a
    TFLite, cada BN se pliega en la convolución y deja un sesgo por canal: TFLite = PyTorch − Σ canales con BN.
    """
    c = json.loads((CONFIGS / f"{nombre_config}.json").read_text(encoding="utf-8"))
    fc = c["first_conv"]
    total = fc["kernel_size"] ** 2 * fc["in_channels"] * fc["out_channels"] + 2 * fc["out_channels"]
    for b in c["blocks"]:
        mic = b["mobile_inverted_conv"]
        if mic is None or mic.get("name") == "ZeroLayer":
            continue
        cin, cout, k = mic["in_channels"], mic["out_channels"], mic["kernel_size"]
        mid = mic.get("mid_channels") or round(cin * mic["expand_ratio"])
        if mic["expand_ratio"] != 1:
            total += cin * mid + 2 * mid
        total += k * k * mid + 2 * mid + mid * cout + 2 * cout
    if c.get("feature_mix_layer"):
        f = c["feature_mix_layer"]
        total += f["kernel_size"] ** 2 * f["in_channels"] * f["out_channels"] + 2 * f["out_channels"]
    cl = c["classifier"]
    return total + cl["in_features"] * cl["out_features"] + (cl["out_features"] if cl.get("bias", True) else 0)


def secuencia_reconstruida(unidades):
    seq = []
    for u in unidades:
        if u["tipo"].split("+")[0] in ("MBConv", "DW-sep lineal", "DW-sep"):
            mb = u["tipo"].startswith("MBConv")
            seq.append(("MBConv" if mb else "DW-sep lineal", u["k"], u["s"], u["e"] if mb else None, u["cout"], u["residual"]))
        elif u["tipo"] == "CONV_2D" and u.get("papel") in ("convolución inicial", "cabeza (mezcla de canales)"):
            seq.append(("conv", u["k"], u["s"], None, u["cout"], False))
        elif u["tipo"] == "FULLY_CONNECTED" or u.get("papel", "").startswith("clasificador"):
            seq.append(("fc", None, None, None, u["cout"], False))
    return seq


def contrastar(seq_r, seq_o):
    filas, iguales = [], 0
    for i in range(max(len(seq_r), len(seq_o))):
        a = seq_r[i] if i < len(seq_r) else None
        b = seq_o[i] if i < len(seq_o) else None
        ok = a is not None and b is not None and a[0] == b[0] and a[1:3] == b[1:3] and a[4:] == b[4:] and (
            a[3] is None or b[3] is None or abs(a[3] - b[3]) < 1e-3)
        iguales += ok
        filas.append(dict(posicion=i, reconstruida=str(a), oficial=str(b), coincide=ok))
    return filas, iguales


def distribucion(g):
    """Parámetros, MAC y pico de activación (entrada+salida de un operador) por resolución de salida."""
    grupos = defaultdict(lambda: dict(ops=0, parametros=0, MAC=0, pico_act_B=0))
    total_p = sum(d["parametros"] for d in g["ops"]) or 1
    total_m = sum(d["MAC"] for d in g["ops"]) or 1
    for d in g["ops"]:
        f = d["forma_sal"]
        res = f"{f[1]}x{f[2]}" if len(f) == 4 else "1x1"
        x = grupos[res]
        x["ops"] += 1
        x["parametros"] += d["parametros"]
        x["MAC"] += d["MAC"]
        x["pico_act_B"] = max(x["pico_act_B"], d["bytes_act"])
    filas = []
    for res, x in sorted(grupos.items(), key=lambda kv: -int(kv[0].split("x")[0]) * int(kv[0].split("x")[1])):
        filas.append(dict(resolucion=res, **x, frac_parametros=round(x["parametros"] / total_p, 4),
                          frac_MAC=round(x["MAC"] / total_m, 4)))
    return filas


# Clase de cada modelo respecto a los 20 papers (docs/model-analysis/universo-arquitecturas.md, PR #56). Los modelos
# sin clase aquí son auxiliares: se reconstruyen igualmente, pero no son el objetivo de esta etapa.
CLASE = {**{m: "directa" for m in ("mcunet-in0", "mcunet-in1", "mcunet-in2", "mcunet-in3", "mcunet-in4",
                                   "mcunet-vww0-oficial", "mcunet-vww1-oficial", "mcunet-vww2-oficial", "mbv2-w035-r144",
                                   "proxyless-w03-r176", "micronets-vww2-oficial", "micronets-vww3-oficial",
                                   "micronets-vww4-oficial", "nanou-botanicgarden", "nanou-tinyagri")},
         **{m: "familia" for m in ("mobilenetv2-wv", "tinyengine-mcunetv2-large")},
         **{m: "redundante" for m in ("mcunet-10fps-vww", "mcunet-5fps-vww", "mcunet-320kb-1mb-vww", "micronets-vww2-50",
                                      "micronets-vww3-128", "micronets-vww4-128", "tinyengine-vww")}}


def modelos_a_procesar():
    man = {r["nombre"]: r for r in csv.DictReader(open(RAIZ / "results/modelos/inventario-modelos/manifiesto.csv", encoding="utf-8"))}
    lista = []
    for n, r in man.items():
        if r["formato"] != "tflite":
            continue
        lista.append((n, LAB / r["ruta"], CLASE.get(n, "auxiliar")))
    lista.append(("person-detect-tflm", PERSON_DETECT, "directa (control fuera del manifiesto)"))
    return lista


def escribir(ruta, filas):
    if not filas:
        return
    ruta.parent.mkdir(parents=True, exist_ok=True)
    campos = list(dict.fromkeys(k for f in filas for k in f))
    with open(ruta, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=campos)
        w.writeheader()
        w.writerows(filas)


def principal():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--salida", type=Path, required=True)
    a = p.parse_args()
    resumen, contraste, censo, cifras = [], [], defaultdict(
        lambda: dict(apariciones=0, MAC=0, modelos=set(), por_modelo=defaultdict(lambda: [0, 0]))), []
    clases = {}
    for nombre, ruta, clase in modelos_a_procesar():
        clases[nombre] = clase
        g = cargar(nombre, ruta)
        campo_receptivo(g)
        unidades = segmentar(g)
        destino = a.salida / nombre
        escribir(destino / "capas.csv", [dict(paso=d["paso"], operador=d["op"], entrada=d["forma_ent"], salida=d["forma_sal"],
                                              kernel=f"{d['kh']}x{d['kw']}" if "kh" in d else "", stride=d.get("stride_h", ""),
                                              activacion=d.get("activacion", ""), pads=d.get("pads", ""),
                                              parametros=d["parametros"], MAC=d["MAC"], bytes_act=d["bytes_act"],
                                              rf_h=round(d["rf"][0], 2), rf_w=round(d["rf"][1], 2),
                                              salto_h=round(d["salto"][0], 3), salto_w=round(d["salto"][1], 3))
                                         for d in g["ops"]])
        por_paso = {d["paso"]: d for d in g["ops"]}
        filas_u = []
        for i, u in enumerate(unidades):
            ult = por_paso[u["pasos"][-1]]
            filas_u.append(dict(unidad=i, etiqueta=etiqueta(u), tipo=u["tipo"], papel=u.get("papel", ""),
                                pasos=" ".join(map(str, u["pasos"])), cin=u["cin"], cexp=u.get("cexp", ""), cout=u["cout"],
                                e=u.get("e", ""), k=u["k"], s=u["s"], residual=u["residual"],
                                salida=f"{u['h_sal']}x{u['w_sal']}",
                                parametros=sum(por_paso[x]["parametros"] for x in u["pasos"]),
                                MAC=sum(por_paso[x]["MAC"] for x in u["pasos"]),
                                pico_act_B=max(por_paso[x]["bytes_act"] for x in u["pasos"]),
                                rf=round(ult["rf"][0], 1)))
        escribir(destino / "bloques.csv", filas_u)
        dist = distribucion(g)
        escribir(destino / "distribucion-resolucion.csv", dist)
        firma_txt = " | ".join(f["etiqueta"] for f in filas_u if f["tipo"] not in INTERFAZ)
        firma = hashlib.sha256(firma_txt.encode()).hexdigest()[:12]
        # Firma arquitectónica: solo unidades con pesos (convoluciones, bloques y clasificador), sin interfaz ni PAD.
        firma_arq = hashlib.sha256(str(secuencia_reconstruida(unidades)).encode()).hexdigest()[:12]
        entrada = g["formas"][g["entrada"]]
        rf_final = max((d["rf"][0] for d in g["ops"] if len(d["forma_sal"]) == 4 and d["forma_sal"][1] > 1), default=0)
        total_p = sum(d["parametros"] for d in g["ops"])
        total_m = sum(d["MAC"] for d in g["ops"])
        pico = max(g["ops"], key=lambda d: d["bytes_act"])
        mitad = len(g["ops"]) // 2
        # Primer operador cuyo RF teórico cubre toda la altura de entrada y fracción de MAC posterior.
        cubre = next((d for d in g["ops"] if d["rf"][0] >= entrada[1]), None)
        mac_tras = sum(d["MAC"] for d in g["ops"] if cubre and d["paso"] > cubre["paso"]) / max(sum(d["MAC"] for d in g["ops"]), 1)
        frac_p_2a_mitad = sum(d["parametros"] for d in g["ops"][mitad:]) / max(total_p, 1)
        n_bloques = sum(1 for f in filas_u if f["tipo"].split("+")[0] in ("MBConv", "DW-sep", "DW-sep lineal", "DW"))
        n_res = sum(1 for f in filas_u if f["residual"])
        pads = [d for d in g["ops"] if d["op"] in ("PAD", "PADV2")]
        nulos = [d for d in pads if d["pad_nulo"]]
        r = dict(modelo=nombre, clase=clase, entrada=entrada, operadores=len(g["ops"]), bloques=n_bloques, residuales=n_res,
                 pads=len(pads), pads_nulos=len(nulos), bytes_copiados_pads_nulos=sum(g["tam"][d["sal"][0]] for d in nulos),
                 parametros=total_p, MAC=total_m, rf_max_espacial=round(rf_final, 1),
                 rf_sobre_entrada=round(rf_final / entrada[1], 2), pico_act_B=pico["bytes_act"], paso_pico=pico["paso"],
                 frac_paso_pico=round(pico["paso"] / len(g["ops"]), 3),
                 paso_rf_cubre_entrada=cubre["paso"] if cubre else "", frac_MAC_tras_cubrir=round(mac_tras, 3), frac_parametros_2a_mitad=round(frac_p_2a_mitad, 3),
                 bloques_se=sum(1 for f in filas_u if f["tipo"].endswith("+SE")),
                 firma=firma, firma_arquitectonica=firma_arq, contraste_manual=CONTRASTE_MANUAL.get(nombre, ("", False))[0],
                 contraste_manual_valida=CONTRASTE_MANUAL.get(nombre, ("", False))[1],
                 secuencia=firma_txt)
        if nombre in CONFIG_OFICIAL:
            seq_o, res_o = secuencia_oficial(CONFIG_OFICIAL[nombre])
            filas_c, iguales = contrastar(secuencia_reconstruida(unidades), seq_o)
            escribir(destino / "contraste-config-oficial.csv", filas_c)
            r["config_oficial"] = CONFIG_OFICIAL[nombre]
            r["coincidencias_config"] = f"{iguales}/{len(filas_c)}"
            r["resolucion_config"] = res_o
            contraste.append(dict(modelo=nombre, config=CONFIG_OFICIAL[nombre], unidades_coinciden=iguales,
                                  unidades_total=len(filas_c), resolucion_config=res_o, resolucion_tflite=entrada[1]))
        resumen.append(r)
        for d in g["ops"]:
            clave = (d["op"], f"{d['kh']}x{d['kw']}" if "kh" in d else "", d.get("stride_h", ""))
            c = censo[clave]
            c["apariciones"] += 1
            c["MAC"] += d["MAC"]
            c["modelos"].add(nombre)
            c["por_modelo"][nombre][0] += 1
            c["por_modelo"][nombre][1] += d["MAC"]
        for (m, met, val, _, fuente) in PUBLICADO:
            if m != nombre:
                continue
            # Mops = 2×MAC (una multiplicación y una suma por MAC). parametros_con_constantes incluye los tensores
            # constantes de forma (RESHAPE, RESIZE), que algunos autores cuentan como parámetros.
            constantes_extra = g["constantes_no_parametro"]
            nuestro = {"MAC": total_m, "parametros": total_p, "Mops": 2 * total_m,
                       "capas": sum(1 for d in g["ops"] if d["op"] not in INTERFAZ)}[met]
            if met == "parametros" and nombre in CONFIG_OFICIAL:
                pt = parametros_pytorch(CONFIG_OFICIAL[nombre])
                cifras.append(dict(modelo=nombre, metrica="parametros_pytorch_desde_json", publicado=val, reconstruido=pt,
                                   relacion=round(pt / val, 4), coincide_al_redondeo=coincide_al_redondeo(pt, val),
                                   fuente=fuente + "; JSON oficial con BN sin plegar"))
            if met == "parametros" and nuestro != val and nuestro + constantes_extra == val:
                nuestro += constantes_extra
                fuente += f" (incluye {constantes_extra} constantes de forma)"
            cifras.append(dict(modelo=nombre, metrica=met, publicado=val, reconstruido=nuestro,
                               relacion=round(nuestro / val, 4), coincide_al_redondeo=coincide_al_redondeo(nuestro, val),
                               fuente=fuente))
    escribir(a.salida / "resumen.csv", resumen)
    escribir(a.salida / "contraste-config-oficial.csv", contraste)
    escribir(a.salida / "contraste-cifras-publicadas.csv", cifras)
    for archivo, filtro in (("censo-operadores.csv", lambda m: True),
                            ("censo-operadores-directas.csv", lambda m: clases[m].startswith(("directa", "familia")))):
        filas = []
        for (op, k, s), c in censo.items():
            ms = [m for m in c["modelos"] if filtro(m)]
            if not ms:
                continue
            filas.append(dict(operador=op, kernel=k, stride=s, apariciones=sum(c["por_modelo"][m][0] for m in ms),
                              MAC=sum(c["por_modelo"][m][1] for m in ms), n_modelos=len(ms), modelos=" ".join(sorted(ms))))
        total = sum(f["MAC"] for f in filas) or 1
        for f in filas:
            f["frac_MAC"] = round(f["MAC"] / total, 4)
        escribir(a.salida / archivo, sorted(filas, key=lambda f: (-f["MAC"], -f["apariciones"])))
    print(f"{len(resumen)} modelos; resultados en {a.salida}")


if __name__ == "__main__":
    principal()
