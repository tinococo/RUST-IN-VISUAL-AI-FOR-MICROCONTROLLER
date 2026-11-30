"""Prepara MobileNet y dos fixtures upstream sin publicar pesos ni imágenes."""
from pathlib import Path
import hashlib
import re
import struct
import urllib.request
import json
import numpy as np
import tensorflow as tf
from tensorflow.lite.python import schema_py_generated as s

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / ".vision-data"
OUT = ROOT / "firmware/host-smoke/generated"
REV = "89ad16ddab98913126909965151127d744a92572"
URL = "https://raw.githubusercontent.com/matteocarnelos/microflow-rs/" + REV
ORIGINAL = "808cfdfc0cf3a6fa6f6fa26bfa379ea97c16d5db7334637766e39c3408502e9d"
FIXED = "77cac99d46416295fc3ec9cf752dec8e0c8aafd9421475da6c86439aee22e1c4"
INDICES = (33,36,40,44,48,52,56,60,64,68,72,76,80,84)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def git_blob(data):
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()

DATA.mkdir(exist_ok=True)
OUT.mkdir(parents=True, exist_ok=True)
src = DATA / "person_detect.tflite"
if not src.exists():
    src.write_bytes(urllib.request.urlopen(URL + "/models/person_detect.tflite", timeout=60).read())
original = src.read_bytes()
assert sha(original) == ORIGINAL, "SHA256 original inesperado"
assert git_blob(original) == "8159d01e5b5971605fbd2d8a22d16a74b4ec178b"
raw = bytearray(original)
graph = s.Model.GetRootAsModel(raw, 0).Subgraphs(0)
positions = set()
for idx in INDICES:
    t = graph.Tensors(idx)
    q = t.Quantization()
    assert t.ShapeLength() == 1 and t.Type() == s.TensorType.INT32
    assert q.QuantizedDimension() == 3
    offset = q._tab.Offset(16)
    assert offset != 0
    positions.add(q._tab.Pos + offset)
for pos in positions:
    struct.pack_into("<i", raw, pos, 0)
assert sha(raw) == FIXED, "SHA256 de la reparación inesperado"
(OUT / "person_detect.tflite").write_bytes(raw)

# Los fixtures upstream ya están cuantizados; no reconvertir imágenes BMP.
features = urllib.request.urlopen(URL + "/samples/features/person_detect.rs", timeout=60).read()
assert git_blob(features) == "50e04045d7db8785d800f5a7b9a19449f7b6ebe9"
(OUT / "person_features.rs").write_bytes(features)
source = features.decode("utf-8")
interpreter = tf.lite.Interpreter(
    model_path=str(OUT / "person_detect.tflite"),
    experimental_op_resolver_type=tf.lite.experimental.OpResolverType.BUILTIN_REF,
    num_threads=1,
)
interpreter.allocate_tensors()
inp, out = interpreter.get_input_details()[0], interpreter.get_output_details()[0]
assert list(inp["shape"]) == [1,96,96,1] and inp["dtype"] == np.int8
assert list(out["shape"]) == [1,2] and out["dtype"] == np.int8
scale, zero = out["quantization"]
assert scale == 1/256 and zero == -128
reference = []
for name in ("PERSON", "NO_PERSON"):
    block = re.search(r"pub const " + name + r":.*?matrix!\[(.*?)\]\];", source, re.S)
    assert block is not None, name
    values = [int(x) for x in re.findall(r"\[\s*(-?\d+)\s*\]", block.group(1))]
    assert len(values) == 96*96 and all(-128 <= x <= 127 for x in values), name
    interpreter.set_tensor(inp["index"], np.array(values, dtype=np.int8).reshape(1,96,96,1))
    interpreter.invoke()
    result = interpreter.get_tensor(out["index"]).reshape(-1).tolist()
    reference.append(result)
    print(name, "reference_int8=", result, "clase=", int(np.argmax(result)))
(OUT / "person_reference.rs").write_text(
    "pub const EXPECTED: [[i8; 2]; 2] = " + str(reference) + ";\n", encoding="utf-8"
)
manifest = {
    "upstream_commit": REV, "model_original_sha256": ORIGINAL,
    "model_fixed_sha256": FIXED, "features_sha256": sha(features),
    "reference_sha256": sha((OUT / "person_reference.rs").read_bytes()),
    "tensorflow": tf.__version__, "numpy": np.__version__,
    "resolver": "BUILTIN_REF", "reference_int8": reference,
    "bias_indices_repaired": INDICES, "physical_fields_changed": len(positions),
    "bytes_changed": sum(a != b for a,b in zip(original,raw)),
}
(OUT / "person_manifest.json").write_text(json.dumps(manifest, indent=2)+"\n", encoding="utf-8")
print("PERSON_PREPARE=PASS")
