"""Conteo de personas en host con MOT17 (train) para Swift-YOLO persona 192 y tinyengine-detection.

Fase I de los detectores (PR #90). Tres subórdenes, cada una en su entorno:

    # 1) Preprocesado oficial de cada detector (necesita Pillow: .lab-venv)
    .lab-venv/Scripts/python.exe -I scripts/vision/conteo_personas_host.py preprocesar \
        --zip D:/investigacion/NEUROYAMS-LAB/datasets/mot17/MOT17.zip --cache D:/investigacion/NEUROYAMS-LAB/datasets/mot17/cache
    # 2) Inferencia con TFLite 2.15.1 BUILTIN_REF (.tflite-venv)
    .tflite-venv/Scripts/python.exe -I scripts/vision/conteo_personas_host.py inferir --cache <cache>
    # 3) Postproceso oficial y métricas (solo numpy)
    .tflite-venv/Scripts/python.exe -I scripts/vision/conteo_personas_host.py evaluar --cache <cache> \
        --salida results/detector-personas/conteo-host

Ninguna imagen ni tensor de MOT17 se escribe en el repositorio: la caché está fuera
(`datasets/mot17/cache`). En el repositorio solo quedan métricas agregadas y conteos por
fotograma (números).

Preprocesado (citas en el documento, §«Fase I: conteo en host»):
  - Swift-YOLO: `rgb888_to_rgb888` de SSCMA-Micro (`sscma/core/cv/ma_cv.cpp`), vecino más
    cercano con paso de punto fijo 16.16 (`beta = (sw << 16) / dw`), estiramiento sin bandas;
    después `u8 - 128` (`ma_model_detector.cpp:45-49`). La entrada del modelo es int8 con
    escala 1/255 y punto cero -128, coherente con esa resta.
  - tinyengine-detection: `eval_det.py:53-63` de MCUNet: `Image.open().convert("RGB")`,
    `resize((160, 128))` con el filtro por defecto de Pillow y `(x / 255) * 2 - 1` en float32.

Reglas de MOT17 (TrackEval `12c8791`, `trackeval/datasets/mot_challenge_2d_box.py:314-400`):
persona evaluable = clase 1 (pedestrian) con la marca `consider` (columna 7) distinta de 0;
las detecciones emparejadas (húngaro, IoU >= 0,5) con una caja de las clases distractoras
2, 7, 8 y 12 se eliminan antes de puntuar.
"""
from __future__ import annotations

import argparse
import configparser
import csv
import hashlib
import io
import json
import platform
import sys
import time
import zipfile
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
LAB = RAIZ.parent
sys.path.insert(0, str(AQUI))
import postproceso_detectores as pp  # noqa: E402

MODELOS = {
    "swift-yolo-person-192": LAB / "upstream/sscma-person-swift-yolo/person_detection_int8.tflite",
    "tinyengine-detection": LAB / "upstream/tinyengine/assets/detection.tflite",
}
SECUENCIAS = ["MOT17-02", "MOT17-04", "MOT17-05", "MOT17-09", "MOT17-10", "MOT17-11", "MOT17-13"]
DISTRACTORAS = (2, 7, 8, 12)  # mot_challenge_2d_box.py:325
SWIFT_HW = (192, 192)
TE_WH = (160, 128)  # (ancho, alto) como en eval_det.py:76


def sha256(ruta: Path) -> str:
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


# ------------------------------------------------------------------ preprocesado
def sscma_vecino(img: np.ndarray, dh: int, dw: int) -> np.ndarray:
    """`rgb888_to_rgb888` (rotación 0) de ma_cv.cpp: índice ((j * beta_w) >> 16)."""
    sh, sw = img.shape[:2]
    beta_w = (sw << 16) // dw
    beta_h = (sh << 16) // dh
    cols = (np.arange(dw, dtype=np.uint64) * beta_w) >> 16
    filas = (np.arange(dh, dtype=np.uint64) * beta_h) >> 16
    return img[filas.astype(np.int64)][:, cols.astype(np.int64)]


def _preprocesar_secuencia(args):
    zip_ruta, prefijo, cache = args
    from PIL import Image
    z = zipfile.ZipFile(zip_ruta)
    ini = configparser.ConfigParser()
    ini.read_string(z.read(prefijo + "seqinfo.ini").decode())
    s = ini["Sequence"]
    n, ancho, alto = int(s["seqLength"]), int(s["imWidth"]), int(s["imHeight"])
    ext = s.get("imExt", ".jpg")
    swift = np.zeros((n, *SWIFT_HW, 3), np.uint8)
    te = np.zeros((n, TE_WH[1], TE_WH[0], 3), np.uint8)
    for k in range(n):
        datos = z.read(f"{prefijo}img1/{k + 1:06d}{ext}")
        im = Image.open(io.BytesIO(datos)).convert("RGB")
        a = np.asarray(im)
        assert a.shape[:2] == (alto, ancho)
        swift[k] = sscma_vecino(a, *SWIFT_HW)
        te[k] = np.asarray(im.resize(TE_WH))  # filtro por defecto, como eval_det.py:56
    nombre = prefijo.rstrip("/").split("/")[-1][:8]
    np.save(cache / f"{nombre}_swift.npy", swift)
    np.save(cache / f"{nombre}_te.npy", te)
    (cache / f"{nombre}_gt.txt").write_bytes(z.read(prefijo + "gt/gt.txt"))
    return nombre, {"fotogramas": n, "ancho": ancho, "alto": alto}


def preprocesar(a):
    import PIL
    from concurrent.futures import ProcessPoolExecutor
    a.cache.mkdir(parents=True, exist_ok=True)
    trabajos = [(str(a.zip), f"MOT17/train/{s}-{a.variante}/", a.cache) for s in SECUENCIAS]
    info = {}
    with ProcessPoolExecutor(max_workers=len(trabajos)) as ex:
        for nombre, d in ex.map(_preprocesar_secuencia, trabajos):
            info[nombre] = d
            print(nombre, d, flush=True)
    man = {"zip": str(a.zip), "variante": a.variante, "pillow": PIL.__version__, "numpy": np.__version__,
           "secuencias": info,
           "sha256": {p.name: sha256(p) for p in sorted(a.cache.glob("MOT17-*"))}}
    (a.cache / "manifiesto-preprocesado.json").write_text(json.dumps(man, indent=1, ensure_ascii=False))


# ------------------------------------------------------------------ inferencia
def _inferir(args):
    cache, seq, modelo = args
    import tensorflow as tf
    it = tf.lite.Interpreter(model_path=str(MODELOS[modelo]), num_threads=1,
                             experimental_op_resolver_type=tf.lite.experimental.OpResolverType.BUILTIN_REF)
    it.allocate_tensors()
    ent = it.get_input_details()[0]
    sal = it.get_output_details()
    if modelo.startswith("swift"):
        x = np.load(cache / f"{seq}_swift.npy")
        x = (x.astype(np.int16) - 128).astype(np.int8)  # ma_model_detector.cpp:45-49
    else:
        x = np.load(cache / f"{seq}_te.npy")
        x = ((x / 255) * 2 - 1).astype(np.float32)  # eval_det.py:60-62
    outs = [[] for _ in sal]
    tiempos = []
    for k in range(len(x)):
        it.set_tensor(ent["index"], x[k:k + 1])
        t0 = time.perf_counter()
        it.invoke()
        tiempos.append(time.perf_counter() - t0)
        for j, d in enumerate(sal):
            outs[j].append(it.get_tensor(d["index"])[0].copy())
    np.savez(cache / f"{seq}_{modelo}_salidas.npz", *[np.stack(o) for o in outs])
    q = [d["quantization"] for d in sal]
    return seq, modelo, float(np.median(tiempos)), len(x), q, tf.__version__


def inferir(a):
    from concurrent.futures import ProcessPoolExecutor
    trabajos = [(a.cache, s, m) for s in SECUENCIAS for m in MODELOS]
    res = []
    with ProcessPoolExecutor(max_workers=a.procesos) as ex:
        for r in ex.map(_inferir, trabajos):
            print(r[:4], flush=True)
            res.append({"secuencia": r[0], "modelo": r[1], "mediana_invoke_s": r[2], "fotogramas": r[3],
                        "cuantizacion_salidas": r[4], "tensorflow": r[5]})
    (a.cache / "manifiesto-inferencia.json").write_text(json.dumps(
        {"resolvedor": "BUILTIN_REF", "num_threads": 1, "procesos_en_paralelo": a.procesos,
         "cpu": platform.processor(), "modelos": {m: {"ruta": str(p), "sha256": sha256(p)} for m, p in MODELOS.items()},
         "ejecuciones": res}, indent=1, ensure_ascii=False))


# ------------------------------------------------------------------ evaluación
def leer_gt(ruta: Path) -> np.ndarray:
    """gt.txt: fotograma, id, x, y, w, h, consider, clase, visibilidad."""
    return np.loadtxt(ruta, delimiter=",", ndmin=2)


def iou_matriz(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """IoU geométrica (x1, y1, x2, y2) en float64 para la evaluación (no es la de los motores)."""
    if len(a) == 0 or len(b) == 0:
        return np.zeros((len(a), len(b)))
    ix1 = np.maximum(a[:, None, 0], b[None, :, 0]); iy1 = np.maximum(a[:, None, 1], b[None, :, 1])
    ix2 = np.minimum(a[:, None, 2], b[None, :, 2]); iy2 = np.minimum(a[:, None, 3], b[None, :, 3])
    inter = np.clip(ix2 - ix1, 0, None) * np.clip(iy2 - iy1, 0, None)
    aa = (a[:, 2] - a[:, 0]) * (a[:, 3] - a[:, 1]); ab = (b[:, 2] - b[:, 0]) * (b[:, 3] - b[:, 1])
    return inter / np.maximum(aa[:, None] + ab[None, :] - inter, 1e-12)


def hungaro_max(sim: np.ndarray):
    """Asignación de suma máxima (equivale a `linear_sum_assignment(-sim)` de TrackEval)."""
    n, m = sim.shape
    if n == 0 or m == 0:
        return np.zeros(0, int), np.zeros(0, int)
    t = n > m
    c = (-sim.T if t else -sim).astype(np.float64)
    n, m = c.shape  # n <= m
    INF = 1e18
    u = np.zeros(n + 1); v = np.zeros(m + 1); p = np.zeros(m + 1, int); way = np.zeros(m + 1, int)
    for i in range(1, n + 1):
        p[0] = i; j0 = 0
        minv = np.full(m + 1, INF); usado = np.zeros(m + 1, bool)
        while True:
            usado[j0] = True
            i0 = p[j0]
            cur = c[i0 - 1] - u[i0] - v[1:]
            libres = ~usado[1:]
            mejora = libres & (cur < minv[1:])
            minv[1:][mejora] = cur[mejora]; way[1:][mejora] = j0
            cand = np.where(libres, minv[1:], INF)
            j1 = int(np.argmin(cand)) + 1
            delta = cand[j1 - 1]
            u[p[usado]] += delta; v[usado] -= delta
            minv[1:][libres] -= delta
            j0 = j1
            if p[j0] == 0:
                break
        while True:
            j1 = way[j0]; p[j0] = p[j1]; j0 = j1
            if j0 == 0:
                break
    filas, cols = [], []
    for j in range(1, m + 1):
        if p[j]:
            filas.append(p[j] - 1); cols.append(j - 1)
    filas, cols = np.array(filas, int), np.array(cols, int)
    return (cols, filas) if t else (filas, cols)


def quitar_distractores(det: np.ndarray, gt_todo: np.ndarray) -> np.ndarray:
    """Preprocesado de TrackEval (pasos 2 y 4): elimina detecciones emparejadas con distractores."""
    if len(det) == 0 or len(gt_todo) == 0:
        return det
    sim = iou_matriz(gt_todo[:, :4], det[:, :4])
    sim[sim < 0.5 - np.finfo(float).eps] = 0
    f, c = hungaro_max(sim)
    ok = sim[f, c] > np.finfo(float).eps
    f, c = f[ok], c[ok]
    quitar = c[np.isin(gt_todo[f, 4], DISTRACTORAS)]
    return np.delete(det, quitar, axis=0)


def emparejar(det: np.ndarray, gt: np.ndarray, ignorar: np.ndarray, umbral=0.5):
    """Emparejamiento voraz por puntuación (estilo COCO): cada detección toma el GT válido no
    usado de mayor IoU >= umbral; si no hay, un GT «ignorar» la descarta. Devuelve
    (tp, valida) por detección y el GT emparejado (-1 si ninguno)."""
    orden = np.argsort(-det[:, 4], kind="stable")
    tp = np.zeros(len(det), bool); valida = np.ones(len(det), bool); asig = np.full(len(det), -1)
    usado = np.zeros(len(gt), bool)
    iou = iou_matriz(det[:, :4], gt[:, :4]) if len(gt) else np.zeros((len(det), 0))
    for i in orden:
        if len(gt):
            cand = np.where(~usado & ~ignorar & (iou[i] >= umbral), iou[i], -1)
            j = int(np.argmax(cand))
            if cand[j] >= 0:
                tp[i] = True; usado[j] = True; asig[i] = j
                continue
            if np.any(ignorar & (iou[i] >= umbral)):
                valida[i] = False
    return tp, valida, asig


def ap_todos_los_puntos(puntuaciones, tp, n_gt) -> float:
    """AP con interpolación en todos los puntos (VOC 2010+)."""
    if n_gt == 0:
        return float("nan")
    o = np.argsort(-np.asarray(puntuaciones), kind="stable")
    tp = np.asarray(tp, float)[o]
    ctp = np.cumsum(tp); cfp = np.cumsum(1 - tp)
    rec = ctp / n_gt; prec = ctp / np.maximum(ctp + cfp, 1e-12)
    mrec = np.concatenate([[0], rec, [1]]); mpre = np.concatenate([[0], prec, [0]])
    for k in range(len(mpre) - 2, -1, -1):
        mpre[k] = max(mpre[k], mpre[k + 1])
    idx = np.nonzero(mrec[1:] != mrec[:-1])[0]
    return float(np.sum((mrec[idx + 1] - mrec[idx]) * mpre[idx + 1]))


def variantes(modelo: str, salidas, k: int, ancho: int, alto: int, q):
    """Cajas (x1, y1, x2, y2, puntuación) en píxeles originales para cada variante oficial."""
    if modelo.startswith("swift"):
        esc, zp = q[0]
        s8 = salidas[0][k]
        r = {}
        for nombre, (us, ui) in {"despliegue": (0.25, 0.45), "evaluacion": (0.001, 0.55)}.items():
            c = pp.swift_postproceso(s8, esc, zp, SWIFT_HW[1], SWIFT_HW[0], us, ui)
            r[nombre] = pp.swift_a_xyxy(c, ancho, alto)
        return r
    sx, sy = ancho / TE_WH[0], alto / TE_WH[1]
    outs = [s[k][None] for s in salidas]
    esc = np.array([sx, sy, sx, sy, 1.0])
    nms = pp.mcunet_nms(pp.mcunet_decodificar(outs))
    py = nms[:, [2, 3, 4, 5, 1]].astype(np.float64) * esc
    te = pp.tinyengine_postproceso(outs).astype(np.float64) * esc
    return {"evaluacion": py, "despliegue": py[py[:, 4] > 0.3], "tinyengine-c": te}


CONTEO = {"swift-yolo-person-192": ["despliegue"], "tinyengine-detection": ["despliegue", "tinyengine-c"]}
UMBRALES = {
    ("swift-yolo-person-192", "despliegue"): "puntuación > 0,25; NMS 0,45 (SSCMA-Micro)",
    ("swift-yolo-person-192", "evaluacion"): "puntuación > 0,001; NMS 0,55 (model zoo)",
    ("tinyengine-detection", "evaluacion"): "MergeNMS 0,01 / 0,45 / top-400 / 100 (eval_det.py)",
    ("tinyengine-detection", "despliegue"): "MergeNMS y puntuación > 0,3 (eval_det.py:37)",
    ("tinyengine-detection", "tinyengine-c"): "puntuación >= 0,15; máx. 10 candidatas; NMS 0,45 (yoloOutput.c)",
}
ALTURAS = [(0, 50), (50, 100), (100, 200), (200, 1e9)]


def evaluar(a):
    man = json.loads((a.cache / "manifiesto-preprocesado.json").read_text())
    inf = json.loads((a.cache / "manifiesto-inferencia.json").read_text())
    a.salida.mkdir(parents=True, exist_ok=True)
    filas_frame = []
    resumen = {}
    for modelo in MODELOS:
        acum = {}
        for seq in SECUENCIAS:
            info = man["secuencias"][seq]
            ancho, alto = info["ancho"], info["alto"]
            gt = leer_gt(a.cache / f"{seq}_gt.txt")
            z = np.load(a.cache / f"{seq}_{modelo}_salidas.npz")
            salidas = [z[f"arr_{j}"] for j in range(len(z.files))]
            q = next(e["cuantizacion_salidas"] for e in inf["ejecuciones"] if e["secuencia"] == seq and e["modelo"] == modelo)
            for k in range(info["fotogramas"]):
                g = gt[gt[:, 0] == k + 1]
                xyxy = np.stack([g[:, 2], g[:, 3], g[:, 2] + g[:, 4], g[:, 3] + g[:, 5], g[:, 7]], 1) if len(g) else np.zeros((0, 5))
                xyxy[:, [0, 2]] = np.clip(xyxy[:, [0, 2]], 0, ancho); xyxy[:, [1, 3]] = np.clip(xyxy[:, [1, 3]], 0, alto)
                ev = (g[:, 7] == 1) & (g[:, 6] != 0) if len(g) else np.zeros(0, bool)
                gt_ev = xyxy[ev]
                vis = g[ev, 8] if len(g) else np.zeros(0)
                alt = g[ev, 5] if len(g) else np.zeros(0)
                for var, det in variantes(modelo, salidas, k, ancho, alto, q).items():
                    d = acum.setdefault(var, {"pred": [], "pred_sin_dist": [], "gt": [], "gt_vis05": [], "seq": [],
                                              "punt": [], "tp": [], "punt_v": [], "tp_v": [], "n_gt": 0, "n_gt_v": 0,
                                              "alt_tp": np.zeros(len(ALTURAS)), "alt_n": np.zeros(len(ALTURAS))})
                    det2 = quitar_distractores(det, xyxy)
                    d["pred"].append(len(det)); d["pred_sin_dist"].append(len(det2))
                    d["gt"].append(len(gt_ev)); d["gt_vis05"].append(int(np.sum(vis >= 0.5))); d["seq"].append(seq)
                    tp, val, asig = emparejar(det2, gt_ev, np.zeros(len(gt_ev), bool))
                    d["punt"] += list(det2[val, 4]); d["tp"] += list(tp[val]); d["n_gt"] += len(gt_ev)
                    ign = vis < 0.5
                    tpv, valv, _ = emparejar(det2, gt_ev, ign)
                    d["punt_v"] += list(det2[valv, 4]); d["tp_v"] += list(tpv[valv]); d["n_gt_v"] += int(np.sum(~ign))
                    enc = np.zeros(len(gt_ev), bool); enc[asig[asig >= 0]] = True
                    for b, (lo, hi) in enumerate(ALTURAS):
                        m = (alt >= lo) & (alt < hi)
                        d["alt_n"][b] += m.sum(); d["alt_tp"][b] += (enc & m).sum()
                    if var in CONTEO[modelo]:
                        filas_frame.append([modelo, var, seq, k + 1, len(gt_ev), int(np.sum(vis >= 0.5)), len(det), len(det2)])
        resumen[modelo] = {}
        for var, d in acum.items():
            pred, gtc, gtv = np.array(d["pred"]), np.array(d["gt"]), np.array(d["gt_vis05"])
            e = pred - gtc
            r = {"umbrales": UMBRALES[(modelo, var)], "fotogramas": len(pred),
                 "ap50": ap_todos_los_puntos(d["punt"], d["tp"], d["n_gt"]),
                 "ap50_vis05_ignorando_resto": ap_todos_los_puntos(d["punt_v"], d["tp_v"], d["n_gt_v"]),
                 "gt_evaluables": int(d["n_gt"]), "detecciones_validas": int(len(d["tp"])),
                 "tp": int(np.sum(d["tp"])),
                 "recall_por_altura_px": {f"{lo}-{int(hi) if hi < 1e9 else 'inf'}": (float(d["alt_tp"][b] / d["alt_n"][b]) if d["alt_n"][b] else None)
                                          for b, (lo, hi) in enumerate(ALTURAS)},
                 "gt_por_altura_px": [int(x) for x in d["alt_n"]]}
            if var in CONTEO[modelo]:
                r.update({"conteo_medio_gt": float(gtc.mean()), "conteo_medio_pred": float(pred.mean()),
                          "mae": float(np.abs(e).mean()), "error_medio": float(e.mean()),
                          "rmse": float(np.sqrt((e ** 2).mean())),
                          "mae_relativo": float(np.abs(e).sum() / max(gtc.sum(), 1)),
                          "mae_sin_distractores": float(np.abs(np.array(d["pred_sin_dist"]) - gtc).mean()),
                          "mae_gt_vis05": float(np.abs(pred - gtv).mean()),
                          "precision": float(np.sum(d["tp"]) / max(len(d["tp"]), 1)),
                          "recall": float(np.sum(d["tp"]) / max(d["n_gt"], 1)),
                          "mae_por_secuencia": {s: float(np.abs(e[np.array(d["seq"]) == s]).mean()) for s in SECUENCIAS}})
            resumen[modelo][var] = r
    with open(a.salida / "conteo-por-fotograma.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["modelo", "variante", "secuencia", "fotograma", "gt_evaluables", "gt_vis05", "pred", "pred_sin_distractores"])
        w.writerows(filas_frame)
    tiempos = {m: float(np.median([e["mediana_invoke_s"] for e in inf["ejecuciones"] if e["modelo"] == m])) for m in MODELOS}
    out = {"fecha": time.strftime("%Y-%m-%d"), "dataset": "MOT17 train, variante " + man["variante"] + " (imágenes idénticas en DPM/FRCNN/SDP)",
           "secuencias": man["secuencias"], "pillow": man["pillow"], "tflite": {"resolvedor": inf["resolvedor"],
           "tensorflow": inf["ejecuciones"][0]["tensorflow"], "modelos": inf["modelos"]},
           "tiempo_host_mediana_invoke_s": tiempos, "tiempo_host_nota": "BUILTIN_REF, 1 hilo, varios procesos en paralelo; solo referencia, no se extrapola a la placa",
           "resultados": resumen}
    (a.salida / "resumen.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(json.dumps({m: {v: {k: r[k] for k in ("ap50", "mae", "error_medio", "conteo_medio_gt", "conteo_medio_pred") if k in r}
                          for v, r in d.items()} for m, d in resumen.items()}, indent=1, ensure_ascii=False))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = p.add_subparsers(dest="orden", required=True)
    a = sp.add_parser("preprocesar"); a.add_argument("--zip", type=Path, required=True)
    a.add_argument("--cache", type=Path, required=True); a.add_argument("--variante", default="FRCNN")
    a = sp.add_parser("inferir"); a.add_argument("--cache", type=Path, required=True); a.add_argument("--procesos", type=int, default=14)
    a = sp.add_parser("evaluar"); a.add_argument("--cache", type=Path, required=True); a.add_argument("--salida", type=Path, required=True)
    a = p.parse_args()
    {"preprocesar": preprocesar, "inferir": inferir, "evaluar": evaluar}[a.orden](a)


if __name__ == "__main__":
    main()
