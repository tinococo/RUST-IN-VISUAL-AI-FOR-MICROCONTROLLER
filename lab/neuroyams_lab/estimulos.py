"""Laboratorio de estímulos reproducibles (sección 4 de la arquitectura).

Cada transformación es una función pura `T(img, params, rng) -> img`. La aleatoriedad
solo sale de `rng` (`np.random.Generator(PCG64(semilla))`); con la misma imagen, la misma
cadena y la misma semilla el resultado es idéntico bit a bit.

Orden de la cadena: el que da la lista; la interfaz usa `ORDEN_ESTANDAR`.
Convenciones: imágenes HxWx3 uint8 RGB; el contraste se aplica alrededor de 128;
la rotación es antihoraria, en grados, con fondo negro; el desplazamiento rellena con 0.
"""
from __future__ import annotations

import copy

import cv2
import numpy as np

INTERPOLACIONES = {"bilineal": cv2.INTER_LINEAR, "nearest": cv2.INTER_NEAREST,
                   "area": cv2.INTER_AREA, "bicubica": cv2.INTER_CUBIC}
PARAMS_ENTEROS = {"ancho", "alto", "dx", "dy", "x", "y", "valor"}


def nuevo_rng(semilla: int) -> np.random.Generator:
    return np.random.Generator(np.random.PCG64(semilla))


def _clip(a: np.ndarray) -> np.ndarray:
    return np.clip(a, 0, 255).astype(np.uint8)


def t_resolucion(img, p, rng):
    interp = INTERPOLACIONES[p.get("interpolacion", "bilineal")]
    return cv2.resize(img, (int(p["ancho"]), int(p["alto"])), interpolation=interp)


def t_brillo(img, p, rng):
    return _clip(img.astype(np.float32) + float(p["delta"]))


def t_contraste(img, p, rng):
    return _clip((img.astype(np.float32) - 128.0) * float(p["factor"]) + 128.0)


def t_ruido(img, p, rng):
    tipo = p.get("tipo", "gaussiano")
    if tipo == "gaussiano":
        ruido = rng.normal(0.0, float(p["sigma"]), img.shape)
        return _clip(img.astype(np.float64) + ruido)
    if tipo == "sal_pimienta":
        prop = float(p["proporcion"])
        sorteo = rng.random(img.shape[:2])
        out = img.copy()
        out[sorteo < prop / 2] = 0
        out[(sorteo >= prop / 2) & (sorteo < prop)] = 255
        return out
    raise ValueError(f"Tipo de ruido desconocido: {tipo}")


def _afin(img, m):
    h, w = img.shape[:2]
    return cv2.warpAffine(img, m, (w, h), flags=cv2.INTER_LINEAR,
                          borderMode=cv2.BORDER_CONSTANT, borderValue=0)


def t_rotacion(img, p, rng):
    h, w = img.shape[:2]
    return _afin(img, cv2.getRotationMatrix2D(((w - 1) / 2, (h - 1) / 2), float(p["grados"]), 1.0))


def t_desplazamiento(img, p, rng):
    return _afin(img, np.float32([[1, 0, float(p["dx"])], [0, 1, float(p["dy"])]]))


def t_oclusion(img, p, rng):
    out = img.copy()
    x, y = max(int(p["x"]), 0), max(int(p["y"]), 0)
    out[y:y + int(p["alto"]), x:x + int(p["ancho"])] = int(p.get("valor", 0))
    return out


def t_desenfoque(img, p, rng):
    s = float(p["sigma"])
    return img.copy() if s <= 0 else cv2.GaussianBlur(img, (0, 0), s)


def t_canales(img, p, rng):
    out = img
    orden = p.get("orden", "RGB").upper()
    if orden != "RGB":
        if sorted(orden) != ["B", "G", "R"]:
            raise ValueError(f"Orden de canales inválido: {orden}")
        out = out[:, :, [("RGB").index(c) for c in orden]]
    if p.get("gris"):
        g = np.rint(out @ np.array([0.299, 0.587, 0.114])).astype(np.uint8)
        out = np.repeat(g[:, :, None], 3, axis=2)
    out = np.ascontiguousarray(out)
    for c in p.get("anular", []) or []:
        k = "RGB".index(c.upper()) if isinstance(c, str) else int(c)
        out[:, :, k] = 0
    return out


TRANSFORMACIONES = {
    "resolucion": t_resolucion, "brillo": t_brillo, "contraste": t_contraste, "ruido": t_ruido,
    "rotacion": t_rotacion, "desplazamiento": t_desplazamiento, "oclusion": t_oclusion,
    "desenfoque": t_desenfoque, "canales": t_canales,
}
ORDEN_ESTANDAR = ["resolucion", "brillo", "contraste", "ruido", "rotacion", "desplazamiento",
                  "oclusion", "desenfoque", "canales"]


def aplicar_cadena(img: np.ndarray, cadena: list[dict], rng: np.random.Generator
                   ) -> tuple[np.ndarray, list[dict]]:
    """Aplica la cadena en orden; devuelve la imagen y los parámetros efectivos."""
    efectivos = []
    for paso in cadena:
        nombre, params = paso["nombre"], dict(paso.get("params", {}))
        if nombre not in TRANSFORMACIONES:
            raise ValueError(f"Transformación desconocida: {nombre}")
        img = TRANSFORMACIONES[nombre](img, params, rng)
        efectivos.append({"nombre": nombre, "params": params})
    return img, efectivos


def _interpolar(inicio, fin, t: float, param: str):
    v = inicio + (fin - inicio) * t
    return int(round(v)) if param in PARAMS_ENTEROS else float(v)


def parametros_en(cadena: list[dict], variaciones: dict | None, t: float) -> list[dict]:
    """Cadena con los parámetros variables evaluados en t ∈ [0, 1] (interpolación lineal).

    Las claves de `variaciones` son `"nombre.param"` (todos los pasos con ese nombre) o
    `"<índice>.param"`; el valor es `(inicio, fin)`.
    """
    c = copy.deepcopy(cadena)
    for clave, (a, b) in (variaciones or {}).items():
        ref, param = clave.split(".", 1)
        aplicado = False
        for k, paso in enumerate(c):
            if (ref.isdigit() and int(ref) == k) or paso["nombre"] == ref:
                paso.setdefault("params", {})[param] = _interpolar(a, b, t, param)
                aplicado = True
        if not aplicado:
            raise ValueError(f"La variación «{clave}» no corresponde a ningún paso de la cadena")
    return c


def generar_secuencia(img: np.ndarray, cadena: list[dict], variaciones: dict | None,
                      n_fotogramas: int, semilla: int) -> list[tuple[np.ndarray, list[dict]]]:
    """Secuencia reproducible: lista de (imagen, parámetros efectivos por fotograma)."""
    rng = nuevo_rng(semilla)
    salida = []
    for f in range(n_fotogramas):
        t = f / (n_fotogramas - 1) if n_fotogramas > 1 else 0.0
        im, ef = aplicar_cadena(img, parametros_en(cadena, variaciones, t), rng)
        salida.append((im, ef))
    return salida


def descripcion_estimulos(cadena, variaciones, n_fotogramas, semilla) -> dict:
    """Bloque serializable para el manifiesto."""
    return {"semilla": int(semilla), "generador": "numpy.random.Generator(PCG64)",
            "cadena": copy.deepcopy(cadena),
            "variaciones": {k: list(v) for k, v in (variaciones or {}).items()},
            "n_fotogramas": int(n_fotogramas)}
