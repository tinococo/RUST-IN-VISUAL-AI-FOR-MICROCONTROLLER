"""Arena de TFLM (GreedyMemoryPlanner) con los scratch de ESP-NN en ESP32-S3, simulada en el host (etapa E).

Uso (en .tflite-venv, con clang y clang++ en el PATH):
    python -I scripts/vision/arena_tflm_esp_nn.py [--salida results/arena-tflm-esp-nn]

Reproduce, para los 18 modelos TFLite del despacho de ESP-NN, la sección no
persistente (head) del arena de TFLM, que contiene las activaciones y los
scratch. Las fuentes son de solo lectura y están en NEUROYAMS-LAB/upstream/:

- tflite-micro c30ea54c. Sus archivos de planificación (micro_allocation_info.cc,
  micro_allocator.cc, greedy_memory_planner.cc/.h, memory_helpers.cc,
  micro_arena_constants.h, reduce_common.cc, padding.h, conv_common.cc y
  depthwise_conv_common.cc) tienen el mismo blob de Git que la copia de
  esp-tflite-micro 131773e6.
- esp-tflite-micro 131773e6: el glue que pide el scratch
  (kernels/esp_nn/conv.cc:138-167, depthwise_conv.cc:266-296 y softmax.cc:152-173).
- esp-nn 9f16d67 (v1.6.0): las funciones que calculan el tamaño en ESP32-S3
  (src/convolution/esp_nn_scratch_sizes_esp32s3.c), que se compilan en el host
  con scripts/vision/arena_tflm_esp_nn_scratch.c.

Pasos:
1. Calcula los tiempos de vida como AllocationInfoBuilder::MarkAllocationLifetimes
   (micro_allocation_info.cc:234-331):
   - las entradas del subgrafo empiezan y terminan en el ámbito 0;
   - el operador i abre el ámbito i+1; sus salidas nacen ahí y sus entradas y
     salidas se usan por última vez ahí;
   - las salidas del subgrafo llegan hasta el último ámbito;
   - un scratch vive solo en el ámbito de su operador.
2. Toma como planificados los tensores sin datos constantes, no variables y de
   tamaño distinto de 0 (micro_allocation_info.cc:203-206), más todas las
   peticiones de scratch (:221-230).
3. Alinea cada tamaño a 16 B (micro_allocator.cc:112-113 y micro_arena_constants.h:24)
   y planifica con el greedy de TFLM, reimplementado en Python
   (greedy_memory_planner.cc:43-59 y 163-331).
4. Contrasta el resultado con el GreedyMemoryPlanner original compilado en el host
   (arena_tflm_esp_nn_planner.cc). Se exigen los mismos offsets y el mismo máximo.

Descomposición (todo con tamaños alineados a 16 B):
- pico_alineado_B: máximo, por ámbito, de la suma de tensores vivos. Es una
  cota inferior para cualquier planificador sin scratch.
- sobrecoste_scratch_X_B = pico_con_scratch_X_B − pico_alineado_B, donde
  pico_con_scratch_X_B es el máximo por ámbito de los tensores vivos más el
  scratch de ese operador.
- sobrecoste_planificador_X_B = arena_greedy_X_B − pico_con_scratch_X_B. Es una
  cota superior de lo que pierde el greedy frente a un planificador óptimo.

X es la caché de datos del ESP32-S3 con la que se compila ESP-NN: 64K o 32K
(CONFIG_ESP32S3_DATA_CACHE_SIZE, esp_nn_conv_dispatch_esp32s3.h:249-268).
«host» es el getter compilado sin esa macro.

Límites: no se mide nada en el ESP32-S3. No se modela la cola persistente
del arena (TfLiteEvalTensor, datos de operador, multiplicadores por canal),
ni las tablas temporales del planificador durante Prepare, ni el padding de
alineación del puntero base. Las cifras no son la RAM total del firmware.
"""
import argparse
import csv
import ctypes
import datetime
import hashlib
import json
import os
import platform
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
LAB = RAIZ.parent
UP = LAB / "upstream"
sys.path.insert(0, str(AQUI))
from analizar_tflite import BYTES_TIPO, NOMBRES_TIPO, codigo_op, opciones, sha256   # noqa: E402

ALINEACION = 16                                  # micro_arena_constants.h:24
VARIANTES = {"64K": 65536, "32K": 32768, "host": None}
MODELOS = ["mcunet-in0", "mcunet-in1", "mcunet-in2", "mcunet-in3", "mcunet-in4", "mcunet-vww0-oficial",
           "mcunet-vww1-oficial", "mcunet-vww2-oficial", "mbv2-w035-r144", "proxyless-w03-r176",
           "micronets-vww2-oficial", "micronets-vww3-oficial", "micronets-vww4-oficial", "nanou-botanicgarden",
           "nanou-tinyagri", "person-detect-tflm", "mobilenetv2-wv", "tinyengine-mcunetv2-large"]
RUTAS_EXTRA = {"person-detect-tflm": LAB / "RUST-IN-VISUAL-AI-FOR-MICROCONTROLLER" / ".vision-data"
               / "person_detect.tflite"}
RAMAS = {1: "conv_agrupada", 2: "conv_3x3_small_map", 3: "conv_3x3_lotes", 4: "conv_1x1_panel_oc",
         5: "conv_1x1_lotes", 6: "conv_1x1_transpuesta", 7: "conv_im2col_filas_cortas",
         8: "conv_general_relleno_y_filtro", 11: "dw_kx1", 12: "dw_kxk_sin_copia", 13: "dw_kxk_anillo",
         14: "dw_3x3_s8_sin_relleno", 15: "dw_3x3_s8_relleno", 16: "dw_3x3_s8_tiras", 17: "dw_3x3_canales_a_16",
         18: "dw_3x3_s16_ch8", 19: "dw_s16", 20: "dw_s16_mosaico", 21: "dw_s16_canales_a_8", 22: "dw_s16_mult4",
         23: "dw_reserva_minima"}
FUENTES = {
    "shim_scratch": AQUI / "arena_tflm_esp_nn_scratch.c",
    "shim_planificador": AQUI / "arena_tflm_esp_nn_planner.cc",
    "esp_nn_scratch_sizes_esp32s3.c": UP / "esp-nn/src/convolution/esp_nn_scratch_sizes_esp32s3.c",
    "esp_nn_conv_dispatch_esp32s3.h": UP / "esp-nn/src/convolution/esp_nn_conv_dispatch_esp32s3.h",
    "esp_nn_conv_1x1_panel_esp32s3.h": UP / "esp-nn/src/convolution/esp_nn_conv_1x1_panel_esp32s3.h",
    "greedy_memory_planner.cc": UP / "tflite-micro/tensorflow/lite/micro/memory_planner/greedy_memory_planner.cc",
    "greedy_memory_planner.h": UP / "tflite-micro/tensorflow/lite/micro/memory_planner/greedy_memory_planner.h",
    "glue_conv.cc": UP / "esp-tflite-micro/tensorflow/lite/micro/kernels/esp_nn/conv.cc",
    "glue_depthwise_conv.cc": UP / "esp-tflite-micro/tensorflow/lite/micro/kernels/esp_nn/depthwise_conv.cc",
    "glue_softmax.cc": UP / "esp-tflite-micro/tensorflow/lite/micro/kernels/esp_nn/softmax.cc",
    "reduce_common.cc": UP / "tflite-micro/tensorflow/lite/micro/kernels/reduce_common.cc",
}


def alinear(n):
    return -(-int(n) // ALINEACION) * ALINEACION


def git_head(repo):
    return subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True,
                          check=True).stdout.strip()


# ------------------------------------------------------------ compilación ----
def compilar(directorio):
    """Compila los shims de host y devuelve las bibliotecas cargadas y los comandos usados."""
    directorio.mkdir(parents=True, exist_ok=True)
    ext = ".dll" if os.name == "nt" else ".so"
    esp = UP / "esp-nn"
    comandos, libs = {}, {}
    for clave, cache in VARIANTES.items():
        salida = directorio / f"scratch_{clave}{ext}"
        cmd = ["clang", "-O1", "-shared", "-I", str(esp / "include"), "-I", str(esp / "src/convolution"),
               "-I", str(esp / "src/common")]
        if cache is not None:
            cmd.append(f"-DCONFIG_ESP32S3_DATA_CACHE_SIZE={cache}")
        cmd += [str(FUENTES["shim_scratch"]), str(FUENTES["esp_nn_scratch_sizes_esp32s3.c"]), "-o", str(salida)]
        if os.name != "nt":
            cmd.insert(1, "-fPIC")
        subprocess.run(cmd, check=True)
        lib = ctypes.CDLL(str(salida))
        for f, n in (("scratch_conv", 13), ("rama_conv", 13), ("scratch_dw", 14), ("rama_dw", 14),
                     ("scratch_softmax", 2)):
            getattr(lib, f).argtypes = [ctypes.c_int] * n
            getattr(lib, f).restype = ctypes.c_int
        libs[clave] = lib
        comandos[clave] = " ".join(cmd)
    salida = directorio / f"planificador{ext}"
    cmd = ["clang++", "-std=c++17", "-O1", "-shared", "-I", str(UP / "tflite-micro"),
           str(FUENTES["shim_planificador"]), str(FUENTES["greedy_memory_planner.cc"]), "-o", str(salida)]
    if os.name != "nt":
        cmd.insert(1, "-fPIC")
    subprocess.run(cmd, check=True)
    plan = ctypes.CDLL(str(salida))
    pi = ctypes.POINTER(ctypes.c_int)
    plan.planificar.argtypes = [ctypes.c_int, pi, pi, pi, pi, ctypes.c_char_p, ctypes.c_int]
    plan.planificar.restype = ctypes.c_int
    comandos["planificador"] = " ".join(cmd)
    return libs, plan, comandos


# ------------------------------------------------------ planificador greedy ----
def greedy_tflm(tam, primero, ultimo):
    """GreedyMemoryPlanner::CalculateOffsetsIfNeeded (greedy_memory_planner.cc:163-311).

    1. Los ids se escriben desde la cola (:175-189), así que el orden de inserción
       queda invertido.
    2. ReverseSortInPlace (:43-59) es una burbuja que solo intercambia si
       values[i-1] < values[i], es decir, un orden estable descendente. Con tamaños
       iguales va primero el búfer añadido más tarde.
    3. Cada búfer se coloca en el primer hueco, entre los búferes que coinciden con
       él en el tiempo y ordenados por offset, donde cabe (:215-262). Se inserta
       detrás de los que tienen el mismo offset (:280-309).
    """
    n = len(tam)
    if n == 0:
        return 0, []
    ids = list(range(n))[::-1]
    ids = sorted(ids, key=lambda b: -tam[b])               # estable
    offsets = [-1] * n
    offsets[ids[0]] = 0
    lista = [(0, ids[0])]
    for b in ids[1:]:
        f, l, s = primero[b], ultimo[b], tam[b]
        cand, fin_previo, colocado = 0, None, False
        for off, e in lista:
            if primero[e] > l or f > ultimo[e]:            # DoesEntryOverlapInTime (:120-132)
                continue
            if fin_previo is not None:
                cand = max(cand, fin_previo)
            if off - cand >= s:
                colocado = True
                break
            fin_previo = off + tam[e]
        if not colocado and fin_previo is not None:
            cand = max(cand, fin_previo)
        offsets[b] = cand
        pos = next((k for k, (off, _) in enumerate(lista) if off > cand), len(lista))
        lista.insert(pos, (cand, b))
    return max(offsets[b] + tam[b] for b in range(n)), offsets       # GetMaximumMemorySize (:313-331)


def greedy_original(plan, tam, primero, ultimo):
    n = len(tam)
    arr = ctypes.c_int * max(n, 1)
    offs = arr()
    trabajo = ctypes.create_string_buffer(64 * n + 1024)
    r = plan.planificar(n, arr(*tam), arr(*primero), arr(*ultimo), offs, trabajo, len(trabajo))
    if r < 0:
        raise RuntimeError(f"GreedyMemoryPlanner devolvió el código {r}")
    return r, list(offs)[:n]


# ---------------------------------------------------------------- modelos ----
def rutas_modelos():
    filas = {r["nombre"]: r for r in csv.DictReader(open(RAIZ / "results/inventario-modelos/manifiesto.csv",
                                                         encoding="utf-8"))}
    return {n: RUTAS_EXTRA.get(n) or (LAB / filas[n]["ruta"]) for n in MODELOS}


def padding_tflm(tipo, entrada, filtro, stride, dilatacion):
    """ComputeOutSizeChecked y ComputePaddingWithOffsetChecked de kernels/padding.h:51-65 y 94-120."""
    efectivo = (filtro - 1) * dilatacion + 1
    salida = (entrada + stride - 1) // stride if tipo == "SAME" else (entrada + stride - efectivo) // stride
    total = max((salida - 1) * stride + efectivo - entrada, 0)
    return salida, total // 2


def analizar_modelo(nombre, ruta, libs):
    from tensorflow.lite.tools import flatbuffer_utils
    modelo = flatbuffer_utils.read_model(str(ruta))
    if len(modelo.subgraphs) != 1:
        raise ValueError(f"{nombre}: {len(modelo.subgraphs)} subgrafos; el script solo modela uno")
    meta = [m.name.decode() if isinstance(m.name, (bytes, bytearray)) else m.name for m in (modelo.metadata or [])]
    if "OfflineMemoryAllocation" in meta:
        raise ValueError(f"{nombre}: plan offline en metadatos; no se modela")
    sg = modelo.subgraphs[0]
    nt = len(sg.tensors)
    forma = [[int(x) for x in (t.shape if t.shape is not None else [])] for t in sg.tensors]
    tipo = [NOMBRES_TIPO.get(t.type, "?") for t in sg.tensors]

    def constante(t):
        b = modelo.buffers[t.buffer] if t.buffer < len(modelo.buffers) else None
        return b is not None and b.data is not None and len(b.data) > 0

    bytes_t = []
    for i, t in enumerate(sg.tensors):
        if tipo[i] == "INT4" and not constante(t):
            raise ValueError(f"{nombre}: activación INT4 no modelada")
        bytes_t.append(int(np.prod(forma[i] or [1])) * int(BYTES_TIPO[tipo[i]]))   # memory_helpers.cc:83-100
    planificado = [not constante(t) and not t.isVariable and bytes_t[i] != 0 for i, t in enumerate(sg.tensors)]

    # Tiempos de vida: micro_allocation_info.cc:247-331.
    primero, ultimo = [-1] * nt, [-1] * nt
    ambito = 0
    for i in (sg.inputs if sg.inputs is not None else []):
        primero[i] = ambito if primero[i] == -1 else primero[i]
        ultimo[i] = ambito
    capas, ops = [], []
    for nodo, op in enumerate(sg.operators):
        ambito += 1
        nop = codigo_op(modelo, op)
        ops.append(nop)
        ent = [int(x) for x in (op.inputs if op.inputs is not None else [])]
        sal = [int(x) for x in (op.outputs if op.outputs is not None else [])]
        for i in sal:
            if primero[i] == -1:
                primero[i] = ambito
        for i in ent:
            if i >= 0:
                ultimo[i] = ambito
        for i in sal:
            ultimo[i] = ambito
        capa = scratch_operador(nombre, nodo, nop, op, ent, sal, forma, tipo, libs)
        if capa is not None:
            capa.update(ambito=ambito)
            capas.append(capa)
    for i in (sg.outputs if sg.outputs is not None else []):
        if primero[i] == -1:
            primero[i] = ambito
        ultimo[i] = ambito
    nombres = [t.name.decode() if isinstance(t.name, (bytes, bytearray)) else (t.name or f"t{i}")
               for i, t in enumerate(sg.tensors)]
    tensores = [dict(id=i, nombre=nombres[i], bytes=bytes_t[i], primero=primero[i], ultimo=ultimo[i])
                for i in range(nt) if planificado[i]]
    return dict(ops=ops, tensores=tensores, capas=capas, n_ambitos=ambito,
                pico_logico=pico(tensores, [], ambito, alineado=False))


def scratch_operador(nombre, nodo, nop, op, ent, sal, forma, tipo, libs):
    """Peticiones de scratch del Prepare de cada operador. Devuelve None si no pide ninguna."""
    o = opciones(op)
    base = dict(paso=nodo + 1, operador=nop, entrada=json.dumps(forma[ent[0]]) if ent else "",
                salida=json.dumps(forma[sal[0]]) if sal else "")
    if nop in ("CONV_2D", "DEPTHWISE_CONV_2D") and tipo[ent[0]] == "INT8":
        if tipo[ent[1]] == "INT4":
            raise ValueError(f"{nombre}: filtro INT4 en el paso {nodo + 1} (pediría otro scratch)")
        _, ih, iw, ic = forma[ent[0]]
        _, oh, ow, oc = forma[sal[0]]
        f = forma[ent[1]]
        fh, fw, fc = f[1], f[2], f[3]
        sh, sw = o.get("stride_h", 1), o.get("stride_w", 1)
        dh, dw = o.get("dilatacion_h", 1), o.get("dilatacion_w", 1)
        pad = o.get("padding", "VALID")
        oh_c, ph = padding_tflm(pad, ih, fh, sh, dh)
        ow_c, pw = padding_tflm(pad, iw, fw, sw, dw)
        if (oh_c, ow_c) != (oh, ow):
            raise ValueError(f"{nombre} paso {nodo + 1}: la salida calculada {oh_c}x{ow_c} no coincide con {oh}x{ow}")
        base.update(kernel=f"{fh}x{fw}", stride=f"{sh}x{sw}", padding=f"{pad} (top={ph}, left={pw})",
                    dilatacion=f"{dh}x{dw}")
        if nop == "CONV_2D":
            # conv.cc:139-163: dims de entrada, salida y filtro; channels del filtro = dims[3].
            args = (iw, ih, ic, fw, fh, fc, ow, oh, oc, sw, sh, pw, ph)
            base["multiplicador"] = ""
            res = {k: lib.scratch_conv(*args) for k, lib in libs.items()}
            ramas = {k: RAMAS[lib.rama_conv(*args)] for k, lib in libs.items()}
        else:
            # depthwise_conv.cc:267-292: ch_mult = params.depth_multiplier.
            mult = o.get("multiplicador", 1)
            args = (iw, ih, ic, fw, fh, fc, ow, oh, oc, mult, sw, sh, pw, ph)
            base["multiplicador"] = mult
            res = {k: lib.scratch_dw(*args) for k, lib in libs.items()}
            ramas = {k: RAMAS[lib.rama_dw(*args)] for k, lib in libs.items()}
        base.update({f"rama_{k}": ramas[k] for k in libs})
        base.update({f"scratch_{k}_B": res[k] for k in libs})
        base["_peticiones_por_variante"] = {k: ([v] if v > 0 else []) for k, v in res.items()}
        return base
    if nop == "SOFTMAX" and tipo[ent[0]] == "INT8" and tipo[sal[0]] == "INT8":
        # softmax.cc:159-168: depth = última dimensión, outer = producto del resto.
        d = forma[ent[0]]
        res = {k: lib.scratch_softmax(d[-1], int(np.prod(d[:-1] or [1]))) for k, lib in libs.items()}
        base.update(kernel="", stride="", padding="", dilatacion="", multiplicador="")
        base.update({f"rama_{k}": "softmax_lut" for k in libs})
        base.update({f"scratch_{k}_B": res[k] for k in libs})
        base["_peticiones_por_variante"] = {k: ([v] if v > 0 else []) for k, v in res.items()}
        return base
    if nop == "MEAN":
        # reduce_common.cc:234-264 (PrepareMeanOrSumHelper), por orden de petición:
        # acumulador int32 si la entrada es int8/int16, iterador de entrada y ejes resueltos.
        d_in, d_out, ejes = forma[ent[0]], forma[sal[0]], forma[ent[1]]
        pet = []
        if tipo[ent[0]] in ("INT8", "INT16"):
            pet.append(4 * int(np.prod(d_out or [1])))
        pet += [4 * len(d_in), 4 * int(np.prod(ejes or [1]))]
        base.update(kernel="", stride="", padding="", dilatacion="", multiplicador="")
        base.update({f"rama_{k}": "mean_tflm" for k in libs})
        base.update({f"scratch_{k}_B": sum(pet) for k in libs})
        base["_peticiones_por_variante"] = {k: list(pet) for k in libs}
        return base
    return None


def pico(tensores, scratch, n_ambitos, alineado=True):
    """Máximo por ámbito de la suma de búferes vivos. Devuelve (bytes, ámbito)."""
    f = alinear if alineado else int
    mejor, en = 0, 0
    for t in range(0, n_ambitos + 1):
        s = sum(f(x["bytes"]) for x in tensores if x["primero"] <= t <= x["ultimo"])
        s += sum(f(x["bytes"]) for x in scratch if x["ambito"] == t)
        if s > mejor:
            mejor, en = s, t
    return mejor, en


def planificar(info, peticiones, plan):
    """Lista de búferes en el orden de CreatePlan (micro_allocator.cc:105-126), plan greedy en Python y en C++."""
    bufs = [dict(tipo="tensor", id=t["id"], nombre=t["nombre"], bytes=t["bytes"], primero=t["primero"],
                 ultimo=t["ultimo"]) for t in info["tensores"]]
    bufs += [dict(tipo="scratch", id=k, nombre=f"scratch paso {p['nodo'] + 1} {p['operador']} #{p['orden']}",
                  bytes=p["bytes"], primero=p["ambito"], ultimo=p["ambito"]) for k, p in enumerate(peticiones)]
    tam = [alinear(b["bytes"]) for b in bufs]
    pri = [b["primero"] for b in bufs]
    ult = [b["ultimo"] for b in bufs]
    maximo, offs = greedy_tflm(tam, pri, ult)
    maximo_c, offs_c = greedy_original(plan, tam, pri, ult)
    for b, t, o in zip(bufs, tam, offs):
        b.update(alineados=t, offset=o)
    return maximo, (maximo == maximo_c and offs == offs_c), bufs


# ---------------------------------------------------------------- informe ----
def principal():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--salida", type=Path, default=RAIZ / "results/arena-tflm-esp-nn")
    p.add_argument("--compilacion", type=Path,
                   default=Path(os.environ.get("TEMP", tempfile.gettempdir())) / "neuroyams-arena-tflm-esp-nn")
    args = p.parse_args()
    args.salida.mkdir(parents=True, exist_ok=True)
    libs, plan, comandos = compilar(args.compilacion)
    previa = {r["modelo"]: r for r in csv.DictReader(open(RAIZ / "results/tinyai-tflite-auditado/comparacion.csv",
                                                          encoding="utf-8"))}
    filas_m, filas_c, filas_b = [], [], []
    for nombre, ruta in rutas_modelos().items():
        info = analizar_modelo(nombre, ruta, libs)
        huella = sha256(ruta)
        fila = dict(modelo=nombre, sha256=huella, operadores=len(info["ops"]), tensores_planificados=len(info["tensores"]))
        pico_log, amb_log = info["pico_logico"]
        pico_sin, amb_sin = pico(info["tensores"], [], info["n_ambitos"])
        arena_sin, ok_sin, _ = planificar(info, [], plan)
        fila.update(pico_logico_B=pico_log, pico_alineado_B=pico_sin, paso_pico_alineado=amb_sin,
                    operador_pico_alineado=info["ops"][amb_sin - 1] if amb_sin else "entrada",
                    arena_greedy_sin_scratch_B=arena_sin,
                    sobrecoste_planificador_sin_scratch_B=arena_sin - pico_sin)
        coincide = ok_sin
        por_variante = {}
        for k in VARIANTES:
            pet = []
            for c in info["capas"]:
                for o, tam in enumerate(c["_peticiones_por_variante"][k]):
                    pet.append(dict(nodo=c["paso"] - 1, ambito=c["ambito"], operador=c["operador"], orden=o, bytes=tam))
            pico_con, amb_con = pico(info["tensores"], pet, info["n_ambitos"])
            arena, ok, bufs = planificar(info, pet, plan)
            coincide = coincide and ok
            por_variante[k] = (pet, bufs)
            mayor = max(pet, key=lambda x: alinear(x["bytes"]), default=None)
            fila.update({
                f"peticiones_scratch_{k}": len(pet),
                f"scratch_max_{k}_B": alinear(mayor["bytes"]) if mayor else 0,
                f"paso_scratch_max_{k}": mayor["nodo"] + 1 if mayor else "",
                f"pico_con_scratch_{k}_B": pico_con,
                f"paso_pico_con_scratch_{k}": amb_con,
                f"operador_pico_con_scratch_{k}": info["ops"][amb_con - 1] if amb_con else "entrada",
                f"arena_greedy_{k}_B": arena,
                f"sobrecoste_scratch_{k}_B": pico_con - pico_sin,
                f"sobrecoste_planificador_{k}_B": arena - pico_con,
                f"aumento_arena_por_scratch_{k}_B": arena - arena_sin,
            })
        pv = previa.get(nombre)
        fila.update(arena_greedy_alineada_B_previa=pv["arena_greedy_alineada_B"] if pv else "",
                    dif_arena_sin_scratch_vs_previa_B=(arena_sin - int(pv["arena_greedy_alineada_B"])) if pv else "",
                    pico_logico_B_previa=pv["pico_logico_B"] if pv else "",
                    sha256_igual_previa=("sí" if pv["sha256"] == huella else "no") if pv else "",
                    planificador_cpp_coincide="sí" if coincide else "no")
        filas_m.append(fila)
        # Por capa: tensores vivos en el ámbito del operador más su scratch (variante 64K).
        for c in info["capas"]:
            vivos = sum(alinear(t["bytes"]) for t in info["tensores"] if t["primero"] <= c["ambito"] <= t["ultimo"])
            fc = {k: v for k, v in c.items() if not k.startswith("_") and k != "ambito"}
            sc = sum(alinear(x) for x in c["_peticiones_por_variante"]["64K"])
            fc.update(vivos_alineados_B=vivos, scratch_alineado_64K_B=sc, demanda_64K_B=vivos + sc)
            filas_c.append(dict(modelo=nombre, **fc))
        for b in por_variante["64K"][1]:
            filas_b.append(dict(modelo=nombre, **b))
        print(f"{nombre}: pico {pico_sin} B, greedy sin scratch {arena_sin} B, con scratch 64K "
              f"{fila['arena_greedy_64K_B']} B, C++ {'coincide' if coincide else 'NO coincide'}")
    escribir(args.salida / "arena-por-modelo.csv", filas_m)
    escribir(args.salida / "scratch-por-capa.csv", filas_c)
    escribir(args.salida / "plan-buferes-64K.csv", filas_b)
    clang = subprocess.run(["clang", "--version"], capture_output=True, text=True).stdout.splitlines()[0]
    procedencia = dict(
        fecha=datetime.date.today().isoformat(),
        host=platform.platform(), python=sys.version.split()[0], compilador=clang,
        commits={r: git_head(UP / r) for r in ("tflite-micro", "esp-tflite-micro", "esp-nn")},
        sha256_fuentes={k: hashlib.sha256(v.read_bytes()).hexdigest() for k, v in FUENTES.items()},
        comandos={k: anonimizar(v, args.compilacion) for k, v in comandos.items()},
        alineacion=ALINEACION, variantes_cache=VARIANTES,
        modelos={f["modelo"]: f["sha256"] for f in filas_m})
    (args.salida / "procedencia.json").write_text(json.dumps(procedencia, indent=2, ensure_ascii=False) + "\n",
                                                  encoding="utf-8")


def anonimizar(texto, compilacion):
    """Sustituye las rutas locales por marcadores para que la procedencia no dependa del equipo."""
    for ruta, marca in ((compilacion, "<COMPILACION>"), (LAB, "<LAB>")):
        for forma in {str(ruta), str(ruta).replace("\\", "/")}:
            texto = texto.replace(forma, marca)
    return texto


def escribir(ruta, filas):
    campos = list(dict.fromkeys(k for f in filas for k in f))
    with open(ruta, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=campos)
        w.writeheader()
        w.writerows(filas)


if __name__ == "__main__":
    principal()
