"""Generador AOT de la Fase II, variante equivalente (PT1.2).

Uso (en D:/investigacion/NEUROYAMS-LAB/.tflite-venv, TensorFlow 2.15.1):
    python -I scripts/fase2/generar_aot.py --lab D:/investigacion/NEUROYAMS-LAB \
        --contratos lab/modelos --modelos colabnas-k2-c3,wv-anas-benalla,wv-benx13 \
        --variante equivalente --salida D:/investigacion/NEUROYAMS-LAB/tmp-fase2/aot

Por modelo escribe, en <salida>/<modelo>/ (fuera del repositorio):
- equivalente.rs: constantes, plan de memoria e invocar()/invocar_perfil(), que llaman en orden a
  neuroyams_kernels::referencia::* con tramos de la arena;
- pesos-equivalente.bin: pesos y sesgos int8/int32 en orden de ejecucion, cada tramo alineado a 16 B;
- manifiesto-equivalente.json: SHA-256 del .tflite y de los pesos, version del generador, y por paso
  los operadores cubiertos, formas, rangos de la arena, multiplicadores y precondiciones verificadas.

Los parametros que TFLM calcula en Prepare se calculan aqui con la misma aritmetica (double/float
donde corresponde). Citas [F] contra esp-tflite-micro@131773e6 (tensorflow/lite/micro/...) y contra
TFLite v2.15.1 (tensorflow/lite/...). Es determinista: no hay marcas de tiempo ni rutas absolutas.
No ejecuta ninguna inferencia.
"""
import argparse
import hashlib
import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
from tensorflow.lite.python import schema_py_generated as esquema
from tensorflow.lite.tools import flatbuffer_utils

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent / "vision"))   # python -I no añade el directorio del script
sys.path.insert(0, str(AQUI))
from planificador_tflm import alinear, greedy_tflm, vidas_tflm  # noqa: E402
from inventariar_fase2 import padding_tflm, rango_activacion  # noqa: E402

VERSION_GENERADOR = "1.1.0"
SALIDA_POR_DEFECTO = "D:/investigacion/NEUROYAMS-LAB/tmp-fase2/aot"
MODELOS_FASE2 = ["colabnas-k2-c3", "wv-anas-benalla", "wv-benx13"]
NOMBRES_OP = {v: k for k, v in vars(esquema.BuiltinOperator).items() if not k.startswith("_")}
NOMBRES_TIPO = {v: k for k, v in vars(esquema.TensorType).items() if not k.startswith("_")}
NOMBRES_ACT = {v: k for k, v in vars(esquema.ActivationFunctionType).items() if not k.startswith("_")}
OPERADORES_SOPORTADOS = {"QUANTIZE", "PAD", "CONV_2D", "DEPTHWISE_CONV_2D", "MAX_POOL_2D", "ADD", "MEAN",
                         "FULLY_CONNECTED", "SOFTMAX"}
DOS_21 = 1 << 21
DOS_29 = 1 << 29
DOS_30 = 1 << 30


# --------------------------------------------------------------------------------------------------
# Parametros de Prepare (aritmetica de TFLM)
# --------------------------------------------------------------------------------------------------
def redondeo_tflite(x):
    """TfLiteRound = std::round: mitades alejandose de cero (no el redondeo bancario de Python)."""
    return int(math.floor(abs(x) + 0.5)) * (1 if x >= 0 else -1)


def quantize_multiplier(m_real):
    """QuantizeMultiplier [F: micro/kernels/internal/quantization_util.cc:54-105; TFLite v2.15.1
    kernels/internal/quantization_util.cc:53-104, ramas por defecto: sin TFLITE_EMULATE_FLOAT ni
    TFLITE_SINGLE_ROUNDING]. Devuelve (multiplicador int32, shift)."""
    if m_real == 0.0:
        return 0, 0
    q, shift = math.frexp(m_real)                       # std::frexp, q en [0.5, 1)
    q_fixed = redondeo_tflite(q * (1 << 31))            # TfLiteRound(q * (1LL << 31))
    assert q_fixed <= (1 << 31)
    if q_fixed == (1 << 31):
        q_fixed //= 2
        shift += 1
    assert q_fixed <= 2**31 - 1
    if shift < -31:
        shift, q_fixed = 0, 0
    return int(q_fixed), int(shift)


def multiplicador_menor_que_uno(m_real):
    """QuantizeMultiplierSmallerThanOneExp [F: quantization_util.cc:115-124]: exige 0 < m < 1."""
    assert 0.0 < m_real < 1.0, m_real
    mult, shift = quantize_multiplier(m_real)
    assert shift <= 0
    return mult, shift


def preprocesar_softmax(beta, escala_entrada, bits_enteros=5):
    """PreprocessSoftmaxScaling + CalculateInputRadius [F: quantization_util.cc:283-336 y :339-358;
    softmax_common.cc:110-133; TFLite activations.cc:550-562]. Devuelve (mult, left_shift, diff_min)."""
    max_real = float((1 << 31) - 1)
    real = min(beta * escala_entrada * float(1 << (31 - bits_enteros)), max_real)
    assert real > 1.0
    mult, left_shift = quantize_multiplier(real)
    assert left_shift >= 0
    radio = math.floor(1.0 * ((1 << bits_enteros) - 1) * (1 << (31 - bits_enteros)) / (1 << left_shift))
    return mult, left_shift, int(-1.0 * radio)


def parametros_mean(escala_entrada, escala_salida, n):
    """MEAN [F: micro/kernels/reduce_common.cc:243-247 (QuantizeMultiplier de s_in/s_out; TFLite
    reduce.cc:331 hace lo mismo) y internal/reference/reduce.h:431-445 (reescalado por n en Eval)]."""
    mult, shift = quantize_multiplier(escala_entrada / escala_salida)
    sh = int(n).bit_length() - 1                         # 63 - CountLeadingZeros(uint64(n)) = floor(log2 n)
    sh = min(sh, 32)
    sh = min(sh, 31 + shift)
    mult_n = (mult << sh) // n                           # int64 positivo: la division C trunca igual
    assert mult_n < 2**31
    return mult, shift, mult_n, shift - sh


def parametros_add(e1, e2, so, left_shift=20):
    """ADD [F: micro/kernels/add_common.cc:47-67; TFLite add.cc:178-200]."""
    doble_max = 2.0 * max(e1, e2)
    m1 = multiplicador_menor_que_uno(e1 / doble_max)
    m2 = multiplicador_menor_que_uno(e2 / doble_max)
    mo = multiplicador_menor_que_uno(doble_max / ((1 << left_shift) * so))
    return m1, m2, mo


# --------------------------------------------------------------------------------------------------
# Lectura del modelo y analisis de pasos
# --------------------------------------------------------------------------------------------------
class ErrorGenerador(Exception):
    pass


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def cargar_contrato(contratos, ident):
    ruta = contratos / f"{ident}.json"
    if not ruta.exists():
        raise ErrorGenerador(f"{ident}: no existe el contrato {ruta}")
    c = json.loads(ruta.read_text(encoding="utf-8"))
    for clave in ("ruta", "sha256", "nombre_dispositivo"):
        if clave not in c:
            raise ErrorGenerador(f"{ident}: el contrato no tiene '{clave}'")
    return c


def analizar(ident, contrato, lab, fc_aritmetica="tflm"):
    """Devuelve un dict con todo lo necesario para emitir: pasos, pesos, plan de memoria, E/S."""
    ruta = lab / contrato["ruta"]
    datos = ruta.read_bytes()
    sha = sha256_bytes(datos)
    if sha != contrato["sha256"]:
        raise ErrorGenerador(f"{ident}: SHA-256 del .tflite {sha} != contrato {contrato['sha256']}")
    m = flatbuffer_utils.read_model(str(ruta))
    if len(m.subgraphs) != 1:
        raise ErrorGenerador(f"{ident}: se esperaba 1 subgrafo")
    sg = m.subgraphs[0]
    T = sg.tensors

    def forma(i):
        return [int(d) for d in (T[i].shape if T[i].shape is not None else [])]

    def tipo(i):
        return NOMBRES_TIPO.get(T[i].type, str(T[i].type))

    def cuant(i):
        q = T[i].quantization
        if q is None or q.scale is None or len(q.scale) == 0:
            raise ErrorGenerador(f"{ident}: tensor {i} sin cuantizacion")
        return [float(s) for s in q.scale], [int(z) for z in q.zeroPoint], q.quantizedDimension

    def dato(i):
        b = m.buffers[T[i].buffer]
        if b.data is None or len(b.data) == 0:
            raise ErrorGenerador(f"{ident}: tensor {i} sin datos constantes")
        return bytes(b.data)

    def constante(i):
        b = m.buffers[T[i].buffer]
        return b.data is not None and len(b.data) > 0

    # --- Plan de memoria: el del GreedyMemoryPlanner de TFLM, alineado a 16 B ---
    tensores, _ = vidas_tflm(m)
    tam = [alinear(t["bytes"]) for t in tensores]
    cabeza, offsets = greedy_tflm(tam, [t["primero"] for t in tensores], [t["ultimo"] for t in tensores])
    rango = {t["id"]: (off, t["bytes"]) for t, off in zip(tensores, offsets)}
    for off, _ in rango.values():
        assert off % 16 == 0

    pesos = bytearray()

    def agregar_pesos(b):
        """Añade un tramo alineado a 16 B y devuelve (offset, len)."""
        while len(pesos) % 16:
            pesos.append(0)
        ini = len(pesos)
        pesos.extend(b)
        return ini, len(b)

    pasos = []
    previas = {}          # tensor -> paso que lo produce
    for k, op in enumerate(sg.operators):
        cod = m.operatorCodes[op.opcodeIndex]
        nop = NOMBRES_OP.get(max(cod.builtinCode, cod.deprecatedBuiltinCode))
        if nop not in OPERADORES_SOPORTADOS:
            raise ErrorGenerador(f"{ident}: operador {nop} no soportado por el generador equivalente")
        ent = [int(x) for x in op.inputs if x >= 0]
        sal = [int(x) for x in op.outputs]
        assert len(sal) == 1
        o = op.builtinOptions
        act_nombre = NOMBRES_ACT.get(getattr(o, "fusedActivationFunction", 0), "NONE") if o is not None else "NONE"
        entrada = ent[0]
        salida = sal[0]
        se, ze, _ = cuant(entrada)
        ss, zs, _ = cuant(salida)
        p = dict(indice=k, operador=nop, version=int(cod.version), tensor_entrada=entrada, tensor_salida=salida,
                 forma_entrada=forma(entrada), forma_salida=forma(salida),
                 tipo_entrada=tipo(entrada), tipo_salida=tipo(salida),
                 escala_entrada=se[0], zp_entrada=ze[0], escala_salida=ss[0], zp_salida=zs[0],
                 arena_entrada=list(rango[entrada]), arena_salida=list(rango[salida]), activacion=act_nombre)
        if len(forma(entrada)) == 4 and forma(entrada)[0] != 1:
            raise ErrorGenerador(f"{ident}: batch != 1 en el paso {k}")
        previas[salida] = k

        if nop == "QUANTIZE":
            # [F: micro/kernels/quantize_common.cc:64-78; TFLite quantize.cc:138-144]
            mult, shift = quantize_multiplier(se[0] / ss[0])
            p.update(mult=mult, shift=shift, es_xor_0x80=(mult == 1 << 30 and shift == 1 and abs(ze[0] - zs[0]) == 128))
        elif nop == "PAD":
            pad = np.frombuffer(dato(ent[1]), dtype=np.int64 if T[ent[1]].type == 4 else np.int32).reshape(-1, 2)
            if pad.shape != (4, 2) or pad[0].any() or pad[3].any():
                raise ErrorGenerador(f"{ident}: PAD no espacial en el paso {k}: {pad.tolist()}")
            if len(ent) > 2:
                raise ErrorGenerador(f"{ident}: PAD con constant_values no soportado (paso {k})")
            p.update(pad_hw=[[int(pad[1][0]), int(pad[1][1])], [int(pad[2][0]), int(pad[2][1])]],
                     valor=zs[0])      # sin constant_values: output_zero_point [F: micro/kernels/pad.cc:61-65]
            assert all(0 <= v <= 255 for fila in p["pad_hw"] for v in fila)
            assert -128 <= zs[0] <= 127
        elif nop in ("CONV_2D", "DEPTHWISE_CONV_2D"):
            w, b = ent[1], ent[2]
            sw_, zw, qd = cuant(w)
            if any(z != 0 for z in zw):
                raise ErrorGenerador(f"{ident}: pesos con zp != 0 en el paso {k}")
            fw = forma(w)
            fe = forma(entrada)
            kh, kw = fw[1], fw[2]
            dh, dw = int(o.dilationHFactor), int(o.dilationWFactor)
            sh, sw = int(o.strideH), int(o.strideW)
            pad = {0: "SAME", 1: "VALID"}[o.padding]
            ph, oh, ho = padding_tflm(pad, fe[1], kh, sh, dh)
            pw, ow, wo = padding_tflm(pad, fe[2], kw, sw, dw)
            fs = forma(salida)
            assert [ho, wo] == fs[1:3], (ident, k)
            if nop == "CONV_2D":
                cout, dm = fw[0], 0
                assert qd == 0 and fw[3] == fe[3]
            else:
                dm = int(o.depthMultiplier)
                cout = fw[3]
                assert qd == 3 and fw[0] == 1 and cout == fe[3] * dm
            assert fs[3] == cout
            # Escala efectiva por canal: (double)s_in * (double)s_w[c] / (double)s_out, en ese orden
            # [F: micro/kernels/kernel_util.cc:405-421; TFLite kernels/kernel_util.cc:263-281].
            mults, shifts = [], []
            for c in range(cout):
                s_w = sw_[c if len(sw_) > 1 else 0]
                mq, sh_ = quantize_multiplier(se[0] * s_w / ss[0])
                mults.append(mq)
                shifts.append(sh_)
            wd = np.frombuffer(dato(w), dtype=np.int8)
            bd = np.frombuffer(dato(b), dtype=np.int32)
            assert wd.size == int(np.prod(fw)) and bd.size == cout
            lo, hi = rango_activacion(act_nombre, ss[0], zs[0])
            ow_ = agregar_pesos(wd.tobytes())
            ob_ = agregar_pesos(bd.astype("<i4").tobytes())
            # Cotas (Lema A): sum|w| * max|x + off| + |b|
            if nop == "DEPTHWISE_CONV_2D":
                mat = wd.astype(np.int64).reshape(-1, fw[3]).T
            else:
                mat = wd.astype(np.int64).reshape(fw[0], -1)
            off = -ze[0]
            sabs = np.abs(mat).sum(axis=1)
            cota = int((sabs * max(abs(-128 + off), abs(127 + off)) + np.abs(bd.astype(np.int64))).max())
            p.update(kernel=[kh, kw], stride=[sh, sw], dilatacion=[dh, dw], padding=pad,
                     pad_arriba_izq=[ph, pw], offset_pad=[oh, ow], dm=dm, forma_pesos=fw,
                     off_entrada=off, off_salida=zs[0], act=[lo, hi], mult=mults, shift=shifts,
                     pesos=list(ow_), sesgos=list(ob_), cota_acumulador=cota,
                     terminos_por_salida=int(mat.shape[1]))
        elif nop == "MAX_POOL_2D":
            fe = forma(entrada)
            fh, fw_ = int(o.filterHeight), int(o.filterWidth)
            sh, sw = int(o.strideH), int(o.strideW)
            pad = {0: "SAME", 1: "VALID"}[o.padding]
            ph, oh, ho = padding_tflm(pad, fe[1], fh, sh, 1)
            pw, ow, wo = padding_tflm(pad, fe[2], fw_, sw, 1)
            assert [ho, wo] == forma(salida)[1:3]
            assert se == ss and ze == zs, "MAX_POOL con cuantizacion distinta"
            lo, hi = rango_activacion(act_nombre, ss[0], zs[0])
            p.update(ventana=[fh, fw_], stride=[sh, sw], padding=pad, pad_arriba_izq=[ph, pw], act=[lo, hi])
        elif nop == "ADD":
            e2 = ent[1]
            if forma(e2) != forma(entrada) or constante(e2) or constante(entrada):
                raise ErrorGenerador(f"{ident}: ADD con broadcast o constantes (paso {k})")
            s2, z2, _ = cuant(e2)
            m1, m2, mo = parametros_add(se[0], s2[0], ss[0])
            lo, hi = rango_activacion(act_nombre, ss[0], zs[0])
            p.update(tensor_entrada2=e2, escala_entrada2=s2[0], zp_entrada2=z2[0], arena_entrada2=list(rango[e2]),
                     left_shift=20, off1=-ze[0], off2=-z2[0], off_salida=zs[0],
                     m1=list(m1), m2=list(m2), mo=list(mo), act=[lo, hi])
        elif nop == "MEAN":
            ax = np.frombuffer(dato(ent[1]), dtype=np.int32).tolist()
            fe = forma(entrada)
            if sorted(ax) != [1, 2] or bool(o.keepDims) or len(fe) != 4 or forma(salida) != [1, fe[3]]:
                raise ErrorGenerador(f"{ident}: MEAN no es [1,2] con keep_dims=0 (paso {k})")
            mult, shift, mult_n, shift_n = parametros_mean(se[0], ss[0], fe[1] * fe[2])
            p.update(mult=mult, shift=shift, n=fe[1] * fe[2], mult_reescalado=mult_n, shift_reescalado=shift_n,
                     canales=fe[3])
        elif nop == "FULLY_CONNECTED":
            w, b = ent[1], ent[2]
            sw_, zw, _ = cuant(w)
            if len(sw_) != 1 or any(z != 0 for z in zw):
                raise ErrorGenerador(f"{ident}: FC no es por tensor con zp = 0 (paso {k})")
            fw = forma(w)
            salidas, prof = fw
            if int(np.prod(forma(entrada))) != prof or int(np.prod(forma(salida))) != salidas:
                raise ErrorGenerador(f"{ident}: formas de FC inconsistentes (paso {k})")
            # (double)s_in * (double)s_w / (double)s_out [F: micro/kernels/kernel_util.cc:484-495]. TFLite
            # v2.15.1 (kernel_util.cc:329-336) multiplica en float32 antes de pasar a double: se calcula
            # tambien y se registra si difiere (hallazgo para PT1.3/PT1.4).
            real = se[0] * sw_[0] / ss[0]
            mq, sh_ = quantize_multiplier(real)
            real_tfl = float(np.float32(se[0]) * np.float32(sw_[0])) / ss[0]
            mq_tfl, sh_tfl = quantize_multiplier(real_tfl)
            if fc_aritmetica == "tflite":     # opcion para contrastar con BUILTIN_REF; por defecto, TFLM
                mq, sh_ = mq_tfl, sh_tfl
            wd = np.frombuffer(dato(w), dtype=np.int8)
            bd = np.frombuffer(dato(b), dtype=np.int32)
            assert wd.size == salidas * prof and bd.size == salidas
            lo, hi = rango_activacion(act_nombre, ss[0], zs[0])
            ow_ = agregar_pesos(wd.tobytes())
            ob_ = agregar_pesos(bd.astype("<i4").tobytes())
            mat = wd.astype(np.int64).reshape(salidas, prof)
            off = -ze[0]
            cota = int((np.abs(mat).sum(axis=1) * max(abs(-128 + off), abs(127 + off)) + np.abs(bd.astype(np.int64))).max())
            p.update(profundidad=prof, salidas=salidas, off_entrada=off, off_salida=zs[0], act=[lo, hi],
                     mult=mq, shift=sh_, mult_tflite_float32=mq_tfl, shift_tflite_float32=sh_tfl,
                     mult_tflm_double=quantize_multiplier(real)[0], shift_tflm_double=quantize_multiplier(real)[1],
                     aritmetica_fc=fc_aritmetica,
                     coincide_con_tflite=quantize_multiplier(real) == (mq_tfl, sh_tfl),
                     pesos=list(ow_), sesgos=list(ob_), cota_acumulador=cota, terminos_por_salida=prof)
        elif nop == "SOFTMAX":
            beta = float(o.beta)
            if beta != 1.0 or forma(entrada)[0] != 1 or len(forma(entrada)) != 2:
                raise ErrorGenerador(f"{ident}: SOFTMAX no es [1,N] con beta 1 (paso {k})")
            if not (ss[0] == 1.0 / 256 and zs[0] == -128):
                raise ErrorGenerador(f"{ident}: SOFTMAX con cuantizacion de salida distinta de 1/256 y -128")
            mult, ls, dmin = preprocesar_softmax(beta, se[0])
            p.update(mult_entrada=mult, left_shift_entrada=ls, diff_min=dmin, filas=1, profundidad=forma(entrada)[1])
        pasos.append(p)

    if len(sg.inputs) != 1 or len(sg.outputs) != 1:
        raise ErrorGenerador(f"{ident}: se esperaba 1 entrada y 1 salida")
    ei, so = int(sg.inputs[0]), int(sg.outputs[0])
    se_, ze_, _ = cuant(ei)
    ss_, zs_, _ = cuant(so)
    while len(pesos) % 16:
        pesos.append(0)
    return dict(ident=ident, contrato=contrato, sha256_tflite=sha, bytes_tflite=len(datos), pasos=pasos,
                pesos=bytes(pesos), sha256_pesos=sha256_bytes(bytes(pesos)), arena_bytes=int(cabeza),
                scratch_bytes=0, rango=rango, tensor_entrada=ei, tensor_salida=so,
                forma_entrada=forma(ei), forma_salida=forma(so), escala_entrada=se_[0], zp_entrada=ze_[0],
                escala_salida=ss_[0], zp_salida=zs_[0], tipo_entrada=tipo(ei), tipo_salida=tipo(so))


# --------------------------------------------------------------------------------------------------
# Precondiciones (manifiesto)
# --------------------------------------------------------------------------------------------------
def verificar_precondiciones(a):
    """Comprueba y devuelve las precondiciones de equivalencia (Lema A, dominio, zp de relleno).

    Las que son necesarias para la corrección abortan; las informativas solo se registran."""
    pasos = a["pasos"]
    res = {"capas": [], "pad": [], "globales": {}}
    for p in pasos:
        if p["operador"] in ("CONV_2D", "DEPTHWISE_CONV_2D", "FULLY_CONNECTED"):
            cota = p["cota_acumulador"]
            if cota >= 2**31:
                raise ErrorGenerador(f"{a['ident']}: la cota del acumulador del paso {p['indice']} desborda int32")
            shifts = p["shift"] if isinstance(p["shift"], list) else [p["shift"]]
            res["capas"].append(dict(
                paso=p["indice"], operador=p["operador"], cota_acumulador=cota,
                lema_a_menor_2e21=cota < DOS_21, dominio_srdhm_menor_2e30=cota < DOS_30,
                dominio_lema3_menor_2e29=cota < DOS_29,
                shift_min=min(shifts), shift_max=max(shifts), shifts_en_m21_m1=all(-21 <= s <= -1 for s in shifts),
                left_shift_cero=all(s <= 0 for s in shifts), terminos_por_salida=p["terminos_por_salida"]))
        elif p["operador"] == "MEAN":
            cota = p["n"] * 255            # sum |x - zp| <= n * 255 en int8
            res["capas"].append(dict(paso=p["indice"], operador="MEAN", cota_suma=cota, n=p["n"],
                                     dominio_srdhm_menor_2e30=cota < DOS_30, canales=p["canales"],
                                     acumulador_pila_canales_le_64=p["canales"] <= 64))
        elif p["operador"] == "ADD":
            cota = 255 * (1 << p["left_shift"])
            res["capas"].append(dict(paso=p["indice"], operador="ADD", cota_entrada_desplazada=cota,
                                     dominio_srdhm_menor_2e30=cota < DOS_30))
        elif p["operador"] == "QUANTIZE":
            res["capas"].append(dict(paso=p["indice"], operador="QUANTIZE", xor_0x80=p["es_xor_0x80"]))
    # zp de relleno de PAD: igual al zp de entrada de cada consumidor (necesario para fusionar, O5)
    consumidores = {}
    for p in pasos:
        consumidores.setdefault(p["tensor_entrada"], []).append(p)
        if p["operador"] == "ADD":
            consumidores.setdefault(p["tensor_entrada2"], []).append(p)
    for p in pasos:
        if p["operador"] == "PAD":
            cons = consumidores.get(p["tensor_salida"], [])
            res["pad"].append(dict(
                paso=p["indice"], valor_relleno=p["valor"], zp_salida_pad=p["zp_salida"],
                zp_entrada_pad=p["zp_entrada"],
                escala_igual_entrada_salida=p["escala_entrada"] == p["escala_salida"],
                consumidores=[c["indice"] for c in cons],
                zp_igual_en_consumidores=all(c["zp_entrada"] == p["valor"] for c in cons)))
    res["globales"] = dict(
        batch_1=True, sin_punto_flotante_en_invocar=True,
        fc_multiplicador_igual_tflite=all(p.get("coincide_con_tflite", True) for p in pasos),
        todas_las_capas_lema_a=all(c.get("lema_a_menor_2e21", True) for c in res["capas"]),
        todas_las_capas_dominio=all(c.get("dominio_srdhm_menor_2e30", True) for c in res["capas"]))
    return res


# --------------------------------------------------------------------------------------------------
# Emision de Rust
# --------------------------------------------------------------------------------------------------
def lista(v):
    return "[" + ", ".join(str(int(x)) for x in v) + "]"


def forma4(f):
    assert len(f) == 4 and all(0 < d < 65536 for d in f), f
    return f"Forma {{ n: {f[0]}, h: {f[1]}, w: {f[2]}, c: {f[3]} }}"


def rg(nombre, r):
    return f"const {nombre}: Rango = Rango {{ ini: {r[0]}, len: {r[1]} }};"


def emitir_rs(a, nombre_snake):
    ident = a["ident"]
    L = []
    w = L.append
    w(f"// Código generado por scripts/fase2/generar_aot.py v{VERSION_GENERADOR}. NO EDITAR A MANO.")
    w(f"// Modelo: {ident} (variante equivalente). SHA-256 del .tflite: {a['sha256_tflite']}")
    w(f"// SHA-256 de los pesos: {a['sha256_pesos']}")
    w("// Semántica: transcripción de los kernels de referencia de TFLM/TFLite (neuroyams_kernels::referencia).")
    w("// El plan de memoria es el del GreedyMemoryPlanner de TFLM, con offsets alineados a 16 B.")
    tr = "tramos2, tramos3" if any(p["operador"] == "ADD" for p in a["pasos"]) else "tramos2"
    w(f"use crate::{{como_i32, como_i8, como_i8_mut, {tr}, Alineado16, EntradaModelo, InfoModelo, Perfil, Rango}};")
    w("use neuroyams_kernels::referencia;")
    tipos = {"CONV_2D": "Conv", "DEPTHWISE_CONV_2D": "Conv", "MAX_POOL_2D": "Pool", "ADD": "Add", "MEAN": "Mean",
             "FULLY_CONNECTED": "Fc", "SOFTMAX": "Softmax"}
    usa_tipos = sorted({tipos[p["operador"]] for p in a["pasos"] if p["operador"] in tipos} | {"Forma"})
    w("use neuroyams_kernels::{" + ", ".join(usa_tipos) + "};")
    w("")
    w(f"pub const ARENA_BYTES: u32 = {a['arena_bytes']};")
    w(f"pub const SCRATCH_BYTES: u32 = {a['scratch_bytes']};")
    w(f"pub const NUM_PASOS: usize = {len(a['pasos'])};")
    w("")
    ruta_pesos = f'"/{ident}/pesos-equivalente.bin"'
    w(f"#[cfg_attr(target_arch = \"xtensa\", unsafe(link_section = \".rodata.ny_aot.{nombre_snake}\"))]")
    w(f"pub static PESOS: Alineado16<[u8; {len(a['pesos'])}]> = "
      f"Alineado16(*include_bytes!(concat!(env!(\"NY_AOT_DIR\"), {ruta_pesos})));")
    w("")
    w("fn pesos_i8(ini: usize, len: usize) -> &'static [i8] { como_i8(&PESOS.0[ini..ini + len]) }")
    w("fn pesos_i32(ini: usize, n: usize) -> &'static [i32] { como_i32(&PESOS.0[ini..ini + 4 * n]) }")
    w("")
    # Rangos de los tensores que usa algun paso
    usados = {}
    for p in a["pasos"]:
        for clave in ("tensor_entrada", "tensor_salida", "tensor_entrada2"):
            if clave in p:
                usados[p[clave]] = a["rango"][p[clave]]
    for t in sorted(usados):
        w(rg(f"T{t}", usados[t]))
    w(rg("ENTRADA", a["rango"][a["tensor_entrada"]]))
    w(rg("SALIDA", a["rango"][a["tensor_salida"]]))
    w("")
    # Multiplicadores por canal
    for p in a["pasos"]:
        if p["operador"] in ("CONV_2D", "DEPTHWISE_CONV_2D"):
            k = p["indice"]
            w(f"static M{k}: [i32; {len(p['mult'])}] = {lista(p['mult'])};")
            w(f"static S{k}: [i8; {len(p['shift'])}] = {lista(p['shift'])};")
    w("")
    # Un paso por operador TFLite
    for p in a["pasos"]:
        k, op = p["indice"], p["operador"]
        te, ts = f"T{p['tensor_entrada']}", f"T{p['tensor_salida']}"
        w(f"fn paso_{k}(arena: &mut [u8]) {{ // {op}")
        if op == "QUANTIZE":
            w(f"    let (e, s) = tramos2(arena, {te}, {ts});")
            if p["tipo_entrada"] == "UINT8":
                w(f"    referencia::requantize_u8_s8(e, como_i8_mut(s), {p['mult']}, {p['shift']}, {p['zp_entrada']}, {p['zp_salida']});")
            else:
                w(f"    referencia::requantize_s8_u8(como_i8(e), s, {p['mult']}, {p['shift']}, {p['zp_entrada']}, {p['zp_salida']});")
        elif op == "PAD":
            w(f"    let (e, s) = tramos2(arena, {te}, {ts});")
            ph = p["pad_hw"]
            w(f"    referencia::pad({forma4(p['forma_entrada'])}, como_i8(e), [({ph[0][0]}, {ph[0][1]}), ({ph[1][0]}, {ph[1][1]})], "
              f"{forma4(p['forma_salida'])}, como_i8_mut(s), {p['valor']});")
        elif op in ("CONV_2D", "DEPTHWISE_CONV_2D"):
            w(f"    let (e, s) = tramos2(arena, {te}, {ts});")
            w(f"    let p = Conv {{ stride: ({p['stride'][0]}, {p['stride'][1]}), dilatacion: ({p['dilatacion'][0]}, {p['dilatacion'][1]}), "
              f"pad: ({p['pad_arriba_izq'][0]}, {p['pad_arriba_izq'][1]}), off_entrada: {p['off_entrada']}, "
              f"off_salida: {p['off_salida']}, act: ({p['act'][0]}, {p['act'][1]}), mult: &M{k}, shift: &S{k} }};")
            fw = p["forma_pesos"]
            nw, nb = p["pesos"][1], p["sesgos"][1] // 4
            wexpr = f"pesos_i8({p['pesos'][0]}, {nw})"
            bexpr = f"pesos_i32({p['sesgos'][0]}, {nb})"
            if op == "CONV_2D":
                w(f"    referencia::conv2d(&p, {forma4(p['forma_entrada'])}, como_i8(e), {forma4(fw)}, {wexpr}, {bexpr}, "
                  f"{forma4(p['forma_salida'])}, como_i8_mut(s));")
            else:
                w(f"    referencia::depthwise(&p, {p['dm']}, {forma4(p['forma_entrada'])}, como_i8(e), {forma4(fw)}, {wexpr}, {bexpr}, "
                  f"{forma4(p['forma_salida'])}, como_i8_mut(s));")
        elif op == "MAX_POOL_2D":
            w(f"    let (e, s) = tramos2(arena, {te}, {ts});")
            w(f"    let p = Pool {{ ventana: ({p['ventana'][0]}, {p['ventana'][1]}), stride: ({p['stride'][0]}, {p['stride'][1]}), "
              f"pad: ({p['pad_arriba_izq'][0]}, {p['pad_arriba_izq'][1]}), act: ({p['act'][0]}, {p['act'][1]}) }};")
            w(f"    referencia::max_pool(&p, {forma4(p['forma_entrada'])}, como_i8(e), {forma4(p['forma_salida'])}, como_i8_mut(s));")
        elif op == "ADD":
            w(f"    let (a, b, s) = tramos3(arena, {te}, T{p['tensor_entrada2']}, {ts});")
            w(f"    let p = Add {{ off1: {p['off1']}, off2: {p['off2']}, off_salida: {p['off_salida']}, left_shift: {p['left_shift']}, "
              f"m1: {p['m1'][0]}, s1: {p['m1'][1]}, m2: {p['m2'][0]}, s2: {p['m2'][1]}, mo: {p['mo'][0]}, so: {p['mo'][1]}, "
              f"act: ({p['act'][0]}, {p['act'][1]}) }};")
            w("    referencia::add(&p, como_i8(a), como_i8(b), como_i8_mut(s));")
        elif op == "MEAN":
            w(f"    let (e, s) = tramos2(arena, {te}, {ts});")
            w(f"    let p = Mean {{ zp_entrada: {p['zp_entrada']}, zp_salida: {p['zp_salida']}, mult: {p['mult']}, shift: {p['shift']} }};")
            w(f"    referencia::mean_hw(&p, {forma4(p['forma_entrada'])}, como_i8(e), como_i8_mut(s));")
        elif op == "FULLY_CONNECTED":
            w(f"    let (e, s) = tramos2(arena, {te}, {ts});")
            w(f"    let p = Fc {{ off_entrada: {p['off_entrada']}, off_salida: {p['off_salida']}, "
              f"act: ({p['act'][0]}, {p['act'][1]}), mult: {p['mult']}, shift: {p['shift']} }};")
            w(f"    referencia::fully_connected(&p, como_i8(e), pesos_i8({p['pesos'][0]}, {p['pesos'][1]}), "
              f"pesos_i32({p['sesgos'][0]}, {p['sesgos'][1] // 4}), como_i8_mut(s), {p['profundidad']}, {p['salidas']});")
        elif op == "SOFTMAX":
            w(f"    let (e, s) = tramos2(arena, {te}, {ts});")
            w(f"    let p = Softmax {{ mult_entrada: {p['mult_entrada']}, left_shift_entrada: {p['left_shift_entrada']}, diff_min: {p['diff_min']} }};")
            w(f"    referencia::softmax(&p, {p['filas']}, {p['profundidad']}, como_i8(e), como_i8_mut(s));")
        w("}")
        w("")
    pasos_fn = ", ".join(f"paso_{p['indice']}" for p in a["pasos"])
    w(f"static PASOS: [fn(&mut [u8]); NUM_PASOS] = [{pasos_fn}];")
    w("")
    w("fn comprobar(arena: &[u8]) {")
    w("    assert!(arena.len() >= (ARENA_BYTES + SCRATCH_BYTES) as usize, \"arena insuficiente\");")
    w("    assert!(arena.as_ptr() as usize % 16 == 0, \"arena no alineada a 16 B\");")
    w("}")
    w("")
    w("/// Ejecuta el modelo sobre la arena (entrada ya copiada en `ENTRADA`, salida en `SALIDA`).")
    w("pub fn invocar(arena: &mut [u8]) {")
    w("    comprobar(arena);")
    w("    for paso in PASOS.iter() { paso(arena); }")
    w("}")
    w("")
    w("/// Igual que `invocar`, avisando al perfilador antes y después de cada paso.")
    w("pub fn invocar_perfil(arena: &mut [u8], perfil: &mut dyn Perfil) {")
    w("    comprobar(arena);")
    w("    for (i, paso) in PASOS.iter().enumerate() {")
    w("        perfil.inicio(i as u16);")
    w("        paso(arena);")
    w("        perfil.fin(i as u16);")
    w("    }")
    w("}")
    w("")
    ops = ", ".join(f'"{p["operador"]}"' for p in a["pasos"])
    w(f"static OPERADORES: [&str; NUM_PASOS] = [{ops}];")
    w(f"static FORMA_ENTRADA: [usize; {len(a['forma_entrada'])}] = {lista(a['forma_entrada'])};")
    w(f"static FORMA_SALIDA: [usize; {len(a['forma_salida'])}] = {lista(a['forma_salida'])};")
    w("")
    w("pub static INFO: InfoModelo = InfoModelo {")
    w(f"    nombre: \"{a['contrato']['nombre_dispositivo']}\",")
    w("    variante: \"equivalente\",")
    w(f"    sha256_tflite: {lista(bytes.fromhex(a['sha256_tflite']))},")
    w(f"    sha256_pesos: {lista(bytes.fromhex(a['sha256_pesos']))},")
    w("    arena_bytes: ARENA_BYTES, scratch_bytes: SCRATCH_BYTES,")
    w("    entrada: ENTRADA, salida: SALIDA,")
    w("    forma_entrada: &FORMA_ENTRADA, forma_salida: &FORMA_SALIDA,")
    w(f"    escala_entrada: {a['escala_entrada']!r}, zp_entrada: {a['zp_entrada']},")
    w(f"    escala_salida: {a['escala_salida']!r}, zp_salida: {a['zp_salida']},")
    w("    operadores: &OPERADORES,")
    w("};")
    w("")
    w("pub static ENTRADA_MODELO: EntradaModelo = EntradaModelo { info: &INFO, invocar, invocar_perfil };")
    return "\n".join(L) + "\n"


# --------------------------------------------------------------------------------------------------
# Manifiesto
# --------------------------------------------------------------------------------------------------
def git_ultimo_commit(ruta):
    try:
        r = subprocess.run(["git", "log", "-1", "--format=%H", "--", str(ruta)], cwd=ruta.parent,
                           capture_output=True, text=True, check=True)
        return r.stdout.strip() or None
    except Exception:
        return None


def manifiesto(a, pre, sha_rs):
    pasos = []
    for p in a["pasos"]:
        q = {k: v for k, v in p.items()}
        pasos.append(q)
    script = Path(__file__).resolve()
    return dict(
        modelo=a["ident"], variante="equivalente", nombre_dispositivo=a["contrato"]["nombre_dispositivo"],
        tflite=dict(ruta=a["contrato"]["ruta"], sha256=a["sha256_tflite"], bytes=a["bytes_tflite"]),
        pesos=dict(archivo="pesos-equivalente.bin", sha256=a["sha256_pesos"], bytes=len(a["pesos"]), alineacion=16),
        codigo=dict(archivo="equivalente.rs", sha256=sha_rs),
        generador=dict(nombre="scripts/fase2/generar_aot.py", version=VERSION_GENERADOR,
                       sha256_script=sha256_bytes(script.read_bytes()), commit_ultimo_cambio=git_ultimo_commit(script)),
        plan_memoria=dict(planificador="GreedyMemoryPlanner de TFLM (scripts/vision/planificador_tflm.py)",
                          alineacion=16, arena_bytes=a["arena_bytes"], scratch_bytes=a["scratch_bytes"],
                          nota_scratch="los kernels de referencia no usan scratch; el acumulador de MEAN es [i32; C] en la pila",
                          tensores={str(t): dict(ini=o, len=n) for t, (o, n) in sorted(a["rango"].items())}),
        entrada=dict(tensor=a["tensor_entrada"], forma=a["forma_entrada"], tipo=a["tipo_entrada"],
                     escala=a["escala_entrada"], zp=a["zp_entrada"], arena=list(a["rango"][a["tensor_entrada"]])),
        salida=dict(tensor=a["tensor_salida"], forma=a["forma_salida"], tipo=a["tipo_salida"],
                    escala=a["escala_salida"], zp=a["zp_salida"], arena=list(a["rango"][a["tensor_salida"]])),
        precondiciones=pre, pasos=pasos)


def escribir(ruta, datos):
    ruta.write_bytes(datos if isinstance(datos, bytes) else datos.encode("utf-8"))


def generar(lab, contratos, ident, salida, fc_aritmetica="tflm"):
    contrato = cargar_contrato(contratos, ident)
    a = analizar(ident, contrato, lab, fc_aritmetica)
    pre = verificar_precondiciones(a)
    destino = salida / ident
    destino.mkdir(parents=True, exist_ok=True)
    rs = emitir_rs(a, ident.replace("-", "_"))
    escribir(destino / "equivalente.rs", rs)
    escribir(destino / "pesos-equivalente.bin", a["pesos"])
    man = manifiesto(a, pre, sha256_bytes(rs.encode("utf-8")))
    escribir(destino / "manifiesto-equivalente.json",
             json.dumps(man, indent=2, sort_keys=True, ensure_ascii=False) + "\n")
    return dict(modelo=ident, arena_bytes=a["arena_bytes"], pasos=len(a["pasos"]), sha256_pesos=a["sha256_pesos"],
                sha256_rs=man["codigo"]["sha256"])


def generar_optimizada(lab, contratos, ident, salida, fc_aritmetica="tflm"):
    """Variante optimizada (PT3): ver scripts/fase2/generar_aot_optimizada.py. No cambia la salida de la
    equivalente (equivalente.rs y pesos-equivalente.bin quedan idénticos byte a byte)."""
    import generar_aot_optimizada as gopt
    contrato = cargar_contrato(contratos, ident)
    a = analizar(ident, contrato, lab, fc_aritmetica)
    pre = verificar_precondiciones(a)
    try:
        rs, pesos, parcial, cabeza, n_pasos = gopt.generar_optimizada(a, VERSION_GENERADOR, sha256_bytes)
    except gopt.ErrorOpt as e:
        raise ErrorGenerador(f"{ident} (optimizada): {e}")
    destino = salida / ident
    destino.mkdir(parents=True, exist_ok=True)
    escribir(destino / "optimizada.rs", rs)
    escribir(destino / "pesos-optimizada.bin", pesos)
    script = Path(__file__).resolve()
    script_opt = AQUI / "generar_aot_optimizada.py"
    man = dict(
        modelo=ident, variante="optimizada", nombre_dispositivo=contrato["nombre_dispositivo"],
        tflite=dict(ruta=contrato["ruta"], sha256=a["sha256_tflite"], bytes=a["bytes_tflite"]),
        pesos=parcial["pesos"], codigo=dict(archivo="optimizada.rs", sha256=sha256_bytes(rs.encode("utf-8"))),
        generador=dict(nombre="scripts/fase2/generar_aot.py", version=VERSION_GENERADOR,
                       version_optimizada=gopt.VERSION_OPTIMIZADA,
                       sha256_script=sha256_bytes(script.read_bytes()),
                       sha256_script_optimizada=sha256_bytes(script_opt.read_bytes()),
                       commit_ultimo_cambio=git_ultimo_commit(script_opt)),
        plan_memoria=parcial["plan_memoria"],
        entrada=dict(tensor=a["tensor_entrada"], forma=a["forma_entrada"], tipo=a["tipo_entrada"],
                     escala=a["escala_entrada"], zp=a["zp_entrada"]),
        salida=dict(tensor=a["tensor_salida"], forma=a["forma_salida"], tipo=a["tipo_salida"],
                    escala=a["escala_salida"], zp=a["zp_salida"]),
        precondiciones_equivalente=pre, pasos=parcial["pasos"])
    escribir(destino / "manifiesto-optimizada.json", json.dumps(man, indent=2, sort_keys=True, ensure_ascii=False) + "\n")
    return dict(modelo=ident, variante="optimizada", arena_bytes=cabeza, pasos=n_pasos,
                sha256_pesos=parcial["pesos"]["sha256"], sha256_rs=man["codigo"]["sha256"])


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--lab", type=Path, default=Path("D:/investigacion/NEUROYAMS-LAB"))
    ap.add_argument("--contratos", type=Path, default=AQUI.parents[1] / "lab" / "modelos")
    ap.add_argument("--modelos", default=",".join(MODELOS_FASE2))
    ap.add_argument("--variante", choices=["equivalente", "optimizada", "ambas"], default="equivalente")
    ap.add_argument("--salida", type=Path, default=Path(SALIDA_POR_DEFECTO))
    ap.add_argument("--fc-aritmetica", choices=["tflm", "tflite"], default="tflm",
                    help="producto s_in*s_w del multiplicador de FULLY_CONNECTED: double como TFLM (por defecto, "
                         "kernel_util.cc:484-495) o float32 como TFLite v2.15.1 (kernel_util.cc:329-336)")
    a = ap.parse_args()
    resumen = []
    try:
        for ident in [x.strip() for x in a.modelos.split(",") if x.strip()]:
            if a.variante in ("equivalente", "ambas"):
                resumen.append(generar(a.lab, a.contratos, ident, a.salida, a.fc_aritmetica))
            if a.variante in ("optimizada", "ambas"):
                resumen.append(generar_optimizada(a.lab, a.contratos, ident, a.salida, a.fc_aritmetica))
    except ErrorGenerador as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1
    print(json.dumps(resumen, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
