r"""Conteo de personas con los tres modelos del artículo mediante ventana deslizante en la ESP32-S3.

ColabNAS-k2-c3, WV-Anas-Benalla y WV-Benx13 son clasificadores persona / no persona. Para contar,
cada cuadro se recorre con ventanas cuadradas de varios tamaños; cada ventana se preprocesa con el
contrato del modelo y se clasifica en la placa (TFLM + ESP-NN, Rust equivalente y Rust optimizado,
firmware LAB B3-v2) y en el host (TFLite BUILTIN_REF). Las ventanas positivas se agrupan:

1. se ordenan de menor a mayor tamaño y, a igual tamaño, por probabilidad de persona;
2. una ventana se descarta si su IoU con una ya aceptada supera `--iou`, o si contiene o está
   contenida en una aceptada en más de `--contencion` de su área;
3. el conteo es el número de ventanas aceptadas.

Es un conteo aproximado: los modelos no se entrenaron para localizar personas. El video no tiene
etiquetas; los conteos de los detectores Swift-YOLO y tinyengine se incluyen solo como referencia.
Los valores por defecto (umbral 0,8, IoU 0,2, contención 0,4) se eligieron mirando los cuadros 0, 310
y 610, así que el conteo en esos cuadros no es una evaluación independiente.

Uso, desde lab/:
    ..\..\.lab-venv\Scripts\python.exe herramientas\contar_ventanas_modelos_paper.py --puerto COM12 \
        --video <video.mp4> --salida <dir> [--cuadros 0 310 610]
"""
import argparse
import csv
import hashlib
import json
import statistics
import sys
import time
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from neuroyams_lab.cliente import Cliente  # noqa: E402
from neuroyams_lab.comparacion import clasificar  # noqa: E402
from neuroyams_lab.modelos import cargar_contrato  # noqa: E402
from neuroyams_lab.motores import MotorDispositivo, MotorTFLiteHost  # noqa: E402
from neuroyams_lab.preprocesado import preprocesar  # noqa: E402
from neuroyams_lab.transporte import TransporteSerie  # noqa: E402

MODELOS = ["colabnas-k2-c3", "wv-anas-benalla", "wv-benx13"]
MOTORES = ["tflm-esp-nn", "rust-equivalente", "rust-optimizado"]
LAB = Path(__file__).resolve().parents[1]
# Conteos de los detectores en los cuadros 0, 310 y 610 (results/.../2026-12-12-conteo-puente).
DETECTORES = {"swift-yolo-person-192": {0: 1, 310: 1, 610: 3}, "tinyengine-detection": {0: 5, 310: 3, 610: 9}}


def posiciones(total, lado, paso):
    p = list(range(0, total - lado + 1, paso))
    if p[-1] != total - lado:
        p.append(total - lado)
    return p


def ventanas(ancho, alto, escalas, solape):
    v = []
    for lado in escalas:
        paso = max(1, round(lado * (1 - solape)))
        v += [(x, y, lado) for y in posiciones(alto, lado, paso) for x in posiciones(ancho, lado, paso)]
    return v


def iou_y_contencion(a, b):
    ax, ay, al = a
    bx, by, bl = b
    w = min(ax + al, bx + bl) - max(ax, bx)
    h = min(ay + al, by + bl) - max(ay, by)
    i = max(w, 0) * max(h, 0)
    return i / (al * al + bl * bl - i), i / min(al * al, bl * bl)


def agrupar(positivas, umbral_iou, umbral_contencion):
    """positivas: [(x, y, lado, prob)]. Devuelve las ventanas aceptadas."""
    aceptadas = []
    for x, y, lado, p in sorted(positivas, key=lambda v: (v[2], -v[3])):
        if all(max(iou_y_contencion((x, y, lado), k[:3])[0] / umbral_iou,
                   iou_y_contencion((x, y, lado), k[:3])[1] / umbral_contencion) <= 1 for k in aceptadas):
            aceptadas.append((x, y, lado, p))
    return aceptadas


def leer_cuadros(video, indices):
    cap = cv2.VideoCapture(str(video))
    cuadros, n = {}, 0
    while len(cuadros) < len(indices):
        ok, bgr = cap.read()
        if not ok:
            break
        if n in indices:
            cuadros[n] = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        n += 1
    cap.release()
    return cuadros


def dibujar(rgb, positivas, aceptadas, titulo):
    img = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    for x, y, lado, _ in positivas:
        cv2.rectangle(img, (x, y), (x + lado, y + lado), (0, 160, 255), 1)
    for x, y, lado, p in aceptadas:
        cv2.rectangle(img, (x, y), (x + lado, y + lado), (80, 255, 80), 4)
        cv2.putText(img, f"{p:.2f}", (x + 6, y + 34), cv2.FONT_HERSHEY_SIMPLEX, 1.1, (80, 255, 80), 3)
    cv2.rectangle(img, (0, 0), (img.shape[1], 64), (0, 0, 0), -1)
    cv2.putText(img, titulo, (16, 44), cv2.FONT_HERSHEY_SIMPLEX, 1.3, (255, 255, 255), 3)
    return img


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--puerto", default="COM12")
    ap.add_argument("--video", type=Path, required=True)
    ap.add_argument("--salida", type=Path, required=True)
    ap.add_argument("--cuadros", type=int, nargs="+", default=[0, 310, 610])
    ap.add_argument("--modelos", nargs="+", default=MODELOS)
    ap.add_argument("--motores", nargs="+", default=MOTORES)
    ap.add_argument("--escalas", type=int, nargs="+", default=[720, 480, 320, 240])
    ap.add_argument("--solape", type=float, default=0.5)
    ap.add_argument("--umbral", type=float, default=0.8, help="probabilidad mínima de persona por ventana")
    ap.add_argument("--iou", type=float, default=0.2)
    ap.add_argument("--contencion", type=float, default=0.4)
    a = ap.parse_args()
    a.salida.mkdir(parents=True, exist_ok=True)

    contratos = {m: cargar_contrato(LAB / "modelos" / f"{m}.json") for m in a.modelos}
    cuadros = leer_cuadros(a.video, set(a.cuadros))
    alto, ancho = next(iter(cuadros.values())).shape[:2]
    lista = ventanas(ancho, alto, a.escalas, a.solape)
    print(f"{len(cuadros)} cuadros {ancho}x{alto}, {len(lista)} ventanas por cuadro", flush=True)

    host = MotorTFLiteHost()
    cli = Cliente(TransporteSerie(a.puerto), reconectar=True)
    identidad = cli.conectar()
    filas, conteos, fallos = [], [], []
    try:
        for m, c in contratos.items():
            positivo = c.salida["indice_positivo"]
            host.cargar(c)
            tensores = {k: [preprocesar(rgb[y:y + s, x:x + s], c)[0] for x, y, s in lista]
                        for k, rgb in cuadros.items()}
            ref = {k: [np.asarray(host.inferir(t, "observacion").salida).tobytes() for t in ts]
                   for k, ts in tensores.items()}
            salidas_tflm = {}
            for motor in a.motores:
                dev = MotorDispositivo(cli, motor)
                dev.cargar(c)
                for k, ts in tensores.items():
                    t0 = time.monotonic()
                    positivas, ms, iguales_host, iguales_tflm = [], [], 0, 0
                    salidas = []
                    for (x, y, s), t, r_host in zip(lista, ts, ref[k]):
                        r = dev.inferir(t, "observacion")
                        q = np.asarray(r.salida)
                        salidas.append(q.tobytes())
                        top = clasificar(q, c, k=2)
                        prob = next(e["probabilidad"] for e in top if e["indice"] == positivo)
                        decision = top[0]["indice"] == positivo
                        ciclos = (r.ciclos or [None])[0]
                        igual_host = q.tobytes() == r_host
                        igual_tflm = q.tobytes() == (salidas_tflm.get(k) or salidas)[len(salidas) - 1]
                        iguales_host += igual_host
                        iguales_tflm += igual_tflm
                        if ciclos:
                            ms.append(ciclos / (identidad["cpu_mhz"] * 1e3))
                        if decision and prob >= a.umbral:
                            positivas.append((x, y, s, prob))
                        filas.append({"cuadro": k, "modelo": m, "motor": motor, "x": x, "y": y, "lado": s,
                                      "persona": int(decision), "prob_persona": round(prob, 6),
                                      "salida_q": q.reshape(-1).tolist(),
                                      "invoke_ms": round(ms[-1], 4) if ciclos else None,
                                      "igual_host": igual_host, "igual_tflm": igual_tflm})
                    if motor == "tflm-esp-nn":
                        salidas_tflm[k] = salidas
                    aceptadas = agrupar(positivas, a.iou, a.contencion)
                    n = len(lista)
                    if iguales_host != n or iguales_tflm != n:
                        fallos.append(f"{m} {motor} cuadro {k}: host {iguales_host}/{n}, tflm {iguales_tflm}/{n}")
                    conteos.append({"cuadro": k, "modelo": m, "motor": motor, "personas": len(aceptadas),
                                    "ventanas": n, "ventanas_positivas": len(positivas),
                                    "iguales_host": iguales_host, "iguales_tflm": iguales_tflm,
                                    "invoke_ms_ventana_mediana": statistics.median(ms) if ms else None,
                                    "invoke_ms_cuadro": sum(ms) if ms else None,
                                    "tiempo_pc_cuadro_s": round(time.monotonic() - t0, 3),
                                    "cajas": [list(v) for v in aceptadas]})
                    print(f"{m} {motor} cuadro {k}: {len(aceptadas)} personas, {len(positivas)}/{n} ventanas "
                          f"positivas, Invoke {sum(ms) / 1e3:.2f} s, iguales host {iguales_host}/{n} "
                          f"tflm {iguales_tflm}/{n}", flush=True)
                    if motor == a.motores[-1]:
                        titulo = f"{m} - {motor} - cuadro {k}: {len(aceptadas)} personas"
                        cv2.imwrite(str(a.salida / f"{m}-cuadro-{k}.jpg"),
                                    dibujar(cuadros[k], positivas, aceptadas, titulo),
                                    [cv2.IMWRITE_JPEG_QUALITY, 85])
    finally:
        cli.cerrar()
        host.cerrar()

    with open(a.salida / "ventanas.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)
    resumen = {
        "video": str(a.video), "video_sha256": hashlib.sha256(a.video.read_bytes()).hexdigest(),
        "cuadros": a.cuadros, "escalas": a.escalas, "umbral": a.umbral, "solape": a.solape, "iou": a.iou, "contencion": a.contencion,
        "ventanas_por_cuadro": len(lista),
        "firmware": {k: identidad.get(k) for k in ("firmware", "version", "commit", "cpu_mhz")},
        "modelos_sha256": {m: c.sha256 for m, c in contratos.items()},
        "referencia_detectores": DETECTORES,
        "conteos": conteos, "fallos": fallos,
        "nota": "Invoke medido por la placa con CCOUNT; invoke_ms_cuadro suma todas las ventanas del cuadro.",
    }
    (a.salida / "conteo.json").write_text(json.dumps(resumen, indent=2, ensure_ascii=False), encoding="utf-8")
    print("fallos:", len(fallos), fallos[:5])
    return 1 if fallos else 0


if __name__ == "__main__":
    raise SystemExit(main())
