"""Comprueba cómo cuantiza el conversor de TFLite una CONCATENATION cuyas entradas tienen rangos distintos.

Motivo: el kernel INT8 de CONCATENATION de TFLM exige que cada entrada tenga la
misma escala y zero point que la salida (`concatenation.cc:178-184` en
tflite-micro c30ea54c y esp-tflite-micro 131773e6) y no recuantiza. BU-Net, el
profesor de Nano-U, concatena saltos del encoder con el decoder
(`architectures.py:119-122`); Nano-U no tiene CONCATENATION.

Construye dos grafos sintéticos con pesos fijos (sin entrenamiento, sin datos):
1. Concatenate de dos ramas con rangos de activación 1:20;
2. el bloque de subida de BU-Net en miniatura: UpSampling2D (nearest) +
   Concatenate con un salto del encoder.
Los cuantiza a INT8 completo con un conjunto representativo pseudoaleatorio
(semilla 0) y registra, para cada CONCATENATION, las escalas y zero points de
entradas y salida, y si el conversor insertó operadores de recuantización.

No es una medición de BU-Net (no hay TFLite publicado de BU-Net): solo
caracteriza el conversor de TF 2.15.1.

Uso (.tflite-venv): python -I scripts/vision/probar_concat_cuantizada.py --salida <json>
"""

import argparse
import json
from pathlib import Path

import numpy as np
import tensorflow as tf


def grafo_ramas():
    x = tf.keras.Input((8, 8, 3))
    a = tf.keras.layers.Conv2D(4, 1, kernel_initializer=tf.keras.initializers.Constant(0.05))(x)
    b = tf.keras.layers.Conv2D(4, 1, kernel_initializer=tf.keras.initializers.Constant(1.0))(x)
    y = tf.keras.layers.Concatenate()([a, b])
    y = tf.keras.layers.Conv2D(2, 1, kernel_initializer=tf.keras.initializers.Constant(0.1))(y)
    return tf.keras.Model(x, y)


def grafo_subida():
    x = tf.keras.Input((16, 16, 3))
    salto = tf.keras.layers.Conv2D(4, 3, padding="same", activation="relu",
                                   kernel_initializer=tf.keras.initializers.Constant(0.02))(x)
    abajo = tf.keras.layers.MaxPooling2D()(salto)
    abajo = tf.keras.layers.Conv2D(8, 3, padding="same", activation="relu",
                                   kernel_initializer=tf.keras.initializers.Constant(0.3))(abajo)
    arriba = tf.keras.layers.UpSampling2D(2, interpolation="nearest")(abajo)
    y = tf.keras.layers.Concatenate()([salto, arriba])
    y = tf.keras.layers.Conv2D(1, 1, kernel_initializer=tf.keras.initializers.Constant(0.1))(y)
    return tf.keras.Model(x, y)


def cuantizar(modelo, forma):
    rng = np.random.default_rng(0)

    def rep():
        for _ in range(32):
            yield [rng.uniform(-1, 1, (1,) + forma).astype(np.float32)]

    c = tf.lite.TFLiteConverter.from_keras_model(modelo)
    c.optimizations = [tf.lite.Optimize.DEFAULT]
    c.representative_dataset = rep
    c.target_spec.supported_ops = [tf.lite.OpsSet.TFLITE_BUILTINS_INT8]
    c.inference_input_type = tf.int8
    c.inference_output_type = tf.int8
    return c.convert()


def inspeccionar(buf):
    it = tf.lite.Interpreter(model_content=buf,
                             experimental_op_resolver_type=tf.lite.experimental.OpResolverType.BUILTIN_REF)
    it.allocate_tensors()
    det = {t["index"]: t for t in it.get_tensor_details()}
    ops = it._get_ops_details()
    res = {"operadores": [o["op_name"] for o in ops], "concatenaciones": []}
    for o in ops:
        if o["op_name"] != "CONCATENATION":
            continue
        q = lambda i: [float(det[i]["quantization"][0]), int(det[i]["quantization"][1])]
        ent = [q(i) for i in o["inputs"]]
        sal = q(o["outputs"][0])
        res["concatenaciones"].append(dict(entradas=ent, salida=sal,
                                           todas_iguales_a_salida=all(e == sal for e in ent)))
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", required=True)
    a = ap.parse_args()
    tf.keras.utils.set_random_seed(0)
    res = {"tensorflow": tf.__version__,
           "ramas_rango_1_a_20": inspeccionar(cuantizar(grafo_ramas(), (8, 8, 3))),
           "subida_tipo_bu_net": inspeccionar(cuantizar(grafo_subida(), (16, 16, 3)))}
    Path(a.salida).write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
