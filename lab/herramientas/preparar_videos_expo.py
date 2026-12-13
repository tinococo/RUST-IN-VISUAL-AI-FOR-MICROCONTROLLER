r"""Descarga de Wikimedia Commons la secuencia de videos de la demo de la expo y la recorta.

Cada video tiene licencia libre (CC0, dominio público, CC BY o CC BY-SA); los créditos quedan en
`CREDITOS.txt` y `manifiesto.json` dentro de la carpeta de salida, que no va al repositorio.
Cada clip se recorta a `--segundos` y se reescala a 1280 px de ancho como máximo.
`esperado` es lo que muestra el video según la revisión manual; la demo no lo usa para decidir,
solo para comprobar sus aciertos.

Uso, desde lab/:
    ..\..\.lab-venv\Scripts\python.exe herramientas\preparar_videos_expo.py --salida <carpeta>
"""
import argparse
import json
import random
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import cv2

UA = {"User-Agent": "neuroyams-expo/0.1 (demo de investigacion)"}
API = "https://commons.wikimedia.org/w/api.php"

# (archivo en Commons, esperado, segundo de inicio)
LISTA = [
    ("Pedestrian area Ljubljana.webm", "persona", 5),
    ("Ocean surface waves.ogv", "sin_persona", 0),
    ("Lindy Hop dancing at Mobtown Ballroom, October 2024.webm", "persona", 0),
    ("Autumn stream in West Virginia.webm", "sin_persona", 0),
    ("Chinese fitness dancing in Haikou People's Park.ogv", "persona", 5),
    ("Cat reacting to a fish tank.webm", "sin_persona", 5),
    ("Video Codec Test pedestrian area 1080p25.y4m.webm", "persona", 0),
    ("Timelapse of Clouds over Bellevue Canyon.webm", "sin_persona", 0),
    ("Maasai people singing and dancing.webm", "persona", 0),
    ("Aquarium fishes (1).ogv", "sin_persona", 5),
    ("Spring shoes jogger Riverside Park jeh.ogv", "persona", 0),
    ("Horses running in a pasture.webm", "sin_persona", 10),
    ("DC hand dancing demonstration.webm", "persona", 5),
    ("Cascading stream at Cascade Springs, May 17.webm", "sin_persona", 0),
    ("The dancing men of Liberia.webm", "persona", 3),
    ("Vaduvoor Bird Sanctuary - Birds flying.ogv", "sin_persona", 5),
    ("Lost Forest Research Natural Area (44359678475).webm", "sin_persona", 0),
    ("A grazing horse at the Écomusée de la Bintinais.webm", "sin_persona", 5),
]


def api(**p):
    p |= {"action": "query", "format": "json"}
    for intento in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(API + "?" + urllib.parse.urlencode(p), headers=UA)) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code != 429:
                raise
            time.sleep(10 * (intento + 1))
    raise RuntimeError("Commons sigue respondiendo 429")


def info(archivo):
    d = api(titles="File:" + archivo, prop="videoinfo", viprop="url|size|extmetadata|derivatives",
            viextmetadatafilter="LicenseShortName|LicenseUrl|Artist|Credit")
    p = next(iter(d["query"]["pages"].values()))
    v = p["videoinfo"][0]
    m = {k: x.get("value") for k, x in v.get("extmetadata", {}).items()}
    # derivado WebM de 720p o el más cercano por debajo; si no hay, el original
    der = [x for x in v.get("derivatives", []) if "webm" in x.get("type", "") and x.get("height", 0) <= 720]
    url = max(der, key=lambda x: x["height"])["src"] if der else v["url"]
    return {"archivo": archivo, "pagina": v["descriptionurl"], "url_descarga": url,
            "licencia": m.get("LicenseShortName"), "licencia_url": m.get("LicenseUrl"),
            "autor_html": m.get("Artist"), "credito_html": m.get("Credit")}


def descargar(url, destino):
    for intento in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
                destino.with_suffix(".parcial").write_bytes(r.read())
            destino.with_suffix(".parcial").replace(destino)
            return
        except urllib.error.HTTPError as e:
            if e.code != 429:
                raise
            time.sleep(60 * (intento + 1))
    raise RuntimeError(f"Commons sigue limitando la descarga de {url}")


def recortar(origen, destino, inicio, segundos):
    cap = cv2.VideoCapture(str(origen))
    if not cap.isOpened():
        raise ValueError(f"OpenCV no abre {origen}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 25
    if not 1 <= fps <= 120:
        fps = 25
    cap.set(cv2.CAP_PROP_POS_MSEC, inicio * 1000)
    out, n = None, 0
    while n < round(fps * segundos):
        ok, bgr = cap.read()
        if not ok:
            break
        h, w = bgr.shape[:2]
        if w > 1280:
            bgr = cv2.resize(bgr, (1280, round(h * 1280 / w / 2) * 2), interpolation=cv2.INTER_AREA)
        if out is None:
            out = cv2.VideoWriter(str(destino), cv2.VideoWriter_fourcc(*"mp4v"), fps, bgr.shape[1::-1])
        out.write(bgr)
        n += 1
    cap.release()
    if out is not None:
        out.release()
    return n, fps


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--salida", type=Path, required=True)
    ap.add_argument("--segundos", type=float, default=12)
    a = ap.parse_args()
    crudos = a.salida / "_descargas"
    crudos.mkdir(parents=True, exist_ok=True)
    man = []
    for i, (archivo, esperado, inicio) in enumerate(LISTA, 1):
        d = info(archivo)
        ext = Path(urllib.parse.urlparse(d["url_descarga"]).path).suffix or ".webm"
        crudo = crudos / f"{i:02d}{ext}"
        if not crudo.exists():
            descargar(d["url_descarga"], crudo)
            time.sleep(8 + 4 * random.random())   # Commons limita las descargas seguidas
        clip = a.salida / f"{i:02d}.mp4"
        if clip.exists():
            cap = cv2.VideoCapture(str(clip))
            n, fps = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)), cap.get(cv2.CAP_PROP_FPS)
            cap.release()
        else:
            n, fps = recortar(crudo, clip, inicio, a.segundos)
        d |= {"clip": clip.name, "esperado": esperado, "inicio_s": inicio, "cuadros": n, "fps": fps}
        man.append(d)
        print(f"{clip.name}: {esperado:11s} {n} cuadros a {fps:.1f} fps  {d['licencia']}  {archivo}", flush=True)
        time.sleep(1)
    (a.salida / "manifiesto.json").write_text(json.dumps(man, indent=1, ensure_ascii=False), encoding="utf-8")
    import html
    import re
    lineas = ["Videos de Wikimedia Commons usados en la demo de NEUROYAMS (recortados y reescalados).", ""]
    for d in man:
        autor = html.unescape(re.sub(r"<[^>]+>", "", d["autor_html"] or "desconocido")).strip()
        lineas.append(f"{d['clip']}: «{d['archivo']}», {autor}, {d['licencia']} — {d['pagina']}")
    (a.salida / "CREDITOS.txt").write_text("\n".join(lineas) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
