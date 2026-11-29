"""Prepara un control lineal INT8 de BloodMNIST y fixtures locales."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
from urllib.request import urlopen

os.environ.setdefault("TF_ENABLE_ONEDNN_OPTS", "0")
os.environ.setdefault("TF_DETERMINISTIC_OPS", "1")
os.environ.setdefault("CUDA_VISIBLE_DEVICES", "-1")

import numpy as np
import tensorflow as tf

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / ".vision-data" / "bloodmnist.npz"
OUT = ROOT / "firmware" / "host-smoke" / "generated"
URL = "https://zenodo.org/records/10519652/files/bloodmnist.npz?download=1"
MD5 = "7053d0359d879ad8a5505303e11de1dc"
SEED = 42
DIMS = 28 * 28 * 3
CLASSES = 8


def digest(path, algorithm):
    h = hashlib.new(algorithm)
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def acquire():
    DATA.parent.mkdir(parents=True, exist_ok=True)
    if not DATA.exists():
        tmp = DATA.with_suffix(".partial")
        with urlopen(URL, timeout=120) as response, tmp.open("wb") as stream:
            shutil.copyfileobj(response, stream)
        if digest(tmp, "md5") != MD5:
            tmp.unlink()
            raise RuntimeError("Checksum oficial no coincide.")
        tmp.replace(DATA)
    if digest(DATA, "md5") != MD5:
        raise RuntimeError("Archivo local inválido; retirar y descargar nuevamente.")


def split(data, name, count):
    images, labels = data[name + "_images"], data[name + "_labels"].reshape(-1)
    if images.shape != (count, 28, 28, 3) or images.dtype != np.uint8:
        raise ValueError("Dimensión inesperada en " + name)
    if labels.shape != (count,) or not np.all((0 <= labels) & (labels < CLASSES)):
        raise ValueError("Etiquetas inválidas en " + name)
    return images.reshape(count, DIMS).astype(np.float32) / 255.0, labels


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--epochs", type=int, default=10)
    args = parser.parse_args()
    if args.epochs < 1:
        raise ValueError("epochs debe ser positivo.")
    tf.keras.utils.set_random_seed(SEED)
    tf.config.experimental.enable_op_determinism()
    acquire()
    with np.load(DATA, allow_pickle=False) as data:
        x, y = split(data, "train", 11959)
        xv, yv = split(data, "val", 1712)
        # No abrir ni utilizar test para calibrar, ajustar o seleccionar fixtures.
    model = tf.keras.Sequential([
        tf.keras.Input(shape=(DIMS,), name="pixels"),
        tf.keras.layers.Dense(CLASSES, name="logits"),
    ])
    model.compile(optimizer="adam",
                  loss=tf.keras.losses.SparseCategoricalCrossentropy(from_logits=True),
                  metrics=["accuracy"])
    model.fit(x, y, validation_data=(xv, yv), epochs=args.epochs, batch_size=64)
    rng = np.random.default_rng(SEED)
    calibration = rng.choice(len(x), size=256, replace=False)

    def representative():
        for i in calibration:
            yield [x[i:i+1]]

    converter = tf.lite.TFLiteConverter.from_keras_model(model)
    converter.optimizations = [tf.lite.Optimize.DEFAULT]
    converter.representative_dataset = representative
    converter.target_spec.supported_ops = [tf.lite.OpsSet.TFLITE_BUILTINS_INT8]
    converter.inference_input_type = tf.int8
    converter.inference_output_type = tf.int8
    blob = converter.convert()
    runtime = tf.lite.Interpreter(model_content=blob, num_threads=1,
                                 experimental_op_resolver_type=tf.lite.experimental.OpResolverType.BUILTIN_REF)
    runtime.allocate_tensors()
    inp, out = runtime.get_input_details()[0], runtime.get_output_details()[0]
    if tuple(inp["shape"]) != (1, DIMS) or tuple(out["shape"]) != (1, CLASSES):
        raise RuntimeError("Shapes no compatibles.")
    if inp["dtype"] != np.int8 or out["dtype"] != np.int8:
        raise RuntimeError("Se requiere INT8.")
    for d in runtime.get_tensor_details():
        if len(d["quantization_parameters"]["scales"]) > 1:
            raise RuntimeError("MicroFlow FullyConnected requiere comprobar cuantización por tensor.")
    si, zi = inp["quantization"]
    so, zo = out["quantization"]
    if si <= 0 or so <= 0:
        raise RuntimeError("Escala inválida.")
    # Una imagen de validation por clase, fijada por el orden oficial.
    indices = [int(np.flatnonzero(yv == c)[0]) for c in range(CLASSES)]
    samples, expected = [], []
    for i in indices:
        q = np.clip(np.rint(xv[i] / si) + zi, -128, 127).astype(np.int8)
        runtime.set_tensor(inp["index"], q.reshape(1, DIMS))
        runtime.invoke()
        pred = runtime.get_tensor(out["index"]).reshape(-1).astype(int)
        samples.append(q.tolist())
        expected.append(pred.tolist())
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "model.tflite").write_bytes(blob)

    def rust_array(rows):
        return ",\n".join("    [" + ", ".join(map(str, row)) + "]" for row in rows)

    fixture = (
        "// Generado localmente; no subir imágenes ni pesos sin autorización.\n"
        f"pub const INPUTS: [[i8; {DIMS}]; {CLASSES}] = [\n{rust_array(samples)}\n];\n"
        f"pub const EXPECTED: [[i8; {CLASSES}]; {CLASSES}] = [\n{rust_array(expected)}\n];\n"
        f"pub const OUTPUT_SCALE: f32 = {float(so):.12e}_f32;\n"
        f"pub const OUTPUT_ZERO: i32 = {int(zo)};\n"
    )
    (OUT / "fixtures.rs").write_text(fixture, encoding="utf-8")
    manifest = {
        "dataset": "BloodMNIST 28 RGB", "source": URL,
        "dataset_sha256": digest(DATA, "sha256"), "dataset_md5": MD5,
        "dataset_license": "CC BY 4.0; cite MedMNIST and Acevedo et al.",
        "model_sha256": hashlib.sha256(blob).hexdigest(),
        "fixtures_sha256": digest(OUT / "fixtures.rs", "sha256"),
        "tensorflow": tf.__version__, "numpy": np.__version__,
        "seed": SEED, "epochs": args.epochs, "batch_size": 64,
        "calibration_train_indices": calibration.tolist(),
        "fixture_validation_indices": indices, "labels": yv[indices].tolist(),
        "input_scale": float(si), "input_zero": int(zi),
        "output_scale": float(so), "output_zero": int(zo),
        "reference_int8": expected,
        "scope": "Engineering smoke test; not a final test-set evaluation."
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("Modelo y ocho fixtures generados en", OUT)
    print("SHA256 del modelo:", manifest["model_sha256"])


if __name__ == "__main__":
    main()
