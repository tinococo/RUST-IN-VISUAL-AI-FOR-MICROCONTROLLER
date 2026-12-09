"""Modelo ciego de ciclos por operador de los operadores no convolucionales en ESP32-S3.

Fase I de NEUROYAMS: ingeniería inversa, sin optimizar nada. Extiende el método de
modelo_ciclos_dw.py (PR #82) a FULLY_CONNECTED, ADD, PAD, MAX_POOL_2D y SOFTMAX.
El modelo se deriva solo del código fuente de ESP-NN (9f16d67), del glue de
esp-tflite-micro (131773e6), del desensamblado de las bibliotecas que se midieron
(b-int y b-psram, idénticas en código) y de la ROM del ESP32-S3 (memcpy/memset).
No usa ciclos medidos.

Rutas modeladas:
  fc_fused_al     esp_nn_fc_fused_s8_esp32s3, filas alineadas a 16 B (row_len % 16 == 0)
  fc_fused_un     esp_nn_fc_fused_s8_esp32s3, filas no alineadas (USAR+QUP y copia de la cola)
  add_s8_vec      esp_nn_add_elementwise_s8_esp32s3 (asm), bucle de 8 elementos
  pad_fast        PadSpatialFast del glue esp_nn/pad.cc: memset/memcpy de la ROM por fila
  mp_s3_k2c16     esp_nn_max_pool_s8_esp32s3_run, 2x2, C % 16 == 0, cargas de 128 bits
  mp_s3_k2c4      esp_nn_max_pool_s8_esp32s3_run, 2x2, C % 8 == 4 y C < 16, trozos de 4 lanes
  mp_s3_gen       esp_nn_max_pool_s8_esp32s3_run, ventana genérica, C % 8 == 0 y C % 16 != 0
  mp_ansi         esp_nn_max_pool_s8_ansi (C % 4 != 0)
  softmax_s3_lut  esp_nn_softmax_s8_esp32s3: tabla exp de 256 entradas por llamada + filas

Cada componente es la suma de bloques del desensamblado (instrucciones contadas y riesgos
de cauce por adyacencia) multiplicados por las veces que se ejecutan según la forma del
operador. Las penalizaciones son las del PR #82 (results/fases/fase1/fase1-rutas-dw/constantes-modelo.json);
las constantes nuevas están en results/fases/fase1/fase1-rutas-dw/constantes-modelo-otros-ops.json.

Uso (en D:/investigacion/NEUROYAMS-LAB/.tflite-venv):
  python -I scripts/vision/modelo_ciclos_otros_ops.py modelo \
      --operadores D:/investigacion/NEUROYAMS-LAB/tmp-rutas/rutas-dw/operadores-sin-ciclos.csv
  python -I scripts/vision/modelo_ciclos_otros_ops.py contar <objdump -dr.txt> <función> 7d-a5 ...
  python -I scripts/vision/modelo_ciclos_otros_ops.py verificar --dis <directorio con b-int_*.obj.txt>
"""

import argparse
import csv
import json
import math
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from modelo_ciclos_dw import Coste, Modelo  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
SALIDA = RAIZ / "results/fases/fase1/fase1-rutas-dw"
LAB = Path("D:/investigacion/NEUROYAMS-LAB")
ZOO = LAB / "upstream/Wake_Vision/model_zoo"
TFLITE = {
    "colabnas-k2-c3": ZOO / "wv_quality_k_2_c_3.tflite",
    "colabnas-k4-c5": ZOO / "wv_quality_k_4_c_5.tflite",
    "colabnas-k8-c5": ZOO / "wv_quality_k_8_c_5.tflite",
    "wv-anas-benalla": ZOO / "wv_quality_anas_benalla.tflite",
    "wv-apighetti": ZOO / "wv_quality_apighetti.tflite",
    "wv-mohammad-hallaq": ZOO / "wv_quality_mohammad_hallaq.tflite",
    "wv-samy": ZOO / "wv_quality_samy.tflite",
    "wv-cezar": ZOO / "wv_quality_cezar.tflite",
    "mobilenetv2-wv": ZOO / "wv_quality_mobilenetv2.tflite",
    "mbv2-w035-r144": LAB / "upstream/mcunet-release/mbv2-w0.35-r144_imagenet.tflite",
}
COMPONENTES = ["nucleo", "recuantizacion", "tabla_exp", "copia", "relleno", "memoria", "otros"]
DCACHE_BYTES = 65536   # CONFIG_ESP32S3_DATA_CACHE_SIZE=0x10000 (sdkconfig de b-int y b-psram)


# ------------------------------------------------------------ contador ----
CARGAS_ESC = ("l8ui", "l16ui", "l16si", "l32i", "l32r")
MULS = ("mull", "mulsh", "muluh", "mul16u", "mul16s")
SIN_DESTINO = ("s8i", "s16i", "s32i", "b", "j", "loop", "call", "ret", "entry", "ssl", "ssr", "ssa",
               "wur", "wsr", "nop", "ee.")


def leer_funcion(ruta, funcion):
    """Instrucciones (dirección, mnemónico, operandos) de una función de un objdump -dr,
    incluidas las etiquetas locales del asm (cabeceras <.xxx> que no son .literal)."""
    dentro, ins = False, []
    for linea in open(ruta, encoding="utf-8", errors="replace"):
        s = linea.rstrip()
        if s.endswith(">:"):
            nombre = s[s.index("<") + 1:-2]
            if nombre == funcion:
                dentro = True
            elif not nombre.startswith(".") or nombre.startswith(".literal"):
                dentro = False
            continue
        m = re.match(r"\s*([0-9a-f]+):\s+(?:[0-9a-f]+\s+)?([a-z][\w.]*)\s*(.*)", linea)
        if dentro and m and m.group(2) != "byte":
            ops = [o.strip() for o in m.group(3).split("<")[0].split(",") if o.strip()]
            ins.append((int(m.group(1), 16), m.group(2), ops))
    return ins


def _es_q(o):
    return re.fullmatch(r"q[0-7]", o) is not None


def _fuentes(op, ops):
    """Registros que lee una instrucción (aproximación por posición de operandos)."""
    if op.startswith(("s8i", "s16i", "s32i", "ee.vst", "ee.movi.32.a")) or \
            (op.startswith("ee.vmulas") and ".ld." not in op) or op.startswith(("b", "loop")):
        return set(ops)
    return set(ops[1:])


def contar(ins, rangos):
    """N y riesgos por adyacencia dentro de los rangos [ini, fin] (fin inclusive):
    carga escalar -> uso (distancia 1), carga PIE (ee.vld*, ee.ld*, ee.vldbc*, *.ld.*) -> uso
    (distancia 1) y mul -> uso (distancias 1 y 2). Estático: no sigue saltos; los saltos tomados
    se declaran a mano en las constantes."""
    sel = [x for x in ins if any(a <= x[0] <= b for a, b in rangos)]
    cu = pcu = m1 = m2 = 0
    for i, (_, op, ops) in enumerate(sel):
        sig = sel[i + 1] if i + 1 < len(sel) else None
        sig2 = sel[i + 2] if i + 2 < len(sel) else None
        es_pie_carga = op.startswith(("ee.vld", "ee.ld")) or ".ld." in op
        if es_pie_carga and ops and _es_q(ops[0]) and sig and ops[0] in _fuentes(sig[1], sig[2]):
            pcu += 1
        if op.startswith(CARGAS_ESC) and ops and sig and ops[0] in _fuentes(sig[1], sig[2]):
            cu += 1
        if op.startswith(MULS) and ops:
            d = ops[0]
            if sig and d in _fuentes(sig[1], sig[2]):
                m1 += 1
            elif sig2 and d in _fuentes(sig2[1], sig2[2]):
                m2 += 1
    return dict(N=len(sel), carga_uso=cu, pie_carga_uso=pcu, mul_uso1=m1, mul_uso2=m2)


def rangos_de(texto):
    res = []
    for r in texto:
        a, b = (int(x, 16) for x in r.split("-"))
        res.append((a, b))
    return res


# ------------------------------------------------------------- modelo -----
class ModeloOps(Modelo):
    def __init__(self, base, nuevas):
        super().__init__(base)
        self.n = nuevas
        self.bo = nuevas["bloques"]
        self.sn = nuevas["supuestos"]

    def blq(self, nombre, veces=1):
        """Ciclos de un bloque contado; N_extra y pie_manual son añadidos a mano y documentados."""
        b = dict(self.bo[nombre])
        b["N"] = b.get("N", 0) + b.get("N_extra", 0)
        b["pie_carga_uso"] = b.get("pie_carga_uso", 0) + b.get("pie_manual", 0)
        return self.bloque(b) * veces

    def est(self, nombre, veces=1):
        """Bloque estimado por inspección: intervalo de instrucciones [lo, hi] a CPI 1."""
        lo, hi = self.bo[nombre]["N"]
        return Coste(lo, hi) * veces

    def llamada(self, veces=1):
        s = self.s["llamada_extra"]
        return Coste(s["min"], s["max"]) * veces

    def rom(self, funcion, nbytes, alineado=True):
        """memcpy/memset de la ROM: instrucciones por byte del bucle de 16 B más una base por
        llamada (trampolín jx, entry, comprobaciones de alineación, cola y retw)."""
        r = self.sn["rom_libc"]
        if funcion == "memcpy":
            k = r["memcpy_instr_por_16B_alineado" if alineado else "memcpy_instr_por_16B_no_alineado"] / 16
        else:
            k = r["memset_instr_por_16B"] / 16
        base = r["base_por_llamada"]
        return Coste(base["min"] + k * nbytes, base["max"] + k * nbytes) + self.llamada()

    def flash(self, nbytes):
        """Pesos y bias en flash. Si el tensor no cabe en la DCache, todas las líneas fallan en
        cada invocación (flujo); si cabe, el mínimo es 0 (invocación caliente), como en el #82."""
        lineas = math.ceil(nbytes / 32)
        if nbytes > DCACHE_BYTES:
            f = self.sn["fallo_linea_flash_flujo"]
            return Coste(lineas * f["min"], lineas * f["max"])
        f = self.s["fallo_linea_flash"]
        return Coste(lineas * f["min"], lineas * f["max"])


def nuevo():
    return defaultdict(Coste)


# --- ADD -------------------------------------------------------------------
def ruta_add(m, p):
    n = p["elementos"]
    if n % 8 or n < 12:
        raise ValueError("solo se modela el bucle vectorial de 8 elementos sin cola escalar")
    it = n // 8
    c = nuevo()
    div = lambda neg, blq: m.blq(blq) if neg >= 1 else Coste(*[m.s["salto_tomado_extra"][k] for k in ("min", "max")])  # noqa: E731
    c["nucleo"] = (m.blq("add_carga1") + m.blq("add_carga2") + m.blq("add_suma") + m.blq("add_salida")) * it
    c["recuantizacion"] = (m.blq("add_rq1") + m.blq("add_rq2") + m.blq("add_rqo")
                           + div(-p["shift1"], "add_div1") + div(-p["shift2"], "add_div2")
                           + div(-p["shift_out"], "add_divo")) * it
    otros = m.blq("add_prologo") + m.blq("add_epilogo") + m.llamada(2) + m.glue()
    otros += m.blq("add_mt_grande") + m.llamada(1) if n >= 8192 else m.blq("add_mt_pequeno")
    c["otros"] = otros
    notas = [f"iteraciones de 8 = {it}", f"shifts (in1, in2, out) = ({p['shift1']}, {p['shift2']}, {p['shift_out']})",
             "dual_core_begin() devuelve false (un núcleo)" if n >= 8192 else "n < 8192: sin intento de doble núcleo"]
    trafico = 3 * n
    return c, notas, trafico, 0


# --- PAD -------------------------------------------------------------------
def ruta_pad(m, p):
    H, W, C = p["H"], p["W"], p["C"]
    pt, pb, pl, pr = p["pad"]
    OW = W + pl + pr
    out_row, in_row = OW * C, W * C
    c = nuevo()
    # memcpy de una fila: alineación real del destino y del origen (arena alineada a 16 B)
    for h in range(H):
        dst = (pt + h) * out_row + pl * C
        src = h * in_row
        pre = (-dst) % 4 if in_row >= 7 else 0
        c["copia"] += m.rom("memcpy", in_row, alineado=((src + pre) % 4 == 0))
    c["relleno"] = (m.rom("memset", pt * out_row) + m.rom("memset", pb * out_row)
                    + (m.rom("memset", pl * C) + m.rom("memset", pr * C)) * H)
    c["otros"] = m.blq("pad_preparacion") + m.blq("pad_fila", H) + m.blq("pad_cierre") + m.glue()
    notas = [f"pad (arriba, abajo, izq., der.) = {p['pad']}", f"{H} filas: {3 * H + 2} llamadas a la ROM"]
    if p["pad"] == (0, 0, 0, 0):
        notas.append("PAD con relleno nulo: copia íntegra del tensor")
    trafico = H * W * C + (H + pt + pb) * OW * C
    return c, notas, trafico, 0


# --- MAX_POOL_2D -------------------------------------------------------------
def ruta_maxpool(m, p):
    C, Ho, Wo = p["C"], p["Ho"], p["Wo"]
    fh, fw = p["fh"], p["fw"]
    ruta = p["ruta"]
    c = nuevo()
    px = Ho * Wo
    tomado = Coste(*[m.s["salto_tomado_extra"][k] for k in ("min", "max")])
    if ruta == "mp_ansi":
        canal = m.blq("mpa_canal") + (m.blq("mpa_fila_filtro") + m.blq("mpa_tap", fw)) * fh
        c["nucleo"] = canal * (px * C)
        c["otros"] = m.blq("mpa_prologo") + m.blq("mpa_fila", Ho) + m.blq("mpa_pixel", px) + m.llamada(1) + m.glue()
        return c, [f"ANSI: {px * C} salidas, ventana {fh}x{fw}"], 0, 0
    # S3: el front en C hace una sola llamada a _rows con rows = Ho (ventanas sin recorte)
    filas = m.blq("mps_rows_fila", Ho) + m.llamada(Ho) + m.blq("mps_run_entrada", Ho)
    if ruta == "mp_s3_k2c16":
        n16 = C // 16
        pixel = m.blq("mps_k2c16_pixel") + m.blq("mps_k2c16_trozo", n16)
        filas += m.blq("mps_k2c16_despacho", Ho)
    elif ruta == "mp_s3_k2c4":
        n4 = C // 4
        pixel = m.blq("mps_k2c4_pixel") + m.blq("mps_k2c4_trozo", n4)
        filas += m.blq("mps_k2c4_despacho", Ho)
    else:   # mp_s3_gen, C % 8 == 0 y C % 16 != 0
        n16, n8 = (C // 16) & 1, (C // 8) & 1
        if C // 32:
            raise ValueError("C >= 32 sin C % 16 == 0 no aparece en estos modelos")
        pixel = m.blq("mps_gen_pixel")
        pixel += (m.blq("mps_gen_c16_ini") + (m.blq("mps_gen_c16_fila") + m.blq("mps_gen_c16_col", fw)) * fh
                  + m.blq("mps_gen_c16_fin")) if n16 else tomado
        pixel += (m.blq("mps_gen_c8_ini") + (m.blq("mps_gen_c8_fila") + m.blq("mps_gen_c8_col", fw)) * fh
                  + m.blq("mps_gen_c8_fin")) if n8 else Coste()
        filas += m.blq("mps_gen_despacho", Ho)
    c["nucleo"] = pixel * px
    c["otros"] = (filas + m.blq("mps_rows_entrada") + m.est("mp_front_c") + m.blq("mp_front_fila", Ho)
                  + m.llamada(2) + m.glue())
    return c, [f"S3 ({ruta}): {Ho} llamadas a _run, {px} píxeles"], 0, 0


# --- SOFTMAX -----------------------------------------------------------------
def ruta_softmax(m, p):
    c = nuevo()
    entradas = sum(1 for d in range(256) if -d >= p["diff_min"])
    c["tabla_exp"] = m.blq("sm_lut_entrada", entradas) + m.blq("sm_lut_cero", 256 - entradas)
    c["nucleo"] = m.est("sm_fila_ancho2", p["filas"])
    c["otros"] = m.blq("sm_prologo") + m.llamada(2) + m.glue()
    return c, [f"tabla exp: {entradas} de 256 entradas con exp (diff_min = {p['diff_min']})",
               f"{p['filas']} fila(s) de ancho {p['ancho']}"], 0, 0


# --- FULLY_CONNECTED ---------------------------------------------------------
def ruta_fc(m, p):
    rl, oc = p["row_len"], p["out_ch"]
    chunks = (rl + 15) >> 4
    c = nuevo()
    if p["ruta"] == "fc_fused_al":
        nm1 = chunks - 1
        fila = (m.blq("fca_fila_ini") + m.blq("fca_par", nm1 >> 1)
                + (m.blq("fca_cola_impar") if nm1 & 1 else m.blq("fca_cola_par")))
        c["nucleo"] = fila * oc
        c["recuantizacion"] = m.blq("fca_requant", oc)
        c["otros"] = m.blq("fca_prologo")
    else:
        fila = m.blq("fcu_fila_ini") + m.blq("fcu_cuerpo", max(chunks - 2, 0)) + m.blq("fcu_cola")
        c["nucleo"] = fila * oc
        c["recuantizacion"] = m.blq("fcu_requant", oc)
        c["otros"] = m.blq("fcu_prologo") + m.rom("memset", 48) + m.rom("memcpy", rl - (chunks - 1) * 16, False) \
            + m.rom("memset", rl - (chunks - 1) * 16) * 2
    c["otros"] += m.est("fc_envoltorios") + m.llamada(3) + m.glue()
    c["memoria"] = m.flash(rl * oc + 4 * oc)
    notas = [f"row_len={rl}, out={oc}, {chunks} bloques de 16 B por fila",
             f"pesos+bias {rl * oc + 4 * oc} B en flash"
             + (" > DCache de 64 KB: todas las líneas fallan en cada invocación" if rl * oc > DCACHE_BYTES else "")]
    return c, notas, 0, rl * oc + 4 * oc


RUTAS = {"ADD": ruta_add, "PAD": ruta_pad, "MAX_POOL_2D": ruta_maxpool, "SOFTMAX": ruta_softmax,
         "FULLY_CONNECTED": ruta_fc}


# ------------------------------------------------------- lectura TFLite ----
def quantize_multiplier_exp(d):
    """Exponente de QuantizeMultiplier de TFLM (quantization_util.cc), redondeo mitad lejos de 0."""
    if d == 0.0:
        return 0
    q, e = math.frexp(d)
    if math.floor(abs(q) * (1 << 31) + 0.5) == (1 << 31):
        e += 1
    return e


def parametros(modelo_tfl, indice, op_csv, cache):
    if modelo_tfl not in cache:
        from tensorflow.lite.tools import flatbuffer_utils               # noqa: E402
        from tensorflow.lite.python import schema_py_generated as S     # noqa: E402
        import numpy as np                                              # noqa: E402
        cache[modelo_tfl] = (flatbuffer_utils.read_model(str(modelo_tfl)), S, np)
    mod, S, np = cache[modelo_tfl]
    sg = mod.subgraphs[0]
    op = sg.operators[indice]
    oc = mod.operatorCodes[op.opcodeIndex]
    nombres = {v: k for k, v in vars(S.BuiltinOperator).items() if not k.startswith("_")}
    nombre = nombres[max(oc.builtinCode, oc.deprecatedBuiltinCode)]
    if nombre != op_csv:
        raise SystemExit(f"{modelo_tfl.name} operador {indice}: {nombre} != {op_csv} del CSV")
    t = lambda i: sg.tensors[i]                                         # noqa: E731
    forma = lambda i: [int(x) for x in t(i).shape]                      # noqa: E731
    esc = lambda i: float(t(i).quantization.scale[0])                   # noqa: E731
    zp = lambda i: int(t(i).quantization.zeroPoint[0])                  # noqa: E731
    tipos = {v: k for k, v in vars(S.TensorType).items() if not k.startswith("_")}
    ent, sal = [int(x) for x in op.inputs], [int(x) for x in op.outputs]
    if tipos[t(ent[0]).type] != "INT8" or tipos[t(sal[0]).type] != "INT8":
        raise SystemExit(f"{modelo_tfl.name} operador {indice}: no es int8")
    p = dict(op=nombre, entrada="x".join(map(str, forma(ent[0]))), salida="x".join(map(str, forma(sal[0]))),
             elementos=int(np.prod(forma(sal[0]))))
    o = op.builtinOptions
    if nombre == "ADD":
        a, b = forma(ent[0]), forma(ent[1])
        if a != b:
            raise SystemExit("ADD con broadcast: va a la referencia de TFLM (add.cc:122-129), no modelado")
        s1, s2, so = esc(ent[0]), esc(ent[1]), esc(sal[0])
        twice = 2 * max(s1, s2)                                          # add_common.cc (TFLM)
        p.update(entrada=f"{p['entrada']};{'x'.join(map(str, b))}",
                 shift1=quantize_multiplier_exp(s1 / twice), shift2=quantize_multiplier_exp(s2 / twice),
                 shift_out=quantize_multiplier_exp(twice / ((1 << 20) * so)))
        p.update(ruta="add_s8_vec", funcion="esp_nn_add_elementwise_s8_mt_esp32s3 -> esp_nn_add_elementwise_s8_esp32s3",
                 condicion="sin broadcast (esp_nn/add.cc:122,136-154); n>=12, entradas alineadas a 16 B y salida a 8 B "
                           "(esp_nn_add_s8_esp32s3.S:101-112); un núcleo (esp_nn_add_mt_esp32s3.c:58, "
                           "esp_nn_multicore.c:202-206)")
    elif nombre == "PAD":
        pads = np.frombuffer(np.asarray(mod.buffers[t(ent[1]).buffer].data, np.uint8).tobytes(),
                             dtype=np.int32).reshape(-1, 2)
        if pads[0].any() or pads[3].any():
            raise SystemExit("PAD fuera de las dimensiones espaciales: no modelado")
        _, H, W, C = forma(ent[0])
        p.update(H=H, W=W, C=C, pad=(int(pads[1][0]), int(pads[1][1]), int(pads[2][0]), int(pads[2][1])),
                 ruta="pad_fast", funcion="PadEval -> PadSpatialFast (memset/memcpy de la ROM)",
                 condicion="int8, 4D, relleno solo en H y W y no negativo (esp_nn/pad.cc:37-53, 113-117)")
    elif nombre == "MAX_POOL_2D":
        _, H, W, C = forma(ent[0])
        _, Ho, Wo, _ = forma(sal[0])
        fh, fw, sh, sw = o.filterHeight, o.filterWidth, o.strideH, o.strideW
        if o.padding != 1 or (fh, fw, sh, sw) != (2, 2, 2, 2):
            raise SystemExit("solo se modela 2x2/2 VALID (todas las ventanas sin recorte)")
        p.update(C=C, Ho=Ho, Wo=Wo, fh=fh, fw=fw)
        if C % 4:
            p.update(ruta="mp_ansi", funcion="esp_nn_max_pool_s8_ansi",
                     condicion="depth % 4 != 0 (esp_nn/pooling.cc:123,134-144)")
        elif C % 16 == 0:
            p.update(ruta="mp_s3_k2c16", funcion="esp_nn_max_pool_s8_esp32s3 -> _rows -> _run (.Lk2c16_q)",
                     condicion="depth % 4 == 0 (pooling.cc:123-133); 2x2 y C % 16 == 0, entrada y salida "
                               "alineadas a 16 B (esp_nn_max_pool_s8_esp32s3.S:60-63, 205-210)")
        elif C % 8 == 4 and C < 16:
            p.update(ruta="mp_s3_k2c4", funcion="esp_nn_max_pool_s8_esp32s3 -> _rows -> _run (.Lk2c4)",
                     condicion="depth % 4 == 0; 2x2, C % 8 == 4 y C < 16 (esp_nn_max_pool_s8_esp32s3.S:64-65, 562-563)")
        else:
            p.update(ruta="mp_s3_gen", funcion="esp_nn_max_pool_s8_esp32s3 -> _rows -> _run (.Lgen/.Lpix)",
                     condicion="depth % 4 == 0; 2x2 con C % 8 == 0 y C % 16 != 0: ni .Lk2c16 ni .Lk2c4x16 "
                               "(esp_nn_max_pool_s8_esp32s3.S:60-79)")
    elif nombre == "SOFTMAX":
        forma_e = forma(ent[0])
        s, beta = esc(ent[0]), float(o.beta)
        real = min(beta * s * (1 << 26), (1 << 31) - 1.0)                # PreprocessSoftmaxScaling, 5 bits
        left = quantize_multiplier_exp(real)
        radio = math.floor(31 * (1 << 26) / (1 << left))                  # CalculateInputRadius(5, left)
        p.update(diff_min=-radio, filas=int(np.prod(forma_e[:-1])), ancho=forma_e[-1],
                 ruta="softmax_s3_lut", funcion="esp_nn_softmax_s8_esp32s3",
                 condicion="int8 -> int8 (esp_nn/softmax.cc:57-84); scratch reservado "
                           "(softmax.cc:152-171, esp_nn_scratch_sizes_esp32s3.c:41-47), así que no cae en ANSI "
                           "(esp_nn_softmax_s8_esp32s3.c:79-85)")
        if p["ancho"] >= 32:
            raise SystemExit("softmax con ancho >= 32 no modelado (máximo SIMD)")
    elif nombre == "FULLY_CONNECTED":
        rl = forma(ent[1])[1]
        ocn = forma(ent[1])[0]
        if len(t(ent[1]).quantization.scale) != 1 or zp(ent[1]) != 0:
            raise SystemExit("FC por canal o con offset de filtro: no modelado")
        al = rl % 16 == 0
        p.update(row_len=rl, out_ch=ocn, input_offset=-zp(ent[0]),
                 ruta="fc_fused_al" if al else "fc_fused_un",
                 funcion="esp_nn_fully_connected_s8_esp32s3 -> esp_nn_fc_fused_s8_pt -> esp_nn_fc_fused_s8_esp32s3",
                 condicion="pesos por tensor (esp_nn/fully_connected.cc:244-292); filter_offset == 0, entrada "
                           "alineada a 16 B y row_len >= 16 (esp_nn_fully_connected_esp32s3.c:130-134, 215-219); "
                           f"out_ch={ocn} < 192: sin reparto entre núcleos (esp_nn_esp32s3.h:411, "
                           "esp_nn_fully_connected_mt.h:33-34); filas "
                           + ("alineadas" if al else "no alineadas")
                           + " (esp_nn_fc_fused_s8_esp32s3.c:236, 256-278)")
    return p


def modelar(args):
    base = json.load(open(args.constantes_dw, encoding="utf-8"))
    nuevas = json.load(open(args.constantes, encoding="utf-8"))
    m = ModeloOps(base, nuevas)
    cache, filas = {}, []
    for f in csv.DictReader(open(args.operadores, encoding="utf-8")):
        p = parametros(TFLITE[f["modelo"]], int(f["indice_operador"]), f["op"], cache)
        comp, notas, trafico, _ = RUTAS[f["op"]](m, p)
        if f["configuracion"] == "psram":
            if trafico == 0:
                raise SystemExit(f"{f['modelo']} {f['op']}: falta el tráfico de PSRAM")
            comp["memoria"] += m.psram(trafico, 2 * trafico)
            notas.append(f"arena en PSRAM: tráfico obligatorio {trafico} B (supuesto #82)")
        lo = sum(comp[k].lo for k in COMPONENTES)
        hi = sum(comp[k].hi for k in COMPONENTES)
        medio = {k: (comp[k].lo + comp[k].hi) / 2 for k in COMPONENTES}
        dom = max(medio, key=medio.get)
        fila = dict(modelo=f["modelo"], configuracion=f["configuracion"], indice_operador=f["indice_operador"],
                    op=f["op"], ruta=p["ruta"], funcion_final=p["funcion"], condicion=p["condicion"],
                    entrada=p["entrada"], salida=p["salida"], elementos=p["elementos"])
        for k in COMPONENTES:
            fila[f"{k}_min"] = round(comp[k].lo)
            fila[f"{k}_max"] = round(comp[k].hi)
        fila.update(ciclos_min=round(lo), ciclos_max=round(hi),
                    ciclos_min_sin_memoria=round(lo - comp["memoria"].lo),
                    ciclos_por_elemento_min=round(lo / p["elementos"], 2),
                    ciclos_por_elemento_max=round(hi / p["elementos"], 2),
                    componente_dominante=dom, fraccion_dominante=round(medio[dom] / ((lo + hi) / 2), 3),
                    notas="; ".join(notas))
        filas.append(fila)
    args.salida.mkdir(parents=True, exist_ok=True)
    with open(args.salida / "modelo-ciclos-ciego-otros-ops.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)
    agg = defaultdict(lambda: [0, 0.0, 0.0, 0, set()])
    for r in filas:
        a = agg[(r["modelo"], r["op"])]
        a[0] += 1
        a[1] += r["ciclos_min"]
        a[2] += r["ciclos_max"]
        a[3] += r["elementos"]
        a[4].add(r["ruta"])
    for (mo, op), (n, lo, hi, el, rutas) in sorted(agg.items()):
        print(f"{mo:20s} {op:16s} n={n:2d} ciclos=[{lo:10.0f}, {hi:10.0f}] rutas={','.join(sorted(rutas))}")


def verificar(args):
    """Recuenta cada bloque contado de las constantes sobre el desensamblado y compara."""
    nuevas = json.load(open(args.constantes, encoding="utf-8"))
    errores = 0
    for nombre, b in nuevas["bloques"].items():
        if "obj" not in b:
            continue
        ins = leer_funcion(args.dis / f"b-int_{b['obj']}.txt", b["funcion"])
        r = contar(ins, rangos_de(b["rangos"]))
        dif = {k: (r[k], b.get(k, 0)) for k in r if r[k] != b.get(k, 0)}
        if dif:
            errores += 1
            print(f"{nombre}: {dif}")
    print("bloques correctos" if not errores else f"{errores} bloques con diferencias")
    return errores


def principal():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="orden", required=True)
    pm = sub.add_parser("modelo")
    pm.add_argument("--operadores", type=Path,
                    default=LAB / "tmp-rutas/rutas-dw/operadores-sin-ciclos.csv")
    pm.add_argument("--constantes", type=Path, default=SALIDA / "constantes-modelo-otros-ops.json")
    pm.add_argument("--constantes-dw", type=Path, default=SALIDA / "constantes-modelo.json")
    pm.add_argument("--salida", type=Path, default=SALIDA)
    pc = sub.add_parser("contar")
    pc.add_argument("objdump", type=Path)
    pc.add_argument("funcion")
    pc.add_argument("rangos", nargs="+", help="ini-fin en hexadecimal, fin inclusive")
    pv = sub.add_parser("verificar")
    pv.add_argument("--dis", type=Path, required=True)
    pv.add_argument("--constantes", type=Path, default=SALIDA / "constantes-modelo-otros-ops.json")
    args = p.parse_args()
    if args.orden == "contar":
        ins = leer_funcion(args.objdump, args.funcion)
        for r in args.rangos:
            print(r, contar(ins, rangos_de([r])))
        print("total", contar(ins, rangos_de(args.rangos)))
    elif args.orden == "verificar":
        sys.exit(1 if verificar(args) else 0)
    else:
        modelar(args)


if __name__ == "__main__":
    principal()
