"""Referencia en Python (host) del postproceso oficial de los dos detectores de personas.

Fase I de los detectores (PR #90). Solo numpy: sirve en `.tflite-venv` y en `.lab-venv`, y
es la referencia contra la que se validará la NMS de la Fase II (misma lista de cajas en la
entrada, mismo conjunto de cajas y mismo conteo en la salida).

Cada función reproduce un código oficial concreto; las citas son archivo:línea en el commit
indicado (copias fuera del repositorio, en `D:\\investigacion\\NEUROYAMS-LAB\\upstream\\`).

Swift-YOLO persona 192 (Seeed SSCMA), SSCMA-Micro `e830d545200ef28406bb765483909928ec2e1baa`:
  - `sscma/core/model/ma_model_yolov5.cpp:110-195` (`YoloV5::generalPostProcess`): la salida
    [2268, 6] ya trae las cajas decodificadas [x, y, w, h, puntuación, clase]; se descuantiza,
    se filtra con `score <= threshold_score_` (línea 123), se normaliza por el tamaño de la
    entrada si `scale >= 0.1` (115, 121, 140-145), se recorta a [0, 1] (147), se inserta con
    `emplace_front` (149, orden inverso al índice), NMS (191) y orden final por x (193).
  - `sscma/core/utils/ma_nms.cpp:12-46` (`nms_impl`): orden estable por puntuación
    descendente (`forward_list::sort`, 15) y supresión `iou > threshold_iou` (29).
  - `sscma/core/utils/ma_nms.h:18-31` (`compute_iou`): trata (x, y) como esquina superior
    izquierda aunque YoloV5 guarda el CENTRO (lo confirma `ma_model_yolo11.cpp:152`). Se
    reproduce tal cual (peculiaridad oficial, registrada en el documento).
  - Umbrales de despliegue: `ma_model_detector.cpp:14-15` (NMS 0,45 y puntuación 0,25) y los
    mismos por defecto del servidor AT, `sscma/server/at/callback/resource.hpp:60-61`.
  - Umbrales de evaluación del model zoo: `swift_yolo_192.json` (`benchmark_note`,
    sscma-model-zoo `67c5d10`): confianza 0,001 e IoU 0,55.

tinyengine-detection (MIT HAN Lab):
  - MCUNet `9c164f8483003a5c6445871d94d30720aecc5918`, `eval_det.py:24-77` y
    `mcunet/utils/det_helper.py:10-245` (`Yolo3Output`, `MergeNMS`): referencia Python del
    mismo `.tflite` (`person-det`). Umbral de visualización 0,3 (`eval_det.py:37`); NMS con
    `nms_valid_thres` 0,01, `nms_thres` 0,45, `nms_topk` 400 y `post_nms` 100
    (`eval_det.py:62-69`). `MergeNMS` promedia las cajas suprimidas con pesos
    `detections[invalid, 4:5]` (`det_helper.py:64`), que es la columna x2, no la
    puntuación (columnas: clase, puntuación, x1, y1, x2, y2); se reproduce tal cual.
  - TinyEngine `47bb283ce9d7e33c6fea623b3792726046dc9cfa`, `TinyEngine/src/yoloOutput.c:22-170`:
    decodificación en C para el MCU, con un máximo de 10 candidatas por clase ANTES de la
    NMS (líneas 22 y 46, en orden de barrido: stride 32, 16 y 8; fila, columna y ancla),
    NMS por máximo iterativo (80-137), NMS 0,45 (`code_generator/detection_utils.py:83`)
    y umbral 0,15 en la demo de personas
    (`examples/openmv_person_detection/person_detection_demo.py:14`).
"""
from __future__ import annotations

import numpy as np

F32 = np.float32
FLT_EPSILON = float(np.finfo(np.float32).eps)

# Anclas y strides de tinyengine-detection: `assets/detection_config.json:1-23` (TinyEngine) y
# `eval_det.py:70-74` (MCUNet). Orden: stride 32, 16 y 8.
TE_SALIDAS = (
    {"stride": 32, "anclas": ((116, 90), (156, 198), (373, 326))},
    {"stride": 16, "anclas": ((30, 61), (62, 45), (59, 119))},
    {"stride": 8, "anclas": ((10, 13), (16, 30), (33, 23))},
)


# ---------------------------------------------------------------- Swift-YOLO (SSCMA-Micro)
def swift_decodificar(salida_s8: np.ndarray, escala: float, punto_cero: int, ancho: int, alto: int,
                      umbral_puntuacion: float) -> np.ndarray:
    """`YoloV5::generalPostProcess` hasta la NMS (ma_model_yolov5.cpp:111-150).

    Devuelve un array (k, 6) float32 [x, y, w, h, puntuación, clase] en el orden de
    `results_` tras los `emplace_front` (índice descendente). x, y es el centro normalizado.
    """
    d = salida_s8.reshape(-1, salida_s8.shape[-1]).astype(np.int32)
    esc = F32(escala)
    normalizado = esc < F32(0.1)
    score = (d[:, 4] - punto_cero).astype(F32) * esc
    if not normalizado:
        score = score / F32(100.0)
    validos = ~(score.astype(np.float64) <= float(umbral_puntuacion))  # double, como threshold_score_
    idx = np.nonzero(validos)[0]
    if idx.size == 0:
        return np.zeros((0, 6), F32)
    # Clase: argmax con `max_class < valor` (primer máximo); con una clase siempre es 0.
    clases = d[idx, 5:]
    target = np.argmax(clases, axis=1).astype(F32)
    xywh = (d[idx, 0:4] - punto_cero).astype(F32) * esc
    if not normalizado:
        xywh = xywh / np.array([ancho, alto, ancho, alto], F32)
    xywh = np.clip(xywh, F32(0.0), F32(1.0))
    cajas = np.concatenate([xywh, score[idx, None], target[:, None]], axis=1).astype(F32)
    return cajas[::-1].copy()  # emplace_front: la última insertada queda delante


def _iou_sscma(c: np.ndarray, otras: np.ndarray) -> np.ndarray:
    """`compute_iou` de ma_nms.h:18-31, en float32 y con (x, y) como esquina."""
    x1 = np.maximum(c[0], otras[:, 0])
    y1 = np.maximum(c[1], otras[:, 1])
    x2 = np.minimum(c[0] + c[2], otras[:, 0] + otras[:, 2])
    y2 = np.minimum(c[1] + c[3], otras[:, 1] + otras[:, 3])
    w = np.maximum(F32(0.0), x2 - x1)
    h = np.maximum(F32(0.0), y2 - y1)
    inter = w * h
    den = c[2] * c[3] + otras[:, 2] * otras[:, 3] - inter
    with np.errstate(divide="ignore", invalid="ignore"):
        iou = np.where(np.abs(den) < FLT_EPSILON, F32(0.0), inter / den).astype(F32)
    return iou


def swift_nms(cajas: np.ndarray, umbral_iou: float) -> np.ndarray:
    """`nms_impl` de ma_nms.cpp:12-46 (sin soft-NMS ni multi_target) y el orden por x de
    ma_model_yolov5.cpp:193. Entrada y salida (k, 6) [x, y, w, h, puntuación, clase]."""
    if len(cajas) == 0:
        return cajas
    orden = np.argsort(-cajas[:, 4].astype(np.float64), kind="stable")  # forward_list::sort es estable
    c = cajas[orden].copy()
    vivo = np.ones(len(c), bool)
    thr = F32(umbral_iou)  # el parámetro es float
    for i in range(len(c)):
        if not vivo[i]:
            continue
        resto = np.nonzero(vivo[i + 1:])[0] + i + 1
        if resto.size == 0:
            break
        iou = _iou_sscma(c[i], c[resto])
        vivo[resto[iou > thr]] = False
    c = c[vivo]
    return c[np.argsort(c[:, 0], kind="stable")]


def swift_postproceso(salida_s8, escala, punto_cero, ancho, alto, umbral_puntuacion=0.25, umbral_iou=0.45):
    """Cajas finales (k, 6) normalizadas [xc, yc, w, h, puntuación, clase]."""
    return swift_nms(swift_decodificar(salida_s8, escala, punto_cero, ancho, alto, umbral_puntuacion), umbral_iou)


def swift_a_xyxy(cajas: np.ndarray, ancho_img: float, alto_img: float) -> np.ndarray:
    """Centro normalizado → esquinas en píxeles de la imagen original (el reescalado es un
    estiramiento sin bandas, como `rgb888_to_rgb888` de ma_cv.cpp)."""
    xc, yc, w, h = (cajas[:, k].astype(np.float64) for k in range(4))
    return np.stack([(xc - w / 2) * ancho_img, (yc - h / 2) * alto_img,
                     (xc + w / 2) * ancho_img, (yc + h / 2) * alto_img, cajas[:, 4].astype(np.float64)], axis=1)


# ---------------------------------------------------------------- tinyengine-detection (MCUNet, Python)
def _sigmoid32(x):
    x = np.asarray(x, F32)
    return (F32(1.0) / (F32(1.0) + np.exp(-x))).astype(F32)


def mcunet_decodificar(salidas: list[np.ndarray]) -> np.ndarray:
    """`Yolo3Output.forward` en inferencia (det_helper.py:203-245), con una clase.

    `salidas`: las 3 salidas float32 NHWC (1, H, W, 18) en el orden stride 32, 16, 8.
    Devuelve (n, 6) float32 [clase, puntuación, x1, y1, x2, y2] en píxeles de la entrada.
    """
    filas = []
    for s, cfg in zip(salidas, TE_SALIDAS):
        _, h, w, c = s.shape
        na = len(cfg["anclas"])
        pred = s.reshape(h * w, na, c // na).astype(F32)  # permute(0,3,1,2) + reshape + permute ≡ NHWC
        gy, gx = np.meshgrid(np.arange(h), np.arange(w), indexing="ij")
        off = np.stack([gx.ravel(), gy.ravel()], axis=1).astype(F32)[:, None, :]
        centros = (_sigmoid32(pred[..., 0:2]) + off) * F32(cfg["stride"])
        escalas = np.exp(pred[..., 2:4]).astype(F32) * np.array(cfg["anclas"], F32)[None]
        wh = escalas / F32(2.0)
        bbox = np.concatenate([centros - wh, centros + wh], axis=-1)
        conf = _sigmoid32(pred[..., 4:5])
        score = _sigmoid32(pred[..., 5:6]) * conf
        filas.append(np.concatenate([np.zeros_like(score), score, bbox], axis=-1).reshape(-1, 6))
    return np.concatenate(filas, axis=0).astype(F32)


def _iou_xyxy(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """`bbox_iou` con offset 0 (det_helper.py:10-31), float32."""
    ix1 = np.maximum(a[0], b[:, 0]); iy1 = np.maximum(a[1], b[:, 1])
    ix2 = np.minimum(a[2], b[:, 2]); iy2 = np.minimum(a[3], b[:, 3])
    inter = np.maximum(ix2 - ix1, F32(0)) * np.maximum(iy2 - iy1, F32(0))
    aa = (a[2] - a[0]) * (a[3] - a[1]); ab = (b[:, 2] - b[:, 0]) * (b[:, 3] - b[:, 1])
    with np.errstate(divide="ignore", invalid="ignore"):
        return (inter / (aa + ab - inter)).astype(F32)


def mcunet_nms(det: np.ndarray, valid_thres=0.01, nms_thres=0.45, topk=400, post_nms=100, merge=True) -> np.ndarray:
    """`standard_nms` + `StandardNMS.__call__` (det_helper.py:34-126) para una imagen.

    Desempate: la referencia usa `torch.argsort` (no estable); aquí se usa un orden estable
    por índice (limitación documentada). Devuelve (k, 6) sin el relleno -1.
    """
    d = det[det[:, 1] >= F32(valid_thres)]
    if len(d) == 0:
        return np.zeros((0, 6), F32)
    d = d[np.argsort(-d[:, 1], kind="stable")]
    if topk > 0:
        d = d[:topk]
    d = d.copy()
    keep = []
    while len(d):
        invalid = (_iou_xyxy(d[0, 2:6], d[:, 2:6]) > F32(nms_thres)) & (d[0, 0] == d[:, 0])
        if merge:
            pesos = d[invalid, 4:5]  # columna x2: así está en det_helper.py:64
            d[0, 2:6] = (pesos * d[invalid, 2:6]).sum(0) / pesos.sum()
        keep.append(d[0].copy())
        d = d[~invalid]
    out = np.stack(keep).astype(F32)
    return out[:post_nms] if post_nms > 0 else out


def mcunet_postproceso(salidas, umbral_conteo=0.3, **nms):
    """Cajas de `eval_det.py:31-38`: NMS y luego `scores > threshold` (0,3)."""
    d = mcunet_nms(mcunet_decodificar(salidas), **nms)
    return d[d[:, 1] > F32(umbral_conteo)]


# ---------------------------------------------------------------- tinyengine-detection (TinyEngine, C)
MAX_BOX_PER_CLASS = 10  # yoloOutput.c:22


def _sigmoid_c(x):
    """`sigmoid` de yoloOutput.c:25: exp() de doble precisión, resultado float."""
    return (1.0 / (1.0 + np.exp(-np.asarray(x, np.float64)))).astype(F32)


def tinyengine_decodificar(salidas: list[np.ndarray], umbral: float) -> np.ndarray:
    """`postprocessing` + `postprocess_single` (yoloOutput.c:28-69, 139-170), una clase.

    Devuelve hasta 10 candidatas (k, 5) float32 [x0, y0, x1, y1, puntuación] en el orden de
    barrido; los valores de entrada son los float de DEQUANTIZE, iguales a `data_requantize`.
    """
    cand = []
    thr = F32(umbral)
    for s, cfg in zip(salidas, TE_SALIDAS):
        _, h, w, c = s.shape
        na = len(cfg["anclas"])
        p = s.reshape(h, w, na, c // na).astype(F32)
        stride = F32(cfg["stride"])
        conf = _sigmoid_c(p[..., 4])
        score = (_sigmoid_c(p[..., 5]) * conf).astype(F32)
        for y, x, a in zip(*np.nonzero(score >= thr)):  # np.nonzero recorre en orden C: fila, columna, ancla
            if len(cand) >= MAX_BOX_PER_CLASS:
                break
            pt = p[y, x, a]
            cx = ((_sigmoid_c(pt[0]) + F32(x)) * stride).astype(F32)
            cy = ((_sigmoid_c(pt[1]) + F32(y)) * stride).astype(F32)
            sx = F32(np.exp(np.float64(pt[2])) * cfg["anclas"][a][0])
            sy = F32(np.exp(np.float64(pt[3])) * cfg["anclas"][a][1])
            x0 = F32(cx - sx / F32(2.0)); y0 = F32(cy - sy / F32(2.0))
            cand.append((x0, y0, F32(x0 + sx), F32(y0 + sy), score[y, x, a]))
    return np.array(cand, F32).reshape(-1, 5)


def tinyengine_nms(cand: np.ndarray, umbral_nms=0.45) -> np.ndarray:
    """`nms_impl` de yoloOutput.c:80-137 (máximo iterativo, primer índice en empates)."""
    n = len(cand)
    sup = np.zeros(n, bool)
    res = []
    thr = F32(umbral_nms)
    while True:
        max_i, max_s = -1, F32(0.0)
        for i in range(n):
            if not sup[i] and cand[i, 4] > max_s:
                max_s, max_i = cand[i, 4], i
        if max_i == -1:
            break
        res.append(cand[max_i].copy()); sup[max_i] = True
        x1, y1, x2, y2 = cand[max_i, :4]
        area_max = (x2 - x1) * (y2 - y1)
        for i in range(n):
            if sup[i]:
                continue
            xx1 = max(F32(0), max(x1, cand[i, 0])); yy1 = max(F32(0), max(y1, cand[i, 1]))
            xx2 = max(F32(0), min(x2, cand[i, 2])); yy2 = max(F32(0), min(y2, cand[i, 3]))
            bw = max(F32(0), F32(xx2 - xx1 + F32(0.001))); bh = max(F32(0), F32(yy2 - yy1 + F32(0.001)))
            inter = F32(bw * bh)
            area_i = F32((cand[i, 2] - cand[i, 0]) * (cand[i, 3] - cand[i, 1]))
            if F32(inter / (area_max + area_i - inter)) > thr:
                sup[i] = True
    return np.array(res, F32).reshape(-1, 5)


def tinyengine_postproceso(salidas, umbral=0.15, umbral_nms=0.45):
    return tinyengine_nms(tinyengine_decodificar(salidas, umbral), umbral_nms)


def _autoprueba():
    # Swift: dos cajas casi iguales + una separada; la NMS deja 2; orden final por x.
    q = np.array([[100, 100, 20, 40, 120, 127], [101, 100, 20, 40, 110, 127],
                  [10, 10, 10, 10, 90, 127], [0, 0, 0, 0, -128, 127]], np.int8)
    r = swift_postproceso(q, 1 / 255, -128, 192, 192, 0.25, 0.45)
    assert len(r) == 2 and r[0, 0] < r[1, 0], r
    # TinyEngine NMS: dos cajas solapadas → 1.
    c = np.array([[0, 0, 10, 10, 0.9], [1, 1, 11, 11, 0.8], [50, 50, 60, 60, 0.7]], F32)
    assert len(tinyengine_nms(c)) == 2
    # MCUNet NMS con fusión.
    d = np.array([[0, 0.9, 0, 0, 10, 10], [0, 0.8, 1, 1, 11, 11], [0, 0.5, 50, 50, 60, 60]], F32)
    assert len(mcunet_nms(d)) == 2
    print("autoprueba de postproceso_detectores: correcta")


if __name__ == "__main__":
    _autoprueba()
