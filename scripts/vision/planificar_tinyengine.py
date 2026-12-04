"""Ejecuta el planificador de memoria real de TinyEngine sobre archivos TFLite.

Reproduce los pasos de GenerateSourceFilesFromTFlite (CodegenUtilTFlite.py de
mit-han-lab/tinyengine) hasta allocateMemory(), sin generar código C. Para cada
modelo y para inplace=True/False informa:
- arena_B: pico del asignador FirstFit de activaciones (buffers["input_output"]),
  que es lo que devuelve GenerateSourceFilesFromTFlite.
- im2col_B y kernel_B: búferes de runtime máximos (GeneralMemoryScheduler.py:248-249).
- total_B: arena + im2col + kernel, como en GeneralMemoryScheduler.py:355.
- capas, PAD del grafo TFLite y capas tras la conversión (los PAD se fusionan en la conv).

Uso (entorno .tinyengine-venv):
    python -I scripts/vision/planificar_tinyengine.py --tinyengine <repo tinyengine> \
        --trabajo <dir temporal> --salida <csv> nombre=ruta.tflite ...
"""
import argparse
import contextlib
import csv
import io
import os
import pathlib
import sys


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tinyengine", required=True)
    ap.add_argument("--trabajo", required=True)
    ap.add_argument("--salida", required=True)
    ap.add_argument("modelos", nargs="+")
    a = ap.parse_args()
    sys.path.insert(0, str(pathlib.Path(a.tinyengine).resolve()))
    from code_generator.GeneralMemoryScheduler import GeneralMemoryScheduler
    from code_generator.TfliteConvertor import TfliteConvertor
    from code_generator.tflite import Model

    trabajo = pathlib.Path(a.trabajo)
    trabajo.mkdir(parents=True, exist_ok=True)
    filas = []
    for item in a.modelos:
        nombre, ruta = item.split("=", 1)
        datos = open(ruta, "rb").read()
        m = Model.Model.GetRootAsModel(datos, 0)
        g = m.Subgraphs(0)
        codigos = [m.OperatorCodes(g.Operators(i).OpcodeIndex()) for i in range(g.OperatorsLength())]
        n_pad = sum(1 for c in codigos if max(c.BuiltinCode(), c.DeprecatedBuiltinCode()) == 34)  # 34 = PAD
        for inplace in (True, False):
            fila = dict(modelo=nombre, inplace=inplace, ops_tflite=g.OperatorsLength(), pad_tflite=n_pad)
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    conv = TfliteConvertor(ruta)
                    conv.parseOperatorInfo()
                    sched = GeneralMemoryScheduler(conv.layer, False, False, outputTables=[], inplace=inplace,
                                                   mem_visual_path=str(trabajo / f"{nombre}-{inplace}.png"),
                                                   VisaulizeTrainable=False)
                    sched.USE_INPLACE = inplace
                    sched.allocateMemory()
                b = sched.buffers
                fila.update(capas_tinyengine=len(conv.layer),
                            pad_restantes=sum(1 for l in conv.layer if l.params["op"] == "PAD"),
                            arena_B=int(b["input_output"]), im2col_B=int(b["im2col"]), kernel_B=int(b["kernel"]),
                            total_B=int(b["input_output"] + b["im2col"] + b["kernel"]), error="")
            except Exception as e:
                fila.update(capas_tinyengine="", pad_restantes="", arena_B="", im2col_B="", kernel_B="", total_B="",
                            error=f"{type(e).__name__}: {str(e)[:150]}")
            filas.append(fila)
            print(fila)
    with open(a.salida, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=filas[0])
        w.writeheader()
        w.writerows(filas)


if __name__ == "__main__":
    main()
