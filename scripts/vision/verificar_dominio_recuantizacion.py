"""Verifica, capa a capa y canal a canal, el dominio en el que la recuantización de ESP-NN es igual a la de TFLM.

Uso (en .tflite-venv):
    python -I scripts/vision/verificar_dominio_recuantizacion.py [--salida results/runtime/kernels-esp-nn]

docs/model-analysis/kernels-esp-nn.md (Proposición) demuestra que todas las variantes por defecto de
ESP-NN 9f16d67 coinciden bit a bit con MultiplyByQuantizedMultiplier de TFLM (doble redondeo) si
|x·2^ls| < 2^30 y m ∈ [0, 2^31). Este script comprueba esa hipótesis con los pesos, los sesgos y las
escalas reales de los 18 modelos del despacho, para cada canal de salida de cada CONV_2D y
DEPTHWISE_CONV_2D int8:

- Cota del peor caso del acumulador: |x| ≤ Σ|w_c|·max|x_in − zp| + |b_c|, con max|x_in − zp| =
  max(127 − zp, zp + 128). Después se multiplica por 2^ls.
- (m, e) = QuantizeMultiplier(s_in·s_w[c]/s_out), como en quantization_util.cc:54-95 (TfLiteRound) y
  kernel_util.cc:413-418.
- Canales con m = 0 (escala efectiva < 2^-32): TFLM y ESP-NN devuelven 0, porque SRDHM(x, 0) = 0 por el
  Lema 1. Además se comprueba que |x|·d < 0,5, de modo que el redondeo exacto también da 0 y la anulación
  no pierde información.
- Canales con m ≠ 0 y cota ≥ 2^30: se aplica la condición exacta del desborde de la suma de redondeo
  (Lema 2): r ≥ 2^31 − 2^(rs−1), con r = ⌊(cota·m + 2^30)/2^31⌋. Para min·min haría falta m = −2^31, que
  QuantizeMultiplier no produce.

Es una verificación analítica (cotas del peor caso), no una ejecución en el ESP32-S3.
"""
import argparse
import csv
import math
import sys
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
LAB = RAIZ.parent
sys.path.insert(0, str(AQUI))
from analizar_tflite import codigo_op                                # noqa: E402
from arena_tflm_esp_nn import MODELOS, rutas_modelos                 # noqa: E402


def quantize_multiplier(d):
    """(multiplicador, exponente) de QuantizeMultiplier de TFLM (quantization_util.cc:54-95), también con d < 0."""
    if d == 0.0:
        return 0, 0
    q, e = math.frexp(d)                             # q ∈ ±[0,5, 1): una escala negativa da m negativo
    qf = int(math.copysign(math.floor(abs(q) * (1 << 31) + 0.5), q))   # TfLiteRound: mitad lejos de cero
    if qf == (1 << 31):                              # solo el caso positivo, como en quantization_util.cc:77
        qf //= 2
        e += 1
    if e < -31:                                      # quantization_util.cc:92-95
        return 0, 0
    return qf, e


def verificar(nombre, ruta):
    from tensorflow.lite.tools import flatbuffer_utils
    m = flatbuffer_utils.read_model(str(ruta))
    sg = m.subgraphs[0]

    def datos(i, dt):
        b = m.buffers[sg.tensors[i].buffer].data
        return None if b is None else np.frombuffer(np.asarray(b, np.uint8).tobytes(), dtype=dt)

    r = dict(modelo=nombre, capas_int8=0, canales=0, canales_m0=0, capas_con_m0=0, canales_m0_pesos_cero=0,
             canales_m0_sesgo_saturado=0, max_x_por_d_m0=0.0, peor_cota_log2=0.0, peor_cota_en="",
             canales_m_negativo=0, m_minimo=0, canales_m_min_int32=0,
             canales_fuera_dominio=0, fuera_dominio_que_desbordan=0, detalle_fuera_dominio="")
    peor = 0
    for paso, op in enumerate(sg.operators, 1):
        nop = codigo_op(m, op)
        if nop not in ("CONV_2D", "DEPTHWISE_CONV_2D"):
            continue
        ent, sal = list(op.inputs), list(op.outputs)
        ti, tw, to = sg.tensors[ent[0]], sg.tensors[ent[1]], sg.tensors[sal[0]]
        if ti.type != 9:                              # solo int8 (TensorType.INT8)
            continue
        w = datos(ent[1], np.int8).reshape([int(x) for x in tw.shape])
        b = datos(ent[2], np.int32) if len(ent) > 2 and ent[2] >= 0 else None
        zp = int(ti.quantization.zeroPoint[0])
        xmax = max(127 - zp, zp + 128)
        si, so = float(ti.quantization.scale[0]), float(to.quantization.scale[0])
        sw = np.asarray(tw.quantization.scale, float)
        wc = w.reshape(w.shape[0], -1) if nop == "CONV_2D" else np.moveaxis(w, 3, 0).reshape(w.shape[3], -1)
        r["capas_int8"] += 1
        con_m0 = False
        for c in range(wc.shape[0]):
            r["canales"] += 1
            d = si * float(sw[c] if len(sw) > 1 else sw[0]) / so
            mq, e = quantize_multiplier(d)
            ls, rs = max(e, 0), max(-e, 0)
            bc = int(b[c]) if b is not None else 0
            x = int(np.abs(wc[c].astype(np.int64)).sum()) * xmax + abs(bc)
            if mq == 0:
                con_m0 = True
                r["canales_m0"] += 1
                r["canales_m0_pesos_cero"] += int(not wc[c].any())
                r["canales_m0_sesgo_saturado"] += int(abs(bc) >= (1 << 31) - 1)
                r["max_x_por_d_m0"] = max(r["max_x_por_d_m0"], x * d)
                continue
            if mq < 0:
                r["canales_m_negativo"] += 1
                r["m_minimo"] = min(r["m_minimo"], mq)
                r["canales_m_min_int32"] += int(mq == -(1 << 31))
            cota = x << ls
            if cota > peor:
                peor = cota
                r["peor_cota_en"] = f"paso {paso} {nop} canal {c}"
            if cota >= (1 << 30):
                r["canales_fuera_dominio"] += 1
                rmax = (cota * abs(mq) + (1 << 30)) >> 31
                desborda = rs >= 1 and rmax >= (1 << 31) - (1 << (rs - 1))
                r["fuera_dominio_que_desbordan"] += int(desborda)
                r["detalle_fuera_dominio"] += (f"paso {paso} canal {c}: cota={cota} rs={rs} r_max={rmax} "
                                               f"umbral={(1 << 31) - (1 << (rs - 1)) if rs else 'sin división'}; ")
        r["capas_con_m0"] += int(con_m0)
    r["peor_cota_log2"] = round(math.log2(peor), 4) if peor else 0.0
    r["max_x_por_d_m0"] = f"{r['max_x_por_d_m0']:.3e}"
    return r


def principal():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--salida", type=Path, default=RAIZ / "results/runtime/kernels-esp-nn")
    args = p.parse_args()
    filas = [verificar(n, ruta) for n, ruta in rutas_modelos().items()]
    assert [f["modelo"] for f in filas] == MODELOS
    args.salida.mkdir(parents=True, exist_ok=True)
    with open(args.salida / "dominio-recuantizacion.csv", "w", newline="", encoding="utf-8") as fh:
        wr = csv.DictWriter(fh, fieldnames=list(filas[0]))
        wr.writeheader()
        wr.writerows(filas)
    tot = {k: sum(f[k] for f in filas) for k in ("capas_int8", "canales", "canales_m0", "capas_con_m0",
                                                   "canales_m0_pesos_cero", "canales_m0_sesgo_saturado",
                                                   "canales_fuera_dominio", "fuera_dominio_que_desbordan",
                                                   "canales_m_negativo", "canales_m_min_int32")}
    print(tot, "| max |x|·d en canales m=0:", max(float(f["max_x_por_d_m0"]) for f in filas))


if __name__ == "__main__":
    principal()
