"""Variante optimizada del generador AOT de la Fase II (PT3). La invoca `generar_aot.py --variante optimizada`.

Parte del mismo análisis que la equivalente (`generar_aot.analizar`) y emite, por modelo:
- optimizada.rs: pasos fusionados que llaman a `neuroyams_kernels::optimizado::*` (y a `referencia::mean_hw`);
- pesos-optimizada.bin: pesos reordenados para los carriles (bloques de 16 canales con relleno 0) y sesgos
  plegados `b + o_x * sum(w)`, cada tramo alineado a 16 B;
- manifiesto-optimizada.json: pasos, rutas, fusiones, plan de memoria y **precondiciones verificadas por capa**
  (Lema A por carril con el tramo de QACC, dominio de la recuantización rápida, relleno = -o_x del consumidor...).

Fusiones (diseño §5): PAD → consumidor (O5), QUANTIZE final → SOFTMAX o FULLY_CONNECTED (O9). La QUANTIZE de la
entrada se ejecuta como `xor 0x80` por palabras. Es determinista; no ejecuta ninguna inferencia.

**v2** (docs/fase2/optimizada-v2.md): las CONV con `nv = kh·⌈kw·cin/16⌉ <= 6` van por `accx_conv`
(`optimizado::conv_accx`) y las DEPTHWISE por `dw_anillo` (`optimizado::dw_anillo`), con parámetros de
recuantización ACCX por canal `[4·b', m, 1 + 2^rs + zp·2^(rs+1), rs + 1]` (Lema 3: exige `rs <= 21` y
`|acc + b'| < 2^29`, que se verifican por capa). Las CONV con `nv > 6` conservan la ruta `pie_conv` de la v1.
"""
import json
import math

import numpy as np

from planificador_tflm import alinear, greedy_tflm
import oraculo_aritmetica as oa

I32_MIN, I32_MAX = -(1 << 31), (1 << 31) - 1
COTA_CARRIL = (1 << 19) - 1
DOS_29 = 1 << 29
DOS_30 = 1 << 30
VERSION_OPTIMIZADA = "2.0.0"
NV_MAX = 6
KH_MAX_ANILLO = 8


class ErrorOpt(Exception):
    pass


def exigir(cond, msg):
    if not cond:
        raise ErrorOpt(msg)


# --------------------------------------------------------------------------------------------------
# Transcripción de SOFTMAX (la misma que neuroyams_kernels::referencia::softmax) para la tabla de O1
# --------------------------------------------------------------------------------------------------
W = oa.envolver32


def _srmbpot(x, e):
    if e > 0:
        thr = (1 << (31 - e)) - 1
        if x > thr:
            return I32_MAX
        if x < -thr:
            return I32_MIN
        return W(x << e)
    if e < 0:
        return oa.rdbpot(x, -e)
    return x


def _rounding_half_sum(a, b):
    s = a + b
    return W(oa.div_trunc(s + (1 if s >= 0 else -1), 2))


def _exp_intervalo(a):
    ct, c13 = 1895147668, 715827883
    x = W(a + (1 << 28))
    x2 = oa.srdhm(x, x)
    x3 = oa.srdhm(x2, x)
    x4 = oa.srdhm(x2, x2)
    x4_4 = _srmbpot(x4, -2)
    t = _srmbpot(W(oa.srdhm(W(x4_4 + x3), c13) + x2), -1)
    return W(ct + oa.srdhm(ct, W(x + t)))


def _exp_neg_f5(a):
    q = 1 << 24
    amq = W((a & (q - 1)) - q)
    r = _exp_intervalo(_srmbpot(amq, 5))
    rem = W(amq - a)
    for e, m in [(-2, 1672461947), (-1, 1302514674), (0, 790015084), (1, 290630308), (2, 39332535),
                 (3, 720401), (4, 242)]:
        if rem & (1 << (26 + e)):
            r = oa.srdhm(r, m)
    return I32_MAX if a == 0 else r


def _uno_entre(a):
    half = _rounding_half_sum(a, I32_MAX)
    x = W(1515870810 + oa.srdhm(half, -1010580540))
    for _ in range(3):
        hx = oa.srdhm(half, x)
        x = W(x + _srmbpot(oa.srdhm(x, W((1 << 29) - hx)), 2))
    return _srmbpot(x, 1)


def _reciproco(x):
    u = x & 0xFFFFFFFF
    hpo = 32 - u.bit_length()
    return _uno_entre(W(((u << (hpo & 31)) & 0xFFFFFFFF) - (1 << 31))), 12 - hpo


def softmax_ref(mult, ls, dmin, fila):
    mx = max(fila)
    suma = 0
    for v in fila:
        d = v - mx
        if d >= dmin:
            suma = W(suma + _srmbpot(_exp_neg_f5(oa.mbqm_mayor(d, mult, ls)), -12))
    esc, nbou = _reciproco(suma)
    ex = nbou + 31 - 8
    assert 0 <= ex <= 31
    out = []
    for v in fila:
        d = v - mx
        if d >= dmin:
            u = oa.rdbpot(oa.srdhm(esc, _exp_neg_f5(oa.mbqm_mayor(d, mult, ls))), ex)
            out.append(max(-128, min(127, W(u - 128))))
        else:
            out.append(-128)
    return out


def tabla_softmax2(p):
    """T[d] = (salida del máximo, salida del otro) en uint8 (QUANTIZE fusionada: ^0x80)."""
    t = []
    for d in range(256):
        a, b = softmax_ref(p["mult_entrada"], p["left_shift_entrada"], p["diff_min"], [127, 127 - d])
        t.append(((a & 0xFF) ^ 0x80, (b & 0xFF) ^ 0x80))
    return t


# --------------------------------------------------------------------------------------------------
# Lema A por carril
# --------------------------------------------------------------------------------------------------
def tramo_maximo(mat):
    """Mayor L <= términos con 128 * sum|w| <= 2^19 - 1 en toda ventana de L términos de todo canal
    (la misma búsqueda que `optimizado::autoprueba::tramo_maximo`)."""
    a = np.abs(mat.astype(np.int64))
    cs = np.concatenate([np.zeros((a.shape[0], 1), np.int64), np.cumsum(a, axis=1)], axis=1)
    terminos = a.shape[1]

    def cabe(l):
        if l == 0:
            return True
        return int((128 * (cs[:, l:] - cs[:, :-l])).max()) <= COTA_CARRIL

    lo, hi = 0, terminos
    while lo < hi:
        m = (lo + hi + 1) // 2
        if cabe(m):
            lo = m
        else:
            hi = m - 1
    return lo


# --------------------------------------------------------------------------------------------------
# Pasos fusionados
# --------------------------------------------------------------------------------------------------
def construir_pasos(a, datos_pesos):
    """Devuelve la lista de pasos optimizados (dicts) a partir de los pasos de `analizar`."""
    pasos = a["pasos"]
    consumidores = {}
    for p in pasos:
        consumidores.setdefault(p["tensor_entrada"], []).append(p["indice"])
        if p["operador"] == "ADD":
            consumidores.setdefault(p["tensor_entrada2"], []).append(p["indice"])
    por_indice = {p["indice"]: p for p in pasos}
    fusionados = set()
    pad_de = {}        # índice del consumidor -> paso PAD fusionado
    quant_final = {}   # índice del productor -> paso QUANTIZE fusionado
    for p in pasos:
        if p["operador"] == "PAD":
            cons = consumidores.get(p["tensor_salida"], [])
            exigir(len(cons) == 1, f"PAD {p['indice']}: {len(cons)} consumidores")
            c = por_indice[cons[0]]
            exigir(c["operador"] in ("CONV_2D", "DEPTHWISE_CONV_2D"), f"PAD {p['indice']}: consumidor {c['operador']}")
            exigir(p["tensor_salida"] != a["tensor_salida"], "PAD como salida del modelo")
            pad_de[c["indice"]] = p
            fusionados.add(p["indice"])
        if p["operador"] == "QUANTIZE" and p["tipo_entrada"] == "INT8":
            prod = [q for q in pasos if q["tensor_salida"] == p["tensor_entrada"]]
            exigir(len(prod) == 1 and prod[0]["operador"] in ("SOFTMAX", "FULLY_CONNECTED"),
                   "QUANTIZE final sin productor fusionable")
            exigir(consumidores.get(p["tensor_entrada"], []) == [p["indice"]], "QUANTIZE final: más consumidores")
            exigir(p["es_xor_0x80"] and p["zp_entrada"] - p["zp_salida"] == -128, "QUANTIZE final no es ^0x80")
            quant_final[prod[0]["indice"]] = p
            fusionados.add(p["indice"])

    out = []
    for p in pasos:
        k, op = p["indice"], p["operador"]
        if k in fusionados:
            continue
        q = dict(indices=[k], operador=op, tensor_entrada=p["tensor_entrada"], tensor_salida=p["tensor_salida"],
                 forma_entrada=p["forma_entrada"], forma_salida=p["forma_salida"], precondiciones={})
        pre = q["precondiciones"]
        if op == "QUANTIZE":
            exigir(p["es_xor_0x80"] and p["tipo_entrada"] == "UINT8", "QUANTIZE de entrada no es ^0x80")
            q.update(ruta="quantize_xor80_palabras")
            pre.update(misma_escala_y_dzp_128=True)
        elif op in ("CONV_2D", "DEPTHWISE_CONV_2D"):
            pad_previo = pad_de.get(k)
            pt, pl = p["pad_arriba_izq"]
            fe = p["forma_entrada"]
            if pad_previo is not None:
                q["indices"] = [pad_previo["indice"], k]
                q["operador"] = "PAD+" + op
                q["tensor_entrada"] = pad_previo["tensor_entrada"]
                fe = pad_previo["forma_entrada"]
                q["forma_entrada"] = fe
                (pa, _), (pi, _) = pad_previo["pad_hw"]
                pt, pl = pt + pa, pl + pi
                exigir(pad_previo["valor"] == -p["off_entrada"], f"paso {k}: relleno del PAD != -o_x")
                exigir(pad_previo["escala_entrada"] == pad_previo["escala_salida"]
                       and pad_previo["zp_entrada"] == pad_previo["zp_salida"], f"PAD {pad_previo['indice']}: cuantización")
                pre.update(pad_fusionado=pad_previo["indice"], valor_relleno=pad_previo["valor"],
                           relleno_igual_menos_o_x=True)
            exigir(p["dilatacion"] == [1, 1], f"paso {k}: dilatación")
            exigir(fe[0] == 1, f"paso {k}: batch")
            o_x = p["off_entrada"]
            exigir(-128 <= -o_x <= 127, f"paso {k}: -o_x fuera de int8")
            shifts, mults = p["shift"], p["mult"]
            exigir(all(-31 <= s <= -1 for s in shifts), f"paso {k}: shift fuera de [-31, -1]")
            exigir(all((1 << 30) <= m < (1 << 31) for m in mults), f"paso {k}: multiplicador fuera de [2^30, 2^31)")
            wd = np.frombuffer(datos_pesos[p["pesos"][0]:p["pesos"][0] + p["pesos"][1]], dtype=np.int8)
            bd = np.frombuffer(datos_pesos[p["sesgos"][0]:p["sesgos"][0] + p["sesgos"][1]], dtype="<i4").astype(np.int64)
            fw = p["forma_pesos"]
            kh, kw = p["kernel"]
            fs = p["forma_salida"]
            if op == "CONV_2D":
                cout, cin = fw[0], fw[3]
                terminos = kh * kw * cin
                mat = wd.astype(np.int64).reshape(cout, terminos)
                nseg = math.ceil(kw * cin / 16)
                nv = kh * nseg
                if nv <= NV_MAX:
                    # v2: [oc][fila][segmento][16], ceros fuera de kw·cin.
                    emp = np.zeros((cout, kh, nseg * 16), np.int8)
                    emp[:, :, :kw * cin] = wd.reshape(cout, kh, kw * cin)
                    modo = "filas" if (pt, pl) != (0, 0) or (kh, kw) != (1, 1) else "directo"
                    q.update(ruta="accx_conv", nv=int(nv), nseg=int(nseg), modo=modo, terminos=int(terminos))
                    pre.update(nv_le_6=True, terminos=int(terminos))
                else:
                    bloques = math.ceil(cout / 16)
                    emp = np.zeros((bloques, terminos, 16), np.int8)
                    for oc in range(cout):
                        emp[oc // 16, :, oc % 16] = mat[oc]
                    tramo = tramo_maximo(mat)
                    exigir(tramo >= 1, f"paso {k}: tramo 0")
                    q.update(ruta="pie_conv", tramo=int(tramo), terminos=int(terminos))
                    pre.update(lema_a_carril_tramo=int(tramo), terminos=int(terminos),
                               volcados_por_bloque=int(math.ceil(terminos / tramo)))
            else:
                exigir(p["dm"] == 1, f"paso {k}: multiplicador de profundidad {p['dm']}")
                cout = fw[3]
                tomas = kh * kw
                exigir(tomas <= 31, f"paso {k}: {tomas} tomas > 31")
                exigir(kh <= KH_MAX_ANILLO, f"paso {k}: kh = {kh} > {KH_MAX_ANILLO}")
                mat = wd.astype(np.int64).reshape(tomas, cout).T
                bloques = math.ceil(cout / 16)
                # v2: [bloque][toma][16], ceros en los canales de relleno.
                emp = np.zeros((bloques, tomas, 16), np.int8)
                w2 = wd.reshape(tomas, cout)
                for c in range(cout):
                    emp[c // 16, :, c % 16] = w2[:, c]
                q.update(ruta="dw_anillo")
                pre.update(tomas=tomas, cota_carril_tomas=tomas * 128 * 128, tomas_le_31=True, kh_le_8=True)
            plegado = bd + o_x * mat.sum(axis=1)
            exigir(np.abs(plegado).max() <= I32_MAX, f"paso {k}: sesgo plegado no cabe en int32")
            cota = int((128 * np.abs(mat).sum(axis=1) + np.abs(plegado)).max())
            exigir(cota < DOS_30, f"paso {k}: |acc + b'| puede llegar a 2^30")
            ancho_rel = (fs[2] - 1) * p["stride"][1] + kw
            alto_rel = (fs[1] - 1) * p["stride"][0] + kh
            copia = (pt, pl) != (0, 0) or ancho_rel > fe[2] or alto_rel > fe[1]
            if q["ruta"] in ("accx_conv", "dw_anillo"):
                # Recuantización ACCX (Lema 3): rs en [1, 21], |acc + b'| < 2^29, zp de salida en int8.
                zp_s = p["off_salida"]
                exigir(all(1 <= -sh <= 21 for sh in shifts), f"paso {k}: rs fuera de [1, 21] (ACCX)")
                exigir(cota < DOS_29, f"paso {k}: |acc + b'| puede llegar a 2^29 (ACCX)")
                exigir(-128 <= zp_s <= 127, f"paso {k}: zp de salida fuera de int8")
                params = []
                for c in range(len(mults)):
                    rs = -shifts[c]
                    params.append([4 * int(plegado[c]), int(mults[c]), 1 + (1 << rs) + zp_s * (1 << (rs + 1)), rs + 1])
                    exigir(all(I32_MIN <= v <= I32_MAX for v in params[-1]), f"paso {k}: parámetro ACCX fuera de int32")
                q["params_accx"] = params
                pre.update(rs_le_21=True, cota_menor_2e29=True, zp_salida_int8=True)
            if q["ruta"] == "accx_conv":
                if q["modo"] == "filas":
                    l_fila = math.ceil(((fs[2] - 1) * p["stride"][1] * fe[3] + 16 * q["nseg"] + 16) / 16) * 16
                    scratch = kh * l_fila + 15
                else:
                    scratch = 0
            elif op == "CONV_2D":
                scratch = kh * ancho_rel * fe[3] if copia else 0
            else:
                c16 = math.ceil(fe[3] / 16) * 16
                scratch = kh * ancho_rel * c16 + 15
            q.update(kernel=[kh, kw], stride=p["stride"], pad=[pt, pl], off_entrada=o_x, off_salida=p["off_salida"],
                     act=p["act"], mult=mults, rs=[-s for s in shifts], pesos_emp=emp.tobytes(),
                     scratch=int(scratch), cota_acumulador_plegado=cota)
            if q["ruta"] in ("pie_conv", "pie_dw"):
                q["sesgo_plegado"] = plegado.astype("<i4").tobytes()
            pre.update(shift_en_m31_m1=True, mult_en_2e30_2e31=True, menos_o_x_en_int8=True,
                       cota_acumulador_plegado=cota, cota_menor_2e30=True, dilatacion_1=True)
        elif op == "MAX_POOL_2D":
            fe = p["forma_entrada"]
            c, w = fe[3], fe[2]
            ok = (p["ventana"] == [2, 2] and p["stride"] == [2, 2] and p["padding"] == "VALID" and
                  p["act"] == [-128, 127] and c <= 8 and (2 * c) % 4 == 0 and (w * c) % 4 == 0)
            q.update(ruta="maxpool_swar" if ok else "referencia", ventana=p["ventana"], stride=p["stride"],
                     pad_arriba_izq=p["pad_arriba_izq"], act=p["act"])
            pre.update(swar_2x2_valid_act_completa_alineado=ok)
        elif op == "MEAN":
            q.update(ruta="referencia", zp_entrada=p["zp_entrada"], zp_salida=p["zp_salida"], mult=p["mult"],
                     shift=p["shift"])
        elif op == "FULLY_CONNECTED":
            exigir(-31 <= p["shift"] <= -1 and (1 << 30) <= p["mult"] < (1 << 31), f"paso {k}: FC fuera de dominio")
            wd = np.frombuffer(datos_pesos[p["pesos"][0]:p["pesos"][0] + p["pesos"][1]], dtype=np.int8)
            bd = np.frombuffer(datos_pesos[p["sesgos"][0]:p["sesgos"][0] + p["sesgos"][1]], dtype="<i4").astype(np.int64)
            mat = wd.astype(np.int64).reshape(p["salidas"], p["profundidad"])
            plegado = bd + p["off_entrada"] * mat.sum(axis=1)
            cota = int((128 * np.abs(mat).sum(axis=1) + np.abs(plegado)).max())
            exigir(cota < DOS_30, f"paso {k}: FC cota")
            xor = k in quant_final
            if xor:
                qf = quant_final[k]
                q["indices"] = [k, qf["indice"]]
                q["operador"] = "FULLY_CONNECTED+QUANTIZE"
                q["tensor_salida"] = qf["tensor_salida"]
            q.update(ruta="fc_plegado", profundidad=p["profundidad"], salidas=p["salidas"], mult=p["mult"],
                     rs=-p["shift"], off_salida=p["off_salida"], act=p["act"], xor_salida=xor,
                     pesos_emp=wd.tobytes(), sesgo_plegado=plegado.astype("<i4").tobytes())
            pre.update(cota_acumulador_plegado=cota, cota_menor_2e30=True, quantize_fusionada=xor)
        elif op == "ADD":
            t1, t2 = [], []
            for i in range(256):
                x = i - 256 if i >= 128 else i
                t1.append(oa.mbqm_menor(W((x + p["off1"]) << p["left_shift"]), p["m1"][0], p["m1"][1]))
                t2.append(oa.mbqm_menor(W((x + p["off2"]) << p["left_shift"]), p["m2"][0], p["m2"][1]))
            exigir(max(abs(v) for v in t1) + max(abs(v) for v in t2) < DOS_29, f"paso {k}: tablas de ADD")
            mo, so = p["mo"]
            exigir((1 << 30) <= mo < (1 << 31) and -31 <= so <= 0, f"paso {k}: multiplicador de salida de ADD")
            q.update(ruta="add_tablas", tensor_entrada2=p["tensor_entrada2"], t1=t1, t2=t2, mo=mo, rs_o=-so,
                     off_salida=p["off_salida"], act=p["act"])
            pre.update(tablas_suma_menor_2e29=True, mo_en_2e30_2e31=True)
        elif op == "SOFTMAX":
            exigir(k in quant_final and p["profundidad"] == 2 and p["filas"] == 1, f"paso {k}: SOFTMAX no fusionable")
            qf = quant_final[k]
            q["indices"] = [k, qf["indice"]]
            q["operador"] = "SOFTMAX+QUANTIZE"
            q["tensor_salida"] = qf["tensor_salida"]
            q.update(ruta="softmax2_tabla", tabla=tabla_softmax2(p), mult_entrada=p["mult_entrada"],
                     left_shift_entrada=p["left_shift_entrada"], diff_min=p["diff_min"])
            pre.update(profundidad_2=True, quantize_fusionada=True)
        else:
            raise ErrorOpt(f"operador {op} sin ruta optimizada")
        out.append(q)
    return out


def plan_memoria(a, pasos):
    """GreedyMemoryPlanner de TFLM sobre el grafo fusionado, con el scratch de cada paso como pseudotensor."""
    n = len(pasos)
    vida = {}
    tam = {}
    for t in (a["tensor_entrada"],):
        vida[t] = [0, 0]
    for j, q in enumerate(pasos):
        amb = j + 1
        for clave in ("tensor_entrada", "tensor_entrada2"):
            if clave in q:
                vida[q[clave]][1] = amb
        t = q["tensor_salida"]
        vida.setdefault(t, [amb, amb])[1] = amb
    vida[a["tensor_salida"]][1] = n
    for t in vida:
        tam[t] = a["rango"][t][1]
    ids = sorted(vida)
    bufs = [(alinear(tam[t]), vida[t][0], vida[t][1]) for t in ids]
    sc = [(j, q["scratch"]) for j, q in enumerate(pasos) if q.get("scratch", 0) > 0]
    bufs += [(alinear(s), j + 1, j + 1) for j, s in sc]
    cabeza, offs = greedy_tflm([b[0] for b in bufs], [b[1] for b in bufs], [b[2] for b in bufs])
    rango = {t: (offs[i], tam[t]) for i, t in enumerate(ids)}
    rango_sc = {j: (offs[len(ids) + i], s) for i, (j, s) in enumerate(sc)}
    return int(cabeza), rango, rango_sc


# --------------------------------------------------------------------------------------------------
# Emisión
# --------------------------------------------------------------------------------------------------
def _lista(v):
    return "[" + ", ".join(str(int(x)) for x in v) + "]"


def _forma4(f):
    assert len(f) == 4 and all(0 < d < 65536 for d in f), f
    return f"Forma {{ n: {f[0]}, h: {f[1]}, w: {f[2]}, c: {f[3]} }}"


def generar_optimizada(a, version, sha256_bytes):
    """Devuelve (rs, pesos, manifiesto_parcial)."""
    pasos = construir_pasos(a, a["pesos"])
    blob = bytearray()

    def agregar(b):
        while len(blob) % 16:
            blob.append(0)
        ini = len(blob)
        blob.extend(b)
        return ini, len(b)

    for q in pasos:
        if "pesos_emp" in q:
            q["tramo_pesos"] = agregar(q.pop("pesos_emp"))
        if "sesgo_plegado" in q:
            q["tramo_sesgo"] = agregar(q.pop("sesgo_plegado"))
    while len(blob) % 16:
        blob.append(0)
    pesos = bytes(blob)
    cabeza, rango, rango_sc = plan_memoria(a, pasos)
    ident = a["ident"]
    L = []
    w = L.append
    w(f"// Código generado por scripts/fase2/generar_aot.py v{version} (variante optimizada {VERSION_OPTIMIZADA}). NO EDITAR A MANO.")
    w(f"// Modelo: {ident}. SHA-256 del .tflite: {a['sha256_tflite']}")
    w(f"// SHA-256 de los pesos optimizados: {sha256_bytes(pesos)}")
    w("// Kernels: neuroyams_kernels::optimizado (carriles PIE con la característica `pie`, modelo portable si no).")
    w("// Plan de memoria: GreedyMemoryPlanner de TFLM sobre el grafo fusionado, con el scratch como pseudotensor.")
    w("#[allow(unused_imports)]")
    w("use crate::{como_i32, como_i8, como_i8_mut, tramos2, tramos3, tramos2s, Alineado16, EntradaModelo, InfoModelo, Perfil, Rango};")
    w("#[allow(unused_imports)]")
    w("use neuroyams_kernels::{optimizado, referencia, Forma, Mean};")
    w("")
    w(f"pub const ARENA_BYTES: u32 = {cabeza};")
    w("pub const SCRATCH_BYTES: u32 = 0; // el scratch está dentro de ARENA_BYTES (pseudotensores del plan)")
    w(f"pub const NUM_PASOS: usize = {len(pasos)};")
    w(f"/// Versión de la variante optimizada (rutas v2: accx_conv y dw_anillo).")
    w(f"pub const VERSION_OPTIMIZADA: &str = \"{VERSION_OPTIMIZADA}\";")
    w("")
    snake = ident.replace("-", "_")
    w(f"#[cfg_attr(target_arch = \"xtensa\", unsafe(link_section = \".rodata.ny_aot_opt.{snake}\"))]")
    w(f"pub static PESOS: Alineado16<[u8; {len(pesos)}]> = "
      f"Alineado16(*include_bytes!(concat!(env!(\"NY_AOT_DIR\"), \"/{ident}/pesos-optimizada.bin\")));")
    w("")
    w("#[allow(dead_code)]")
    w("fn pesos_i8(ini: usize, len: usize) -> &'static [i8] { como_i8(&PESOS.0[ini..ini + len]) }")
    w("#[allow(dead_code)]")
    w("fn pesos_i32(ini: usize, n: usize) -> &'static [i32] { como_i32(&PESOS.0[ini..ini + 4 * n]) }")
    w("")
    for t in sorted(rango):
        w(f"const T{t}: Rango = Rango {{ ini: {rango[t][0]}, len: {rango[t][1]} }};")
    for j in sorted(rango_sc):
        w(f"const SC{j}: Rango = Rango {{ ini: {rango_sc[j][0]}, len: {rango_sc[j][1]} }};")
    w(f"const ENTRADA: Rango = T{a['tensor_entrada']};")
    w(f"const SALIDA: Rango = T{a['tensor_salida']};")
    w("")
    for j, q in enumerate(pasos):
        if q["ruta"] in ("pie_conv", "pie_dw"):
            w(f"static M{j}: [i32; {len(q['mult'])}] = {_lista(q['mult'])};")
            w(f"static RS{j}: [u8; {len(q['rs'])}] = {_lista(q['rs'])};")
        elif q["ruta"] in ("accx_conv", "dw_anillo"):
            w(f"static PK{j}: [[i32; 4]; {len(q['params_accx'])}] = [" + ", ".join(_lista(v) for v in q["params_accx"]) + "];")
        elif q["ruta"] == "add_tablas":
            w(f"pub static T1_{j}: [i32; 256] = {_lista(q['t1'])};")
            w(f"pub static T2_{j}: [i32; 256] = {_lista(q['t2'])};")
        elif q["ruta"] == "softmax2_tabla":
            w(f"pub static TABLA_SOFTMAX_{j}: [[u8; 2]; 256] = [" + ", ".join(f"[{x}, {y}]" for x, y in q["tabla"]) + "];")
    # Acceso uniforme a las tablas para las pruebas exhaustivas del host (índice del paso TFLite, tablas).
    sm = [j for j, q in enumerate(pasos) if q["ruta"] == "softmax2_tabla"]
    w("/// Tabla de SOFTMAX de 2 clases (si existe) e índice TFLite del SOFTMAX.")
    if sm:
        w(f"pub static TABLA_SOFTMAX: Option<(usize, &[[u8; 2]; 256])> = Some(({pasos[sm[0]]['indices'][0]}, &TABLA_SOFTMAX_{sm[0]}));")
    else:
        w("pub static TABLA_SOFTMAX: Option<(usize, &[[u8; 2]; 256])> = None;")
    ad = [j for j, q in enumerate(pasos) if q["ruta"] == "add_tablas"]
    w("/// Tablas de cada ADD: (índice TFLite, t1, t2).")
    w(f"pub static TABLAS_ADD: [(usize, &[i32; 256], &[i32; 256]); {len(ad)}] = ["
      + ", ".join(f"({pasos[j]['indices'][0]}, &T1_{j}, &T2_{j})" for j in ad) + "];")
    w("")
    for j, q in enumerate(pasos):
        te, ts = f"T{q['tensor_entrada']}", f"T{q['tensor_salida']}"
        ruta = q["ruta"]
        w(f"fn paso_{j}(arena: &mut [u8]) {{ // {q['operador']} (TFLite {q['indices']}), ruta {ruta}")
        fe, fs = _forma4(q["forma_entrada"]) if len(q["forma_entrada"]) == 4 else None, \
            _forma4(q["forma_salida"]) if len(q["forma_salida"]) == 4 else None
        if ruta == "quantize_xor80_palabras":
            w(f"    let (e, s) = tramos2(arena, {te}, {ts});")
            w("    optimizado::quantize::xor80(como_i8(e), como_i8_mut(s));")
        elif ruta in ("pie_conv", "pie_dw"):
            pw, pb = q["tramo_pesos"], q["tramo_sesgo"]
            n = q["forma_salida"][3]
            if q["scratch"] > 0:
                w(f"    let (e, s, sc) = tramos2s(arena, {te}, {ts}, SC{j});")
                scx = "como_i8_mut(sc)"
            else:
                w(f"    let (e, s) = tramos2(arena, {te}, {ts});")
                scx = "&mut []"
            comun = (f"kernel: ({q['kernel'][0]}, {q['kernel'][1]}), stride: ({q['stride'][0]}, {q['stride'][1]}), "
                     f"pad: ({q['pad'][0]}, {q['pad'][1]}), off_entrada: {q['off_entrada']}, off_salida: {q['off_salida']}, "
                     f"act: ({q['act'][0]}, {q['act'][1]}), mult: &M{j}, rs: &RS{j}, sesgo: pesos_i32({pb[0]}, {n}), "
                     f"pesos: pesos_i8({pw[0]}, {pw[1]})")
            if ruta == "pie_conv":
                w(f"    let p = optimizado::conv::ConvOpt {{ {comun}, tramo: {q['tramo']} }};")
                w(f"    optimizado::conv::conv(&mut optimizado::carriles_por_defecto(), &p, {fe}, como_i8(e), {fs}, como_i8_mut(s), {scx});")
            else:
                w(f"    let p = optimizado::dw::DwOpt {{ {comun} }};")
                w(f"    optimizado::dw::dw(&mut optimizado::carriles_por_defecto(), &p, {fe}, como_i8(e), {fs}, como_i8_mut(s), {scx});")
        elif ruta in ("accx_conv", "dw_anillo"):
            pw = q["tramo_pesos"]
            if q["scratch"] > 0:
                w(f"    let (e, s, sc) = tramos2s(arena, {te}, {ts}, SC{j});")
                scx = "como_i8_mut(sc)"
            else:
                w(f"    let (e, s) = tramos2(arena, {te}, {ts});")
                scx = "&mut []"
            comun = (f"kernel: ({q['kernel'][0]}, {q['kernel'][1]}), stride: ({q['stride'][0]}, {q['stride'][1]}), "
                     f"pad: ({q['pad'][0]}, {q['pad'][1]}), off_entrada: {q['off_entrada']}, "
                     f"act: ({q['act'][0]}, {q['act'][1]}), params: &PK{j}, pesos: pesos_i8({pw[0]}, {pw[1]})")
            if ruta == "accx_conv":
                w(f"    let p = optimizado::conv_accx::ConvAccx {{ {comun} }};")
                w(f"    optimizado::conv_accx::conv_accx(&mut optimizado::accx_por_defecto(), &p, {fe}, como_i8(e), {fs}, como_i8_mut(s), {scx});")
            else:
                w(f"    let p = optimizado::dw_anillo::DwAnillo {{ {comun} }};")
                w(f"    optimizado::dw_anillo::dw_anillo(&mut optimizado::carriles_por_defecto(), &p, {fe}, como_i8(e), {fs}, como_i8_mut(s), {scx});")
        elif ruta == "maxpool_swar":
            w(f"    let (e, s) = tramos2(arena, {te}, {ts});")
            w(f"    optimizado::pool::max_pool_2x2({fe}, como_i8(e), {fs}, como_i8_mut(s));")
        elif ruta == "referencia" and q["operador"] == "MAX_POOL_2D":
            w(f"    let (e, s) = tramos2(arena, {te}, {ts});")
            w(f"    let p = neuroyams_kernels::Pool {{ ventana: ({q['ventana'][0]}, {q['ventana'][1]}), stride: ({q['stride'][0]}, {q['stride'][1]}), "
              f"pad: ({q['pad_arriba_izq'][0]}, {q['pad_arriba_izq'][1]}), act: ({q['act'][0]}, {q['act'][1]}) }};")
            w(f"    referencia::max_pool(&p, {fe}, como_i8(e), {fs}, como_i8_mut(s));")
        elif ruta == "referencia" and q["operador"] == "MEAN":
            w(f"    let (e, s) = tramos2(arena, {te}, {ts});")
            w(f"    let p = Mean {{ zp_entrada: {q['zp_entrada']}, zp_salida: {q['zp_salida']}, mult: {q['mult']}, shift: {q['shift']} }};")
            w(f"    referencia::mean_hw(&p, {fe}, como_i8(e), como_i8_mut(s));")
        elif ruta == "fc_plegado":
            pw, pb = q["tramo_pesos"], q["tramo_sesgo"]
            w(f"    let (e, s) = tramos2(arena, {te}, {ts});")
            w(f"    let p = optimizado::fc::FcOpt {{ mult: {q['mult']}, rs: {q['rs']}, off_salida: {q['off_salida']}, "
              f"act: ({q['act'][0]}, {q['act'][1]}), sesgo: pesos_i32({pb[0]}, {q['salidas']}), xor_salida: {str(q['xor_salida']).lower()} }};")
            w(f"    optimizado::fc::fc(&p, como_i8(e), pesos_i8({pw[0]}, {pw[1]}), como_i8_mut(s), {q['profundidad']}, {q['salidas']});")
        elif ruta == "add_tablas":
            w(f"    let (a, b, s) = tramos3(arena, {te}, T{q['tensor_entrada2']}, {ts});")
            w(f"    let p = optimizado::add::AddOpt {{ t1: &T1_{j}, t2: &T2_{j}, mo: {q['mo']}, rs_o: {q['rs_o']}, "
              f"off_salida: {q['off_salida']}, act: ({q['act'][0]}, {q['act'][1]}) }};")
            w("    optimizado::add::add(&p, como_i8(a), como_i8(b), como_i8_mut(s));")
        elif ruta == "softmax2_tabla":
            w(f"    let (e, s) = tramos2(arena, {te}, {ts});")
            w(f"    optimizado::softmax::softmax2_u8(&TABLA_SOFTMAX_{j}, como_i8(e), s);")
        else:
            raise ErrorOpt(f"ruta {ruta} sin emisión")
        w("}")
        w("")
    w(f"static PASOS: [fn(&mut [u8]); NUM_PASOS] = [{', '.join(f'paso_{j}' for j in range(len(pasos)))}];")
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
    w(f"static OPERADORES: [&str; NUM_PASOS] = [{', '.join(chr(34) + q['operador'] + chr(34) for q in pasos)}];")
    w(f"static FORMA_ENTRADA: [usize; {len(a['forma_entrada'])}] = {_lista(a['forma_entrada'])};")
    w(f"static FORMA_SALIDA: [usize; {len(a['forma_salida'])}] = {_lista(a['forma_salida'])};")
    w("")
    w("pub static INFO: InfoModelo = InfoModelo {")
    w(f"    nombre: \"{a['contrato']['nombre_dispositivo']}\",")
    w("    variante: \"optimizada\",")
    w(f"    sha256_tflite: {_lista(bytes.fromhex(a['sha256_tflite']))},")
    w(f"    sha256_pesos: {_lista(bytes.fromhex(sha256_bytes(pesos)))},")
    w("    arena_bytes: ARENA_BYTES, scratch_bytes: SCRATCH_BYTES,")
    w("    entrada: ENTRADA, salida: SALIDA,")
    w("    forma_entrada: &FORMA_ENTRADA, forma_salida: &FORMA_SALIDA,")
    w(f"    escala_entrada: {a['escala_entrada']!r}, zp_entrada: {a['zp_entrada']},")
    w(f"    escala_salida: {a['escala_salida']!r}, zp_salida: {a['zp_salida']},")
    w("    operadores: &OPERADORES,")
    w("};")
    w("")
    w("pub static ENTRADA_MODELO: EntradaModelo = EntradaModelo { info: &INFO, invocar, invocar_perfil };")
    rs = "\n".join(L) + "\n"

    man_pasos = []
    for j, q in enumerate(pasos):
        m = {k: v for k, v in q.items() if k not in ("t1", "t2", "tabla")}
        m["paso"] = j
        m["arena_entrada"] = list(rango[q["tensor_entrada"]])
        if "tensor_entrada2" in q:
            m["arena_entrada2"] = list(rango[q["tensor_entrada2"]])
        m["arena_salida"] = list(rango[q["tensor_salida"]])
        if j in rango_sc:
            m["arena_scratch"] = list(rango_sc[j])
        for clave in ("tramo_pesos", "tramo_sesgo"):
            if clave in m:
                m[clave] = list(m[clave])
        man_pasos.append(m)
    parcial = dict(
        pesos=dict(archivo="pesos-optimizada.bin", sha256=sha256_bytes(pesos), bytes=len(pesos), alineacion=16),
        plan_memoria=dict(planificador="GreedyMemoryPlanner de TFLM sobre el grafo fusionado; scratch como "
                                       "pseudotensor de un paso", alineacion=16, arena_bytes=cabeza, scratch_bytes=0,
                          tensores={str(t): dict(ini=o, len=n) for t, (o, n) in sorted(rango.items())},
                          scratch={str(j): dict(ini=o, len=n) for j, (o, n) in sorted(rango_sc.items())}),
        pasos=man_pasos)
    return rs, pesos, parcial, cabeza, len(pasos)
