"""Reconstrucción analítica de arquitecturas sin TFLite: BU-Net (profesor de Nano-U), EtinyNet y VGG-Tiny de MCU-MixQ.

- BU-Net: `create_bu_net` y `triple_conv` de `upstream/Nano-U@db997ca` (src/nanou/architectures.py y blocks.py),
  con los filtros del preset del paper (config/presets/*-paper.yaml: [64, 128, 256, 512, 1024], cuello 1024).
- EtinyNet: `etinynet.py` de `github.com/aztc/EtinyNet` (commit en upstream/etinynet-aztc/COMMIT) a 224×224.
- VGG-Tiny de MCU-MixQ (#17): `MixQTinyVGG` de `MCU-MixQ/nas/model.py` en `github.com/blacknickwield/MCU-MixQ`
  (commit 88dfff9d, sin licencia: solo se analiza, no se copia ni se redistribuye código). Es el repositorio al que
  redirige con un 302 la API del repositorio anónimo que cita el paper (anonymous.4open.science/r/MCU-MixQ-FCD7).
  `cfg_tiny = [64, 64, 'M', 128, 128, 'M', 256, 256, 'M']`, conv 3×3 con stride 1 y padding 1, BN, entrada 3×32×32 y
  `QActivLinear(256·4·4 → 10)`. `search.py` la entrena con CIFAR-10 y cfg = None.
- Checkpoint de EtinyNet: se leen solo nombres y formas del `.params` (formato NDArray V2 de MXNet) con `struct`,
  sin MXNet ni pickle. Los pesos no se copian ni se redistribuyen.

- Papers #2, #6 y #16 (añadido el 2026-12-06; filas al final de `faltantes.csv`, sin cambiar las anteriores):
  - #2: familia MobileNetV1 (Howard et al., 2017) a 96×96×3 y 2 clases, con el redondeo `int(c·α)` de
    `keras/src/applications/mobilenet.py:375,437` (Keras 2.15) y la cabeza GAP + 1×1 (líneas 283-287). Se valida con
    α = 0,25 y una entrada de 1 canal frente a `person_detect` (210 706 parámetros TFLite, medido en el PR #56).
  - #6, Tabla 5: MobileNetV2 de `mcunet/tinynas/nn/networks/mobilenet_v2.py@9c164f8` (+ `make_divisible` de
    `mcunet/utils/pytorch_modules.py:17-34`) a 128×128 con la última capa de YOLOv2 para VOC (1×1 a 125 filtros,
    Redmon y Farhadi, 2017, «Training for detection»), y los 10 backbones del zoo de MCUNet a 224×224 con esa cabeza.
  - #16: barrido de resolución de los MAC de `tinyengine-mcunetv2-large` desde su `capas.csv` (convención de MAC del
    PR #56) y contraste con las Tablas 2 y 3 y con `tinyengine-detection`.

Uso: python -I scripts/vision/reconstruir_faltantes.py --salida results/modelos/reconstruccion-arquitecturas
"""
import argparse
import ast
import csv
import json
import math
import struct
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parents[3]
ETINY = LAB / "upstream/etinynet-aztc"
CHECKPOINT = ETINY / "0.6662_imagenet_etinynet_477k-294-best.params"
REPO = Path(__file__).resolve().parents[2]
CONFIGS = LAB / "upstream/mcunet-release/configs"
RECON = REPO / "results/modelos/reconstruccion-arquitecturas"


def bu_net(filtros=(64, 128, 256, 512, 1024), cuello=1024, cin=3):
    """Parámetros de BU-Net. Cada triple_conv tiene 3 × (DW 3×3 sin sesgo + BN + PW 1×1 sin sesgo + BN + ReLU)."""
    def triple(ci, c):
        return 9 * ci + ci * c + 2 * (9 * c + c * c), ci + 5 * c   # pesos, canales con BN
    bloques = [(cin, filtros[0])] + [(filtros[i - 1], filtros[i]) for i in range(1, len(filtros))] + [(filtros[-1], cuello)]
    x = cuello
    for i in range(len(filtros) - 1, -1, -1):        # decoder: concatenación con el salto y triple_conv
        bloques.append((filtros[i] + x, filtros[i]))
        x = filtros[i]
    pesos = sum(triple(*b)[0] for b in bloques) + filtros[0] * 1 + 1   # salida 1×1 con sesgo
    bn = sum(triple(*b)[1] for b in bloques)
    return dict(pesos=pesos, canales_bn=bn, entrenables=pesos + 2 * bn, keras_total=pesos + 4 * bn, tflite_plegado=pesos + bn)


def etinynet(mult=1.0, h=224, clases=1000):
    """Parámetros y MAC de EtinyNet según etinynet.py: stem 3×3 s2 + MaxPool, LinearBottleneck y clasificador 1×1."""
    m = lambda c: int(c * mult)
    h //= 2
    pesos, bn, mac = 27 * m(32), m(32), h * h * 27 * m(32)
    h //= 2
    grupos = [([(32, 32)] * 4 + [(32, 128)] + [(128, 128)] * 3, [1, 1, 1, 1, 2, 1, 1, 1]),
              ([(128, 192), (192, 192), (192, 192)], [2, 1, 1]),
              ([(192, 256), (256, 256), (256, 512)], [2, 1, 1])]
    for canales, strides in grupos:
        for (c0, c1), s in zip(canales, strides):
            c0, c1 = m(c0), m(c1)
            h //= s
            # DW 3×3 lineal sobre c0 + BN; PW c0→c1 + ReLU + BN; DW 3×3 sobre c1 + ReLU + BN
            pesos += 9 * c0 + c0 * c1 + 9 * c1
            bn += c0 + 2 * c1
            mac += h * h * (9 * c0 + c0 * c1 + 9 * c1)
    backbone = dict(pesos=pesos, canales_bn=bn, entrenables=pesos + 2 * bn)
    pesos_t = pesos + m(512) * clases + clases
    mac += m(512) * clases
    return dict(backbone_pesos=pesos, backbone_entrenables=backbone["entrenables"], canales_bn=bn,
                total_entrenables=pesos_t + 2 * bn, total_con_estadisticas=pesos_t + 4 * bn, MAC=mac, resolucion_final=h)


def vgg_tiny_mcu_mixq(cfg=(64, 64, "M", 128, 128, "M", 256, 256, "M"), cin=3, h=32, clases=10):
    """Parámetros, MAC y cotas de memoria INT8 de MixQTinyVGG (MCU-MixQ/nas/model.py:5-51)."""
    pesos = mac = bn = pico = 0
    c = cin
    for v in cfg:
        if v == "M":                                   # MaxPool2d(2, 2)
            pico = max(pico, h * h * c + (h // 2) ** 2 * c)
            h //= 2
            continue
        pesos += 9 * c * v
        mac += h * h * 9 * c * v
        bn += 2 * v
        pico = max(pico, h * h * c + h * h * v)       # entrada y salida simultáneas (una 3×3 no admite in situ)
        c = v
    fc_pesos, fc_mac = c * h * h * clases, c * h * h * clases
    total = pesos + fc_pesos + clases
    return dict(conv_pesos=pesos, fc_pesos_y_sesgo=fc_pesos + clases, total_sin_bn=total, bn_gamma_beta=bn,
                mac_total=mac + fc_mac, pico_int8_entrada_salida_B=pico, pesos_int8_B=total,
                mac_por_ciclo_si_3715233_ciclos=round((mac + fc_mac) / 3715233, 1))


def leer_params(ruta):
    """Nombres y formas de un .params de MXNet (lista de NDArray V2). No interpreta los datos."""
    b = ruta.read_bytes()
    o = 0

    def u(fmt):
        nonlocal o
        v = struct.unpack_from("<" + fmt, b, o)
        o += struct.calcsize("<" + fmt)
        return v

    magia, _ = u("QQ")
    assert magia == 0x112, hex(magia)
    (n,) = u("Q")
    bytes_tipo = {0: 4, 1: 8, 2: 2, 3: 1, 4: 4, 5: 1, 6: 8}
    formas = []
    for _ in range(n):
        (m,) = u("I")
        assert m == 0xF993FAC9, hex(m)
        (stype,) = u("i")
        assert stype == 0, "solo almacenamiento denso"
        (nd,) = u("I")
        dims = u("q" * nd)
        _, _, tipo = u("iii")
        k = 1
        for d in dims:
            k *= d
        o += k * bytes_tipo[tipo]
        formas.append(dims)
    (nn,) = u("Q")
    nombres = []
    for _ in range(nn):
        (largo,) = u("Q")
        nombres.append(b[o:o + largo].decode())
        o += largo
    assert o == len(b), "el archivo no se ha consumido entero"
    return list(zip(nombres, formas))


# ---------------------------------------------------------------------------------------------------------------
# Papers #2, #6 y #16 (2026-12-06)
# ---------------------------------------------------------------------------------------------------------------
MBV1_CFG = [(64, 1), (128, 2), (128, 1), (256, 2), (256, 1), (512, 2)] + [(512, 1)] * 5 + [(1024, 2), (1024, 1)]


def mobilenet_v1(alfa, r=96, cin=3, clases=2):
    """MobileNetV1 de Howard et al. (2017) con BN plegada (un sesgo por canal), como en TFLite.

    Anchuras `int(c·α)` como en Keras 2.15 (mobilenet.py:375 y 437) y cabeza GAP + conv 1×1 con sesgo (283-287).
    `pico_int8_entrada_salida_B` es el máximo de entrada + salida de un operador en INT8: no es la arena de TFLM.
    """
    c = int(32 * alfa)
    h = math.ceil(r / 2)
    pesos, sesgos, mac, pico = 9 * cin * c, c, h * h * 9 * cin * c, r * r * cin + h * h * c
    for f, s in MBV1_CFG:
        co, h0 = int(f * alfa), h
        h = math.ceil(h / s)
        pesos += 9 * c + c * co
        sesgos += c + co
        mac += h * h * (9 * c + c * co)
        pico = max(pico, h0 * h0 * c + h * h * c, h * h * (c + co))
        c = co
    pesos += c * clases
    sesgos += clases
    mac += c * clases
    return dict(parametros_tflite=pesos + sesgos, pesos=pesos, sesgos=sesgos, MAC=mac,
                pico_int8_entrada_salida_B=pico, canales_finales=c)


def make_divisible(v, d=8):
    """`make_divisible` de mcunet/utils/pytorch_modules.py:17-34."""
    n = max(d, int(v + d / 2) // d * d)
    return n + d if n < 0.9 * v else n


def unidades_mbv2(w, ultima_escalada):
    """Unidades de `MobileNetV2` (mcunet/tinynas/nn/networks/mobilenet_v2.py:19-92).

    `ultima_escalada=False` es el valor por defecto del código (1280 canales si w ≤ 1, líneas 23-27); el zoo usa
    `True` en `mbv2-w0.35-r144` (448 canales en su JSON).
    """
    cin = make_divisible(32 * w)
    u = [("conv", 3, cin, 3, 2)]
    for t, c, n, s in [[1, 16, 1, 1], [6, 24, 2, 2], [6, 32, 3, 2], [6, 64, 4, 2], [6, 96, 3, 1], [6, 160, 3, 2],
                       [6, 320, 1, 1]]:
        co = make_divisible(c * w)
        for i in range(n):
            u.append(("mb", cin, round(cin * t), co, 3, s if i == 0 else 1))
            cin = co
    ultima = make_divisible(1280 * w) if (ultima_escalada or w > 1) else 1280
    u.append(("conv", cin, ultima, 1, 1))
    return u


def unidades_json(nombre):
    """Unidades de una configuración JSON oficial de MCUNet (sin el clasificador)."""
    c = json.loads((CONFIGS / f"{nombre}.json").read_text(encoding="utf-8"))
    f = c["first_conv"]
    u = [("conv", f["in_channels"], f["out_channels"], f["kernel_size"], f["stride"])]
    for b in c["blocks"]:
        m = b["mobile_inverted_conv"]
        if not m or m.get("name") == "ZeroLayer":
            continue
        u.append(("mb", m["in_channels"], m.get("mid_channels") or round(m["in_channels"] * m["expand_ratio"]),
                  m["out_channels"], m["kernel_size"], m["stride"]))
    if c.get("feature_mix_layer"):
        x = c["feature_mix_layer"]
        u.append(("conv", x["in_channels"], x["out_channels"], x["kernel_size"], 1))
    return u


def contar_unidades(u, r):
    """Pesos, canales con BN, parámetros PyTorch (pesos + γ, β), MAC y pico INT8 entrada+salida a resolución r."""
    pesos = bn = mac = pico = 0
    h = r
    for x in u:
        if x[0] == "conv":
            _, ci, co, k, s = x
            h0, h = h, math.ceil(h / s)
            pesos += k * k * ci * co
            bn += co
            mac += h * h * k * k * ci * co
            pico = max(pico, h0 * h0 * ci + h * h * co)
            c = co
        else:
            _, ci, mid, co, k, s = x
            if mid != ci:
                pesos += ci * mid
                bn += mid
                mac += h * h * ci * mid
                pico = max(pico, h * h * (ci + mid))
            h0, h = h, math.ceil(h / s)
            pesos += k * k * mid + mid * co
            bn += mid + co
            mac += h * h * (k * k * mid + mid * co)
            pico = max(pico, h0 * h0 * mid + h * h * mid, h * h * (mid + co))
            c = co
    return dict(pesos=pesos, canales_bn=bn, parametros_pytorch=pesos + 2 * bn, MAC=mac, pico=pico, h=h, c=c)


def con_cabeza_yolov2(cuenta, salidas=125):
    """Añade la última capa de YOLOv2 para VOC: 1×1 con sesgo a 5·(5 + 20) = 125 filtros."""
    p = cuenta["c"] * salidas + salidas
    m = cuenta["h"] ** 2 * cuenta["c"] * salidas
    return dict(parametros_pytorch=cuenta["parametros_pytorch"] + p,
                parametros_con_estadisticas_bn=cuenta["parametros_pytorch"] + 2 * cuenta["canales_bn"] + p,
                MAC=cuenta["MAC"] + m, pico_int8_entrada_salida_B=cuenta["pico"], rejilla=f'{cuenta["h"]}x{cuenta["h"]}',
                canales_backbone=cuenta["c"])


def mac_tflite_a_resolucion(capas, r, r0=224):
    """MAC de un grafo TFLite (capas.csv) reescalado a r×r. Las capas 1×1 espaciales (SE, FC) no cambian."""
    total = muls = 0
    for x in capas:
        if not int(x["MAC"]) and x["operador"] != "MUL":
            continue                                   # PAD, MEAN, ADD…: sin MAC
        o = ast.literal_eval(x["salida"])
        espacial = len(o) == 4 and o[1] * o[2] > 1
        h = math.ceil(r / (r0 // o[1])) if espacial else 1
        if int(x["MAC"]):
            total += int(x["MAC"]) // (o[1] * o[2]) * h * h if espacial else int(x["MAC"])
        if x["operador"] == "MUL" and espacial:
            muls += h * h * o[3]
    return total, muls


def filas_6_2_16():
    filas = []

    def f(arq, var, met, val, ref=""):
        filas.append(dict(arquitectura=arq, variante=var, metrica=met, valor=val, referencia=ref))

    # #2: MobileNetV1 96×96×3, 2 clases (Edge Impulse; α no indicado en el paper)
    ei = {0.25: "Edge Impulse: «around 105.9K RAM and 301.6K ROM»", 0.2: "Edge Impulse: «around 83.1K RAM and 218.3K ROM»",
          0.1: "Edge Impulse: «around 53.2K RAM and 101K ROM»"}
    for a in (0.1, 0.2, 0.25, 0.35, 0.5, 0.75, 1.0):
        for k, v in mobilenet_v1(a).items():
            f("MobileNetV1 del paper #2 (candidatos)", f"α={a:g}, 96×96×3, 2 clases", k, v,
              ei.get(a, "") if k == "parametros_tflite" else "")
    f("MobileNetV1 del paper #2 (candidatos)", "validación: α=0.25, 96×96×1, 2 clases", "parametros_tflite",
      mobilenet_v1(0.25, cin=1)["parametros_tflite"], "210 706 en person_detect.tflite (PR #56)")
    # #6, Tabla 5: MbV2 + YOLOv2 a 128 y MCUNet + YOLOv2 a 224
    val = contar_unidades(unidades_json("mbv2-w0.35-r144_imagenet"), 144)
    f("MobileNetV2 (generador de mobilenet_v2.py)", "validación: w=0.35, r=144, última 448, clasificador 1000",
      "parametros_pytorch", val["parametros_pytorch"] + 448 * 1000 + 1000, "0,75 M (README de mcunet@9c164f8)")
    f("MobileNetV2 (generador de mobilenet_v2.py)", "validación: w=0.35, r=144, última 448, clasificador 1000",
      "MAC", val["MAC"] + 448 * 1000, "23,5 M (README de mcunet@9c164f8)")
    f("MobileNetV2 (generador de mobilenet_v2.py)", "validación: igualdad con el JSON mbv2-w0.35-r144", "unidades_iguales",
      unidades_mbv2(0.35, True) == unidades_json("mbv2-w0.35-r144_imagenet"))
    for w in (0.35, 0.5, 0.75, 1.0):
        for esc in (False, True):
            if w == 1.0 and esc:
                continue
            d = con_cabeza_yolov2(contar_unidades(unidades_mbv2(w, esc), 128))
            var = f"w={w:g}, r=128, última {'escalada' if esc else '1280'}, 1×1→125"
            for k, v in d.items():
                ref = {"parametros_pytorch": "0,87 M (#6 Tabla 5; #16 Tabla 3)", "MAC": "34 M (#6 «FLOPs»; #16 «MACs»)",
                       "pico_int8_entrada_salida_B": "519 kB con CMSIS-NN, OOM (#6 Tabla 5)"}.get(k, "")
                f("MbV2 + YOLOv2 del paper #6 (candidatos)", var, k, v, ref)
    for nombre in sorted(p.stem for p in CONFIGS.glob("*.json")):
        d = con_cabeza_yolov2(contar_unidades(unidades_json(nombre), 224))
        for k in ("parametros_pytorch", "MAC"):
            f("MCUNet + YOLOv2 del paper #6 (hipótesis: backbone del zoo)", f"{nombre}, r=224, 1×1→125", k, d[k],
              {"parametros_pytorch": "1,20 M", "MAC": "168 M"}[k] + " (#6 Tabla 5)")
    # #16: tinyengine-mcunetv2-large frente a las Tablas 2 y 3
    ruta = RECON / "tinyengine-mcunetv2-large/capas.csv"
    if ruta.exists():
        capas = list(csv.DictReader(open(ruta, encoding="utf-8")))
        f("tinyengine-mcunetv2-large", "TFLite 224×224", "parametros_tflite", sum(int(x["parametros"]) for x in capas),
          "Flash: M4 1010 kB, H7 2032 kB (#16 Tabla 2)")
        for r in (224, 232, 236, 240, 248, 256):
            mac, muls = mac_tflite_a_resolucion(capas, r)
            f("tinyengine-mcunetv2-large", f"arquitectura reescalada a {r}×{r}", "MAC", mac,
              "M4 119 M, H7 256 M (#16 Tabla 2)" if r == 224 else "")
            f("tinyengine-mcunetv2-large", f"arquitectura reescalada a {r}×{r}", "MAC_mas_MUL_del_SE", mac + muls)
        se = [(x["entrada"], x["salida"]) for x in capas if x["operador"] == "CONV_2D" and x["entrada"].startswith("[1, 1, 1")]
        f("tinyengine-mcunetv2-large", "SE: canales de la 1×1 de reducción", "pares_entrada_salida",
          ";".join(f"{ast.literal_eval(a)[3]}->{ast.literal_eval(b)[3]}" for a, b in se[::2]),
          "SEModule de mcunet: make_divisible(C_expandido // 4) (pytorch_modules.py:115-136)")
    resumen = RECON / "resumen.csv"
    if resumen.exists():
        for x in csv.DictReader(open(resumen, encoding="utf-8")):
            if x["modelo"] == "tinyengine-detection":
                for k in ("entrada", "parametros", "MAC"):
                    f("tinyengine-detection", "TFLite de TinyEngine", k, x[k],
                      "MCUNetV2-M4 0,47 M / 172 M; H7 0,67 M / 343 M (#16 Tabla 3)" if k != "entrada" else "")
    return filas


def principal():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--salida", type=Path, required=True)
    a = p.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    filas = []
    bu = bu_net()
    filas += [dict(arquitectura="BU-Net (profesor de Nano-U)", variante="filtros 64-1024, cuello 1024", metrica=k, valor=v,
                   referencia="12,85 M (Nano-U, sección III-A)" if k == "keras_total" else "") for k, v in bu.items()]
    for mult in (1.0, 0.75, 0.5):
        for k, v in etinynet(mult).items():
            filas.append(dict(arquitectura="EtinyNet (etinynet.py)", variante=f"{mult:g}× a 224×224", metrica=k, valor=v,
                              referencia="0,98 M (README de aztc/EtinyNet)" if (mult == 1.0 and k == "total_con_estadisticas")
                              else ""))
    if CHECKPOINT.exists():
        grupos = {"backbone_pesos": 0, "bn_gamma_beta": 0, "bn_estadisticas": 0, "cabezas_ssd": 0, "anclas_constantes": 0}
        tensores = leer_params(CHECKPOINT)
        for nombre, forma in tensores:
            k = 1
            for d in forma:
                k *= d
            if "anchor" in nombre:
                grupos["anclas_constantes"] += k
            elif "predictors" in nombre:
                grupos["cabezas_ssd"] += k
            elif "running" in nombre or "moving" in nombre:
                grupos["bn_estadisticas"] += k
            elif "gamma" in nombre or "beta" in nombre:
                grupos["bn_gamma_beta"] += k
            else:
                grupos["backbone_pesos"] += k
        for k, v in grupos.items():
            filas.append(dict(arquitectura="EtinyNet (checkpoint publicado)", variante=CHECKPOINT.name, metrica=k, valor=v,
                              referencia="477 K (nombre del archivo y paper #12)" if k == "backbone_pesos" else ""))
        with open(a.salida / "etinynet-checkpoint-formas.csv", "w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["tensor", "forma"])
            w.writerows((n, "x".join(map(str, f))) for n, f in tensores)
    ref_tabla1 = {"pesos_int8_B": "Flash 584,65 KB (Tabla I, TinyEngine 8 bits)",
                  "pico_int8_entrada_salida_B": "pico 51,93 KB (Tabla I, TinyEngine 8 bits)",
                  "mac_por_ciclo_si_3715233_ciclos": "3 715 233 ciclos a 216 MHz (Tabla I, TinyEngine 8 bits)"}
    for k, v in vgg_tiny_mcu_mixq().items():
        filas.append(dict(arquitectura="VGG-Tiny de MCU-MixQ (MixQTinyVGG)", variante="CIFAR-10, 32×32, cfg_tiny",
                          metrica=k, valor=v, referencia=ref_tabla1.get(k, "")))
    filas += filas_6_2_16()
    a.salida.mkdir(parents=True, exist_ok=True)
    with open(a.salida / "faltantes.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["arquitectura", "variante", "metrica", "valor", "referencia"])
        w.writeheader()
        w.writerows(filas)
    for f in filas:
        print(f["arquitectura"], "|", f["variante"], "|", f["metrica"], "=", f["valor"], f["referencia"])


if __name__ == "__main__":
    principal()
