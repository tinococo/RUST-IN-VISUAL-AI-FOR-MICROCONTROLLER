"""Recálculo analítico de STResNet y STYOLO (arXiv:2601.05364) sin pesos.

Fuente única de la arquitectura: las tablas del artículo (Tablas 1-4, 10-12).
No se abre ningún peso ni archivo de modelo del stm32ai-modelzoo (SLA0044).
La estructura del neck y la cabeza sigue el código público de YOLOX
(Megvii-BaseDetection/YOLOX, Apache-2.0, commit 6ddff482), que el artículo
declara como base (§5) pero no detalla.

Uso: python -I recalculo.py [directorio_salida]
Escribe en el directorio del script (por defecto):
  configuracion-stresnet.csv   capas extraídas de las tablas del artículo
  recalculo-parametros.csv     parámetros declarados frente a recalculados
  recalculo-mac.csv            MAC por variante y resolución (no declarados)
  memoria-activaciones.csv     pico de activaciones INT8 (estimación analítica)
  operadores.csv               operadores TFLite previstos y ruta ESP-NN prevista
  rutas-por-modelo.csv         fracción de MAC por ruta ESP-NN prevista y modelo

Todas las cifras recalculadas son estimaciones analíticas: no son mediciones.
"""

import csv
import math
import os
import sys

# ---------------------------------------------------------------------------
# 1. Configuración extraída del artículo
# ---------------------------------------------------------------------------
# Notación: un "grupo" es la sustitución Tucker-2 de una convolución de ResNet-18:
#   ("t", r, s)   -> 1x1 cin->r, 3x3 r->r (stride s), 1x1 r->cout
#   ("c", s)      -> convolución 3x3 sin descomponer cin->cout (stride s)
# Cada bloque BasicBlock tiene dos grupos (conv_a, conv_b); el stride va en conv_a.
# Stem: 1x1 3->r0, 7x7 r0->r1 (stride 2), 1x1 r1->32, MaxPool 3x3/2, proj 1x1 32->64.

STEM = {  # (r0, r1, stride_7x7_declarado)
    "Nano": (3, 8, None),   # Tabla 2: "7x7/3->8", sin stride escrito
    "Pico": (3, 8, None),   # Tabla 10
    "Micro": (3, 8, None),  # Tabla 12
    "Tiny": (3, 16, 2),     # Tabla 11: "7x7 s2/3->16"
}
TABLA = {"Nano": "Tabla 2", "Pico": "Tabla 10", "Tiny": "Tabla 11", "Micro": "Tabla 12"}

# [capa][bloque] = (grupo_a, grupo_b)
BLOQUES = {
    "Nano": [
        [(("t", 32, 1), ("t", 16, 1)), (("t", 40, 1), ("t", 8, 1))],
        [(("t", 32, 2), ("t", 8, 1)), (("t", 64, 1), ("t", 16, 1))],
        [(("t", 48, 2), ("t", 16, 1)), (("t", 48, 1), ("t", 8, 1))],
        [(("t", 32, 2), ("t", 8, 1)), (("t", 48, 1), ("t", 8, 1))],
    ],
    "Pico": [
        [(("t", 24, 1), ("t", 16, 1)), (("t", 24, 1), ("t", 8, 1))],
        [(("t", 24, 2), ("t", 8, 1)), (("t", 8, 1), ("t", 8, 1))],
        [(("t", 8, 2), ("t", 8, 1)), (("t", 8, 1), ("t", 8, 1))],
        [(("t", 8, 2), ("t", 8, 1)), (("t", 8, 1), ("t", 8, 1))],
    ],
    "Micro": [
        [(("t", 64, 1), ("t", 64, 1)), (("t", 64, 1), ("t", 64, 1))],
        [(("t", 40, 2), ("t", 32, 1)), (("t", 88, 1), ("t", 32, 1))],
        [(("t", 88, 2), ("t", 72, 1)), (("t", 80, 1), ("t", 32, 1))],
        [(("t", 80, 2), ("t", 8, 1)), (("t", 72, 1), ("t", 64, 1))],
    ],
    "Tiny": [
        [(("c", 1), ("c", 1)), (("c", 1), ("c", 1))],
        [(("c", 2), ("t", 96, 1)), (("c", 1), ("t", 80, 1))],
        [(("c", 2), ("t", 192, 1)), (("c", 1), ("t", 96, 1))],
        [(("t", 208, 2), ("t", 88, 1)), (("t", 192, 1), ("t", 112, 1))],
    ],
}
CANALES = [64, 128, 256, 512]  # salidas de Layer1..Layer4 (Tablas 1, 2, 10-12)
VARIANTES = ["Pico", "Nano", "Micro", "Tiny"]  # Milli: tabla no publicada

# Cifras declaradas por el artículo
DECL_STRESNET = {  # Tabla 5 (parámetros M, top-1 %, latencia ms, RAM MB)
    "Tiny": (3.99, 71.6, 21.29, 1.39),
    "Milli": (3.00, 70.0, 18.29, 1.39),
    "Micro": (1.50, 66.7, 14.36, 0.882),
    "Nano": (0.95, 58.8, 10.91, 0.833),
    "Pico": (0.62, 48.8, 8.24, 0.833),
}
DECL_STYOLO = {  # Tabla 7 (parámetros M) a 640 px
    "Milli": 3.25, "Micro": 1.69, "Nano": 1.13, "Pico": 0.74,
}
# Flash de pesos del README del zoo v4.1.0 (KiB, INT8 QDQ, ST Edge AI Core 4.0.0)
FLASH_ZOO_KIB = {"Pico": 607.27, "Nano": 992.04, "Micro": 1534.12,
                 "Milli": 3059.81, "Tiny": 4060.57}

# ---------------------------------------------------------------------------
# 2. Grafo mínimo con parámetros, MAC y vida de tensores
# ---------------------------------------------------------------------------


class Grafo:
    def __init__(self, h, w, c):
        self.tensores = {}  # id -> (h, w, c)
        self.ops = []       # dicts
        self.n = 0
        self.entrada = self._nuevo(h, w, c)

    def _nuevo(self, h, w, c):
        t = self.n
        self.n += 1
        self.tensores[t] = (h, w, c)
        return t

    def _op(self, **kw):
        self.ops.append(kw)
        return kw["salida"]

    def conv(self, nombre, x, cout, k, s=1, grupos=1, bias=False, bn=True,
             act="RELU", parte="backbone"):
        h, w, cin = self.tensores[x]
        p = (k - 1) // 2
        ho = (h + 2 * p - k) // s + 1
        wo = (w + 2 * p - k) // s + 1
        y = self._nuevo(ho, wo, cout)
        pesos = (cin // grupos) * cout * k * k
        mac = ho * wo * cout * (cin // grupos) * k * k
        op = "DEPTHWISE_CONV_2D" if grupos > 1 and grupos == cin else "CONV_2D"
        return self._op(nombre=nombre, operador=op, entradas=[x], salida=y,
                        kernel=f"{k}x{k}", stride=s, cin=cin, cout=cout,
                        pesos=pesos, bias=cout if bias else 0,
                        bn=2 * cout if bn else 0, mac=mac, act=act, parte=parte)

    def simple(self, nombre, operador, entradas, forma, kernel="", stride="",
               parte="backbone", pesos=0, bias=0, mac=0):
        y = self._nuevo(*forma)
        cin = self.tensores[entradas[0]][2]
        return self._op(nombre=nombre, operador=operador, entradas=entradas,
                        salida=y, kernel=kernel, stride=stride, cin=cin,
                        cout=forma[2], pesos=pesos, bias=bias, bn=0, mac=mac,
                        act="", parte=parte)

    def add(self, nombre, a, b, parte="backbone"):
        return self.simple(nombre, "ADD", [a, b], self.tensores[a], parte=parte)

    def maxpool(self, nombre, x, k=3, s=2, parte="backbone"):
        h, w, c = self.tensores[x]
        p = (k - 1) // 2
        return self.simple(nombre, "MAX_POOL_2D", [x],
                           ((h + 2 * p - k) // s + 1, (w + 2 * p - k) // s + 1, c),
                           kernel=f"{k}x{k}", stride=s, parte=parte)

    def concat(self, nombre, xs, parte="neck"):
        h, w, _ = self.tensores[xs[0]]
        return self.simple(nombre, "CONCATENATION", xs,
                           (h, w, sum(self.tensores[x][2] for x in xs)), parte=parte)

    def upsample(self, nombre, x, parte="neck"):
        h, w, c = self.tensores[x]
        return self.simple(nombre, "RESIZE_NEAREST_NEIGHBOR", [x], (2 * h, 2 * w, c),
                           parte=parte)

    # ----- resúmenes -----
    def parametros(self, partes=None, bn=True, excluir=()):
        tot = 0
        for o in self.ops:
            if partes and o["parte"] not in partes:
                continue
            if any(e in o["nombre"] for e in excluir):
                continue
            tot += o["pesos"] + o["bias"] + (o["bn"] if bn else 0)
        return tot

    def mac(self, partes=None):
        return sum(o["mac"] for o in self.ops if not partes or o["parte"] in partes)

    def pico_activaciones(self):
        """Pico INT8 (1 B/elemento) con orden secuencial de construcción.

        Un tensor vive desde su productor hasta su último consumidor; durante
        cada op coexisten sus entradas, su salida y los tensores aún vivos
        (atajos residuales y salidas multiescala). Sin operaciones in situ.
        """
        ultimo = {}
        for i, o in enumerate(self.ops):
            for e in o["entradas"]:
                ultimo[e] = i
        tam = {t: h * w * c for t, (h, w, c) in self.tensores.items()}
        vivos = {self.entrada}
        pico, donde = 0, ""
        for i, o in enumerate(self.ops):
            vivos.add(o["salida"])
            uso = sum(tam[t] for t in vivos)
            if uso > pico:
                pico, donde = uso, o["nombre"]
            for e in o["entradas"]:
                if ultimo.get(e) == i:
                    vivos.discard(e)
            if o["salida"] not in ultimo:  # salidas finales: siguen vivas
                pass
        return pico, donde


def grupo(g, nombre, x, cout, spec, parte="backbone", relu=True):
    """Convolución de ResNet-18 sustituida según la tabla del artículo."""
    if spec[0] == "c":
        return g.conv(nombre + ".conv3x3", x, cout, 3, spec[1], act="RELU" if relu else "",
                      parte=parte)
    _, r, s = spec
    # Tucker-2: sin BN ni activación entre factores (supuesto, ver documento §2)
    a = g.conv(nombre + ".u1x1", x, r, 1, 1, bn=False, act="", parte=parte)
    b = g.conv(nombre + ".core3x3", a, r, 3, s, bn=False, act="", parte=parte)
    return g.conv(nombre + ".v1x1", b, cout, 1, 1, act="RELU" if relu else "", parte=parte)


def stresnet(variante, h, w, clasificador=True, proyeccion=True, atajo="1x1"):
    """Construye STResNet-<variante>. Devuelve (grafo, [dark3, dark4, dark5])."""
    g = Grafo(h, w, 3)
    r0, r1, _ = STEM[variante]
    x = g.conv("stem.u1x1", g.entrada, r0, 1, 1, bn=False, act="")
    x = g.conv("stem.core7x7", x, r1, 7, 2, bn=False, act="")  # stride 2 inferido (§2)
    if proyeccion:
        x = g.conv("stem.v1x1", x, 32, 1, 1)                     # 8->32 (§5.3, Tabla 4)
        x = g.maxpool("stem.maxpool", x)
        x = g.conv("stem.proj1x1", x, 64, 1, 1)                  # 32->64 tras el maxpool
    else:
        x = g.conv("stem.v1x1", x, 64, 1, 1)                     # Conv3 original 64
        x = g.maxpool("stem.maxpool", x)
    cin = 64
    salidas = []
    for li, cout in enumerate(CANALES):
        for bi, (ga, gb) in enumerate(BLOQUES[variante][li]):
            n = f"layer{li + 1}.{bi}"
            s = ga[-1]
            y = grupo(g, n + ".a", x, cout, ga)
            y = grupo(g, n + ".b", y, cout, gb, relu=False)
            if s != 1 or cin != cout:
                if atajo == "1x1":
                    sc = g.conv(n + ".downsample1x1", x, cout, 1, s, act="")
                else:
                    raise ValueError(atajo)
            else:
                sc = x
            x = g.add(n + ".add", y, sc)
            cin = cout
        salidas.append(x)
    if clasificador:
        hh, ww, c = g.tensores[x]
        x = g.simple("head.mean", "MEAN", [x], (1, 1, c))
        g.simple("head.fc", "FULLY_CONNECTED", [x], (1, 1, 1000),
                 pesos=c * 1000, bias=1000, mac=c * 1000)
    return g, salidas[1:]


def yolox_neck_head(g, feats, ancho=0.25, prof=0.33, depthwise=True, clases=80,
                    proyectar=True):
    """Proyección (Tabla 3) + YOLOPAFPN + YOLOXHead, según el código de YOLOX."""
    inc = [int(c * ancho) for c in (256, 512, 1024)]
    n = round(3 * prof)

    def base(nombre, x, cout, k, s=1):
        return g.conv(nombre, x, cout, k, s, parte="neck" if "pafpn" in nombre or
                      "proj" in nombre else "head")

    def conv(nombre, x, cout, k, s=1):
        if depthwise:
            cin = g.tensores[x][2]
            y = g.conv(nombre + ".dw", x, cin, k, s, grupos=cin,
                       parte="neck" if "pafpn" in nombre else "head")
            return base(nombre + ".pw", y, cout, 1)
        return base(nombre, x, cout, k, s)

    def csp(nombre, x, cout):
        hid = int(cout * 0.5)
        x1 = base(nombre + ".conv1", x, hid, 1)
        x2 = base(nombre + ".conv2", x, hid, 1)
        for i in range(n):  # Bottleneck(hid, hid, shortcut=False, expansion=1.0)
            x1 = base(f"{nombre}.m{i}.conv1", x1, hid, 1)
            x1 = conv(f"{nombre}.m{i}.conv2", x1, hid, 3)
        cat = g.concat(nombre + ".cat", [x1, x2])
        return base(nombre + ".conv3", cat, cout, 1)

    x2, x1, x0 = feats
    if proyectar:
        x2 = base("proj.dark3", x2, inc[0], 1)
        x1 = base("proj.dark4", x1, inc[1], 1)
        x0 = base("proj.dark5", x0, inc[2], 1)
    f0 = base("pafpn.lateral_conv0", x0, inc[1], 1)
    u = g.upsample("pafpn.up0", f0)
    u = g.concat("pafpn.cat0", [u, x1])
    u = csp("pafpn.C3_p4", u, inc[1])
    f1 = base("pafpn.reduce_conv1", u, inc[0], 1)
    u = g.upsample("pafpn.up1", f1)
    u = g.concat("pafpn.cat1", [u, x2])
    p3 = csp("pafpn.C3_p3", u, inc[0])
    d = conv("pafpn.bu_conv2", p3, inc[0], 3, 2)
    d = g.concat("pafpn.cat2", [d, f1])
    p4 = csp("pafpn.C3_n3", d, inc[1])
    d = conv("pafpn.bu_conv1", p4, inc[1], 3, 2)
    d = g.concat("pafpn.cat3", [d, f0])
    p5 = csp("pafpn.C3_n4", d, inc[2])

    hc = int(256 * ancho)
    salidas = []
    for k, p in enumerate((p3, p4, p5)):
        s = base(f"head{k}.stem", p, hc, 1)
        c = conv(f"head{k}.cls0", s, hc, 3)
        c = conv(f"head{k}.cls1", c, hc, 3)
        r = conv(f"head{k}.reg0", s, hc, 3)
        r = conv(f"head{k}.reg1", r, hc, 3)
        cp = g.conv(f"head{k}.cls_pred", c, clases, 1, bias=True, bn=False, act="",
                    parte="head")
        rp = g.conv(f"head{k}.reg_pred", r, 4, 1, bias=True, bn=False, act="",
                    parte="head")
        op = g.conv(f"head{k}.obj_pred", r, 1, 1, bias=True, bn=False, act="",
                    parte="head")
        cs = g.simple(f"head{k}.cls_sigmoid", "LOGISTIC", [cp], g.tensores[cp], parte="head")
        os_ = g.simple(f"head{k}.obj_sigmoid", "LOGISTIC", [op], g.tensores[op], parte="head")
        salidas.append(g.concat(f"head{k}.cat", [rp, os_, cs], parte="head"))
    # Aplanado y concatenación de los tres niveles; decodificación (grid, exp·stride)
    tot = sum(g.tensores[t][0] * g.tensores[t][1] for t in salidas)
    g.simple("head.concat_levels", "CONCATENATION", salidas, (1, tot, 5 + clases),
             parte="head")
    return g


def cspdarknet(g, ancho, prof, depthwise):
    """Backbone de YOLOX (solo para calibrar el contador con YOLOX-Nano/Tiny)."""
    bc = int(ancho * 64)
    bd = max(round(prof * 3), 1)

    def conv(nombre, x, cout, k, s=1):
        if depthwise:
            cin = g.tensores[x][2]
            y = g.conv(nombre + ".dw", x, cin, k, s, grupos=cin)
            return g.conv(nombre + ".pw", y, cout, 1)
        return g.conv(nombre, x, cout, k, s)

    def csp(nombre, x, cout, n, atajo=True):
        hid = int(cout * 0.5)
        x1 = g.conv(nombre + ".conv1", x, hid, 1)
        x2 = g.conv(nombre + ".conv2", x, hid, 1)
        for i in range(n):
            y = g.conv(f"{nombre}.m{i}.conv1", x1, hid, 1)
            y = conv(f"{nombre}.m{i}.conv2", y, hid, 3)
            x1 = g.add(f"{nombre}.m{i}.add", y, x1) if atajo else y
        return g.conv(nombre + ".conv3", g.concat(nombre + ".cat", [x1, x2], parte="backbone"),
                      cout, 1)

    h, w, _ = g.tensores[g.entrada]
    x = g.simple("focus.s2d", "SPACE_TO_DEPTH", [g.entrada], (h // 2, w // 2, 12))
    x = g.conv("focus.conv", x, bc, 3)
    x = conv("dark2.conv", x, bc * 2, 3, 2)
    x = csp("dark2.csp", x, bc * 2, bd)
    x = conv("dark3.conv", x, bc * 4, 3, 2)
    d3 = csp("dark3.csp", x, bc * 4, bd * 3)
    x = conv("dark4.conv", d3, bc * 8, 3, 2)
    d4 = csp("dark4.csp", x, bc * 8, bd * 3)
    x = conv("dark5.conv", d4, bc * 16, 3, 2)
    x = g.conv("dark5.spp.conv1", x, bc * 8, 1)
    hh, ww, _ = g.tensores[x]
    pools = [g.simple(f"dark5.spp.pool{k}", "MAX_POOL_2D", [x], (hh, ww, bc * 8),
                      kernel=f"{k}x{k}", stride=1) for k in (5, 9, 13)]
    x = g.conv("dark5.spp.conv2", g.concat("dark5.spp.cat", [x] + pools, parte="backbone"),
               bc * 16, 1)
    d5 = csp("dark5.csp", x, bc * 16, bd, atajo=False)
    return [d3, d4, d5]


# ---------------------------------------------------------------------------
# 3. Ruta ESP-NN prevista (condiciones estructurales de despacho-esp-nn.md)
# ---------------------------------------------------------------------------

def ruta_esp_nn(o, g):
    """Predicción de ruta, solo con condiciones que no dependen de los pesos.

    Reglas de docs/model-analysis/despacho-esp-nn.md (ESP-NN 9f16d67f,
    esp_nn_conv_esp32s3.c y esp_nn_conv_dispatch_esp32s3.h) y del glue de
    esp-tflite-micro 131773e6. Supone caché de datos de 64 KB (S5), tensores
    alineados (S2) y un núcleo (S6). accx frente a mult8 depende además del
    out_shift por canal (escalas cuantizadas): sin pesos solo se marca «candidato».
    """
    op, k, s, cin, cout = o["operador"], o["kernel"], o["stride"], o["cin"], o["cout"]
    ho, wo, _ = g.tensores[o["salida"]]
    cache = 64 * 1024
    if op == "CONV_2D":
        if k == "1x1" and s == 1:
            if cin % 8 == 0:
                panel = "1x1_oc_panel" if cin * cout > 24 * 1024 else "1x1_batched"
                if cin < 16 or cin % 16 != 0:
                    return f"{panel} -> mult8 (accx rechaza: in_ch<16 o in_ch%16!=0)"
                return f"{panel} -> accx candidato (o mult8 según out_shift)"
            if cin < 8:
                return "1x1_fallback -> esp_nn_conv_s8_1x1 (C escalar: in_ch<8)"
            return "1x1_fallback -> esp_nn_conv_s8_1x1 (SIMD + C)"
        if k == "3x3" and cin >= 8 and cin % 8 == 0 and cout >= 8:
            mapa = ((wo - 1) * s + 3) * ((ho - 1) * s + 3) * cin
            if cin % 32 == 0 and mapa + 9 * cin <= cache and 9 * cin * cout > cache:
                sub = "small_map_accx"
            elif ho * wo >= 16:
                sub = "staged -> oc_panel_ex"
            else:
                sub = "por píxel (dot asm + recuantización C)"
            return f"3x3_opt -> {sub} (ruta sin uso en los 18 modelos del despacho)"
        fila = int(k.split("x")[1]) * cin
        if fila < 16:
            return "im2col_s3 -> batched_tail"
        return "esp_nn_conv_s8_filter_aligned_input_padded (asm general)"
    if op == "DEPTHWISE_CONV_2D":
        if cin % 8 == 0 and cin >= 16:
            return "dw_kxk -> esp_nn_dw_s8_kxk_esp32s3 (9 taps <= 31)"
        return "dw ruta s16 con relleno de canales"
    if op == "MAX_POOL_2D":
        return ("esp_nn_max_pool_s8 (S3; pooling.cc:123 exige ch%4==0)"
                if cin % 4 == 0 else "esp_nn_max_pool_s8_ansi")
    if op == "ADD":
        return "esp_nn_add_elementwise_s8 (sin broadcast)"
    if op == "MEAN":
        return "reduce.cc de esp-tflite-micro (ruta int8 propia)"
    if op == "FULLY_CONNECTED":
        return "esp_nn_fully_connected_per_ch_s8_batch (fully_connected.cc:208)"
    if op == "LOGISTIC":
        return "LUT de 256 entradas (logistic.cc de esp-tflite-micro)"
    return "kernel de referencia de TFLM (sin versión ESP-NN)"


# ---------------------------------------------------------------------------
# 4. Ejecución
# ---------------------------------------------------------------------------

def veredicto(recalc, dec):
    """Compara con la cifra declarada redondeada a 2 decimales (M)."""
    if abs(recalc / 1e6 - dec) <= 0.005 + 1e-9:
        return "coincide"
    return f"no coincide ({(recalc / 1e6 - dec) / dec * 100:+.1f} %)"


def escribir(ruta, filas, campos):
    with open(ruta, "w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=campos)
        wr.writeheader()
        wr.writerows(filas)


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))

    # 4.1 Configuración extraída
    filas = []
    for v in VARIANTES:
        g, _ = stresnet(v, 224, 224)
        for o in g.ops:
            if o["operador"] in ("CONV_2D", "FULLY_CONNECTED", "MAX_POOL_2D"):
                filas.append(dict(variante=v, capa=o["nombre"], operador=o["operador"],
                                  kernel=o["kernel"], stride=o["stride"], cin=o["cin"],
                                  cout=o["cout"],
                                  salida="x".join(map(str, g.tensores[o["salida"]])),
                                  pesos=o["pesos"], mac_224=o["mac"],
                                  fuente=("supuesto ResNet-18 (Tabla 1); no listado"
                                          if "downsample" in o["nombre"] or "maxpool" in o["nombre"]
                                          or o["nombre"].startswith("head.")
                                          else TABLA[v] + "; stride 2 inferido de la Tabla 3"
                                          if o["nombre"] == "stem.core7x7" and STEM[v][2] is None
                                          else TABLA[v])))
    escribir(os.path.join(out, "configuracion-stresnet.csv"), filas,
             ["variante", "capa", "operador", "kernel", "stride", "cin", "cout", "salida",
              "pesos", "mac_224", "fuente"])

    # 4.2 Parámetros
    par = []
    # Calibración del contador: ResNet-18 de torchvision = 11 689 512
    gr = Grafo(224, 224, 3)
    x = gr.conv("conv1", gr.entrada, 64, 7, 2)
    x = gr.maxpool("mp", x)
    cin = 64
    for li, c in enumerate(CANALES):
        for bi in range(2):
            s = 2 if (bi == 0 and li > 0) else 1
            y = gr.conv(f"l{li}.{bi}.a", x, c, 3, s)
            y = gr.conv(f"l{li}.{bi}.b", y, c, 3, 1)
            sc = gr.conv(f"l{li}.{bi}.ds", x, c, 1, s) if (s != 1 or cin != c) else x
            x = gr.add("add", y, sc)
            cin = c
    x = gr.simple("mean", "MEAN", [x], (1, 1, 512))
    gr.simple("fc", "FULLY_CONNECTED", [x], (1, 1, 1000), pesos=512000, bias=1000, mac=512000)
    par.append(dict(modelo="ResNet-18 (calibración)", declarado_M=11.68,
                    fuente_declarado="Tabla 5; torchvision 11 689 512",
                    recalc_con_bn=gr.parametros(), recalc_sin_bn=gr.parametros(bn=False),
                    recalc_sin_atajos_1x1=gr.parametros(excluir=("ds",)),
                    flash_zoo_bytes="", veredicto="", supuesto="BN tras cada conv; atajo 1x1"))

    for v in VARIANTES + ["Milli"]:
        if v == "Milli":
            par.append(dict(modelo="STResNet-Milli", declarado_M=3.00,
                            fuente_declarado="Tabla 5", recalc_con_bn="", recalc_sin_bn="",
                            recalc_sin_atajos_1x1="",
                            flash_zoo_bytes=round(FLASH_ZOO_KIB[v] * 1024),
                            veredicto="no determinable: arquitectura no publicada",
                            supuesto=""))
            continue
        g, _ = stresnet(v, 224, 224)
        rb = g.parametros()
        rs = g.parametros(excluir=("downsample",))
        dec = DECL_STRESNET[v][0]
        par.append(dict(modelo=f"STResNet-{v}", declarado_M=dec, fuente_declarado="Tabla 5",
                        recalc_con_bn=rb, recalc_sin_bn=g.parametros(bn=False),
                        recalc_sin_atajos_1x1=rs,
                        flash_zoo_bytes=round(FLASH_ZOO_KIB[v] * 1024),
                        veredicto=f"con atajo 1x1: {veredicto(rb, dec)}; "
                                  f"atajo sin parámetros: {veredicto(rs, dec)}",
                        supuesto="Tucker-2 sin BN interna; BN tras cada grupo; atajo 1x1+BN; "
                                 "proj 1x1+BN; FC 512->1000"))

    # Calibración del contador YOLOX con las cifras del README de YOLOX
    for nombre, ancho, dw, res, dec in (("YOLOX-Nano", 0.25, True, 416, 0.91),
                                        ("YOLOX-Tiny", 0.375, False, 416, 5.06)):
        g = Grafo(res, res, 3)
        feats = cspdarknet(g, ancho, 0.33, dw)
        yolox_neck_head(g, feats, ancho, 0.33, dw, proyectar=False)
        p = g.parametros()
        par.append(dict(modelo=f"{nombre} (calibración)", declarado_M=dec,
                        fuente_declarado="README de YOLOX (6ddff482)",
                        recalc_con_bn=p, recalc_sin_bn=g.parametros(bn=False),
                        recalc_sin_atajos_1x1="", flash_zoo_bytes="",
                        veredicto=veredicto(p, dec), supuesto="código YOLOX"))

    for v in ["Pico", "Nano", "Micro", "Tiny", "Milli"]:
        dec = DECL_STYOLO.get(v, "")
        if v == "Milli":
            par.append(dict(modelo="STYOLO-Milli", declarado_M=dec, fuente_declarado="Tabla 7",
                            recalc_con_bn="", recalc_sin_bn="", recalc_sin_atajos_1x1="",
                            flash_zoo_bytes="", veredicto="no determinable: backbone no publicado",
                            supuesto=""))
            continue
        for dw in (True, False):
            g, feats = stresnet(v, 640, 640, clasificador=False)
            yolox_neck_head(g, feats, 0.25, 0.33, dw)
            p = g.parametros()
            if dec == "":
                ver = "sin cifra declarada (STYOLO-Tiny no aparece en la Tabla 7)"
            else:
                ver = "coincide" if abs(p / 1e6 - dec) <= 0.005 else \
                    f"no coincide ({(p / 1e6 - dec) / dec * 100:+.1f} %)"
            par.append(dict(modelo=f"STYOLO-{v} [{'neck/cabeza depthwise' if dw else 'neck/cabeza estándar'}]",
                            declarado_M=dec, fuente_declarado="Tabla 7" if dec != "" else "",
                            recalc_con_bn=p, recalc_sin_bn=g.parametros(bn=False),
                            recalc_sin_atajos_1x1=g.parametros(excluir=("downsample",)),
                            flash_zoo_bytes="", veredicto=ver,
                            supuesto="STResNet sin FC + proj (Tabla 3) + YOLOPAFPN/YOLOXHead "
                                     "ancho 0,25, prof 0,33, 80 clases"))
    escribir(os.path.join(out, "recalculo-parametros.csv"), par,
             ["modelo", "declarado_M", "fuente_declarado", "recalc_con_bn", "recalc_sin_bn",
              "recalc_sin_atajos_1x1", "flash_zoo_bytes", "veredicto", "supuesto"])

    # 4.3 MAC y memoria
    macs, mem = [], []
    for v in VARIANTES:
        for res in (224,):
            for proy in (True, False):
                g, _ = stresnet(v, res, res, proyeccion=proy)
                pico, donde = g.pico_activaciones()
                etiqueta = "con proyección (§5.3)" if proy else "sin proyección (Conv3 64)"
                if proy:
                    macs.append(dict(modelo=f"STResNet-{v}", resolucion=res, mac_total=g.mac(),
                                     mac_sin_atajos=g.mac() - sum(o["mac"] for o in g.ops
                                                                  if "downsample" in o["nombre"]),
                                     mac_backbone=g.mac(), mac_neck="", mac_cabeza="",
                                     declarado="no declarado"))
                mem.append(dict(modelo=f"STResNet-{v}", resolucion=res, variante_stem=etiqueta,
                                pico_bytes=pico, op_pico=donde,
                                declarado=f"{DECL_STRESNET[v][3]} MB (Tabla 5, STM32N6)"))
        for res in (320, 416, 640):
            for dw in (True, False):
                g, feats = stresnet(v, res, res, clasificador=False)
                yolox_neck_head(g, feats, 0.25, 0.33, dw)
                etq = "dw" if dw else "estándar"
                macs.append(dict(modelo=f"STYOLO-{v} [{etq}]", resolucion=res,
                                 mac_total=g.mac(),
                                 mac_sin_atajos=g.mac() - sum(o["mac"] for o in g.ops
                                                              if "downsample" in o["nombre"]), mac_backbone=g.mac(("backbone",)),
                                 mac_neck=g.mac(("neck",)), mac_cabeza=g.mac(("head",)),
                                 declarado="no declarado"))
                if res == 320:
                    for proy in (True, False):
                        g2, f2 = stresnet(v, res, res, clasificador=False, proyeccion=proy)
                        yolox_neck_head(g2, f2, 0.25, 0.33, dw)
                        pico, donde = g2.pico_activaciones()
                        mem.append(dict(modelo=f"STYOLO-{v} [{etq}]", resolucion=res,
                                        variante_stem="con proyección (§5.3)" if proy
                                        else "sin proyección (Conv3 64)",
                                        pico_bytes=pico, op_pico=donde,
                                        declarado={"Micro": "2.46 MB con proj / 4.26 MB sin "
                                                            "(Tabla 8)",
                                                   "Nano": "2.46 MB (Tabla 7)",
                                                   "Pico": "0.75 MB (Tabla 7)"}.get(v, "—")))
    for nombre, ancho, dw, dec in (("YOLOX-Nano", 0.25, True, "1.08 GFLOPs = 2·MAC (README y "
                                   "model_utils.py de YOLOX)"),
                                   ("YOLOX-Tiny", 0.375, False, "6.45 GFLOPs = 2·MAC (README y "
                                    "model_utils.py de YOLOX)")):
        g = Grafo(416, 416, 3)
        yolox_neck_head(g, cspdarknet(g, ancho, 0.33, dw), ancho, 0.33, dw, proyectar=False)
        macs.append(dict(modelo=f"{nombre} (calibración)", resolucion=416, mac_total=g.mac(),
                         mac_sin_atajos="", mac_backbone=g.mac(("backbone",)),
                         mac_neck=g.mac(("neck",)), mac_cabeza=g.mac(("head",)), declarado=dec))
    escribir(os.path.join(out, "recalculo-mac.csv"), macs,
             ["modelo", "resolucion", "mac_total", "mac_sin_atajos", "mac_backbone", "mac_neck", "mac_cabeza",
              "declarado"])
    escribir(os.path.join(out, "memoria-activaciones.csv"), mem,
             ["modelo", "resolucion", "variante_stem", "pico_bytes", "op_pico", "declarado"])

    # 4.4 Operadores y rutas ESP-NN (STResNet a 224 y STYOLO dw/estándar a 320)
    censo = set()
    ruta_censo = os.path.join(os.path.dirname(out), "..", "reconstruccion-arquitecturas",
                              "censo-operadores.csv")
    ruta_censo = os.path.normpath(ruta_censo)
    if os.path.exists(ruta_censo):
        with open(ruta_censo, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                censo.add((r["operador"], r["kernel"], r["stride"]))
    agg = {}
    modelos = [(f"STResNet-{v}", stresnet(v, 224, 224)[0]) for v in VARIANTES]
    for v in VARIANTES:
        for dw in (True, False):
            g, feats = stresnet(v, 320, 320, clasificador=False)
            yolox_neck_head(g, feats, 0.25, 0.33, dw)
            modelos.append((f"STYOLO-{v}[{'dw' if dw else 'std'}]", g))
    for m, g in modelos:
        tot = g.mac() or 1
        for o in g.ops:
            k = o["kernel"] if o["operador"] in ("CONV_2D", "DEPTHWISE_CONV_2D",
                                                 "MAX_POOL_2D") else ""
            s = str(o["stride"]) if k else ""
            ruta = ruta_esp_nn(o, g)
            clave = (o["operador"], k, s, ruta)
            a = agg.setdefault(clave, dict(apariciones=0, modelos=set(), mac=0))
            a["apariciones"] += 1
            a["modelos"].add(m)
            a["mac"] += o["mac"]
    por_modelo = []
    for m, g in modelos:
        tot = g.mac() or 1
        fam = {}
        for o in g.ops:
            if o["mac"]:
                r = ruta_esp_nn(o, g).split(" (")[0]
                fam[r] = fam.get(r, 0) + o["mac"]
        for r, mac in sorted(fam.items(), key=lambda t: -t[1]):
            por_modelo.append(dict(modelo=m, ruta_esp_nn_prevista=r, mac=mac,
                                   fraccion_mac=round(mac / tot, 4)))
    escribir(os.path.join(out, "rutas-por-modelo.csv"), por_modelo,
             ["modelo", "ruta_esp_nn_prevista", "mac", "fraccion_mac"])
    filas = []
    for (op, k, s, ruta), a in sorted(agg.items(), key=lambda t: -t[1]["mac"]):
        en_censo = (op, k, s) in censo
        filas.append(dict(operador=op, kernel=k, stride=s,
                          en_censo="sí" if en_censo else "no",
                          apariciones=a["apariciones"], mac=a["mac"],
                          modelos=" ".join(sorted(a["modelos"])), ruta_esp_nn_prevista=ruta))
    escribir(os.path.join(out, "operadores.csv"), filas,
             ["operador", "kernel", "stride", "en_censo", "apariciones", "mac", "modelos",
              "ruta_esp_nn_prevista"])

    for r in par:
        print(f"{r['modelo']:48s} decl={r['declarado_M']!s:6s} con_bn={r['recalc_con_bn']!s:>9s} "
              f"sin_bn={r['recalc_sin_bn']!s:>9s} sin_ds={r['recalc_sin_atajos_1x1']!s:>9s} "
              f"{r['veredicto']}")
    for r in macs:
        print(f"MAC {r['modelo']:28s} {r['resolucion']:4d} {r['mac_total'] / 1e6:9.2f} M")
    for r in mem:
        print(f"MEM {r['modelo']:28s} {r['resolucion']:4d} {r['variante_stem']:28s} "
              f"{r['pico_bytes'] / 1024:9.1f} KiB  {r['op_pico']}")


if __name__ == "__main__":
    main()
