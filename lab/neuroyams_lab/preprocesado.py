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
   `redimension` es la interpolación: `bilineal`, `area`, `nearest` o `bicubica` (OpenCV),
   `bilineal_pil` (Pillow, con antialiasing al reducir, como torchvision con PIL) o
   `bilineal_tf` (`tf.image.resize(..., 'bilinear')` de TF2: centros de píxel a medio píxel,
   sin antialiasing, en float32 y sin redondear). `bilineal_tf` exige `aritmetica: "float32"`
   y solo admite RGB con `ajuste: "directo"`: la app no depende de TensorFlow.
   `normalizacion_previa` (opcional, solo con `bilineal_tf`) se aplica en float32 **antes** de
   redimensionar (Nano-U divide entre 255 y luego redimensiona).
3. **Conversión a tensor** (`conversion`):
   - `p-128`: `q = p - 128` en int8, entera y exacta (MCUNet `eval_tflite.py`,
     person_detection de TFLM);
   - `trunc_cuantizacion`: `q = trunc(x_real / escala + punto_cero)` con saturación (la del
     despliegue de Arm);
   - sin `conversion` (por defecto): `q = clip(rint(x_real / escala) + punto_cero, qmin, qmax)`,
     con `rint` = redondeo al par más cercano.
   `x_real` sale de la normalización del contrato (`normalizacion`) aplicada a `p` en 0..255.
4. **Aritmética** (`aritmetica`): por defecto float64. Con `"float32"`, la normalización, la
   división entre la escala y el redondeo o truncamiento se hacen en float32, como el código de
   los autores con TF (`test.py` de Wake Vision, `evaluar_nanou_tinyagri.py`).
"""
from __future__ import annotations

import cv2
import numpy as np

from .estimulos import INTERPOLACIONES

NORMALIZACIONES = {
    "x/255": lambda x: x / 255.0,
    "(x-127.5)/127.5": lambda x: (x - 127.5) / 127.5,
    "(x-0.5)/0.5": lambda x: (x - 0.5) / 0.5,   # sobre x ya dividido entre 255 (Nano-U)
    "x": lambda x: x,
}
_F = np.float32
NORMALIZACIONES_F32 = {
    "x/255": lambda x: x / _F(255.0),
    "(x-127.5)/127.5": lambda x: (x - _F(127.5)) / _F(127.5),
    "(x-0.5)/0.5": lambda x: (x - _F(0.5)) / _F(0.5),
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


def _pesos_bilineal_tf(n_ent: int, n_sal: int):
    """Índices y pesos de `ResizeBilinear` de TF2 con `half_pixel_centers` (todo en float32)."""
    escala = _F(n_ent) / _F(n_sal)
    ent = (np.arange(n_sal, dtype=np.float32) + _F(0.5)) * escala - _F(0.5)
    base = np.floor(ent)
    inferior = np.maximum(base.astype(np.int64), 0)
    superior = np.minimum(np.ceil(ent).astype(np.int64), n_ent - 1)
    return inferior, superior, (ent - base).astype(np.float32)


def redimension_bilineal_tf(x: np.ndarray, alto: int, ancho: int) -> np.ndarray:
    """`tf.image.resize(x, (alto, ancho), method='bilinear')` de TF2 sin TensorFlow.

    Mismo cálculo que `resize_bilinear_op.cc`: coordenada `(i + 0.5) * escala - 0.5`, vecinos
    `floor`/`ceil` acotados al borde, sin antialiasing y en float32: primero se interpola en
    horizontal (`izq + (der - izq) * t`) y luego en vertical. `x` es HxWxC; devuelve float32.
    """
    x = np.asarray(x, np.float32)
    if x.ndim != 3:
        raise ValueError("bilineal_tf espera HxWxC")
    h, w, _ = x.shape
    y0, y1, ty = _pesos_bilineal_tf(h, alto)
    x0, x1, tx = _pesos_bilineal_tf(w, ancho)
    tx = tx[None, :, None]
    ty = ty[:, None, None]

    def fila(i):
        izq, der = x[i][:, x0], x[i][:, x1]
        return izq + (der - izq) * tx
    arriba, abajo = fila(y0), fila(y1)
    return (arriba + (abajo - arriba) * ty).astype(np.float32)


def _redimensionar(x: np.ndarray, ancho: int, alto: int, interp: str) -> np.ndarray:
    if interp == "bilineal_tf":
        return redimension_bilineal_tf(x, alto, ancho)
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
    f32 = e.get("aritmetica") == "float32"
    tf_bilineal = e.get("redimension") == "bilineal_tf"
    if tf_bilineal and not f32:
        raise ValueError("La redimensión bilineal_tf exige aritmetica «float32» en el contrato")
    if e.get("normalizacion_previa") and not f32:
        raise ValueError("normalizacion_previa exige aritmetica «float32» en el contrato")
    if e.get("color") == "GRIS" or canales == 1:
        if tf_bilineal:
            raise ValueError("bilineal_tf solo está implementada para entradas RGB")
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
    if tf_bilineal:
        x = x.astype(np.float32)
        previa = e.get("normalizacion_previa")
        if previa:
            if previa not in NORMALIZACIONES_F32:
                raise ValueError(f"Normalización previa desconocida: {previa}")
            x = NORMALIZACIONES_F32[previa](x)
            pasos.append({"paso": "normalizacion_previa", "formula": previa, "aritmetica": "float32"})
    x = _geometria(x, e, pasos)
    if x.shape[:2] != (alto, ancho):
        raise ValueError(f"La geometría dio {x.shape[:2]}, se esperaba {(alto, ancho)}")
    if f32 and not tf_bilineal:
        # Redimensión sobre uint8 (p. ej. Pillow) y después la aritmética en float32, en el orden
        # del protocolo original (Nano-U: fetch.py guarda la imagen reducida en PNG uint8 y la
        # evaluación aplica /255 al cargarla).
        x = x.astype(np.float32)
        previa = e.get("normalizacion_previa")
        if previa:
            if previa not in NORMALIZACIONES_F32:
                raise ValueError(f"Normalización previa desconocida: {previa}")
            x = NORMALIZACIONES_F32[previa](x)
            pasos.append({"paso": "normalizacion_previa", "formula": previa, "aritmetica": "float32",
                          "orden": "después de la redimensión"})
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
    tabla = NORMALIZACIONES_F32 if f32 else NORMALIZACIONES
    if norm not in tabla:
        raise ValueError(f"Normalización desconocida: {norm}")
    real = tabla[norm](x if f32 else x.astype(np.float64))
    pasos.append({"paso": "normalizacion", "formula": norm, "supuesto": supuesto,
                  "aritmetica": "float32" if f32 else "float64"})
    dtype = e["dtype"]
    escala = _F(e["escala"]) if f32 else float(e["escala"])
    cero = _F(int(e["punto_cero"])) if f32 else int(e["punto_cero"])
    if dtype == "float32":
        t = real.astype(np.float32)
    elif conversion == "trunc_cuantizacion":
        lo, hi = LIMITES[dtype]
        q = np.trunc(real / escala + cero)
        t = np.clip(q, lo, hi).astype(dtype)
        pasos.append({"paso": "cuantizacion", "dtype": dtype, "escala": e["escala"],
                      "punto_cero": e["punto_cero"], "redondeo": "truncamiento hacia cero",
                      "saturacion": list(LIMITES[dtype]),
                      "aritmetica": "float32" if f32 else "float64",
                      "evidencia": (e.get("nivel_evidencia") or {}).get("conversion")})
    elif conversion is not None:
        raise ValueError(f"Conversión desconocida: {conversion}")
    else:
        lo, hi = LIMITES[dtype]
        q = np.rint(real / escala) + cero
        t = np.clip(q, lo, hi).astype(dtype)
        pasos.append({"paso": "cuantizacion", "dtype": dtype, "escala": e["escala"],
                      "punto_cero": e["punto_cero"], "redondeo": "al par más cercano (numpy.rint)",
                      "aritmetica": "float32" if f32 else "float64",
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
        px = {"x/255": real * 255.0, "(x-127.5)/127.5": real * 127.5 + 127.5,
              "(x-0.5)/0.5": real * 127.5 + 127.5, "x": real}.get(norm)
        if px is None:
            lo, hi = real.min(), real.max()
            px = (real - lo) / (hi - lo) * 255.0 if hi > lo else np.zeros_like(real)
    px = np.clip(np.rint(px), 0, 255).astype(np.uint8)
    if px.ndim == 2:
        px = px[:, :, None]
    return np.repeat(px, 3, axis=2) if px.shape[2] == 1 else px[:, :, :3]
