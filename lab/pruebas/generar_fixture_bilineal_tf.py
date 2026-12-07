r"""Genera `fixtures/bilineal_tf.npz`: referencias de TF para `redimension: "bilineal_tf"`.

Uso (necesita TensorFlow; el intérprete de la app no lo tiene):
    D:\investigacion\NEUROYAMS-LAB\.tflite-venv\Scripts\python.exe -I lab/pruebas/generar_fixture_bilineal_tf.py

Las imágenes de entrada son sintéticas (numpy con semilla fija), nunca imágenes con personas.
Guarda: la entrada, la salida de `tf.image.resize(..., 'bilinear')` en float32 y, para tres
contratos, el tensor final que produce el código de los autores (`test.py` de Wake Vision y
`cargar` de Nano-U), replicado aquí con TF 2.15.1.
"""
import json
from pathlib import Path

import numpy as np
import tensorflow as tf

LAB = Path(__file__).resolve().parents[1]
SALIDA = Path(__file__).with_name("fixtures") / "bilineal_tf.npz"
rng = np.random.default_rng(20261207)
out = {"tensorflow": np.array(tf.__version__)}

# Redimensiones sueltas (reducción, ampliación e identidad; vecinos en el borde).
casos = [(9, 13, 5, 7), (9, 13, 20, 30), (33, 41, 12, 16), (4, 4, 3, 3), (17, 23, 17, 23), (61, 83, 50, 50)]
for i, (h, w, H, W) in enumerate(casos):
    a = rng.integers(0, 256, (h, w, 3), dtype=np.uint8)
    out[f"rz{i}_entrada"] = a
    out[f"rz{i}_tam"] = np.array([H, W])
    out[f"rz{i}_salida"] = tf.image.resize(tf.constant(a), (H, W), "bilinear").numpy()

# Tensores finales de los contratos (imagen con una región saturada a 255 y otra a 0).
img = rng.integers(0, 256, (61, 83, 3), dtype=np.uint8)
img[:20, :30] = 255
img[40:, 50:] = 0
out["img_modelos"] = img
for id_ in ("wv-apighetti", "colabnas-k2-c3", "nanou-tinyagri"):
    e = json.loads((LAB / "modelos" / f"{id_}.json").read_text(encoding="utf-8"))["entrada"]
    _, H, W, _ = e["forma"]
    s, z = e["escala"], e["punto_cero"]
    if id_.startswith("nanou"):
        x = tf.image.resize(tf.cast(img, tf.float32) / 255.0, (H, W), method=tf.image.ResizeMethod.BILINEAR)
        x = ((x - 0.5) / 0.5).numpy()[None]
        q = np.clip(np.round(x / s) + z, -128, 127).astype(np.int8)
    else:
        x = tf.image.resize(tf.constant(img), (H, W), "bilinear")
        q = tf.dtypes.cast((x / s + z)[None], tf.uint8).numpy()   # test.py:87-90
    out[f"tensor_{id_}"] = q
SALIDA.parent.mkdir(exist_ok=True)
np.savez_compressed(SALIDA, **out)
print("escrito", SALIDA, SALIDA.stat().st_size, "B")
