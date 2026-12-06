"""Conversión de imagen a tensor de entrada según el contrato del modelo.

Convención de cuantización (la del contrato `entrada.convencion`):
    q = clip(round(x_real / escala) + punto_cero, qmin, qmax)
con `round` = redondeo al par más cercano (`numpy.rint`) y `qmin/qmax` los límites del dtype.
`x_real` sale de la normalización del contrato aplicada al píxel `x` en 0..255.
"""
from __future__ import annotations

import cv2
import numpy as np

from .estimulos import INTERPOLACIONES

NORMALIZACIONES = {
    "x/255": lambda x: x / 255.0,
    "(x-127.5)/127.5": lambda x: (x - 127.5) / 127.5,
    "x": lambda x: x,
}
NORMALIZACION_SUPUESTA = "x/255"
LIMITES = {"int8": (-128, 127), "uint8": (0, 255), "int16": (-32768, 32767)}


def cuantizar(real: np.ndarray, escala: float, punto_cero: int, dtype: str) -> np.ndarray:
    lo, hi = LIMITES[dtype]
    q = np.rint(np.asarray(real, np.float64) / escala) + punto_cero
    return np.clip(q, lo, hi).astype(dtype)


def dequantizar(q: np.ndarray, escala: float, punto_cero: int) -> np.ndarray:
    return (q.astype(np.float64) - punto_cero) * escala


def preprocesar(img: np.ndarray, contrato, permitir_supuesto: bool = False
                ) -> tuple[np.ndarray, list[dict]]:
    """Devuelve (tensor con lote, lista de pasos aplicados). `contrato=None`: solo añade el lote."""
    pasos: list[dict] = []
    x = img
    if contrato is None:
        pasos.append({"paso": "lote", "forma": [1, *x.shape]})
        return x[None].copy(), pasos
    e = contrato.entrada
    _, alto, ancho, canales = e["forma"]
    if e.get("color") == "GRIS" or canales == 1:
        x = cv2.cvtColor(x, cv2.COLOR_RGB2GRAY)[:, :, None]
        pasos.append({"paso": "color", "de": "RGB", "a": "GRIS", "pesos": "ITU-R BT.601 (OpenCV)"})
    else:
        pasos.append({"paso": "color", "de": "RGB", "a": e.get("color", "RGB")})
        if e.get("color") == "BGR":
            x = x[:, :, ::-1]
    if x.shape[0] != alto or x.shape[1] != ancho:
        interp = e.get("redimension", "bilineal")
        r = cv2.resize(np.ascontiguousarray(x), (ancho, alto), interpolation=INTERPOLACIONES[interp])
        pasos.append({"paso": "redimension", "de": [x.shape[1], x.shape[0]], "a": [ancho, alto],
                      "interpolacion": interp})
        x = r if r.ndim == 3 else r[:, :, None]
    norm = e.get("normalizacion")
    supuesto = False
    if norm is None:
        if not permitir_supuesto:
            raise ValueError(f"El contrato «{contrato.id}» no define la normalización de entrada; "
                             "no se inventa. Defínala en su JSON o permita el supuesto explícitamente.")
        norm, supuesto = NORMALIZACION_SUPUESTA, True
    if norm not in NORMALIZACIONES:
        raise ValueError(f"Normalización desconocida: {norm}")
    real = NORMALIZACIONES[norm](x.astype(np.float64))
    pasos.append({"paso": "normalizacion", "formula": norm, "supuesto": supuesto})
    dtype = e["dtype"]
    if dtype == "float32":
        t = real.astype(np.float32)
    else:
        t = cuantizar(real, float(e["escala"]), int(e["punto_cero"]), dtype)
        pasos.append({"paso": "cuantizacion", "dtype": dtype, "escala": e["escala"],
                      "punto_cero": e["punto_cero"], "redondeo": "al par más cercano (numpy.rint)",
                      "saturacion": list(LIMITES[dtype])})
    return t[None].copy(), pasos


def tensor_a_imagen(t: np.ndarray, contrato) -> np.ndarray:
    """Reconstruye lo que ve el modelo como imagen HxWx3 uint8 (solo para mostrarla).

    Invierte la cuantización y la normalización del contrato; si no hay normalización
    definida, escala el rango del tensor a 0..255 sin pretender que sea el píxel original.
    """
    a = t[0] if t.ndim == 4 else t
    if contrato is None:
        px = a.astype(np.float64)
    else:
        e = contrato.entrada
        real = a.astype(np.float64)
        if e["dtype"] != "float32" and e.get("escala") is not None:
            real = dequantizar(a, float(e["escala"]), int(e["punto_cero"]))
        norm = e.get("normalizacion")
        px = {"x/255": real * 255.0, "(x-127.5)/127.5": real * 127.5 + 127.5, "x": real}.get(norm)
        if px is None:
            lo, hi = real.min(), real.max()
            px = (real - lo) / (hi - lo) * 255.0 if hi > lo else np.zeros_like(real)
    px = np.clip(np.rint(px), 0, 255).astype(np.uint8)
    if px.ndim == 2:
        px = px[:, :, None]
    return np.repeat(px, 3, axis=2) if px.shape[2] == 1 else px[:, :, :3]
