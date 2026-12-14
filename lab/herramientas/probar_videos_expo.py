r"""Fracción de cuadros con persona por clip de la expo, con los tres modelos del artículo (host).

Clasifica todos los cuadros de cada clip con TFLite BUILTIN_REF, que da salidas idénticas a los
tres motores de la placa, y compara el veredicto del modo expo (fracción >= umbral) con el
`esperado` del manifiesto para varios umbrales. Sirve para elegir el modelo y el umbral por defecto.

Uso, desde lab/:
    ..\..\.lab-venv\Scripts\python.exe herramientas\probar_videos_expo.py --videos <carpeta> --salida <dir>
"""
import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from neuroyams_lab.comparacion import clasificar  # noqa: E402
from neuroyams_lab.modelos import cargar_contrato  # noqa: E402
from neuroyams_lab.motores import MotorTFLiteHost  # noqa: E402
from neuroyams_lab.preprocesado import preprocesar  # noqa: E402

MODELOS = ["colabnas-k2-c3", "wv-anas-benalla", "wv-benx13"]
LAB = Path(__file__).resolve().parents[1]
UMBRALES = [0.2, 0.3, 0.4, 0.5, 0.6, 0.7]


def _modelo(args):
    modelo, clips = args
    c = cargar_contrato(LAB / "modelos" / f"{modelo}.json")
    pos_idx = c.salida["indice_positivo"]
    host = MotorTFLiteHost()
    host.cargar(c)
    out = {}
    try:
        for clip in clips:
            cap = cv2.VideoCapture(clip)
            n = pos = 0
            while True:
                ok, bgr = cap.read()
                if not ok:
                    break
                t = preprocesar(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB), c)[0]
                top = clasificar(host.inferir(t, "observacion").salida, c, k=2)
                n += 1
                pos += top[0]["indice"] == pos_idx
            cap.release()
            out[Path(clip).name] = {"cuadros": n, "con_persona": pos, "fraccion": pos / n if n else None}
    finally:
        host.cerrar()
    return modelo, out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--videos", type=Path, required=True)
    ap.add_argument("--salida", type=Path, required=True)
    a = ap.parse_args()
    man = {d["clip"]: d for d in json.loads((a.videos / "manifiesto.json").read_text(encoding="utf-8"))}
    clips = [str(a.videos / k) for k in sorted(man)]
    with ProcessPoolExecutor(max_workers=len(MODELOS)) as ex:
        res = dict(ex.map(_modelo, [(m, clips) for m in MODELOS]))
    resumen = {"clips": {k: {"esperado": d["esperado"], "archivo": d["archivo"], "licencia": d["licencia"]}
                         for k, d in man.items()}, "fracciones": res, "aciertos": {}}
    print("clip   esperado     " + "  ".join(f"{m[:10]:>10s}" for m in MODELOS))
    for k, d in sorted(man.items()):
        print(f"{k}  {d['esperado']:11s}  " + "  ".join(f"{res[m][k]['fraccion']:10.2f}" for m in MODELOS))
    for m in MODELOS:
        for u in UMBRALES:
            ok = sum((res[m][k]["fraccion"] >= u) == (d["esperado"] == "persona") for k, d in man.items())
            resumen["aciertos"][f"{m}@{u}"] = {"aciertos": ok, "total": len(man)}
        print(m, " ".join(f"u{u}:{resumen['aciertos'][f'{m}@{u}']['aciertos']}/{len(man)}" for u in UMBRALES))
    a.salida.mkdir(parents=True, exist_ok=True)
    (a.salida / "fracciones.json").write_text(json.dumps(resumen, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
