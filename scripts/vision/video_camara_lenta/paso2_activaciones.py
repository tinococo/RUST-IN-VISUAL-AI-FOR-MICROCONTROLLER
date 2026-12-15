"""Activaciones de cada paso de WV-Anas-Benalla con TFLite BUILTIN_REF (igual bit a bit que la placa)."""
import os
from pathlib import Path
import numpy as np, tensorflow as tf
# Se ejecuta con .tflite-venv (TensorFlow 2.15.1); la raíz de NEUROYAMS-LAB contiene upstream/.
RAIZ = Path(os.environ.get("NEUROYAMS_LAB_RAIZ", Path(__file__).resolve().parents[4]))
it = tf.lite.Interpreter(model_path=str(RAIZ / "upstream/Wake_Vision/model_zoo/wv_quality_anas_benalla.tflite"),
    experimental_preserve_all_tensors=True, experimental_op_resolver_type=tf.lite.experimental.OpResolverType.BUILTIN_REF)
it.allocate_tensors()
x = np.load("entrada.npy"); it.set_tensor(it.get_input_details()[0]["index"], x); it.invoke()
out = {}
for o in it._get_ops_details():
    i = o["outputs"][0]; d = it._get_tensor_details(i, 0)
    q = it.get_tensor(i); s, z = d["quantization"]
    out[f"a{o['index']}"] = q; out[f"q{o['index']}"] = np.array([s, z])
    if len(o["inputs"]) > 1 and o["inputs"][1] >= 0:
        out[f"k{o['index']}"] = np.array(it._get_tensor_details(o["inputs"][1], 0)["shape"])
y = it.get_tensor(it.get_output_details()[0]["index"]); od = it.get_output_details()[0]
print("salida", y, od["quantization"]); out["salida"] = y
np.savez("activaciones.npz", **out)
