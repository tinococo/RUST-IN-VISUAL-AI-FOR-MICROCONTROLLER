r"""Conteo por ventana deslizante con los tres modelos del artículo, evaluado en MOT17 (host).

Usa el mismo protocolo que el barrido de los detectores (scripts/vision/pruebas_conteo.py):
uno de cada 10 cuadros de MOT17 train (FRCNN); los parámetros se eligen en MOT17-02/04/05
(calibración) y se evalúan en MOT17-09/10/11/13 (prueba). La referencia de conteo son las
personas con clase 1 y `consider` distinto de 0 en gt.txt (como `gt_evaluables`).

La inferencia es TFLite BUILTIN_REF en el host. En la placa, TFLM + ESP-NN, Rust equivalente y
Rust optimizado dieron salidas idénticas a esa referencia en las 6048 ventanas de
results/laboratorio/neuroyams-lab/2026-12-13-conteo-modelos-paper, así que el conteo vale para los
tres motores; el costo en la placa se estima con el Invoke por ventana medido allí.

Las escalas de las ventanas son fracciones de la altura del cuadro: 2/3, 4/9, 8/27 y 2/9 (720, 480,
320 y 240 px en 1080p) y, opcionalmente, 4/27 (160 px), todas con solape 0,5.

Uso, desde lab/ (.lab-venv):
    python herramientas\evaluar_ventanas_mot17.py inferir --zip <MOT17.zip> --cache <dir>
    python herramientas\evaluar_ventanas_mot17.py evaluar --cache <dir> --salida <dir>
Las imágenes de MOT17 no se copian a la salida; solo probabilidades, conteos y métricas.
"""
import argparse
import configparser
import csv
import hashlib
import io
import itertools
import json
import sys
import time
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from contar_ventanas_modelos_paper import agrupar, iou_y_contencion, ventanas  # noqa: E402,F401
from neuroyams_lab.comparacion import clasificar  # noqa: E402
from neuroyams_lab.modelos import cargar_contrato  # noqa: E402
from neuroyams_lab.motores import MotorTFLiteHost  # noqa: E402
from neuroyams_lab.preprocesado import preprocesar  # noqa: E402

MODELOS = ["colabnas-k2-c3", "wv-anas-benalla", "wv-benx13"]
SECUENCIAS = ["MOT17-02", "MOT17-04", "MOT17-05", "MOT17-09", "MOT17-10", "MOT17-11", "MOT17-13"]
CALIBRACION = {"MOT17-02", "MOT17-04", "MOT17-05"}
FRACCIONES = [2 / 3, 4 / 9, 8 / 27, 2 / 9, 4 / 27]
PASO = 10
LAB = Path(__file__).resolve().parents[1]
# Barrido del detector con la misma partición (results/fases/fase1/detector-personas/conteo-host-2026-12-12).
DETECTORES_PRUEBA = {"swift-yolo-person-192": {"umbral": 0.02, "mae_prueba": 10.725},
                     "tinyengine-detection": {"umbral": 0.05, "mae_prueba": 11.092}}


def sha256(ruta):
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def info_secuencia(z, seq):
    ini = configparser.ConfigParser()
    ini.read_string(z.read(f"MOT17/train/{seq}-FRCNN/seqinfo.ini").decode())
    s = ini["Sequence"]
    return int(s["seqLength"]), int(s["imWidth"]), int(s["imHeight"]), s.get("imExt", ".jpg")


def lista_ventanas(ancho, alto):
    """[(x, y, lado, indice_escala)] para todas las escalas de FRACCIONES."""
    out = []
    for e, f in enumerate(FRACCIONES):
        out += [(x, y, s, e) for x, y, s in ventanas(ancho, alto, [round(f * alto)], 0.5)]
    return out


def _inferir(args):
    zip_ruta, seq, modelo, cache = args
    destino = Path(cache) / f"{seq}_{modelo}_ventanas.npz"
    if destino.exists():
        return seq, modelo, "ya existía", 0.0
    t0 = time.monotonic()
    z = zipfile.ZipFile(zip_ruta)
    n, ancho, alto, ext = info_secuencia(z, seq)
    lista = lista_ventanas(ancho, alto)
    c = cargar_contrato(LAB / "modelos" / f"{modelo}.json")
    positivo = c.salida["indice_positivo"]
    host = MotorTFLiteHost()
    host.cargar(c)
    cuadros = list(range(0, n, PASO))
    prob = np.zeros((len(cuadros), len(lista)), np.float32)
    try:
        for i, k in enumerate(cuadros):
            datos = np.frombuffer(z.read(f"MOT17/train/{seq}-FRCNN/img1/{k + 1:06d}{ext}"), np.uint8)
            rgb = cv2.cvtColor(cv2.imdecode(datos, cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB)
            assert rgb.shape[:2] == (alto, ancho)
            for j, (x, y, s, _) in enumerate(lista):
                t = preprocesar(rgb[y:y + s, x:x + s], c)[0]
                q = np.asarray(host.inferir(t, "observacion").salida)
                top = clasificar(q, c, k=2)
                p = next(e["probabilidad"] for e in top if e["indice"] == positivo)
                # argmax con empate estable: si gana la otra clase, la ventana no es positiva
                prob[i, j] = p if top[0]["indice"] == positivo else -p
    finally:
        host.cerrar()
    np.savez_compressed(destino, prob=prob, cuadros=np.array(cuadros), ventanas=np.array(lista),
                        ancho=ancho, alto=alto, modelo_sha256=c.sha256)
    return seq, modelo, f"{len(cuadros)} cuadros x {len(lista)} ventanas", time.monotonic() - t0


def inferir(a):
    a.cache.mkdir(parents=True, exist_ok=True)
    trabajos = [(str(a.zip), s, m, str(a.cache)) for m in a.modelos for s in a.secuencias]
    with ProcessPoolExecutor(max_workers=a.procesos) as ex:
        for seq, m, txt, dt in ex.map(_inferir, trabajos):
            print(f"{seq} {m}: {txt} en {dt / 60:.1f} min", flush=True)
    with zipfile.ZipFile(a.zip) as z:
        for s in a.secuencias:
            (a.cache / f"{s}_gt.txt").write_bytes(z.read(f"MOT17/train/{s}-FRCNN/gt/gt.txt"))


def gt_conteos(ruta, cuadros):
    gt = np.loadtxt(ruta, delimiter=",", ndmin=2)
    ev = (gt[:, 7] == 1) & (gt[:, 6] != 0)
    return (np.array([int(np.sum(ev & (gt[:, 0] == k + 1))) for k in cuadros]),
            np.array([int(np.sum(ev & (gt[:, 0] == k + 1) & (gt[:, 8] >= 0.5))) for k in cuadros]))


def spearman(p, g):
    """Correlación de rangos (empates promediados); NaN si una serie es constante."""
    def rango(x):
        _, inv, cuenta = np.unique(x, return_inverse=True, return_counts=True)
        fin = np.cumsum(cuenta)
        return ((fin - cuenta + fin - 1) / 2)[inv]
    a, b = rango(p), rango(g)
    return float(np.corrcoef(a, b)[0, 1]) if a.std() and b.std() else float("nan")


def metricas(p, g):
    p, g = np.asarray(p, float), np.asarray(g, float)
    e = np.abs(p - g)
    return {"n": int(len(g)), "gt_medio": float(g.mean()), "pred_medio": float(p.mean()), "mae": float(e.mean()),
            "sesgo": float((p - g).mean()), "exacto_pct": float(100 * (e == 0).mean()),
            "mas_menos_2_pct": float(100 * (e <= 2).mean()),
            "presencia_pct": float(100 * ((p > 0) == (g > 0)).mean()), "spearman": spearman(p, g)}


def contar(prob, lista, escalas, umbral, iou, cont):
    sel = np.flatnonzero((prob >= umbral) & np.isin(lista[:, 3], escalas))
    pos = [(int(lista[j, 0]), int(lista[j, 1]), int(lista[j, 2]), float(prob[j])) for j in sel]
    return len(agrupar(pos, iou, cont))


def _evaluar_modelo(args):
    cache, modelo, rejilla = args
    datos = {}
    for s in SECUENCIAS:
        z = np.load(Path(cache) / f"{s}_{modelo}_ventanas.npz")
        g, gv = gt_conteos(Path(cache) / f"{s}_gt.txt", z["cuadros"])
        datos[s] = (z["prob"], z["ventanas"], g, gv)
    filas = []
    for escalas, umbral, iou, cont in rejilla:
        pred = {s: [contar(p, v, escalas, umbral, iou, cont) for p in pr] for s, (pr, v, _, _) in datos.items()}
        for parte, seqs in (("calibracion", sorted(CALIBRACION)), ("prueba", [s for s in SECUENCIAS if s not in CALIBRACION])):
            p = sum((pred[s] for s in seqs), [])
            g = np.concatenate([datos[s][2] for s in seqs])
            filas.append({"modelo": modelo, "escalas": "+".join(map(str, escalas)), "umbral": umbral, "iou": iou,
                          "contencion": cont, "parte": parte, **metricas(p, g)})
    return modelo, filas, {s: (d[2].tolist(), d[3].tolist()) for s, d in datos.items()}


def evaluar(a):
    a.salida.mkdir(parents=True, exist_ok=True)
    rejilla = list(itertools.product([(0, 1, 2, 3), (0, 1, 2, 3, 4)], a.umbrales, a.ious, a.contenciones))
    rejilla.append(((0, 1, 2, 3), 0.8, 0.2, 0.4))  # parámetros elegidos en el video del puente
    rejilla = list(dict.fromkeys(rejilla))
    trozos = [rejilla[i::a.procesos_por_modelo] for i in range(a.procesos_por_modelo)]
    filas, gts = [], {}
    with ProcessPoolExecutor(max_workers=len(MODELOS) * a.procesos_por_modelo) as ex:
        for m, f, g in ex.map(_evaluar_modelo, [(str(a.cache), m, t) for m in MODELOS for t in trozos]):
            filas += f
            gts[m] = g
    with open(a.salida / "barrido.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(filas[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(filas)

    clave = lambda f: (f["escalas"], f["umbral"], f["iou"], f["contencion"])  # noqa: E731
    resumen = {"protocolo": __doc__.split("Uso,")[0].strip(), "paso_cuadros": PASO, "fracciones_escala": FRACCIONES,
               "referencia_detectores_prueba": DETECTORES_PRUEBA, "modelos": {}}
    for m in MODELOS:
        cal = [f for f in filas if f["modelo"] == m and f["parte"] == "calibracion"]
        pru = {clave(f): f for f in filas if f["modelo"] == m and f["parte"] == "prueba"}
        mejor = min(cal, key=lambda f: (f["mae"], clave(f)))
        puente = next(f for f in cal if clave(f) == ("0+1+2+3", 0.8, 0.2, 0.4))
        oraculo = min(pru.values(), key=lambda f: f["mae"])
        resumen["modelos"][m] = {
            "elegido_en_calibracion": {"parametros": dict(zip(("escalas", "umbral", "iou", "contencion"), clave(mejor))),
                                       "calibracion": mejor, "prueba": pru[clave(mejor)]},
            "parametros_del_puente": {"calibracion": puente, "prueba": pru[clave(puente)]},
            "mejor_en_prueba_solo_referencia": oraculo,
            "modelo_sha256": str(np.load(a.cache / f"MOT17-02_{m}_ventanas.npz")["modelo_sha256"]),
        }
        e = resumen["modelos"][m]["elegido_en_calibracion"]
        print(f"{m}: {e['parametros']} MAE cal {e['calibracion']['mae']:.2f} prueba {e['prueba']['mae']:.2f} "
              f"(gt {e['prueba']['gt_medio']:.1f}, pred {e['prueba']['pred_medio']:.1f}, rho {e['prueba']['spearman']:.2f}); "
              f"puente: prueba {pru[clave(puente)]['mae']:.2f} rho {pru[clave(puente)]['spearman']:.2f}; mejor posible en prueba {oraculo['mae']:.2f}")
    resumen["gt_por_secuencia"] = gts[MODELOS[0]]
    # Línea base: predecir siempre la misma cifra. La mediana de calibración no usa la prueba;
    # la mediana de prueba es la mejor constante posible y solo sirve de referencia.
    gp = np.concatenate([gts[MODELOS[0]][s][0] for s in SECUENCIAS if s not in CALIBRACION])
    gc = np.concatenate([gts[MODELOS[0]][s][0] for s in sorted(CALIBRACION)])
    resumen["constante_prueba"] = {"mediana_calibracion": float(np.median(gc)),
                                   "mae_con_mediana_calibracion": float(np.abs(gp - np.median(gc)).mean()),
                                   "mediana_prueba": float(np.median(gp)),
                                   "mae_con_mediana_prueba": float(np.abs(gp - np.median(gp)).mean())}
    print("constante:", resumen["constante_prueba"])
    # Detectores en los mismos cuadros (uno de cada 10), desde la referencia host de conteo.
    det_csv = LAB.parent / "results/fases/fase1/detector-personas/conteo-host-2026-12-12/conteo-por-fotograma.csv"
    resumen["detectores_mismos_cuadros"] = {}
    if det_csv.exists():
        filas_det = [f for f in csv.DictReader(open(det_csv, encoding="utf-8")) if (int(f["fotograma"]) - 1) % PASO == 0]
        for mo, va in sorted({(f["modelo"], f["variante"]) for f in filas_det}):
            for parte, cond in (("calibracion", lambda s: s in CALIBRACION), ("prueba", lambda s: s not in CALIBRACION)):
                sub = [f for f in filas_det if (f["modelo"], f["variante"]) == (mo, va) and cond(f["secuencia"])]
                r = metricas([int(f["pred"]) for f in sub], [int(f["gt_evaluables"]) for f in sub])
                resumen["detectores_mismos_cuadros"][f"{mo}/{va}/{parte}"] = r
                print(f"detector {mo} {va} {parte}: MAE {r['mae']:.2f} rho {r['spearman']:.2f}")
    resumen["cache_sha256"] = {p.name: sha256(p) for p in sorted(a.cache.glob("*_ventanas.npz"))}
    (a.salida / "resumen.json").write_text(json.dumps(resumen, indent=1, ensure_ascii=False), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="orden", required=True)
    i = sub.add_parser("inferir")
    i.add_argument("--zip", type=Path, required=True)
    i.add_argument("--cache", type=Path, required=True)
    i.add_argument("--modelos", nargs="+", default=MODELOS)
    i.add_argument("--secuencias", nargs="+", default=SECUENCIAS)
    i.add_argument("--procesos", type=int, default=18)
    e = sub.add_parser("evaluar")
    e.add_argument("--cache", type=Path, required=True)
    e.add_argument("--salida", type=Path, required=True)
    e.add_argument("--umbrales", type=float, nargs="+", default=[0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 0.98])
    e.add_argument("--ious", type=float, nargs="+", default=[0.1, 0.2, 0.3, 0.5])
    e.add_argument("--contenciones", type=float, nargs="+", default=[0.2, 0.4, 0.6, 0.8, 1.01])
    e.add_argument("--procesos-por-modelo", type=int, default=6)
    a = ap.parse_args()
    inferir(a) if a.orden == "inferir" else evaluar(a)


if __name__ == "__main__":
    main()
