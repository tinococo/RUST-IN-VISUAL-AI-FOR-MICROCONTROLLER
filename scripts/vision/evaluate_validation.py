"""Evalúa el TFLite existente y MicroFlow sobre validation; no entrena ni abre test."""
import subprocess
import tempfile
from prepare_baseline import ROOT, DATA, OUT, DIMS, CLASSES, digest, split, np, tf
import json

HOST = ROOT / "firmware" / "host-smoke"


def metrics(labels, predictions):
    confusion = np.zeros((CLASSES, CLASSES), dtype=np.int64)
    np.add.at(confusion, (labels, predictions), 1)
    tp = np.diag(confusion)
    def divide(a, b):
        return np.divide(a, b, out=np.zeros_like(a, dtype=np.float64), where=b != 0)
    precision = divide(tp, confusion.sum(axis=0))
    recall = divide(tp, confusion.sum(axis=1))
    f1 = divide(2 * precision * recall, precision + recall)
    return {
        "accuracy": float(np.mean(labels == predictions)),
        "macro_precision": float(precision.mean()),
        "macro_recall": float(recall.mean()),
        "macro_f1": float(f1.mean()),
        "confusion_matrix": confusion.tolist(),
        "per_class": [
            {"class": i, "support": int(confusion[i].sum()),
             "precision": float(precision[i]), "recall": float(recall[i]), "f1": float(f1[i])}
            for i in range(CLASSES)
        ],
    }


def main():
    manifest = json.loads((OUT / "manifest.json").read_text(encoding="utf-8"))
    model = OUT / "model.tflite"
    for path, key in [(DATA, "dataset_sha256"), (model, "model_sha256"),
                      (OUT / "fixtures.rs", "fixtures_sha256")]:
        if digest(path, "sha256") != manifest[key]:
            raise RuntimeError(f"SHA256 no coincide: {path.name}")
    if tf.__version__ != manifest["tensorflow"] or np.__version__ != manifest["numpy"]:
        raise RuntimeError("Las versiones no coinciden con el manifest.")
    with np.load(DATA, allow_pickle=False) as data:
        x, y = split(data, "val", 1712)
    y = y.astype(np.int64)
    runtime = tf.lite.Interpreter(model_path=str(model), num_threads=1,
        experimental_op_resolver_type=tf.lite.experimental.OpResolverType.BUILTIN_REF)
    runtime.allocate_tensors()
    inp, out = runtime.get_input_details()[0], runtime.get_output_details()[0]
    if (tuple(inp["shape"]) != (1, DIMS) or tuple(out["shape"]) != (1, CLASSES)
            or inp["dtype"] != np.int8 or out["dtype"] != np.int8):
        raise RuntimeError("Shapes o tipos inesperados.")
    si, zi = inp["quantization"]
    so, zo = out["quantization"]
    if (si, zi, so, zo) != tuple(manifest[k] for k in
            ("input_scale", "input_zero", "output_scale", "output_zero")) or si <= 0 or so <= 0:
        raise RuntimeError("Parámetros de cuantización incompatibles.")
    inputs = np.clip(np.rint(x / si) + zi, -128, 127).astype(np.int8)
    reference = np.empty((len(y), CLASSES), dtype=np.int8)
    for i, row in enumerate(inputs):
        runtime.set_tensor(inp["index"], row.reshape(1, DIMS))
        runtime.invoke()
        reference[i] = runtime.get_tensor(out["index"]).reshape(-1)
    ids = np.asarray(manifest["fixture_validation_indices"], dtype=np.int64)
    if (ids.shape != (CLASSES,) or not np.array_equal(y[ids], manifest["labels"])
            or not np.array_equal(reference[ids], manifest["reference_int8"])):
        raise RuntimeError("La referencia no reproduce los fixtures originales.")
    # El modo normal de Rust sigue ejecutando las ocho comprobaciones previas.
    subprocess.run(["cargo", "+stable", "run", "--release"], cwd=HOST, check=True)
    with tempfile.TemporaryDirectory(prefix="validation-", dir=OUT) as tmp:
        from pathlib import Path
        path = Path(tmp) / "inputs.bin"
        inputs.tofile(path)
        run = subprocess.run(
            ["cargo", "+stable", "run", "--release", "--", "--validation", str(path)],
            cwd=HOST, stdout=subprocess.PIPE, check=True)
    if len(run.stdout) != len(y) * CLASSES * 4:
        raise RuntimeError("Cantidad de logits Rust inesperada.")
    rust = np.frombuffer(run.stdout, dtype="<f4").reshape(len(y), CLASSES)
    if not np.isfinite(rust).all():
        raise RuntimeError("MicroFlow produjo valores no finitos.")
    ref_float = np.float32(so) * (reference.astype(np.int32) - zo).astype(np.float32)
    errors = np.abs(rust.astype(np.float64) - ref_float.astype(np.float64))
    pred_ref, pred_rust = reference.argmax(axis=1), rust.argmax(axis=1)
    equal = pred_ref == pred_rust
    within = (errors <= 2.0001 * so).all(axis=1)
    report = {
        "scope": "BloodMNIST validation only; not a performance benchmark",
        "samples": len(y), "model_sha256": manifest["model_sha256"],
        "dataset_sha256": manifest["dataset_sha256"],
        "fixtures_sha256": manifest["fixtures_sha256"],
        "cargo_lock_sha256": digest(HOST / "Cargo.lock", "sha256"),
        "tensorflow": tf.__version__, "numpy": np.__version__,
        "rustc": subprocess.check_output(["rustc", "+stable", "-Vv"], text=True).strip(),
        "cargo": subprocess.check_output(["cargo", "+stable", "-V"], text=True).strip(),
        "git_head": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "git_status_tracked": subprocess.check_output(
            ["git", "status", "--porcelain", "--untracked-files=no"], cwd=ROOT, text=True).strip(),
        "tflite_int8": metrics(y, pred_ref),
        "microflow_int8": metrics(y, pred_rust),
        "agreement": {
            "argmax_matches": int(equal.sum()),
            "all_logits_within_tolerance": int(within.sum()),
            "pass_both": int((equal & within).sum()),
            "tolerance": float(2.0001 * so),
            "max_abs_logit_error": float(errors.max()),
            "mean_abs_logit_error": float(errors.mean()),
            "max_error_in_quantization_steps": float(errors.max() / so),
            "failed_validation_indices": np.flatnonzero(~(equal & within)).tolist(),
        },
        "float32": "Not available: original unquantized weights were not saved.",
    }
    dest = OUT / "validation-report.json"
    dest.write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")
    for name in ("tflite_int8", "microflow_int8"):
        print(name, json.dumps({k: v for k, v in report[name].items()
                               if k not in ("confusion_matrix", "per_class")}))
    print("agreement", json.dumps(report["agreement"]))
    print("Reporte:", dest)
    # Una divergencia es un resultado científico: se guarda el reporte antes de devolver error.
    return 0 if (equal & within).all() else 1


if __name__ == "__main__":
    raise SystemExit(main())
