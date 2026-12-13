"""Genera casos de prueba de host para neuroyams-det-rust con el intérprete de referencia de TFLite.

Por modelo escribe en <salida>/: <modelo>-<k>-entrada.bin y <modelo>-<k>-salida<j>.bin, con el
tensor de entrada tal como lo recibe el modelo y las salidas de BUILTIN_REF. Los casos son
entradas aleatorias reproducibles (semilla fija) y, si se da --video, cuadros reales reducidos
con el mismo preprocesado del LAB.

Uso (en .tflite-venv, TensorFlow 2.15.1):
    python -I generar_casos.py --lab D:/investigacion/NEUROYAMS-LAB --salida <dir> [--video v.mp4]
"""
import argparse
from pathlib import Path

import numpy as np
import tensorflow as tf

MODELOS = {"swift": "upstream/sscma-person-swift-yolo/person_detection_int8.tflite",
           "tiny": "upstream/tinyengine/assets/detection.tflite"}


def interprete(ruta):
    it = tf.lite.Interpreter(model_path=str(ruta),
                             experimental_op_resolver_type=tf.lite.experimental.OpResolverType.BUILTIN_REF)
    it.allocate_tensors()
    return it


def entradas(det, rng, n):
    forma, tipo = det["shape"], det["dtype"]
    for _ in range(n):
        if tipo == np.int8:
            yield rng.integers(-128, 128, size=forma, dtype=np.int8)
        else:
            escala, cero = det["quantization"]
            lo, hi = (-128 - cero) * escala, (127 - cero) * escala
            # Incluye valores fuera de rango para ejercitar la saturación de QUANTIZE.
            yield rng.uniform(lo - 0.3, hi + 0.3, size=forma).astype(np.float32)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--lab", type=Path, required=True)
    ap.add_argument("--salida", type=Path, required=True)
    ap.add_argument("--casos", type=int, default=4)
    args = ap.parse_args()
    args.salida.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(20261213)
    for nombre, ruta in MODELOS.items():
        it = interprete(args.lab / ruta)
        det = it.get_input_details()[0]
        for k, x in enumerate(entradas(det, rng, args.casos)):
            it.set_tensor(det["index"], x)
            it.invoke()
            (args.salida / f"{nombre}-{k}-entrada.bin").write_bytes(x.tobytes())
            for j, s in enumerate(it.get_output_details()):
                (args.salida / f"{nombre}-{k}-salida{j}.bin").write_bytes(it.get_tensor(s["index"]).tobytes())
        print(nombre, args.casos, "casos")


if __name__ == "__main__":
    main()
