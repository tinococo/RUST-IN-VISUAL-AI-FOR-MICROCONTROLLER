"""Inventario de los modelos de la Fase II para el generador AOT y los kernels comunes Rust.

Uso (en D:/investigacion/NEUROYAMS-LAB/.tflite-venv, TensorFlow 2.15.1):
    python -I scripts/fase2/inventariar_fase2.py --lab D:/investigacion/NEUROYAMS-LAB \
        --salida results/fases/fase2/inventario

Lee los tres .tflite de la Fase II (rutas y SHA-256 de lab/modelos/*.json, rama
infraestructura/neuroyams-lab-modelos-a) y escribe:
- modelos.csv: un renglón por modelo (SHA-256, bytes, entrada, salida, pesos, operadores,
  arena del planificador de TFLM sin scratch);
- operadores.csv: un renglón por operador, en orden de ejecución, con formas, tipos,
  cuantización, padding (y su desplazamiento calculado como TFLM), strides, dilatación,
  activación fusionada y su rango cuantizado, y bytes de pesos y sesgos;
- multiplicadores.csv: por operador y canal de salida, la escala efectiva y el par
  (multiplicador, desplazamiento) de QuantizeMultiplier de TFLM;
- union-operadores.csv: la unión de operadores de los tres modelos, con sus versiones y las
  variantes de parámetros que debe cubrir cada kernel común.

Todo lo que escribe sale del flatbuffer; no ejecuta ninguna inferencia.
"""
import argparse
import csv
import hashlib
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from tensorflow.lite.python import schema_py_generated as esquema
from tensorflow.lite.tools import flatbuffer_utils

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "vision"))  # python -I no lo añade
from planificador_tflm import arena_tflm, vidas_tflm  # noqa: E402

MODELOS = {
    "colabnas-k2-c3": ("upstream/Wake_Vision/model_zoo/wv_quality_k_2_c_3.tflite",
                       "c15b8f2be126af10e0d9a61036d363421021237a73aaf4efb7f65e72f79aebfc"),
    "wv-anas-benalla": ("upstream/Wake_Vision/model_zoo/wv_quality_anas_benalla.tflite",
                        "7fc9d7390b5927b0ac52280b54faf7d393be7eb3e2bdc886739495f41e7f541c"),
    "wv-benx13": ("upstream/Wake_Vision/model_zoo/wv_quality_benx13.tflite",
                  "d16b388861bf6ec0538e5baad777c79008ed0b397d8d312fae8a8118f4fe194e"),
}
NOMBRES_OP = {v: k for k, v in vars(esquema.BuiltinOperator).items() if not k.startswith("_")}
NOMBRES_TIPO = {v: k for k, v in vars(esquema.TensorType).items() if not k.startswith("_")}
NOMBRES_ACT = {v: k for k, v in vars(esquema.ActivationFunctionType).items() if not k.startswith("_")}
BYTES = {"INT8": 1, "UINT8": 1, "INT16": 2, "INT32": 4, "FLOAT32": 4, "INT64": 8}
CON_PESOS = {"CONV_2D", "DEPTHWISE_CONV_2D", "FULLY_CONNECTED"}


def quantize_multiplier(m_real):
    """QuantizeMultiplier de TFLM (micro/kernels/internal/quantization_util.cc:54-105), en double.

    Compilación por defecto: sin TFLITE_EMULATE_FLOAT ni TFLITE_SINGLE_ROUNDING, así que el
    recorte de shift > 30 (:97-103) no se aplica; se comprueba que no aparece.
    """
    if m_real == 0.0:
        return 0, 0
    q, shift = math.frexp(m_real)                      # q en [0.5, 1)
    q_fixed = int(round(q * (1 << 31)))                # TfLiteRound: redondeo alejándose de cero
    assert q_fixed <= (1 << 31)
    if q_fixed == (1 << 31):
        q_fixed //= 2
        shift += 1
    if shift < -31:                                    # :92-95
        shift, q_fixed = 0, 0
    assert shift <= 30, "shift > 30: solo se recorta con TFLITE_SINGLE_ROUNDING"
    return q_fixed, shift


def redondeo_tflite(x):
    """TfLiteRound / std::round: mitades alejándose de cero."""
    return int(math.floor(abs(x) + 0.5)) * (1 if x >= 0 else -1)


def rango_activacion(act, escala, zp, qmin=-128, qmax=127):
    """CalculateActivationRangeQuantizedImpl (micro/kernels/kernel_util.cc:49-91).

    Quantize divide en float32 y redondea con TfLiteRound sobre float (:51); se emula igual.
    """
    def cuant(v):
        return zp + redondeo_tflite(float(np.float32(v) / np.float32(escala)))
    if act == "RELU":
        return max(qmin, cuant(0.0)), qmax
    if act == "RELU6":
        return max(qmin, cuant(0.0)), min(qmax, cuant(6.0))
    if act == "RELU_N1_TO_1":
        return max(qmin, cuant(-1.0)), min(qmax, cuant(1.0))
    return qmin, qmax


def padding_tflm(padding, entrada, filtro, stride, dil):
    """ComputePaddingWithOffset y ComputeOutSize (micro/kernels/padding.h) para un eje: (pad, offset, salida)."""
    if padding == "VALID":
        salida = (entrada + stride - (dil * (filtro - 1) + 1)) // stride
    else:
        salida = (entrada + stride - 1) // stride
    efectivo = (filtro - 1) * dil + 1
    total = max(0, (salida - 1) * stride + efectivo - entrada)
    return total // 2, total % 2, salida


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lab", required=True, type=Path)
    ap.add_argument("--salida", required=True, type=Path)
    a = ap.parse_args()
    a.salida.mkdir(parents=True, exist_ok=True)

    filas_mod, filas_op, filas_mul = [], [], []
    union = defaultdict(lambda: {"modelos": set(), "versiones": set(), "n": defaultdict(int), "variantes": set()})

    for nombre, (rel, sha_esperado) in MODELOS.items():
        ruta = a.lab / rel
        datos = ruta.read_bytes()
        sha = hashlib.sha256(datos).hexdigest()
        assert sha == sha_esperado, f"{nombre}: SHA {sha} != {sha_esperado}"
        m = flatbuffer_utils.read_model(str(ruta))
        assert len(m.subgraphs) == 1
        sg = m.subgraphs[0]
        T = sg.tensors

        def forma(i):
            return [int(d) for d in (T[i].shape if T[i].shape is not None else [])]

        def tipo(i):
            return NOMBRES_TIPO.get(T[i].type, str(T[i].type))

        def q(i):
            qq = T[i].quantization
            if qq is None or qq.scale is None or len(qq.scale) == 0:
                return [], [], None
            return [float(s) for s in qq.scale], [int(z) for z in qq.zeroPoint], qq.quantizedDimension

        def const(i):
            b = m.buffers[T[i].buffer]
            return b.data is not None and len(b.data) > 0

        def nbytes(i):
            return int(np.prod(forma(i) or [1])) * BYTES.get(tipo(i), 4)

        total_pesos = 0
        ops = []
        for k, op in enumerate(sg.operators):
            cod = m.operatorCodes[op.opcodeIndex]
            nop = NOMBRES_OP.get(max(cod.builtinCode, cod.deprecatedBuiltinCode))
            ver = cod.version
            ent = [int(x) for x in op.inputs if x >= 0]
            sal = [int(x) for x in op.outputs]
            act_in = [x for x in ent if not const(x)]
            consts = [x for x in ent if const(x)]
            o = op.builtinOptions
            g = lambda c, d="": getattr(o, c, d) if o is not None else d  # noqa: E731
            act = NOMBRES_ACT.get(g("fusedActivationFunction", 0), "NONE") if o is not None and hasattr(o, "fusedActivationFunction") else ""
            pad = {0: "SAME", 1: "VALID"}.get(g("padding", None), "") if o is not None and hasattr(o, "padding") else ""
            se, ze, _ = q(act_in[0]) if act_in else ([], [], None)
            ss, zs, _ = q(sal[0])
            fila = dict(modelo=nombre, indice=k, operador=nop, version=ver,
                        entrada=json.dumps(forma(act_in[0])) if act_in else "",
                        entrada2=json.dumps(forma(act_in[1])) if len(act_in) > 1 else "",
                        salida=json.dumps(forma(sal[0])),
                        tipo_entrada=tipo(act_in[0]) if act_in else "", tipo_salida=tipo(sal[0]),
                        escala_entrada=se[0] if se else "", zp_entrada=ze[0] if ze else "",
                        escala_salida=ss[0] if ss else "", zp_salida=zs[0] if zs else "",
                        kernel="", stride="", dilatacion="", padding=pad, pad_h="", pad_w="",
                        multiplicador_profundidad="", activacion=act, act_min="", act_max="",
                        pesos_forma="", pesos_tipo="", pesos_cuant="", pesos_zp_distinto_cero="",
                        bytes_pesos=0, bytes_sesgo=0, keep_dims="", ejes="", beta="",
                        escala_entrada2="", zp_entrada2="", paddings="", MAC=0,
                        cota_acumulador="", cota_productos_s8="", terminos_por_salida="")
            fs = forma(sal[0])
            if nop in ("CONV_2D", "DEPTHWISE_CONV_2D", "MAX_POOL_2D", "AVERAGE_POOL_2D"):
                fe = forma(act_in[0])
                if nop in ("CONV_2D", "DEPTHWISE_CONV_2D"):
                    kh, kw = forma(ent[1])[1:3]
                    dh, dw = g("dilationHFactor", 1), g("dilationWFactor", 1)
                else:
                    kh, kw, dh, dw = g("filterHeight"), g("filterWidth"), 1, 1
                sh, sw = g("strideH"), g("strideW")
                ph, oh_, ho = padding_tflm(pad, fe[1], kh, sh, dh)
                pw, ow_, wo = padding_tflm(pad, fe[2], kw, sw, dw)
                assert [ho, wo] == fs[1:3], (nombre, k, ho, wo, fs)
                fila.update(kernel=f"{kh}x{kw}", stride=f"{sh}x{sw}", dilatacion=f"{dh}x{dw}",
                            pad_h=f"{ph}+{oh_}", pad_w=f"{pw}+{ow_}")
                if nop == "DEPTHWISE_CONV_2D":
                    fila["multiplicador_profundidad"] = g("depthMultiplier", 1)
            if act and ss:
                lo, hi = rango_activacion(act, ss[0], zs[0])
                fila.update(act_min=lo, act_max=hi)
            if nop in CON_PESOS:
                w = ent[1]
                sw_, zw, qd = q(w)
                fila.update(pesos_forma=json.dumps(forma(w)), pesos_tipo=tipo(w),
                            pesos_cuant=("por_canal" if len(sw_) > 1 else "por_tensor") + f"({len(sw_)};eje={qd})",
                            pesos_zp_distinto_cero=sum(1 for z in zw if z != 0), bytes_pesos=nbytes(w))
                # Cotas del acumulador (Lema A del documento): con x en [-128, 127] e
                # input_offset = -zp_entrada, |Σ w·(x+off) + b| <= Σ|w|·max|x+off| + |b|.
                wd = np.frombuffer(bytes(m.buffers[T[w].buffer].data), dtype=np.int8).astype(np.int64)
                if nop == "DEPTHWISE_CONV_2D":
                    wd = wd.reshape(-1, forma(w)[3]).T          # [1,kh,kw,C] -> [C, kh*kw]
                else:
                    wd = wd.reshape(forma(w)[0], -1)            # [O, ...] -> [O, K]
                off = -ze[0]
                bd = (np.frombuffer(bytes(m.buffers[T[ent[2]].buffer].data), dtype=np.int32).astype(np.int64)
                      if len(ent) > 2 else np.zeros(wd.shape[0], np.int64))
                sw_abs = np.abs(wd).sum(axis=1)
                fila["cota_acumulador"] = int((sw_abs * max(abs(-128 + off), abs(127 + off)) + np.abs(bd)).max())
                fila["cota_productos_s8"] = int((sw_abs * 128).max())   # Σ|w·x| sin offset ni sesgo
                fila["terminos_por_salida"] = int(wd.shape[1])
                if len(ent) > 2:
                    fila["bytes_sesgo"] = nbytes(ent[2])
                    sb, _, _ = q(ent[2])
                    # El sesgo int32 debe tener escala s_x * s_w (comprobación, no corrección).
                    for c, s in enumerate(sb):
                        esperado = se[0] * sw_[c if len(sw_) > 1 else 0]
                        assert abs(s - esperado) <= 1e-6 * esperado, (nombre, k, c, s, esperado)
                cout = forma(w)[0] if nop != "DEPTHWISE_CONV_2D" else forma(w)[3]
                for c in range(cout):
                    s_w = sw_[c if len(sw_) > 1 else 0]
                    efectiva = se[0] * s_w / ss[0]
                    mq, sh_ = quantize_multiplier(efectiva)
                    filas_mul.append(dict(modelo=nombre, indice=k, operador=nop, canal=c, escala_pesos=s_w,
                                          escala_efectiva=repr(efectiva), multiplicador=mq, desplazamiento=sh_))
                if nop == "CONV_2D":
                    co, kh, kw, ci = forma(w)
                    fila["MAC"] = int(np.prod(fs[:-1])) * co * kh * kw * ci
                elif nop == "DEPTHWISE_CONV_2D":
                    _, kh, kw, co = forma(w)
                    fila["MAC"] = int(np.prod(fs[:-1])) * co * kh * kw
                else:
                    co, ci = forma(w)
                    fila["MAC"] = co * ci
                total_pesos += fila["bytes_pesos"] + fila["bytes_sesgo"]
            if nop == "MEAN":
                fila["keep_dims"] = int(bool(g("keepDims", False)))
                ax = np.frombuffer(bytes(m.buffers[T[ent[1]].buffer].data), dtype=np.int32)
                fila["ejes"] = json.dumps(ax.tolist())
            if nop == "SOFTMAX":
                fila["beta"] = g("beta")
            if nop == "ADD" and len(act_in) > 1:
                s2, z2, _ = q(act_in[1])
                fila.update(escala_entrada2=s2[0], zp_entrada2=z2[0])
            if nop in ("PAD", "PADV2"):
                t = T[ent[1]]
                dt = np.int64 if t.type == 4 else np.int32
                fila["paddings"] = json.dumps(np.frombuffer(bytes(m.buffers[t.buffer].data), dtype=dt).reshape(-1, 2).tolist())
            if nop == "QUANTIZE":
                mq, sh_ = quantize_multiplier(se[0] / ss[0]) if se and ss else ("", "")
                filas_mul.append(dict(modelo=nombre, indice=k, operador=nop, canal=0, escala_pesos="",
                                      escala_efectiva=repr(se[0] / ss[0]), multiplicador=mq, desplazamiento=sh_))
            ops.append(fila)
            u = union[nop]
            u["modelos"].add(nombre)
            u["versiones"].add(ver)
            u["n"][nombre] += 1
            var = []
            if fila["kernel"]:
                var.append(f"k{fila['kernel']}/s{fila['stride']}/{pad}")
            if fila["activacion"] not in ("", "NONE"):
                var.append(fila["activacion"])
            if fila["pesos_cuant"]:
                var.append(fila["pesos_cuant"].split("(")[0])
            if fila["tipo_entrada"] != fila["tipo_salida"]:
                var.append(f"{fila['tipo_entrada']}->{fila['tipo_salida']}")
            if fila["multiplicador_profundidad"] not in ("", 1):
                var.append(f"dm{fila['multiplicador_profundidad']}")
            if var:
                u["variantes"].add(" ".join(var))
        filas_op.extend(ops)

        tensores, _ = vidas_tflm(m)
        arena = arena_tflm(tensores)
        e, s = sg.inputs[0], sg.outputs[0]
        se, ze, _ = q(e)
        ss, zs, _ = q(s)
        filas_mod.append(dict(modelo=nombre, ruta=rel, sha256=sha, bytes_tflite=len(datos),
                              entrada=json.dumps(forma(e)), tipo_entrada=tipo(e), escala_entrada=se[0], zp_entrada=ze[0],
                              salida=json.dumps(forma(s)), tipo_salida=tipo(s), escala_salida=ss[0], zp_salida=zs[0],
                              operadores=len(ops), bytes_pesos_y_sesgos=total_pesos,
                              MAC=sum(f["MAC"] for f in ops if f["operador"] in ("CONV_2D", "DEPTHWISE_CONV_2D", "FULLY_CONNECTED")),
                              arena_tflm_head_sin_scratch_B=arena,
                              secuencia=" ".join(f["operador"] for f in ops)))

    def escribir(nombre, filas):
        with open(a.salida / nombre, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(filas[0].keys()), lineterminator="\n")
            w.writeheader()
            w.writerows(filas)

    escribir("modelos.csv", filas_mod)
    escribir("operadores.csv", filas_op)
    escribir("multiplicadores.csv", filas_mul)
    escribir("union-operadores.csv", [
        dict(operador=k, versiones=" ".join(map(str, sorted(v["versiones"]))),
             modelos=" ".join(sorted(v["modelos"])),
             **{f"n_{mm}": v["n"].get(mm, 0) for mm in MODELOS},
             variantes=" | ".join(sorted(v["variantes"])))
        for k, v in sorted(union.items())])
    print(json.dumps({"modelos": [f["modelo"] for f in filas_mod], "union": sorted(union)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
