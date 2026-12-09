"""Comprueba, capa a capa, las constantes que el compilador de MicroFlow deriva del .tflite.

Lectura de código (fork `federico-pizz/microflow-rs@a468308`):
- `microflow-macros/src/ops/conv_2d.rs` y `depthwise_conv_2d.rs` (`preprocess`):
  sesgo recalculado como `round((b - zp_b) * s_b / (s_in * s_w))` en f64 y
  multiplicador `s_in * s_w / s_out` en f64 con `quantize_multiplier`
  (`microflow-macros/src/quantize.rs:26-52`).
- `max_pool_2d.rs` y `resize_nearest_neighbor.rs` (`preprocess`): recuantización
  en f32 `(s_in / s_out, zp_out - s_in * zp_in / s_out)`.

TFLM (`tflite-micro@c30ea54c`, `kernel_util.cc:413-418`, `quantization_util.cc:54-80`)
usa el sesgo int32 tal cual y el mismo multiplicador en double. Este script
reproduce ambas derivaciones en Python y cuenta las diferencias. No ejecuta el motor.

Uso:
    ../.tflite-venv/Scripts/python.exe -I scripts/vision/semantica_microflow_nanou.py \
        --modelo <tflite> --salida results/fases/fase1/fase1-nanou-motor-autores/constantes-microflow-nanou.csv
"""
import argparse
import csv
import math

import numpy as np
import tensorflow as tf


def quantize_multiplier(m):
    """Réplica de microflow-macros/src/quantize.rs:26-52 (y de QuantizeMultiplier de TFLM)."""
    if m == 0.0:
        return 0, 0
    q, s = math.frexp(m)
    qf = int(math.floor(abs(q) * (1 << 31) + 0.5)) * (1 if q >= 0 else -1)
    if qf == 1 << 31:
        qf //= 2
        s += 1
    if s < -31:
        return 0, 0
    return qf, s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--modelo", required=True)
    ap.add_argument("--salida", required=True)
    a = ap.parse_args()
    it = tf.lite.Interpreter(model_path=a.modelo)
    it.allocate_tensors()
    det = {d["index"]: d for d in it.get_tensor_details()}
    filas = []
    for op in [o for o in it._get_ops_details() if o["op_name"] != "DELEGATE"]:
        nombre = op["op_name"]
        ent, sal = det[op["inputs"][0]], det[op["outputs"][0]]
        s_in = float(np.float32(ent["quantization_parameters"]["scales"][0]))
        zp_in = int(ent["quantization_parameters"]["zero_points"][0])
        s_out = float(np.float32(sal["quantization_parameters"]["scales"][0]))
        zp_out = int(sal["quantization_parameters"]["zero_points"][0])
        fila = dict(indice=op["index"], operador=nombre, s_in=s_in, zp_in=zp_in, s_out=s_out, zp_out=zp_out)
        if nombre in ("CONV_2D", "DEPTHWISE_CONV_2D"):
            w, b = det[op["inputs"][1]], det[op["inputs"][2]]
            s_w = [float(np.float32(x)) for x in w["quantization_parameters"]["scales"]]
            zp_w = [int(x) for x in w["quantization_parameters"]["zero_points"]]
            s_b = [float(np.float32(x)) for x in b["quantization_parameters"]["scales"]]
            zp_b = [int(x) for x in b["quantization_parameters"]["zero_points"]]
            sesgo = it.get_tensor(b["index"]).astype(np.int64)
            n = len(sesgo)
            dist = 0
            for c in range(n):
                sw = s_w[c] if len(s_w) > 1 else s_w[0]
                sb = s_b[c] if len(s_b) > 1 else s_b[0]
                zb = zp_b[c] if len(zp_b) > 1 else zp_b[0]
                # f64::round redondea a la mitad alejándose de cero.
                v = (sesgo[c] - zb) * sb / (s_in * sw)
                rec = int(math.copysign(math.floor(abs(v) + 0.5), v))
                dist += int(rec != sesgo[c])
            mult = [quantize_multiplier(s_in * sw / s_out) for sw in s_w]
            fila.update(canales=n, escalas_por_canal=len(s_w), zp_pesos_no_nulos=sum(z != 0 for z in zp_w),
                        sesgos_recalculados_distintos=dist,
                        multiplicadores=";".join(f"{m}/{s}" for m, s in mult),
                        sesgo_abs_max=int(np.abs(sesgo).max()))
        elif nombre in ("MAX_POOL_2D", "RESIZE_NEAREST_NEIGHBOR"):
            c0 = np.float32(s_in) / np.float32(s_out)
            c1 = np.float32(zp_out) - (np.float32(s_in) * np.float32(zp_in)) / np.float32(s_out)
            fila.update(recuant_c0=float(c0), recuant_c1=float(c1),
                        recuant_identidad=int(c0 == 1.0 and abs(c1) < 0.5 and s_in == s_out and zp_in == zp_out))
        filas.append(fila)
    campos = []
    for f in filas:
        campos += [k for k in f if k not in campos]
    with open(a.salida, "w", newline="", encoding="utf-8") as fh:
        wr = csv.DictWriter(fh, fieldnames=campos)
        wr.writeheader()
        wr.writerows(filas)
    conv = [f for f in filas if "sesgos_recalculados_distintos" in f]
    otros = [f for f in filas if "recuant_identidad" in f]
    print(f"capas MAC: {len(conv)}; sesgos recalculados distintos: {sum(f['sesgos_recalculados_distintos'] for f in conv)}; "
          f"zp de pesos no nulos: {sum(f['zp_pesos_no_nulos'] for f in conv)}")
    print(f"MAX_POOL/RESIZE: {len(otros)}; con recuantización identidad: {sum(f['recuant_identidad'] for f in otros)}")


if __name__ == "__main__":
    main()
