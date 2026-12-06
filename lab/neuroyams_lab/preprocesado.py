"""Conversión de imagen a tensor de entrada según el contrato del modelo.

Pasos, en este orden (campos de `entrada` del contrato):

1. **Color** (`color`, `gris`): RGB, BGR o gris. Gris `bt601_opencv` (por defecto,
   `cv2.COLOR_RGB2GRAY`) o `bt601_truncado` (0,299R + 0,587G + 0,114B truncado, como el
   despliegue de Arm).
2. **Geometría** (`ajuste`, `redimension`):
   - `directo` (por defecto): redimensiona a H×W sin conservar la proporción;
   - `lado_corto_y_recorte_central`: el lado corto pasa a `lado_corto` conservando la
     proporción (`int(lado_corto * largo / corto)`, como `torchvision.transforms.Resize`)
     y después se recorta el centro H×W (como `CenterCrop`);
   - `recorte_central_fraccion`: recorta el centro con `fraccion` (como
     `tf.image.central_crop`) y redimensiona a H×W.
   `redimension` es la interpolación: `bilineal`, `area`, `nearest` o `bicubica` (OpenCV), o
   `bilineal_pil` (Pillow, con antialiasing al reducir, como torchvision con PIL).
3. **Conversión a tensor** (`conversion`):
   - `p-128`: `q = p - 128` en int8, entera y exacta (MCUNet `eval_tflite.py`,
     person_detection de TFLM);
   - `trunc_cuantizacion`: `q = trunc(x_real / escala + punto_cero)` con saturación (la del
     despliegue de Arm);
   - sin `conversion` (por defecto): `q = clip(rint(x_real / escala) + punto_cero, qmin, qmax)`,
     con `rint` = redondeo al par más cercano.
   `x_real` sale de la normalización del contrato (`normalizacion`) aplicada a `p` en 0..255.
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


def _redimensionar(x: np.ndarray, ancho: int, alto: int, interp: str) -> np.ndarray:
    if interp == "bilineal_pil":
        from PIL import Image  # Pillow; la versión queda en requirements.txt
        im = Image.fromarray(x[:, :, 0] if x.shape[2] == 1 else x)
        r = np.asarray(im.resize((ancho, alto), Image.BILINEAR))
    else:
        r = cv2.resize(np.ascontiguousarray(x), (ancho, alto), interpolation=INTERPOLACIONES[interp])
    return r if r.ndim == 3 else r[:, :, None]


def _geometria(x: np.ndarray, e: dict, pasos: list[dict]) -> np.ndarray:
    _, alto, ancho, _ = e["forma"]
    interp = e.get("redimension", "bilineal")
    ajuste = e.get("ajuste", "directo")
    h, w = x.shape[:2]
    if ajuste == "lado_corto_y_recorte_central":
        s = int(e["lado_corto"])
        if h <= w:
            nh, nw = s, int(s * w / h)
        else:
            nh, nw = int(s * h / w), s
        if (nh, nw) != (h, w):
            x = _redimensionar(x, nw, nh, interp)
            pasos.append({"paso": "redimension", "de": [w, h], "a": [nw, nh], "interpolacion": interp,
                          "regla": f"lado corto a {s} conservando la proporción"})
        top, left = int(round((nh - alto) / 2.0)), int(round((nw - ancho) / 2.0))
        x = x[top:top + alto, left:left + ancho]
        pasos.append({"paso": "recorte", "tipo": "central", "a": [ancho, alto], "origen": [left, top]})
        return x
    if ajuste == "recorte_central_fraccion":
        f = float(e["fraccion"])
        y0, x0 = int((h - h * f) / 2), int((w - w * f) / 2)
        x = x[y0:h - y0, x0:w - x0]
        pasos.append({"paso": "recorte", "tipo": "central_fraccion", "fraccion": f,
                      "a": [x.shape[1], x.shape[0]], "origen": [x0, y0]})
        h, w = x.shape[:2]
    elif ajuste != "directo":
        raise ValueError(f"Ajuste geométrico desconocido: {ajuste}")
    if (h, w) != (alto, ancho):
        x = _redimensionar(x, ancho, alto, interp)
        pasos.append({"paso": "redimension", "de": [w, h], "a": [ancho, alto], "interpolacion": interp,
                      "regla": "directa, sin conservar la proporción"})
    return x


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
        if e.get("gris", "bt601_opencv") == "bt601_truncado":
            g = x.astype(np.float32) @ np.array([0.299, 0.587, 0.114], np.float32)
            x = np.clip(g, 0, 255).astype(np.uint8)[:, :, None]  # astype trunca hacia cero
            pesos = "0,299R + 0,587G + 0,114B truncado (despliegue de Arm)"
        else:
            x = cv2.cvtColor(x, cv2.COLOR_RGB2GRAY)[:, :, None]
            pesos = "ITU-R BT.601 (OpenCV)"
        pasos.append({"paso": "color", "de": "RGB", "a": "GRIS", "pesos": pesos})
    else:
        pasos.append({"paso": "color", "de": "RGB", "a": e.get("color", "RGB")})
        if e.get("color") == "BGR":
            x = x[:, :, ::-1]
    x = _geometria(x, e, pasos)
    if x.shape[:2] != (alto, ancho):
        raise ValueError(f"La geometría dio {x.shape[:2]}, se esperaba {(alto, ancho)}")
    conversion = e.get("conversion")
    if conversion == "p-128":
        if e["dtype"] != "int8":
            raise ValueError("La conversión p-128 exige un tensor int8")
        t = (x.astype(np.int16) - 128).astype(np.int8)
        pasos.append({"paso": "conversion", "formula": "q = p - 128", "dtype": "int8",
                      "evidencia": (e.get("nivel_evidencia") or {}).get("conversion")})
        return t[None].copy(), pasos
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
    elif conversion == "trunc_cuantizacion":
        lo, hi = LIMITES[dtype]
        q = np.trunc(real / float(e["escala"]) + int(e["punto_cero"]))
        t = np.clip(q, lo, hi).astype(dtype)
        pasos.append({"paso": "cuantizacion", "dtype": dtype, "escala": e["escala"],
                      "punto_cero": e["punto_cero"], "redondeo": "truncamiento hacia cero",
                      "saturacion": list(LIMITES[dtype]),
                      "evidencia": (e.get("nivel_evidencia") or {}).get("conversion")})
    elif conversion is not None:
        raise ValueError(f"Conversión desconocida: {conversion}")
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
    elif contrato.entrada.get("conversion") == "p-128":
        px = a.astype(np.float64) + 128.0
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
