"""Modelo ciego de ciclos por capa de las rutas depthwise de ESP-NN en ESP32-S3.

Fase I de NEUROYAMS: ingeniería inversa, sin optimizar nada. El modelo se deriva
solo del código fuente de ESP-NN (9f16d67), del glue de TFLM (131773e6) y del
desensamblado de la biblioteca compilada que se midió. No usa ciclos medidos.

Rutas modeladas (nombres de scripts/vision/despacho_esp_nn.py):
  dw_s8_opt     C genérico esp_nn_depthwise_conv_s8_opt (C <= 3 con ch_mult == 1)
  dw_s16_chpad  ruta 7: s8->s16 con relleno de canales a 8 en C, kernel s16 en asm, copia en C
  dw_s16_3x3    referencia SIMD: esp_nn_depthwise_conv_s16_mult1_3x3_esp32s3
  dw_kxk        referencia SIMD: esp_nn_dw_s8_kxk_esp32s3

Cada componente es la suma de bloques del desensamblado (instrucciones contadas y
riesgos de cauce por adyacencia) multiplicados por las veces que se ejecutan según
la forma de la capa. Las penalizaciones son intervalos supuestos que fija
results/fases/fase1/fase1-rutas-dw/constantes-modelo.json.

Uso (en D:/investigacion/NEUROYAMS-LAB/.tflite-venv):
  python -I scripts/vision/modelo_ciclos_dw.py modelo \
      --capas D:/investigacion/NEUROYAMS-LAB/tmp-rutas/rutas-dw/capas-sin-ciclos.csv
  python -I scripts/vision/modelo_ciclos_dw.py contar <objdump -dr.txt> <función> 59c-5b1 ...
"""

import argparse
import csv
import json
import math
import re
import sys
from collections import defaultdict
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
SALIDA = RAIZ / "results/fases/fase1/fase1-rutas-dw"
COMPONENTES = ["conversion", "relleno", "nucleo", "recuantizacion", "copia", "memoria", "otros"]


# ------------------------------------------------------------ contador ----
CARGAS = ("l8ui", "l16ui", "l16si", "l32i", "l32r", "ld.qr", "ee.vld", "ee.ld")
MULS = ("mull", "mulsh", "muluh", "mul16u", "mul16s")
SIN_DESTINO = ("s8i", "s16i", "s32i", "st.", "ee.vst", "ee.st", "b", "j", "loop", "call", "ret", "entry",
               "ssl", "ssr", "ssa", "wur", "wsr")


def leer_objdump(ruta, funcion):
    """Instrucciones (dirección, mnemónico, operandos) de una función de un objdump -dr."""
    dentro, ins = False, []
    for linea in open(ruta, encoding="utf-8", errors="replace"):
        if linea.rstrip().endswith(">:"):
            dentro = f"<{funcion}>:" in linea
            continue
        m = re.match(r"\s*([0-9a-f]+):\s+(?:[0-9a-f]+\s+)?([a-z][\w.]*)\s*(.*)", linea)
        if dentro and m and m.group(2) != "byte":
            ops = [o.strip() for o in m.group(3).split("<")[0].split(",") if o.strip()]
            ins.append((int(m.group(1), 16), m.group(2), ops))
    return ins


def contar(ins, ini, fin):
    """N instrucciones en [ini, fin] y riesgos por adyacencia: carga->uso (distancia 1)
    y mul->uso (distancias 1 y 2). Es estático: no sigue saltos."""
    sel = [x for x in ins if ini <= x[0] <= fin]
    es_carga = lambda op: op.startswith(CARGAS) or ".ld." in op           # noqa: E731
    destino = lambda op, ops: None if not ops or op.startswith(SIN_DESTINO) else ops[0]  # noqa: E731

    def usa(op, ops, r):
        if r is None:
            return False
        if op.startswith(("s8i", "s16i", "s32i", "st.", "ee.vst")) or op.startswith("ee.vmulas"):
            return r in ops
        return r in ops[1:]
    cu = m1 = m2 = 0
    for i, (_, op, ops) in enumerate(sel):
        d = destino(op, ops)
        if es_carga(op) and i + 1 < len(sel) and usa(*sel[i + 1][1:], d):
            cu += 1
        if op.startswith(MULS):
            if i + 1 < len(sel) and usa(*sel[i + 1][1:], d):
                m1 += 1
            elif i + 2 < len(sel) and usa(*sel[i + 2][1:], d):
                m2 += 1
    return dict(N=len(sel), carga_uso=cu, mul_uso1=m1, mul_uso2=m2)


# ------------------------------------------------------------- modelo -----
class Coste:
    """Intervalo [min, max] de ciclos."""

    def __init__(self, lo=0.0, hi=0.0):
        self.lo, self.hi = float(lo), float(hi)

    def __add__(self, o):
        return Coste(self.lo + o.lo, self.hi + o.hi)

    def __mul__(self, k):
        return Coste(self.lo * k, self.hi * k)

    __rmul__ = __mul__


class Modelo:
    def __init__(self, constantes):
        self.k = constantes
        self.s = constantes["supuestos"]
        self.b = constantes["bloques"]

    def bloque(self, b):
        """Ciclos de una ejecución de un bloque: N + penalizaciones supuestas."""
        s = self.s
        n = b.get("N", 0)
        n_lo, n_hi = (n, n) if not isinstance(n, list) else n
        extra_lo = extra_hi = 0.0
        for clave, pen in (("saltos", "salto_tomado_extra"), ("carga_uso", "carga_uso_extra"),
                           ("mul_uso1", "mul_uso_dist1_extra"), ("mul_uso2", "mul_uso_dist2_extra"),
                           ("pie_carga_uso", "pie_carga_uso_extra"), ("llamadas", "llamada_extra")):
            v = b.get(clave, 0)
            extra_lo += v * s[pen]["min"]
            extra_hi += v * s[pen]["max"]
        return Coste(n_lo * s["cpi_base"]["min"] + extra_lo, n_hi * s["cpi_base"]["max"] + extra_hi)

    def libc(self, nbytes, llamadas=1):
        s = self.s
        return Coste(llamadas * s["libc_llamada"]["min"] + nbytes * s["libc_ciclos_por_byte"]["min"],
                     llamadas * s["libc_llamada"]["max"] + nbytes * s["libc_ciclos_por_byte"]["max"])

    def glue(self):
        g = self.s["glue_tflm_y_perfilador"]
        return Coste(g["min"], g["max"])

    def flash(self, nbytes):
        f = self.s["fallo_linea_flash"]
        lineas = math.ceil(nbytes / 32)
        return Coste(lineas * f["min"], lineas * f["max"])

    def psram(self, bytes_min, bytes_max):
        p = self.s["psram_bytes_por_ciclo"]
        return Coste(bytes_min / p["min_trafico_a"], bytes_max / p["max_trafico_a"])


def validos(n_sal, stride, pad, k, n_ent):
    """Taps válidos (dentro de la imagen) por posición de salida, como recortan los kernels
    (opt.c:69-72, s16_mult1.S:125-128 y 168-170)."""
    res = []
    for o in range(n_sal):
        base = o * stride - pad
        res.append(max(0, min(k, n_ent - base) - max(0, -base)))
    return res


def ruta_s8_opt(m, c):
    b = m.b["dw_s8_opt"]
    if c["C"] >= 4 or c["ch_mult"] != 1:
        raise ValueError("solo se modela el camino C<4, ch_mult=1 (bucle escalar opt.c:132-155)")
    C, Ho, Wo = c["C"], c["Ho"], c["Wo"]
    rsum, csum = sum(c["rv"]), sum(c["cv"])
    comp = defaultdict(Coste)
    comp["nucleo"] = C * (rsum * csum * m.bloque(b["tap"]) + rsum * Wo * m.bloque(b["fila_filtro"]))
    comp["recuantizacion"] = C * Ho * Wo * m.bloque(b["recuantizacion"])
    comp["otros"] = (m.bloque(b["capa"]) + Ho * m.bloque(b["fila_salida"]) + Ho * Wo * m.bloque(b["pixel"])
                     + C * Ho * Wo * m.bloque(b["canal_control"]) + m.glue())
    return comp, []


def ruta_s16_chpad(m, c):
    b = m.b["dw_s16_chpad"]
    C, H, W, Ho, Wo, K, kh = c["C"], c["H"], c["W"], c["Ho"], c["Wo"], c["K"], c["kh"]
    Cp = (C + 7) & ~7
    G = Cp // 8
    rsum, csum = sum(c["rv"]), sum(c["cv"])
    comp = defaultdict(Coste)
    comp["relleno"] = (m.libc(3 * Cp * 4, 3) + m.libc(3 * C * 4, 3) + m.libc(K * Cp * 2) + m.libc(H * W * Cp * 2))
    comp["conversion"] = (C * K * m.bloque(b["conv_filtro_elem"]) + C * kh * m.bloque(b["conv_filtro_fy"])
                          + C * m.bloque(b["conv_filtro_c"]) + H * W * C * m.bloque(b["conv_entrada_elem"])
                          + H * W * m.bloque(b["conv_entrada_pixel"]) + H * m.bloque(b["conv_entrada_fila"]))
    comp["nucleo"] = G * (Ho * Wo * m.bloque(b["nucleo_grupo"]) + rsum * Wo * m.bloque(b["nucleo_fila_filtro"])
                          + rsum * csum * m.bloque(b["nucleo_tap"]))
    comp["recuantizacion"] = G * Ho * Wo * (m.bloque(b["recuant_grupo"]) + 2 * m.bloque(b["recuant_ver1"]))
    comp["copia"] = (Ho * Wo * C * m.bloque(b["copia_elem"]) + Ho * Wo * m.bloque(b["copia_pixel"])
                     + Ho * m.bloque(b["copia_fila"]))
    comp["otros"] = (m.bloque(b["llamada_kernel"]) + m.bloque(b["kernel_capa"]) + Ho * m.bloque(b["kernel_fila"])
                     + Ho * Wo * m.bloque(b["kernel_pixel"]) + m.glue())
    notas = [f"Cp={Cp}: {Cp - C} canales de relleno ({100 * (Cp - C) / Cp:.0f} % de los MAC SIMD)"]
    return comp, notas


def ruta_s16_3x3(m, c):
    b = m.b["dw_s16_3x3"]
    C, H, W, Ho, Wo, K = c["C"], c["H"], c["W"], c["Ho"], c["Wo"], c["K"]
    G = C // 8
    rsum = sum(c["rv"])
    comp = defaultdict(Coste)
    comp["conversion"] = (math.ceil(H * W * C / 32) * m.bloque(b["conv_entrada_por_32B"])
                          + math.ceil(K * C / 16) * m.bloque(b["conv_filtro_por_16B"])
                          + m.libc(0, b["conv_llamadas"]))
    comp["nucleo"] = G * (Ho * Wo * m.bloque(b["nucleo_grupo"]) + rsum * Wo * m.bloque(b["nucleo_fila_filtro"]))
    comp["recuantizacion"] = G * Ho * Wo * (m.bloque(b["recuant_grupo"])
                                             + 2 * m.bloque(m.b["dw_s16_chpad"]["recuant_ver1"]))
    comp["otros"] = (m.bloque(b["kernel_capa"]) + Ho * m.bloque(b["kernel_fila"]) + Ho * Wo * m.bloque(b["kernel_pixel"])
                     + m.glue())
    return comp, []


def ruta_kxk(m, c):
    b = m.b["dw_kxk"]
    C, H, W, Ho, Wo, kh, kw = c["C"], c["H"], c["W"], c["Ho"], c["Wo"], c["kh"], c["kw"]
    if kh != kw or kh not in (3, 5):
        raise ValueError("solo se modelan las variantes 3x3 y 5x5 de KXK_MAC")
    cs = (C + 15) & ~15
    pad_r = max(0, (Wo - 1) * c["sw"] + kw - c["pw"] - W)
    pad_b = max(0, (Ho - 1) * c["sh"] + kh - c["ph"] - H)
    zero_copy = cs == C and (c["pw"] | c["ph"] | pad_r | pad_b) == 0
    mac = m.bloque(b[f"mac_pixel_{kh}x{kh}"])
    ctrl = m.bloque(b[f"control_par_{kh}x{kh}"])
    st64 = m.bloque(b["almacen_extra_st64"]) if cs != C else Coste()
    grupos = [16] * (C // 16) + ([8] if C % 16 else [])
    general = c["kxk_general"]
    pares, solo = Wo // 2, Wo % 2
    comp = defaultdict(Coste)
    for g, lanes in enumerate(grupos):
        n_px = Ho * Wo
        comp["nucleo"] += n_px * mac
        if general[g]:
            n4 = lanes // 4
            comp["recuantizacion"] += n_px * (m.bloque(dict(N=b["general_pixel_base"]["N"]))
                                              + n4 * m.bloque(b["general_pixel_por_grupo4"]))
            comp["copia"] += Ho * (pares + solo) * m.bloque(b["almacen_par"]) + n_px * st64
            comp["otros"] += Ho * (pares + solo) * ctrl
            continue
        rp = m.bloque(b["recuant_par_16" if lanes == 16 else "recuant_par_8"])
        ps = m.bloque(b["pixel_solo_16" if lanes == 16 else "pixel_solo_8"])
        comp["recuantizacion"] += Ho * (pares * rp + solo * ps)
        comp["copia"] += Ho * pares * m.bloque(b["almacen_par"]) + n_px * st64   # almacén de salida
        comp["otros"] += Ho * pares * ctrl
    # llamadas a kxk_row por fila: con salida directa a 16 B todos los grupos de 16 con la misma
    # recuantización van en una llamada (c:838-846); con cs != C, el grupo de cola va aparte.
    corridas = 1 + sum(1 for i in range(1, len(grupos)) if general[i] != general[i - 1] or grupos[i] == 8)
    fila_call = b["llamada_fila"]["N"]
    comp["otros"] += Ho * corridas * Coste(*fila_call) + Ho * (len(grupos) - corridas) * m.bloque(b["cambio_grupo"])
    por_k = b["fila_ring_por_k"]["N"]
    comp["otros"] += Ho * kh * (Coste(*por_k) if not zero_copy else Coste(4, 8))
    if not zero_copy:
        filas_reales = len({oy * c["sh"] + k - c["ph"] for oy in range(Ho) for k in range(kh)} & set(range(H)))
        filas_pad = len({oy * c["sh"] + k - c["ph"] for oy in range(Ho) for k in range(kh)} - set(range(H)))
        if cs == C:
            copia_fila = math.ceil(W * C / 32) * m.bloque(dict(N=b["copia_32B"]["N"])) + Coste(10, 20)
        else:
            copia_fila = W * m.bloque(dict(N=b["copia_pixel_ext"]["N"], saltos=1)) + Coste(10, 20)
        comp["relleno"] += filas_pad * m.libc(W * cs) + m.libc((c["pw"] + pad_r) * cs * kh, 2 * kh)
        comp["copia"] += filas_reales * copia_fila
    prep = b["preparacion_por_grupo16"]["N"]
    comp["otros"] += (cs // 16) * Coste(*prep) + m.glue()
    if cs != C:   # copia del filtro a cs canales (c:944-951)
        comp["relleno"] += m.libc(kh * kw * cs, 2 * kh * kw)
    else:         # filtro usado en su sitio si está alineado a 16; si no, se copia (máximo)
        comp["relleno"] += Coste(0, m.libc(kh * kw * cs, 2 * kh * kw).hi)
    notas = [f"cs={cs}", "zero_copy" if zero_copy else "ring", f"grupos={grupos}"]
    if any(general):
        notas.append(f"recuantización general en {sum(general)} grupo(s)")
    return comp, notas


RUTAS = {"dw_s8_opt": ruta_s8_opt, "dw_s16_chpad": ruta_s16_chpad, "dw_s16_3x3": ruta_s16_3x3, "dw_kxk": ruta_kxk}


# ------------------------------------------------------- lectura TFLite ----
def parametros_capa(ruta_tflite, paso, cache):
    """Forma, padding, offset y flags de recuantización de KxK de la capa `paso` (desde 1)."""
    if ruta_tflite not in cache:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import despacho_esp_nn as D                                     # noqa: E402
        from tensorflow.lite.tools import flatbuffer_utils              # noqa: E402
        import numpy as np                                              # noqa: E402
        modelo = flatbuffer_utils.read_model(str(ruta_tflite))
        sg = modelo.subgraphs[0]
        capas = {f["paso"]: (f, cap) for f, cap in D.leer_modelo(ruta_tflite)}
        cache[ruta_tflite] = (modelo, sg, capas, D, np)
    modelo, sg, capas, D, np = cache[ruta_tflite]
    fila, cap = capas[paso]
    op = sg.operators[paso - 1]
    filtro = np.frombuffer(np.asarray(modelo.buffers[sg.tensors[op.inputs[1]].buffer].data, np.uint8).tobytes(),
                           dtype=np.int8).reshape(-1, cap.in_c * cap.ch_mult)
    suma_w = filtro.astype(np.int64).sum(axis=0)
    # kxk_req_lanes (kxk.c:695-742): general si algún canal desplaza a la izquierda o si
    # bias + in_offset * suma(w) queda fuera de [-2^29, 2^29).
    plegado = [int(cap.bias[i]) + cap.in_offset * int(suma_w[i]) for i in range(cap.out_c)]
    cs = (cap.in_c + 15) & ~15
    general = []
    for g in range(0, cs, 16):
        canales = range(g, min(g + 16, cap.in_c))
        general.append(any(cap.shifts[i] > 0 or not (-(1 << 29) <= plegado[i] < (1 << 29)) for i in canales))
    ruta_disp = D.despacho_dw(cap, D.Escenario()).ruta
    return dict(C=cap.in_c, H=cap.in_h, W=cap.in_w, Ho=cap.out_h, Wo=cap.out_w, kh=cap.k_h, kw=cap.k_w,
                K=cap.k_h * cap.k_w, sh=cap.stride_h, sw=cap.stride_w, ph=cap.pad_h, pw=cap.pad_w,
                ch_mult=cap.ch_mult, in_offset=cap.in_offset, kxk_general=general, ruta_despacho=ruta_disp,
                rv=validos(cap.out_h, cap.stride_h, cap.pad_h, cap.k_h, cap.in_h),
                cv=validos(cap.out_w, cap.stride_w, cap.pad_w, cap.k_w, cap.in_w))


def memoria(m, c, ruta, configuracion):
    """Fallos de caché: pesos y bias en flash (solo en el máximo) y, con arena en PSRAM,
    tráfico de activaciones y scratch."""
    coste = m.flash(c["K"] * c["C"] + 4 * c["C"])
    if configuracion == "psram":
        e, s = c["H"] * c["W"] * c["C"], c["Ho"] * c["Wo"] * c["C"]
        obligatorio = e + s
        if ruta == "dw_s16_3x3":
            obligatorio += 2 * (2 * e)      # escritura y lectura del scratch s16
        if ruta == "dw_s16_chpad":
            obligatorio += 2 * (2 * c["H"] * c["W"] * ((c["C"] + 7) & ~7)) + 2 * s
        coste += m.psram(obligatorio, 2 * obligatorio)
    return coste


def modelar(args):
    constantes = json.load(open(args.constantes, encoding="utf-8"))
    m = Modelo(constantes)
    cache, filas_sal = {}, []
    for f in csv.DictReader(open(args.capas, encoding="utf-8")):
        ruta = f["ruta"].split(":", 1)[1]
        archivo = json.load(open(RAIZ / f"results/modelos/tinyai-tflite-auditado/{f['modelo']}/resumen.json",
                                 encoding="utf-8"))["archivo"]
        c = parametros_capa(archivo, int(f["paso"]), cache)
        if c["ruta_despacho"] != ruta:
            raise SystemExit(f"{f['modelo']} paso {f['paso']}: ruta {ruta} != despacho {c['ruta_despacho']}")
        comp, notas = RUTAS[ruta](m, c)
        comp["memoria"] = memoria(m, c, ruta, f["configuracion"])
        if f["configuracion"] == "psram":
            notas.append("arena en PSRAM (b-psram): componente memoria supuesto")
        lo = sum(comp[k].lo for k in COMPONENTES)
        hi = sum(comp[k].hi for k in COMPONENTES)
        mac = int(f["MAC"])
        medio = {k: (comp[k].lo + comp[k].hi) / 2 for k in COMPONENTES}
        dom = max(medio, key=medio.get)
        fila = dict(modelo=f["modelo"], configuracion=f["configuracion"], paso=f["paso"], ruta=ruta, MAC=mac,
                    entrada=f["entrada"], salida=f["salida"], kernel=f["kernel"], stride=f["stride"],
                    pad_top_left=f"{c['ph']},{c['pw']}", in_offset=c["in_offset"],
                    taps_ejecutados=sum(c["rv"]) * sum(c["cv"]) * c["C"])
        for k in COMPONENTES:
            fila[f"{k}_min"] = round(comp[k].lo)
            fila[f"{k}_max"] = round(comp[k].hi)
        fila.update(ciclos_min=round(lo), ciclos_max=round(hi),
                    ciclos_por_MAC_min=round(lo / mac, 3), ciclos_por_MAC_max=round(hi / mac, 3),
                    componente_dominante=dom, fraccion_dominante=round(medio[dom] / ((lo + hi) / 2), 3),
                    notas="; ".join(notas))
        filas_sal.append(fila)
    args.salida.mkdir(parents=True, exist_ok=True)
    with open(args.salida / "modelo-ciclos-ciego.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(filas_sal[0]))
        w.writeheader()
        w.writerows(filas_sal)
    # resumen por modelo y ruta (ciclos/MAC ponderado por MAC)
    agg = defaultdict(lambda: [0, 0.0, 0.0, 0])
    for r in filas_sal:
        a = agg[(r["modelo"], r["ruta"])]
        a[0] += r["MAC"]
        a[1] += r["ciclos_min"]
        a[2] += r["ciclos_max"]
        a[3] += 1
    with open(args.salida / "modelo-ciclos-ciego-resumen.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["modelo", "ruta", "capas", "MAC", "ciclos_min", "ciclos_max", "ciclos_por_MAC_min",
                    "ciclos_por_MAC_max"])
        for (mo, ru), (mac, lo, hi, n) in sorted(agg.items()):
            w.writerow([mo, ru, n, mac, round(lo), round(hi), round(lo / mac, 3), round(hi / mac, 3)])
            print(f"{mo:20s} {ru:13s} capas={n:2d} MAC={mac:9d} ciclos/MAC=[{lo / mac:6.2f}, {hi / mac:6.2f}]")


def principal():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="orden", required=True)
    pm = sub.add_parser("modelo")
    pm.add_argument("--capas", type=Path,
                    default=Path("D:/investigacion/NEUROYAMS-LAB/tmp-rutas/rutas-dw/capas-sin-ciclos.csv"))
    pm.add_argument("--constantes", type=Path, default=SALIDA / "constantes-modelo.json")
    pm.add_argument("--salida", type=Path, default=SALIDA)
    pc = sub.add_parser("contar")
    pc.add_argument("objdump", type=Path)
    pc.add_argument("funcion")
    pc.add_argument("rangos", nargs="+", help="ini-fin en hexadecimal, fin inclusive")
    args = p.parse_args()
    if args.orden == "contar":
        ins = leer_objdump(args.objdump, args.funcion)
        for r in args.rangos:
            a, b = (int(x, 16) for x in r.split("-"))
            print(r, contar(ins, a, b))
    else:
        modelar(args)


if __name__ == "__main__":
    principal()
