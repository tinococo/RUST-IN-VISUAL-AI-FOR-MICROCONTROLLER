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

Uso: python -I scripts/vision/reconstruir_faltantes.py --salida results/reconstruccion-arquitecturas
"""
import argparse
import csv
import struct
from pathlib import Path

LAB = Path(__file__).resolve().parents[3]
ETINY = LAB / "upstream/etinynet-aztc"
CHECKPOINT = ETINY / "0.6662_imagenet_etinynet_477k-294-best.params"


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


def principal():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--salida", type=Path, required=True)
    a = p.parse_args()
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
    a.salida.mkdir(parents=True, exist_ok=True)
    with open(a.salida / "faltantes.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["arquitectura", "variante", "metrica", "valor", "referencia"])
        w.writeheader()
        w.writerows(filas)
    for f in filas:
        print(f["arquitectura"], "|", f["variante"], "|", f["metrica"], "=", f["valor"], f["referencia"])


if __name__ == "__main__":
    principal()
