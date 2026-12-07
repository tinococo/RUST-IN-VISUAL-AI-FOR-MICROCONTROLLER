"""Genera `<modelo>_quant_params.json` para compilar el firmware de los autores de Nano-U.

El `build.rs` del firmware de Nano-U (`firmware/build.rs`, commit `db997ca`) exige
ese JSON junto al `.tflite` y entra en pánico si falta. Los autores no lo
versionan: lo genera `nanou.quantize.extract_quant_params` (`src/nanou/quantize.py:70-115`).
Este script reproduce el mismo diccionario (escala y punto cero de la entrada y
la salida, forma, y normalización de `config/base.yaml`, que hereda `config/presets/tinyagri.yaml`) sin instalar
el paquete de los autores. Solo lee el `.tflite`; no modifica nada de upstream.

Uso (Python con TFLite, fuera del repositorio):
    ../.tflite-venv/Scripts/python.exe -I scripts/vision/quant_params_nanou_autores.py \
        --modelo <dir>/nanou.tflite --salida <dir>/nanou_quant_params.json
"""
import argparse
import json

import tensorflow as tf


def parametros(det):
    q = det["quantization_parameters"]
    return {
        "dtype": det["dtype"].__name__,
        "scale": float(q["scales"][0]),
        "zero_point": int(q["zero_points"][0]),
        "shape": [int(s) for s in det["shape"]],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--modelo", required=True)
    ap.add_argument("--salida", required=True)
    a = ap.parse_args()
    it = tf.lite.Interpreter(model_path=a.modelo)
    it.allocate_tensors()
    datos = {
        "input": parametros(it.get_input_details()[0]),
        "output": parametros(it.get_output_details()[0]),
        # config/base.yaml:79-82 (Nano-U db997ca; tinyagri.yaml no la redefine): (x/255 - 0.5)/0.5.
        "normalization": {"mean": [0.5, 0.5, 0.5], "std": [0.5, 0.5, 0.5]},
    }
    with open(a.salida, "w", encoding="utf-8") as f:
        json.dump(datos, f, indent=2)
    print(json.dumps(datos))


if __name__ == "__main__":
    main()
