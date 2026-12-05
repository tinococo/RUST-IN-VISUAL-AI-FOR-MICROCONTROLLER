"""Reproduce en enteros la primera DEPTHWISE_CONV_2D de un TFLite y explica las diferencias de otro runtime.

Implementa el camino de referencia de TFLite para INT8 por canal
(reference_integer_ops::DepthwiseConvPerChannel): acumulador INT32 de
(x - zp_in)·w + b, QuantizeMultiplier (mantisa Q31 con round half away from
zero), SaturatingRoundingDoublingHighMul, RoundingDivideByPOT, suma del zero
point de salida y saturación al rango de la activación. Primero debe reproducir
el volcado de TFLite al 100 %; después evalúa hipótesis de redondeo frente al
volcado del otro runtime (tract).

Uso (.tflite-venv): python -I scripts/vision/analizar_recuantizacion.py --modelo m.tflite \
    --tflite <dir volcado TFLite> --otro <dir volcado tract> --salida <json>
"""
import argparse
import json
import math
import pathlib

import numpy as np
import tensorflow as tf


def quantize_multiplier(d):
    if d == 0:
        return 0, 0
    m, e = math.frexp(d)
    q = int(math.copysign(math.floor(abs(m) * (1 << 31) + 0.5), m))  # std::round: mitad lejos de cero
    if q == (1 << 31):
        q //= 2
        e += 1
    return q, e


def srdhm(a, b):
    ab = a * b
    nudge = (1 << 30) if ab >= 0 else (1 - (1 << 30))
    n = ab + nudge
    return int(n / (1 << 31)) if abs(n) < (1 << 52) else (abs(n) // (1 << 31)) * (1 if n >= 0 else -1)


def rdbpot(x, e):
    mask = (1 << e) - 1
    rem = x & mask
    thr = (mask >> 1) + (1 if x < 0 else 0)
    return (x >> e) + (1 if rem > thr else 0)


def mbqm(x, q, shift):
    izq, der = (shift, 0) if shift > 0 else (0, -shift)
    return rdbpot(srdhm(x * (1 << izq), q), der)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--modelo", required=True)
    ap.add_argument("--tflite", required=True)
    ap.add_argument("--otro", required=True)
    ap.add_argument("--salida", required=True)
    a = ap.parse_args()
    it = tf.lite.Interpreter(model_path=a.modelo, experimental_preserve_all_tensors=True,
                             experimental_op_resolver_type=tf.lite.experimental.OpResolverType.BUILTIN_REF)
    it.allocate_tensors()
    op = it._get_ops_details()[0]
    assert op["op_name"] == "DEPTHWISE_CONV_2D"
    det = {t["index"]: t for t in it.get_tensor_details()}
    i_x, i_w, i_b = op["inputs"][:3]
    i_y = op["outputs"][0]
    w = it.get_tensor(i_w).astype(np.int64)[0]          # [kh, kw, C]
    b = it.get_tensor(i_b).astype(np.int64)
    qx, qw, qy = det[i_x]["quantization_parameters"], det[i_w]["quantization_parameters"], det[i_y]["quantization_parameters"]
    zx, zy, sx, sy = int(qx["zero_points"][0]), int(qy["zero_points"][0]), float(qx["scales"][0]), float(qy["scales"][0])
    sw = qw["scales"].astype(np.float64)
    x = np.frombuffer((pathlib.Path(a.tflite) / f"{i_x}.bin").read_bytes(), np.int8).reshape(det[i_x]["shape"])[0].astype(np.int64)
    y_tfl = np.frombuffer((pathlib.Path(a.tflite) / f"{i_y}.bin").read_bytes(), np.int8).reshape(det[i_y]["shape"])[0].astype(np.int64)
    y_otro = np.frombuffer((pathlib.Path(a.otro) / f"{i_y}.bin").read_bytes(), np.int8).reshape(det[i_y]["shape"])[0].astype(np.int64)
    kh, kw, c = w.shape
    h, wd, _ = x.shape
    ph, pw = (kh - 1) // 2, (kw - 1) // 2   # SAME, stride 1 (comprobado en operadores.csv)
    xp = np.pad(x - zx, ((ph, kh - 1 - ph), (pw, kw - 1 - pw), (0, 0)))  # relleno real = 0 tras restar zp
    acc = np.zeros((h, wd, c), np.int64)
    for di in range(kh):
        for dj in range(kw):
            acc += xp[di:di + h, dj:dj + wd, :] * w[di, dj, :]
    acc += b
    lo = zy  # RELU fusionada: [zp_salida, 127]
    escalas = [sx * float(s) / sy for s in sw]
    qm = [quantize_multiplier(d) for d in escalas]

    def requant(fn):
        out = np.empty_like(acc)
        for ch in range(c):
            out[:, :, ch] = np.vectorize(lambda v: fn(int(v), ch))(acc[:, :, ch])
        return np.clip(out + zy, max(lo, -128), 127)

    hip = {
        "tflite_entero_referencia": requant(lambda v, ch: mbqm(v, qm[ch][0], qm[ch][1])),
        "float64_mitad_par": np.clip(np.round(acc * np.array(escalas)) + zy, max(lo, -128), 127),
        "float64_mitad_lejos_de_cero": np.clip(np.sign(acc) * np.floor(np.abs(acc) * np.array(escalas) + 0.5) + zy, max(lo, -128), 127),
        "float64_mitad_hacia_arriba": np.clip(np.floor(acc * np.array(escalas) + 0.5) + zy, max(lo, -128), 127),
        "float32_mitad_par": np.clip(np.round((acc.astype(np.float32) * np.array(escalas, np.float32))) + zy, max(lo, -128), 127),
    }
    res = dict(operador="DEPTHWISE_CONV_2D paso 0", valores=int(y_tfl.size),
               otro_igual_a_tflite=int((y_otro == y_tfl).sum()),
               multiplicadores=[dict(escala_real=e, multiplicador_q31=q, shift=s) for e, (q, s) in zip(escalas, qm)],
               hipotesis={})
    for k, v in hip.items():
        res["hipotesis"][k] = dict(igual_a_tflite=int((v == y_tfl).sum()), igual_al_otro=int((v == y_otro).sum()))
    dif = np.argwhere(y_otro != y_tfl)
    ejemplos = []
    for i, j, ch in dif[:8]:
        exacto = acc[i, j, ch] * escalas[ch]
        ejemplos.append(dict(pos=[int(i), int(j), int(ch)], acumulador=int(acc[i, j, ch]), producto_real=exacto,
                             tflite=int(y_tfl[i, j, ch]), otro=int(y_otro[i, j, ch])))
    fr = [abs((acc[i, j, ch] * escalas[ch]) % 1 - 0.5) for i, j, ch in dif]
    res["diferencias_cerca_de_mitad"] = dict(n=len(fr), distancia_max_a_0_5=float(max(fr)) if fr else None)
    res["ejemplos"] = ejemplos
    pathlib.Path(a.salida).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k not in ("ejemplos", "multiplicadores")}, ensure_ascii=False, indent=1))
    print(json.dumps(ejemplos[:4], ensure_ascii=False))


if __name__ == "__main__":
    main()
