"""Crea las entradas BUILTIN_REF usadas por el firmware detector USB."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path

import numpy as np
import tensorflow as tf


REPO = Path(__file__).resolve().parents[2]
LAB = REPO.parent
MODELOS = (
    ("swift-yolo-person-192", "swift", "upstream/sscma-person-swift-yolo/person_detection_int8.tflite"),
    ("tinyengine-detection", "te", "upstream/tinyengine/assets/detection.tflite"),
)


def sha256(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


def crear(cache: Path, destino: Path, lista: Path) -> None:
    cache = cache.resolve()
    destino = destino.resolve()
    lista = lista.resolve()
    destino.mkdir(parents=True, exist_ok=True)
    filas = []
    manifest = {
        "secuencia": "MOT17-09",
        "fotograma_secuencia": 1,
        "preprocesado": "scripts/vision/conteo_personas_host.py",
        "resolvedor": "TFLite BUILTIN_REF",
        "tensorflow": tf.__version__,
        "modelos": {},
    }

    for nombre, abreviatura, ruta_modelo in MODELOS:
        cache_npy = cache / f"MOT17-09_{abreviatura}.npy"
        original = np.load(cache_npy, mmap_mode="r")[:1]
        if nombre == "swift-yolo-person-192":
            entrada = (original.astype(np.int16) - 128).astype(np.int8)
        else:
            entrada = ((original.astype(np.float32) / 255) * 2 - 1).astype(np.float32)

        modelo = LAB / ruta_modelo
        interprete = tf.lite.Interpreter(
            model_path=str(modelo),
            num_threads=1,
            experimental_op_resolver_type=tf.lite.experimental.OpResolverType.BUILTIN_REF,
        )
        interprete.allocate_tensors()
        detalle_entrada = interprete.get_input_details()[0]
        if tuple(detalle_entrada["shape"]) != tuple(entrada.shape) or detalle_entrada["dtype"] != entrada.dtype:
            raise ValueError(f"La entrada preprocesada no coincide con el contrato de {nombre}")
        interprete.set_tensor(detalle_entrada["index"], entrada)
        interprete.invoke()
        detalles_salida = interprete.get_output_details()
        bytes_entrada = entrada.tobytes()
        bytes_salida = b"".join(interprete.get_tensor(d["index"]).tobytes() for d in detalles_salida)

        carpeta = destino / nombre
        carpeta.mkdir(exist_ok=True)
        (carpeta / "entrada.bin").write_bytes(bytes_entrada)
        (carpeta / "salida.bin").write_bytes(bytes_salida)
        ruta_relativa = carpeta.relative_to(REPO).as_posix()
        filas.append((nombre, f"lab:{ruta_modelo}",
                      f"{ruta_relativa}/entrada.bin", f"{ruta_relativa}/salida.bin", ""))
        manifest["modelos"][nombre] = {
            "ruta": ruta_modelo,
            "sha256_modelo": sha256(modelo.read_bytes()),
            "entrada": {"forma": [int(v) for v in entrada.shape], "dtype": str(entrada.dtype),
                        "bytes": len(bytes_entrada), "sha256": sha256(bytes_entrada)},
            "salidas": [{"forma": [int(v) for v in d["shape"]], "dtype": str(d["dtype"])}
                        for d in detalles_salida],
            "bytes_salida_concatenada": len(bytes_salida),
            "sha256_salida_concatenada": sha256(bytes_salida),
        }

    lista.parent.mkdir(parents=True, exist_ok=True)
    with lista.open("w", newline="", encoding="utf-8") as archivo:
        escritor = csv.writer(archivo, lineterminator="\n")
        escritor.writerow(("nombre", "modelo", "entrada", "salida", "lote"))
        escritor.writerows(filas)
    (destino / "procedencia.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(json.dumps(manifest, indent=2, ensure_ascii=False))
    print(f"Lista de modelos: {lista}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=LAB / "datasets/mot17/cache")
    parser.add_argument(
        "--destino", type=Path,
        default=REPO / "results/fases/fase1/detector-personas/fixtures-conteo-usb",
    )
    parser.add_argument(
        "--lista", type=Path,
        default=REPO / "firmware/tflm-esp-nn-arena/listas/detectores-conteo.csv",
    )
    args = parser.parse_args()
    crear(args.cache, args.destino, args.lista)


if __name__ == "__main__":
    main()
