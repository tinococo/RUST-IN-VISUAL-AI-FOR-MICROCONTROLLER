#!/usr/bin/env python
"""Oráculo BUILTIN_REF de la Fase II (PT1.3): fixtures sintéticas y de Wake Vision.

Genera, para colabnas-k2-c3, wv-anas-benalla y wv-benx13:
  - 32 entradas sintéticas, su salida y el SHA-256 de cada tensor de activación
    (en el repo: results/fases/fase2/fixtures/<modelo>/);
  - los tensores intermedios completos (fuera del repo, NY_FIXTURES_DIR);
  - 500 imágenes de Wake Vision preprocesadas con el protocolo zoo (fuera del repo,
    NY_FIXTURES_WV), identificadas solo por n y SHA del tensor.

Privacidad: las imágenes muestran personas. No se escriben ni imprimen nombres de
archivo, rutas de imagen ni imágenes; solo tensores preprocesados en NY_FIXTURES_WV.

Selección de las 500: las 500 primeras filas en el orden de los parquet (orden de
archivo y de fila), idéntico al de `evaluar_wake_vision.py --limite 500`.

Uso: python -I scripts/fase2/oraculo_builtin_ref.py [--sin-wv] [--modelos a,b]
"""
import argparse
import csv
import datetime
import glob
import hashlib
import importlib.util
import json
import os
import subprocess

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
import numpy as np
import pyarrow.parquet as pq
import tensorflow as tf

RAIZ_LAB = "D:/investigacion/NEUROYAMS-LAB"
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MODELOS = ["colabnas-k2-c3", "wv-anas-benalla", "wv-benx13"]
DIR_REPO = os.path.join(REPO, "results/fases/fase2/fixtures")
DIR_TMP = os.environ.get("NY_FIXTURES_DIR", RAIZ_LAB + "/tmp-fase2/fixtures")
DIR_WV = os.environ.get("NY_FIXTURES_WV", RAIZ_LAB + "/tmp-fase2/fixtures-wv")
DATOS_WV = RAIZ_LAB + "/datasets/wake-vision/test"
N_WV = 500


def sha(b):
    return hashlib.sha256(b).hexdigest()


def cargar_evaluador():
    """Reutiliza el código del evaluador de Wake Vision (preprocesar, predicción)."""
    ruta = os.path.join(REPO, "scripts/vision/evaluar_wake_vision.py")
    spec = importlib.util.spec_from_file_location("evaluar_wake_vision", ruta)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def crear(ruta):
    it = tf.lite.Interpreter(
        model_path=ruta, num_threads=1, experimental_preserve_all_tensors=True,
        experimental_op_resolver_type=tf.lite.experimental.OpResolverType.BUILTIN_REF)
    it.allocate_tensors()
    return it


def entradas_sinteticas(forma):
    """Las 32 entradas de la §9 del diseño: (nombre, semilla, array uint8)."""
    _, H, W, C = forma
    out = [("todo_0", "", np.zeros(forma, np.uint8)),
           ("todo_255", "", np.full(forma, 255, np.uint8))]
    i, j = np.indices((H, W))
    d = (((i + j) % 2) * 255).astype(np.uint8)
    out.append(("damero_0_255", "", np.broadcast_to(d[None, :, :, None], forma).copy()))
    gh = np.round(255 * j / max(W - 1, 1)).astype(np.uint8)
    out.append(("gradiente_horizontal", "", np.broadcast_to(gh[None, :, :, None], forma).copy()))
    gv = np.round(255 * i / max(H - 1, 1)).astype(np.uint8)
    out.append(("gradiente_vertical", "", np.broadcast_to(gv[None, :, :, None], forma).copy()))
    c = np.zeros(forma, np.uint8)
    c[..., 0] = 255
    out.append(("canal_unico_255_R", "", c))
    for s in range(26):
        out.append((f"uniforme_semilla_{s}", s,
                    np.random.default_rng(s).integers(0, 256, size=forma, dtype=np.uint8)))
    assert len(out) == 32
    return out


def activaciones(it):
    """Índices de tensores de activación (entrada y salidas de operadores) y su productor."""
    prod = {}
    for op in it._get_ops_details():
        for t in op["outputs"]:
            prod[int(t)] = op["op_name"]
    ent = int(it.get_input_details()[0]["index"])
    prod.setdefault(ent, "ENTRADA")
    return prod


def volcar_tensores(it, idx):
    return {t: np.ascontiguousarray(it.get_tensor(t)).tobytes() for t in idx}


def escribir(ruta, datos):
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta, "wb") as fh:
        fh.write(datos)


def sinteticas(nombre, meta, tmp_dir):
    it = crear(os.path.join(RAIZ_LAB, meta["ruta"]))
    ent, sal = it.get_input_details()[0], it.get_output_details()[0]
    prod = activaciones(it)
    det = {int(d["index"]): d for d in it.get_tensor_details()}
    inter, filas = {}, []
    base = os.path.join(DIR_REPO, nombre)
    for k, (nom, semilla, x) in enumerate(entradas_sinteticas([int(v) for v in ent["shape"]])):
        nn = f"{k:02d}"
        it.set_tensor(ent["index"], x)
        it.invoke()
        y = it.get_tensor(sal["index"]).copy()
        assert y.dtype == np.uint8
        tens = volcar_tensores(it, prod)
        escribir(f"{base}/sinteticas/{nn}/entrada.bin", x.tobytes())
        escribir(f"{base}/sinteticas/{nn}/salida.bin", y.tobytes())
        inter[nn] = {str(t): sha(b) for t, b in tens.items()}
        for t, b in tens.items():
            escribir(f"{tmp_dir}/{nombre}/{nn}/t{t}.bin", b)
        filas.append([k, nom, semilla, sha(x.tobytes()), sha(y.tobytes())])
    inter["_tensores"] = {str(t): {"nombre": det[t]["name"], "forma": [int(v) for v in det[t]["shape"]],
                                   "dtype": np.dtype(det[t]["dtype"]).name, "operador_productor": p}
                          for t, p in prod.items()}
    with open(f"{base}/sinteticas.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["indice", "nombre", "semilla", "sha256_entrada", "sha256_salida"])
        w.writerows(filas)
    with open(f"{base}/intermedios.json", "w", encoding="utf-8", newline="\n") as fh:
        json.dump(inter, fh, indent=1, sort_keys=True)


def wake_vision(modelos, ev):
    """500 primeras filas en orden de parquet; protocolo zoo; BUILTIN_REF."""
    ficheros = sorted(glob.glob(os.path.join(DATOS_WV, "*.parquet")))
    imgs, etqs = [], []
    for f in ficheros:
        for lote in pq.ParquetFile(f).iter_batches(batch_size=128, columns=["image", "person"]):
            imgs += lote.column("image").field("bytes").to_pylist()
            etqs += lote.column("person").to_pylist()
            if len(imgs) >= N_WV:
                break
        if len(imgs) >= N_WV:
            break
    imgs, etqs = imgs[:N_WV], etqs[:N_WV]
    assert all(e in (0, 1) for e in etqs)
    sumas = os.path.join(DATOS_WV, "SHA256SUMS")
    sha_fuente = sha(open(sumas, "rb").read()) if os.path.isfile(sumas) else None
    resumen = {"N": len(imgs), "positivos": int(sum(etqs)), "negativos": int(len(etqs) - sum(etqs)),
               "criterio_seleccion": "las 500 primeras filas en orden de parquet (nombre de archivo y fila), "
                                     "igual que evaluar_wake_vision.py --limite 500",
               "protocolo": "zoo (decode_image + tf.image.resize bilineal sin antialias + trunc uint8)",
               "fuente": "Harvard-Edge/Wake-Vision, test",
               "sha256_de_SHA256SUMS_del_dataset": sha_fuente,
               "primer_parquet": os.path.basename(ficheros[0]) if ficheros else None,
               "acierto_builtin_ref": {}}
    for nombre, meta in modelos.items():
        it = crear(os.path.join(RAIZ_LAB, meta["ruta"]))
        ent, sal = it.get_input_details()[0], it.get_output_details()[0]
        _, H, W, C = [int(v) for v in ent["shape"]]
        esc, zp = np.float32(ent["quantization"][0]), np.float32(ent["quantization"][1])
        base = f"{DIR_WV}/{nombre}"
        filas, ok = [], 0
        for n, (datos, y) in enumerate(zip(imgs, etqs)):
            dec = tf.io.decode_image(datos, channels=C, expand_animations=False)
            img = ev.preprocesar(dec, "zoo", H, W)
            x = (img / esc + zp)
            x = np.clip(x, 0, 255).astype(np.uint8)[None]
            it.set_tensor(ent["index"], x)
            it.invoke()
            p = it.get_tensor(sal["index"]).copy()
            ok += int(int(p.argmax()) == y)
            escribir(f"{base}/{n:03d}/entrada.bin", x.tobytes())
            escribir(f"{base}/{n:03d}/salida.bin", p.tobytes())
            filas.append([n, sha(x.tobytes()), y, sha(p.tobytes())])
        with open(f"{base}/indice.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh, lineterminator="\n")
            w.writerow(["n", "sha256_entrada", "etiqueta", "sha256_salida"])
            w.writerows(filas)
        resumen["acierto_builtin_ref"][nombre] = {"aciertos": ok, "n": len(imgs),
                                                  "porcentaje": round(100 * ok / len(imgs), 2)}
        print(f"{nombre}: acierto {ok}/{len(imgs)}", flush=True)
    return resumen


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--modelos", default=",".join(MODELOS))
    ap.add_argument("--sin-wv", action="store_true")
    a = ap.parse_args()
    modelos = {}
    for n in a.modelos.split(","):
        meta = json.load(open(os.path.join(REPO, f"lab/modelos/{n}.json"), encoding="utf-8"))
        real = sha(open(os.path.join(RAIZ_LAB, meta["ruta"]), "rb").read())
        if real != meta["sha256"]:
            raise SystemExit(f"{n}: SHA del .tflite no coincide ({real} != {meta['sha256']})")
        modelos[n] = meta
    for n, meta in modelos.items():
        sinteticas(n, meta, DIR_TMP)
        print(f"{n}: sintéticas listas", flush=True)
    commit = subprocess.run(["git", "-C", REPO, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    prov = {"tensorflow": tf.__version__, "numpy": np.__version__,
            "interprete": "tf.lite.Interpreter(BUILTIN_REF, experimental_preserve_all_tensors=True, num_threads=1)",
            "tflite_sha256": {n: m["sha256"] for n, m in modelos.items()},
            "commit_base": commit,
            "fecha_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    if not a.sin_wv:
        res = wake_vision(modelos, cargar_evaluador())
        os.makedirs(DIR_REPO, exist_ok=True)
        json.dump(res, open(f"{DIR_REPO}/wake-vision-resumen.json", "w", encoding="utf-8", newline="\n"),
                  indent=2, ensure_ascii=False)
    json.dump(prov, open(f"{DIR_REPO}/procedencia.json", "w", encoding="utf-8", newline="\n"), indent=2)


if __name__ == "__main__":
    main()
