"""Comparación de la salida del dispositivo con la referencia ejecutada en el host.

La comparación es byte a byte sobre el tensor cuantizado. Las métricas en valores reales
(descuantizados) y de clasificación (top-1, top-k) se añaden solo como lectura auxiliar:
la equivalencia se decide en enteros.
"""
from __future__ import annotations

import numpy as np

from .preprocesado import dequantizar


def softmax(v: np.ndarray) -> np.ndarray:
    z = np.asarray(v, np.float64) - np.max(v)
    e = np.exp(z)
    return e / e.sum()


def clasificar(salida: np.ndarray, contrato, k: int = 5) -> list[dict]:
    """Top-k con etiquetas. Si el modelo da logits (`salida.softmax` false), la probabilidad
    se calcula en el host y se marca como tal."""
    sal = contrato.salida
    v = np.asarray(salida).reshape(-1)
    real = dequantizar(v, sal["escala"], sal["punto_cero"]) if sal.get("escala") is not None else v
    prob = real if sal.get("softmax") else softmax(real)
    etq = sal.get("etiquetas") or [f"clase {i}" for i in range(v.size)]
    return [{"indice": int(i), "etiqueta": etq[i], "q": int(v[i]), "real": float(real[i]),
             "probabilidad": float(prob[i]),
             "probabilidad_origen": "modelo (softmax)" if sal.get("softmax") else "softmax en el host"}
            for i in np.argsort(-real, kind="stable")[:k]]


def comparar(disp: np.ndarray, host: np.ndarray, contrato=None, k: int = 5) -> dict:
    a, b = np.asarray(disp), np.asarray(host)
    r = {"forma_dispositivo": list(a.shape), "forma_host": list(b.shape),
         "dtype_dispositivo": str(a.dtype), "dtype_host": str(b.dtype)}
    if a.shape != b.shape or a.dtype != b.dtype:
        return r | {"identica": False, "motivo": "forma o dtype distintos"}
    dif = a.astype(np.int64) - b.astype(np.int64)
    r |= {"identica": bool(np.array_equal(a, b)), "elementos": int(a.size),
          "elementos_distintos": int(np.count_nonzero(dif)), "max_abs_dif_q": int(np.abs(dif).max(initial=0))}
    if contrato is not None and contrato.salida.get("tipo") == "clasificacion":
        ta, tb = clasificar(a, contrato, k), clasificar(b, contrato, k)
        r |= {"top1_dispositivo": ta[0]["etiqueta"], "top1_host": tb[0]["etiqueta"],
              "top1_igual": ta[0]["indice"] == tb[0]["indice"],
              f"top{k}_igual": [x["indice"] for x in ta] == [x["indice"] for x in tb]}
    return r
