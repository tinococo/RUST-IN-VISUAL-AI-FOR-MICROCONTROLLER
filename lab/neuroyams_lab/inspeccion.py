"""Análisis por capa (sección 6). Nada se inventa: sin activaciones no hay valores."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from .preprocesado import LIMITES, dequantizar

NO_DISPONIBLE = "no disponible en este motor"
# Operadores que conservan el campo receptivo (operan elemento a elemento o combinan ramas).
_TRANSPARENTES = {"ADD", "SUB", "MUL", "RELU", "RELU6", "RELU_N1_TO_1", "LEAKY_RELU", "LOGISTIC",
                  "TANH", "HARD_SWISH", "QUANTIZE", "DEQUANTIZE", "PAD", "PADV2", "CONCATENATION"}
_CON_KERNEL = {"CONV_2D", "DEPTHWISE_CONV_2D"}
_POOL = {"AVERAGE_POOL_2D", "MAX_POOL_2D"}


@dataclass
class InfoCapa:
    indice: int
    tipo: str
    entradas: list[dict]
    salidas: list[dict]
    opciones: dict | None = None
    histograma: dict | None = None
    estadisticas_canal: dict | None = None
    saturacion: dict | None = None
    recuantizacion: dict | None = None
    campo_receptivo: dict | None = None
    motivo: str | None = None                  # por qué faltan valores
    motivo_campo_receptivo: str | None = None
    extra: dict = field(default_factory=dict)


def _descr_tensor(t: dict) -> dict:
    esc = t.get("escalas") or []
    return {"indice": t["indice"], "nombre": t["nombre"], "forma": t["forma"], "dtype": t["dtype"],
            "escalas": esc, "puntos_cero": t.get("puntos_cero") or [],
            "dim_cuantizada": t.get("dim_cuantizada", 0), "por_canal": len(esc) > 1}


def _stats(a: np.ndarray) -> dict:
    v = a.reshape(-1, a.shape[-1]) if a.ndim >= 2 else a.reshape(-1, 1)
    f = v.astype(np.float64)
    return {"eje": "canal (último eje)", "n_canales": v.shape[1], "min": f.min(0).tolist(),
            "max": f.max(0).tolist(), "media": f.mean(0).tolist(), "std": f.std(0).tolist()}


def _histograma(a: np.ndarray, dtype: str, bins: int = 64) -> dict:
    if dtype in LIMITES:
        lo, hi = LIMITES[dtype]
        cuentas, bordes = np.histogram(a.ravel(), bins=bins, range=(lo, hi + 1))
    else:
        cuentas, bordes = np.histogram(a.ravel(), bins=bins)
    return {"cuentas": cuentas.tolist(), "bordes": bordes.tolist(), "unidad": "valor del tensor"}


def _saturacion(a: np.ndarray, dtype: str, puntos_cero: list | None = None) -> dict | None:
    """Fracción de valores en los extremos qmin y qmax del dtype.

    Un valor en un extremo no implica desbordamiento. Si el punto cero coincide con
    un extremo (por ejemplo zp = qmin = -128 tras una ReLU fusionada), ese extremo
    representa el 0 real: sus valores son el recorte de la activación y no cuentan
    como saturación. Sin la activación fusionada del operador no se puede separar
    el recorte de ReLU6 en qmax del desbordamiento; `frac_saturada` es entonces una
    cota superior.
    """
    if dtype not in LIMITES:
        return None
    lo, hi = LIMITES[dtype]
    n = a.size
    zps = set(int(z) for z in (puntos_cero or []))
    cero_en_qmin, cero_en_qmax = lo in zps, hi in zps
    en_lo, en_hi = (a == lo), (a == hi)
    sat = (en_lo & (not cero_en_qmin)) | (en_hi & (not cero_en_qmax))
    return {"qmin": lo, "qmax": hi, "frac_qmin": float(en_lo.sum() / n),
            "frac_qmax": float(en_hi.sum() / n), "cero_real_en_qmin": cero_en_qmin,
            "cero_real_en_qmax": cero_en_qmax,
            "frac_saturada": float(sat.sum() / n),
            "nota": "frac_saturada excluye el extremo que representa el 0 real; es una cota "
                    "superior porque no distingue el recorte de la activación fusionada"}


def _recuantizacion(q: np.ndarray, t: dict, ref: np.ndarray) -> dict | None:
    if not t["escalas"] or q.dtype.kind not in "iu" or q.shape != ref.shape:
        return None
    esc, zp = t["escalas"][0], (t["puntos_cero"] or [0])[0]
    err = np.abs(dequantizar(q, esc, zp) - ref.astype(np.float64))
    return {"max": float(err.max()), "media": float(err.mean()), "max_lsb": float(err.max() / esc),
            "escala": esc}


# ---- campo receptivo ----
def _rf_paso(op: dict, tensores: dict, rf: dict):
    """(rf de salida | None, motivo | None) para el operador `op`."""
    nombre, opc = op["op_name"], op.get("opciones")
    if nombre in _CON_KERNEL or nombre in _POOL:
        if not opc:
            return None, "sin opciones del operador (stride, padding, dilatación)"
        e0 = rf.get(op["entradas"][0])
        if e0 is None:
            return None, "la entrada no tiene campo receptivo"
        if nombre in _POOL:
            kh, kw = opc.get("filtro_h"), opc.get("filtro_w")
        else:
            s = tensores[op["entradas"][1]]["forma"]
            kh, kw = s[1], s[2]
        sh, sw = opc.get("stride_h", 1), opc.get("stride_w", 1)
        dh, dw = opc.get("dilatacion_h", 1), opc.get("dilatacion_w", 1)
        if None in (kh, kw):
            return None, "kernel desconocido"
        forma = tensores[op["entradas"][0]]["forma"]
        centro = None
        if e0["inicio"] is not None and len(forma) == 4:
            centro = []
            for k, s_, d_, n, o_in, j_in in zip((kh, kw), (sh, sw), (dh, dw), forma[1:3],
                                                e0["inicio"], e0["salto"]):
                if opc.get("padding") == "SAME":
                    sal = math.ceil(n / s_)
                    pad = max((sal - 1) * s_ + (k - 1) * d_ + 1 - n, 0) // 2
                else:
                    pad = 0
                centro.append(o_in + ((k - 1) / 2 * d_ - pad) * j_in)
        tam = [e0["tam"][0] + (kh - 1) * dh * e0["salto"][0],
               e0["tam"][1] + (kw - 1) * dw * e0["salto"][1]]
        return {"tam": tam, "salto": [e0["salto"][0] * sh, e0["salto"][1] * sw],
                "inicio": centro}, None
    if nombre in _TRANSPARENTES:
        ent = [rf.get(i) for i in op["entradas"] if i in rf]
        if not ent or any(e is None for e in ent):
            return None, "alguna entrada no tiene campo receptivo"
        if any(e["salto"] != ent[0]["salto"] for e in ent):
            return None, "ramas con distinto salto"
        inicio = ent[0]["inicio"] if all(e["inicio"] == ent[0]["inicio"] for e in ent) and \
            nombre not in ("PAD", "PADV2") else None
        return {"tam": [max(e["tam"][0] for e in ent), max(e["tam"][1] for e in ent)],
                "salto": ent[0]["salto"], "inicio": inicio}, None
    return None, f"el operador {nombre} no tiene regla de campo receptivo"


def campos_receptivos(grafo: dict) -> dict[int, tuple[dict | None, str | None]]:
    """Campo receptivo acumulado por operador (índice) → (rf, motivo)."""
    ops = grafo.get("operadores")
    if not ops:
        return {}
    tensores = grafo["tensores"]
    rf = {i: {"tam": [1, 1], "salto": [1, 1], "inicio": [0.0, 0.0]} for i in grafo["entradas"]}
    res = {}
    for k, op in enumerate(ops):
        r, motivo = _rf_paso(op, tensores, rf)
        res[k] = (r, motivo)
        for s in op["salidas"]:
            rf[s] = r
    return res


def inspeccionar(grafo: dict, activaciones: dict[int, np.ndarray] | None, contrato=None,
                 referencia: dict[int, np.ndarray] | None = None) -> list[InfoCapa]:
    """Una `InfoCapa` por operador. `referencia` (coma flotante) habilita la recuantización."""
    ops = grafo.get("operadores")
    if not ops:
        return []
    tensores = grafo["tensores"]
    rfs = campos_receptivos(grafo)
    sin_acts = NO_DISPONIBLE if not activaciones else None
    capas = []
    for k, op in enumerate(ops):
        capa = InfoCapa(
            indice=k, tipo=op["op_name"], opciones=op.get("opciones"),
            entradas=[_descr_tensor(tensores[i]) for i in op["entradas"]],
            salidas=[_descr_tensor(tensores[i]) for i in op["salidas"]])
        rf, motivo_rf = rfs.get(k, (None, "sin grafo"))
        capa.campo_receptivo, capa.motivo_campo_receptivo = rf, motivo_rf
        if sin_acts:
            capa.motivo = sin_acts
        else:
            idx = op["salidas"][0]
            a = activaciones.get(idx)
            if a is None:
                capa.motivo = f"el tensor {idx} no está en las activaciones del motor"
            else:
                dtype = tensores[idx]["dtype"]
                capa.histograma = _histograma(a, dtype)
                capa.estadisticas_canal = _stats(a)
                capa.saturacion = _saturacion(a, dtype, tensores[idx].get("puntos_cero"))
                if referencia and idx in referencia:
                    capa.recuantizacion = _recuantizacion(a, tensores[idx], referencia[idx])
        capas.append(capa)
    return capas


def _dif(a: np.ndarray, b: np.ndarray) -> dict:
    if a.shape != b.shape or a.dtype != b.dtype or a.dtype.kind not in "iu":
        return {"comparable": False,
                "motivo": f"no comparables: {a.dtype}{list(a.shape)} frente a {b.dtype}{list(b.shape)}"}
    d = a.astype(np.int32) - b.astype(np.int32)
    return {"comparable": True, "diferencia": d, "max_abs": int(np.abs(d).max()) if d.size else 0,
            "n_discrepancias": int((d != 0).sum()), "n_elementos": int(d.size),
            "unidad": "pasos de cuantización (diferencia entera de q)"}


def comparar_motores(res_a, res_b, contrato=None) -> dict:
    """Diferencia por elemento en unidades de cuantización entre dos `ResultadoMotor`."""
    out = {"origen_a": res_a.origen, "origen_b": res_b.origen,
           "sintetico_a": res_a.sintetico, "sintetico_b": res_b.sintetico,
           "salida": None, "activaciones": None, "motivo_activaciones": None}
    if res_a.salida is None or res_b.salida is None:
        out["salida"] = {"comparable": False, "motivo": "algún motor no devolvió salida"}
    else:
        out["salida"] = _dif(res_a.salida, res_b.salida)
    if not res_a.activaciones or not res_b.activaciones:
        out["motivo_activaciones"] = NO_DISPONIBLE
    else:
        comunes = sorted(set(res_a.activaciones) & set(res_b.activaciones))
        out["activaciones"] = {i: _dif(res_a.activaciones[i], res_b.activaciones[i]) for i in comunes}
    return out
