"""Adquisición reproducible de los modelos entrenados de NEUROYAMS.

Descarga cada artefacto desde su fuente oficial fijada (commit o URL de
publicación), verifica tamaño y SHA-256 contra el manifiesto y lo guarda en
<destino>/<ruta del manifiesto>. No sobrescribe archivos existentes que ya
coinciden; un archivo existente con otro SHA-256 se informa y no se toca.

Fuentes:
- Repositorios Git sin LFS (Wake Vision, TinyEngine, Nano-U): raw.githubusercontent.com en el commit fijado.
- MCUNet: URL de publicación de hanlab18.mit.edu enlazada desde mit-han-lab/mcunet.
- MicroNets (ML-zoo): API batch de Git LFS con el OID (= SHA-256) del puntero del commit fec0bb5.
  El repositorio se trasladó de ARM-software/ML-zoo a Arm-Examples/ML-zoo (redirección 307
  comprobada el 2026-12-04); se usa la URL nueva directamente.
- TinyissimoYOLO: no hay pesos publicados; los ONNX con pesos aleatorios se regeneran
  con los scripts de los PR #41 y #46 (no se descargan).
- STYOLO/STResNet: no se descargan (licencia SLA0044, cláusula 4). MCUBench: sin fuente oficial.

Uso:
    python -I scripts/vision/adquirir_modelos.py --manifiesto results/modelos/inventario-modelos/manifiesto.csv \
        --destino <directorio nuevo> [--solo nombre1,nombre2]
"""
import argparse
import csv
import hashlib
import json
import pathlib
import sys
import urllib.request

AGENTE = {"User-Agent": "neuroyams-adquisicion/1.0"}
REPOS = {  # prefijo local -> (propietario/repositorio, commit)
    "upstream/Wake_Vision/": ("harvard-edge/Wake_Vision", "bab1ce4a8ef20a7ef90858279b1a2a0796125946"),
    "upstream/tinyengine/": ("mit-han-lab/tinyengine", "47bb283ce9d7e33c6fea623b3792726046dc9cfa"),
    "upstream/Nano-U/": ("federico-pizz/Nano-U", "db997cab10813b3efb57591bea662f32e85550a4"),
}
MCUNET = "https://hanlab18.mit.edu/projects/tinyml/mcunet/release/"
MLZOO = {
    "vww2_50_50_INT8.tflite": "micronet_vww2",
    "vww3_128_128_INT8.tflite": "micronet_vww3",
    "vww4_128_128_INT8.tflite": "micronet_vww4",
}


def url_lfs(oid, tam):
    cuerpo = json.dumps({"operation": "download", "transfers": ["basic"],
                         "objects": [{"oid": oid, "size": tam}]}).encode()
    req = urllib.request.Request("https://github.com/Arm-Examples/ML-zoo.git/info/lfs/objects/batch", data=cuerpo,
                                 headers={**AGENTE, "Accept": "application/vnd.git-lfs+json",
                                          "Content-Type": "application/vnd.git-lfs+json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        obj = json.load(r)["objects"][0]
    return obj["actions"]["download"]["href"]


def url_oficial(fila):
    ruta = fila["ruta"]
    for pref, (repo, commit) in REPOS.items():
        if ruta.startswith(pref):
            return f"https://raw.githubusercontent.com/{repo}/{commit}/{ruta[len(pref):]}"
    nombre = ruta.rsplit("/", 1)[-1]
    if ruta.startswith("upstream/mcunet-release/"):
        return MCUNET + nombre
    if ruta.startswith("upstream/mlzoo-micronets/"):
        return url_lfs(fila["sha256"], int(fila["bytes"]))
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifiesto", required=True)
    ap.add_argument("--destino", required=True)
    ap.add_argument("--solo", default="")
    a = ap.parse_args()
    solo = {x for x in a.solo.split(",") if x}
    destino = pathlib.Path(a.destino)
    fallos = 0
    for f in csv.DictReader(open(a.manifiesto, encoding="utf-8")):
        if (solo and f["nombre"] not in solo) or not f["sha256"]:
            continue
        url = url_oficial(f)
        if url is None:
            print(f"{f['nombre']}: sin descarga (se regenera o no es redistribuible)")
            continue
        salida = destino / f["ruta"]
        if salida.exists():
            h = hashlib.sha256(salida.read_bytes()).hexdigest()
            print(f"{f['nombre']}: ya existe, {'coincide' if h == f['sha256'] else 'SHA-256 DISTINTO, no se toca'}")
            fallos += h != f["sha256"]
            continue
        with urllib.request.urlopen(urllib.request.Request(url, headers=AGENTE), timeout=120) as r:
            datos = r.read()
        h = hashlib.sha256(datos).hexdigest()
        if h != f["sha256"] or len(datos) != int(f["bytes"]):
            print(f"{f['nombre']}: VERIFICACIÓN FALLIDA ({len(datos)} B, {h[:16]}…); no se guarda")
            fallos += 1
            continue
        salida.parent.mkdir(parents=True, exist_ok=True)
        salida.write_bytes(datos)
        print(f"{f['nombre']}: descargado y verificado ({len(datos)} B)")
    sys.exit(1 if fallos else 0)


if __name__ == "__main__":
    main()
