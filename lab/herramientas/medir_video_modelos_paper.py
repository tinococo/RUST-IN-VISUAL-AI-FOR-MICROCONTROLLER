r"""Prueba de personas en video con los tres modelos del artículo y sus tres motores en la ESP32-S3.

Pasa cada cuadro del video por ColabNAS-k2-c3, WV-Anas-Benalla y WV-Benx13 con TFLM + ESP-NN,
Rust equivalente y Rust optimizado (firmware LAB B3-v2), y por TFLite BUILTIN_REF en el host.
Compara byte a byte las salidas cuantizadas de cada motor con TFLM y con el host, guarda la
decisión persona/no persona (argmax, índice positivo del contrato) y la latencia de Invoke medida
por el dispositivo con CCOUNT. No guarda imágenes.

Uso, desde lab/:
    ..\..\.lab-venv\Scripts\python.exe herramientas\medir_video_modelos_paper.py --puerto COM12 \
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


def leer_cuadros(video, indices, contratos):
    """Preprocesa cada cuadro para cada modelo. Devuelve {modelo: {cuadro: tensor}} y metadatos."""
    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        raise SystemExit(f"No se pudo abrir {video}")
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = cap.get(cv2.CAP_PROP_FPS)
    objetivo = set(indices) if indices else None
    tensores = {m: {} for m in contratos}
    n = 0
    while True:
        ok, bgr = cap.read()
        if not ok:
            break
        if objetivo is None or n in objetivo:
            rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
            for m, c in contratos.items():
                tensores[m][n] = preprocesar(rgb, c)[0]
        n += 1
    cap.release()
    return tensores, {"cuadros_video": n, "cuadros_declarados": total, "fps": fps}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--puerto", default="COM12")
    ap.add_argument("--video", type=Path, required=True)
    ap.add_argument("--salida", type=Path, required=True)
    ap.add_argument("--cuadros", type=int, nargs="*", default=None, help="por defecto, todos")
    ap.add_argument("--modelos", nargs="+", default=MODELOS)
    ap.add_argument("--motores", nargs="+", default=MOTORES)
    a = ap.parse_args()
    a.salida.mkdir(parents=True, exist_ok=True)

    contratos = {m: cargar_contrato(LAB / "modelos" / f"{m}.json") for m in a.modelos}
    t0 = time.monotonic()
    tensores, meta_video = leer_cuadros(a.video, a.cuadros, contratos)
    print(f"{len(next(iter(tensores.values())))} cuadros preprocesados en {time.monotonic() - t0:.1f} s", flush=True)

    host = MotorTFLiteHost()
    cli = Cliente(TransporteSerie(a.puerto), reconectar=True)
    identidad = cli.conectar()
    filas, fallos = [], []
    try:
        for m, c in contratos.items():
            host.cargar(c)
            referencia = {k: np.asarray(host.inferir(x, "observacion").salida).tobytes()
                          for k, x in tensores[m].items()}
            salidas = {}
            for motor in a.motores:
                dev = MotorDispositivo(cli, motor)
                dev.cargar(c)
                t_motor = time.monotonic()
                salidas[motor] = {}
                for k, x in tensores[m].items():
                    r = dev.inferir(x, "observacion")
                    s = np.asarray(r.salida)
                    salidas[motor][k] = s.tobytes()
                    top = clasificar(s, c, k=2)
                    persona = next(t for t in top if t["indice"] == c.salida["indice_positivo"])
                    ciclos = (r.ciclos or [None])[0]
                    fila = {
                        "modelo": m, "motor": motor, "cuadro": k,
                        "decision_persona": int(top[0]["indice"] == c.salida["indice_positivo"]),
                        "prob_persona": round(persona["probabilidad"], 6),
                        "salida_q": s.reshape(-1).tolist(),
                        "invoke_ciclos": ciclos,
                        "invoke_ms": ciclos / (identidad["cpu_mhz"] * 1e3) if ciclos else None,
                        "igual_host": salidas[motor][k] == referencia[k],
                        "igual_tflm": salidas[motor][k] == salidas.get("tflm-esp-nn", {}).get(k),
                    }
                    if not fila["igual_host"] or (motor != "tflm-esp-nn" and not fila["igual_tflm"]):
                        fallos.append(f"{m} {motor} cuadro {k}: host={fila['igual_host']} tflm={fila['igual_tflm']}")
                    filas.append(fila)
                print(f"{m} {motor}: {len(tensores[m])} cuadros en {time.monotonic() - t_motor:.1f} s", flush=True)
    finally:
        cli.cerrar()
        host.cerrar()

    with open(a.salida / "cuadros.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)

    resumen = {}
    for m in contratos:
        resumen[m] = {}
        for motor in a.motores:
            fs = [f for f in filas if f["modelo"] == m and f["motor"] == motor]
            ms = [f["invoke_ms"] for f in fs if f["invoke_ms"] is not None]
            resumen[m][motor] = {
                "cuadros": len(fs),
                "cuadros_con_persona": sum(f["decision_persona"] for f in fs),
                "fraccion_con_persona": sum(f["decision_persona"] for f in fs) / len(fs),
                "iguales_a_host": sum(f["igual_host"] for f in fs),
                "iguales_a_tflm": sum(f["igual_tflm"] for f in fs),
                "invoke_ms_mediana": statistics.median(ms) if ms else None,
                "invoke_ms_min": min(ms) if ms else None,
                "invoke_ms_max": max(ms) if ms else None,
            }
        ref = resumen[m].get("tflm-esp-nn", {}).get("invoke_ms_mediana")
        for motor, v in resumen[m].items():
            v["cociente_motor_tflm"] = v["invoke_ms_mediana"] / ref if ref and v["invoke_ms_mediana"] else None
    salida = {
        "video": str(a.video), "video_sha256": hashlib.sha256(a.video.read_bytes()).hexdigest(),
        **meta_video, "cuadros_medidos": sorted(next(iter(tensores.values()))),
        "firmware": {k: identidad.get(k) for k in ("firmware", "version", "commit", "cpu_mhz")},
        "modelos_sha256": {m: c.sha256 for m, c in contratos.items()},
        "resumen": resumen, "fallos": fallos,
        "nota": "Invoke medido por el dispositivo (CCOUNT); no incluye USB ni preprocesado en el PC.",
    }
    (a.salida / "resumen.json").write_text(json.dumps(salida, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(resumen, indent=2, ensure_ascii=False))
    print("fallos:", len(fallos))
    return 1 if fallos else 0


if __name__ == "__main__":
    raise SystemExit(main())
