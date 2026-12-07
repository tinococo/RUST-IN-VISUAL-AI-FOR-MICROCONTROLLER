"""Descarga el split de TinyAgri que usa Nano-U, replicando su código oficial.

Réplica de `src/nanou/fetch.py` de federico-pizz/Nano-U (commit db997ca):
- listado del repositorio de Hugging Face `federico-pizz/TinyAgri` por secuencia
  (Crops/Tomatoes × scene1/scene2), `fetch.py:68-71`;
- emparejado por número de frame con `frame(\\d+)\\.png$` y `mask(\\d+)\\.png$`
  (`fetch.py:36-37`) y solo los frames con imagen y máscara (`fetch.py:148-180`);
- partición secuencial 70/20/10 por secuencia con `round()` de Python
  (`fetch.py:132-145`);
- redimensionado con Pillow a 80×60: BILINEAR para la imagen (RGB) y NEAREST
  para la máscara (L) (`fetch.py:183-200`).

Diferencias deliberadas con el código oficial (no alteran los píxeles):
- se fija la revisión del dataset (`--revision`, SHA del repositorio de HF) en
  lugar de `main`, para que la descarga sea reproducible;
- se descarga solo el split pedido (por defecto, `test`);
- se guardan los bytes originales y el SHA-256 de cada archivo original y
  procesado en `manifiesto.csv`, dentro del directorio de destino.

El destino debe estar fuera del repositorio. No se sube ningún dato a git.

Uso (Python con Pillow ~= 12.3, la versión fijada por Nano-U en pyproject.toml):
    python -I scripts/vision/descargar_tinyagri_nanou.py --destino <dir> [--split test]
        [--revision e05697c8...] [--limite-bytes 2147483648] [--solo-plan]
"""

import argparse
import csv
import hashlib
import json
import re
import sys
import urllib.parse
import urllib.request
from io import BytesIO
from pathlib import Path

REPO = "federico-pizz/TinyAgri"
REVISION_POR_DEFECTO = "e05697c87b8076f3fb760aa59436fef4d89b7b27"
SECUENCIAS = [(d, s) for d in ("Crops", "Tomatoes") for s in ("scene1", "scene2")]
IMAGEN = re.compile(r"frame(\d+)\.png$")
MASCARA = re.compile(r"mask(\d+)\.png$")
TAM = (80, 60)  # (ancho, alto), fetch.py:63
FRACCIONES = (0.70, 0.20)  # fetch.py:64
SPLITS = ("train", "val", "test")
AGENTE = {"User-Agent": "neuroyams-research-client"}


def obtener(url: str) -> bytes:
    req = urllib.request.Request(url, headers=AGENTE)
    for intento in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except Exception:  # transitorio; se reintenta como en fetch.py:_get
            if intento == 2:
                raise
    raise RuntimeError(url)


def listar(revision: str, ruta: str) -> list[dict]:
    """Entradas de un directorio del repositorio, siguiendo la paginación si existe."""
    url = f"https://huggingface.co/api/datasets/{REPO}/tree/{revision}/{urllib.parse.quote(ruta)}"
    entradas = []
    while url:
        req = urllib.request.Request(url, headers=AGENTE)
        with urllib.request.urlopen(req, timeout=60) as r:
            entradas += json.loads(r.read())
            enlace = r.headers.get("Link") or ""
        m = re.search(r'<([^>]+)>;\s*rel="next"', enlace)
        url = m.group(1) if m else None
    return [e for e in entradas if e.get("type") == "file"]


def por_frame(entradas: list[dict], patron: re.Pattern) -> dict[int, dict]:
    out = {}
    for e in entradas:
        m = patron.search(e["path"])
        if m:
            out[int(m.group(1))] = e
    return out


def particion(items, train: float, val: float):
    n = len(items)
    n_train = round(train * n)
    n_val = round(val * n)
    return items[:n_train], items[n_train : n_train + n_val], items[n_train + n_val :]


def plan(revision: str):
    trabajo = {s: [] for s in SPLITS}
    paginas = {}
    for dominio, escena in SECUENCIAS:
        ent_img = listar(revision, f"{dominio}/{escena}")
        ent_msk = listar(revision, f"SAM2-masks/{dominio}/{escena}")
        paginas[f"{dominio}/{escena}"] = (len(ent_img), len(ent_msk))
        imgs, msks = por_frame(ent_img, IMAGEN), por_frame(ent_msk, MASCARA)
        frames = sorted(set(imgs) & set(msks))
        for split, numeros in zip(SPLITS, particion(frames, *FRACCIONES)):
            trabajo[split] += [(f"{dominio}_{escena}_frame{n}.png", imgs[n], msks[n]) for n in numeros]
    return trabajo, paginas


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--destino", required=True)
    ap.add_argument("--split", default="test", choices=SPLITS)
    ap.add_argument("--revision", default=REVISION_POR_DEFECTO)
    ap.add_argument("--limite-bytes", type=int, default=2 * 1024**3)
    ap.add_argument("--solo-plan", action="store_true")
    a = ap.parse_args()

    trabajo, paginas = plan(a.revision)
    conteo = {s: len(v) for s, v in trabajo.items()}
    items = trabajo[a.split]
    bytes_split = sum(int(i["size"]) + int(m["size"]) for _, i, m in items)
    resumen = {"repositorio": REPO, "revision": a.revision, "pares_por_split": conteo,
               "archivos_listados_por_secuencia": paginas, "split": a.split,
               "bytes_originales_split": bytes_split}
    print(json.dumps(resumen, indent=1))
    if a.solo_plan:
        return
    if bytes_split > a.limite_bytes:
        sys.exit(f"El split ocupa {bytes_split} B, por encima del límite de {a.limite_bytes} B: no se descarga.")

    from PIL import Image, __version__ as pil_version

    destino = Path(a.destino)
    for sub in ("img", "mask"):
        (destino / a.split / sub).mkdir(parents=True, exist_ok=True)
    (destino / "crudo").mkdir(parents=True, exist_ok=True)
    filas = []
    for nombre, ei, em in items:
        fila = {"split": a.split, "nombre": nombre}
        for tipo, e, modo, filtro in (("img", ei, "RGB", Image.Resampling.BILINEAR),
                                      ("mask", em, "L", Image.Resampling.NEAREST)):
            url = f"https://huggingface.co/datasets/{REPO}/resolve/{a.revision}/{urllib.parse.quote(e['path'])}"
            crudo = obtener(url)
            if len(crudo) != int(e["size"]):
                sys.exit(f"Tamaño inesperado en {e['path']}: {len(crudo)} != {e['size']}")
            ruta_cruda = destino / "crudo" / e["path"]
            ruta_cruda.parent.mkdir(parents=True, exist_ok=True)
            ruta_cruda.write_bytes(crudo)
            proc = Image.open(BytesIO(crudo)).convert(modo).resize(TAM, filtro)
            ruta_proc = destino / a.split / tipo / nombre
            proc.save(ruta_proc)
            fila[f"{tipo}_origen"] = e["path"]
            fila[f"{tipo}_sha256_origen"] = sha(crudo)
            fila[f"{tipo}_oid_hf"] = e.get("oid", "")
            fila[f"{tipo}_sha256_pixeles"] = sha(proc.tobytes())
            fila[f"{tipo}_sha256_png"] = sha(ruta_proc.read_bytes())
        filas.append(fila)
    with open(destino / f"manifiesto-{a.split}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)
    resumen["pillow"] = pil_version
    resumen["sha256_manifiesto"] = sha((destino / f"manifiesto-{a.split}.csv").read_bytes())
    (destino / f"resumen-{a.split}.json").write_text(json.dumps(resumen, indent=1), encoding="utf-8")
    print(f"{len(filas)} pares escritos en {destino / a.split}")


if __name__ == "__main__":
    main()
