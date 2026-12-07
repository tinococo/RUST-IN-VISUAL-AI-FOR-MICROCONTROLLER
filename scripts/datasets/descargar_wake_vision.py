"""Descarga una partición de Wake Vision (Harvard-Edge/Wake-Vision, CC BY 4.0) desde Hugging Face.

Uso (cualquier Python 3 con la biblioteca estándar):
    python -I scripts/datasets/descargar_wake_vision.py --particion test --destino <dir FUERA del repositorio>

Las imágenes contienen personas: el destino debe estar fuera del repositorio y nada
de su contenido se versiona ni se publica. Solo se versionan este script, los SHA-256
y los resultados agregados.

Para cada archivo parquet de la partición:
- lee de la API de Hugging Face el tamaño y el SHA-256 del objeto LFS;
- descarga a <archivo>.parcial y verifica tamaño y SHA-256 antes de renombrarlo;
- si el archivo final ya existe y su SHA-256 coincide, no lo vuelve a descargar.
Escribe <destino>/SHA256SUMS y <destino>/procedencia.json (revisión del dataset).
"""
import argparse
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

REPO = "Harvard-Edge/Wake-Vision"
API = f"https://huggingface.co/api/datasets/{REPO}"
AGENTE = {"User-Agent": "neuroyams-descarga/1.0"}


def pedir_json(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=AGENTE), timeout=60) as r:
        return json.load(r)


def sha256_archivo(ruta):
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def descargar(url, destino, tam):
    parcial = destino.with_suffix(destino.suffix + ".parcial")
    h = hashlib.sha256()
    with urllib.request.urlopen(urllib.request.Request(url, headers=AGENTE), timeout=120) as r, \
            open(parcial, "wb") as f:
        for bloque in iter(lambda: r.read(1 << 20), b""):
            f.write(bloque)
            h.update(bloque)
    if parcial.stat().st_size != tam:
        raise RuntimeError(f"{destino.name}: tamaño {parcial.stat().st_size} != {tam}")
    return parcial, h.hexdigest()


def principal():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--particion", default="test")
    ap.add_argument("--destino", type=Path, required=True)
    a = ap.parse_args()
    a.destino.mkdir(parents=True, exist_ok=True)
    info = pedir_json(API)
    revision = info["sha"]
    arbol = pedir_json(f"{API}/tree/{revision}/data")
    archivos = sorted((f for f in arbol if f["path"].split("/")[-1].startswith(a.particion + "-")),
                      key=lambda f: f["path"])
    if not archivos:
        sys.exit(f"No hay archivos de la partición {a.particion}")
    sumas = []
    for i, f in enumerate(archivos, 1):
        nombre = f["path"].split("/")[-1]
        esperado, tam = f["lfs"]["oid"], f["lfs"]["size"]
        final = a.destino / nombre
        if final.exists() and final.stat().st_size == tam and sha256_archivo(final) == esperado:
            print(f"[{i}/{len(archivos)}] {nombre}: ya estaba", flush=True)
        else:
            url = f"https://huggingface.co/datasets/{REPO}/resolve/{revision}/{f['path']}"
            parcial, obtenido = descargar(url, final, tam)
            if obtenido != esperado:
                raise RuntimeError(f"{nombre}: SHA-256 {obtenido} != {esperado}")
            parcial.replace(final)
            print(f"[{i}/{len(archivos)}] {nombre}: {tam} B, SHA-256 verificado", flush=True)
        sumas.append(f"{esperado}  {nombre}")
    (a.destino / "SHA256SUMS").write_text("\n".join(sumas) + "\n", encoding="utf-8")
    (a.destino / "procedencia.json").write_text(json.dumps(dict(
        dataset=REPO, revision=revision, licencia="cc-by-4.0", particion=a.particion,
        archivos=len(archivos), bytes=sum(f["lfs"]["size"] for f in archivos)), indent=2), encoding="utf-8")
    print(f"Hecho: {len(archivos)} archivos de {a.particion}, revisión {revision}")


if __name__ == "__main__":
    principal()
