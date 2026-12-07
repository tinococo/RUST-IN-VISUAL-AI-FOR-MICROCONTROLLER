"""Lotes de F1 con las 181 imágenes de test de TinyAgri para Nano-U en la placa (Fase I, 3chan).

Uso (.tflite-venv, para la reverificación en host):
    python -I scripts/vision/preparar_lotes_tinyagri.py \
        --tensores <NEUROYAMS-LAB/datasets/nano-u/tensores-tinyagri-test> \
        --por-imagen <exactitud-tinyagri-por-imagen.csv del PR #80> \
        --tflite nanou-tinyagri=<ruta.tflite> --tflite nanou-botanicgarden=<ruta.tflite> \
        --salida <dir fuera del repositorio> --resumen results/.../lotes.json

Los tensores INT8 de entrada y la salida de `BUILTIN_REF` de cada imagen los escribió
`scripts/vision/evaluar_nanou_tinyagri.py` (PR #80, `9ace2be`) fuera del repositorio.
Este script:
1. comprueba el SHA-256 de cada entrada y salida contra `exactitud-tinyagri-por-imagen.csv`;
2. vuelve a ejecutar cada entrada en host con `BUILTIN_REF` (num_threads=1) y exige la
   misma salida byte a byte (si se pasa --tflite);
3. concatena los casos en el orden del CSV y escribe, para cada modelo,
   `<modelo>_entradas.bin`, `<modelo>_salidas.bin` y `<modelo>_casos.txt`
   ("orden,caso,sha256_entrada,sha256_salida"), el formato de `preparar_lotes.py`;
4. escribe en --resumen los SHA-256 y tamaños de los lotes (sin datos de imagen).
Aborta ante cualquier diferencia. No escribe imágenes ni tensores en el repositorio.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path


def sha(b):
    return hashlib.sha256(b).hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--tensores", required=True, type=Path)
    ap.add_argument("--por-imagen", required=True, type=Path)
    ap.add_argument("--tflite", action="append", default=[], help="NOMBRE=RUTA para reverificar en host")
    ap.add_argument("--salida", required=True, type=Path)
    ap.add_argument("--resumen", required=True, type=Path)
    a = ap.parse_args()

    filas = list(csv.DictReader(open(a.por_imagen, encoding="utf-8")))
    modelos = list(dict.fromkeys(f["modelo"] for f in filas))
    tflite = dict(t.split("=", 1) for t in a.tflite)
    a.salida.mkdir(parents=True, exist_ok=True)
    resumen = {"por_imagen": a.por_imagen.name, "sha256_por_imagen": sha(a.por_imagen.read_bytes()),
               "reverificado_en_host": {}, "modelos": {}}
    for m in modelos:
        casos = [f for f in filas if f["modelo"] == m]
        interp = None
        if m in tflite:
            import numpy as np
            import tensorflow as tf
            interp = tf.lite.Interpreter(
                tflite[m], num_threads=1,
                experimental_op_resolver_type=tf.lite.experimental.OpResolverType.BUILTIN_REF)
            interp.allocate_tensors()
            di, do = interp.get_input_details()[0], interp.get_output_details()[0]
            resumen["reverificado_en_host"][m] = dict(sha256_tflite=sha(Path(tflite[m]).read_bytes()),
                                                      tensorflow=tf.__version__, resolvedor="BUILTIN_REF")
        ent, sal, lineas = bytearray(), bytearray(), []
        for i, f in enumerate(casos):
            caso = Path(f["imagen"]).stem
            e = (a.tensores / caso / "entrada.bin").read_bytes()
            s = (a.tensores / caso / f"salida_{m}.bin").read_bytes()
            assert sha(e) == f["sha256_entrada_int8"], (m, caso, "entrada")
            assert sha(s) == f["sha256_salida_int8"], (m, caso, "salida")
            if interp is not None:
                interp.set_tensor(di["index"], np.frombuffer(e, np.int8).reshape(di["shape"]))
                interp.invoke()
                assert interp.get_tensor(do["index"]).tobytes() == s, (m, caso, "BUILTIN_REF en host")
            ent += e
            sal += s
            lineas.append(f"{i},{caso},{sha(e)},{sha(s)}")
        txt = ("\n".join(lineas) + "\n").encode("ascii")
        (a.salida / f"{m}_entradas.bin").write_bytes(ent)
        (a.salida / f"{m}_salidas.bin").write_bytes(sal)
        (a.salida / f"{m}_casos.txt").write_bytes(txt)
        resumen["modelos"][m] = dict(casos=len(casos), bytes_lote_entradas=len(ent), sha256_lote_entradas=sha(ent),
                                     bytes_lote_salidas=len(sal), sha256_lote_salidas=sha(sal),
                                     sha256_casos_txt=sha(txt))
    a.resumen.parent.mkdir(parents=True, exist_ok=True)
    a.resumen.write_text(json.dumps(resumen, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(resumen["modelos"], indent=1))


if __name__ == "__main__":
    main()
