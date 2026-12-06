"""Planificación por parches de TinyEngine (inferencia por parches de MCUNetV2) sobre archivos TFLite.

Reproduce los pasos de examples/vww_patchbased.py de mit-han-lab/tinyengine hasta
allocateMemory(), sin generar código C: getPatchParams -> PatchResizer.patchResize ->
GeneralMemoryScheduler(inplace=True).allocateMemory(). Para cada modelo, n_patches y
split_index informa arena_B, im2col_B, kernel_B y total_B (como planificar_tinyengine.py),
los campos relevantes de patch_params y los MAC según op.get_macs() de TinyEngine.

split_index cuenta capas de la lista `layer` de TinyEngine (tras fusionar PAD y omitir
QUANTIZE/DEQUANTIZE/RESHAPE), no operadores TFLite. Se guarda además el índice de tensor
TFLite de la salida de la capa split_index-1 (`tflite_tensor_corte`) para el mapeo.
Los splits que provocan una excepción se registran en la columna `error`.

Uso (entorno .tinyengine-venv):
    python -I scripts/vision/planificar_parches_tinyengine.py --tinyengine <repo tinyengine> \
        --salida <csv> nombre=ruta.tflite ...
"""
import argparse
import contextlib
import csv
import io
import pathlib
import sys


def planificar(conv_cls, sched_cls, patch_fns, ruta, n, split):
    """Ejecuta una planificación por parches y devuelve un diccionario de resultados."""
    getPatchParams, PatchResizer = patch_fns
    conv = conv_cls(ruta)
    conv.parseOperatorInfo()
    layer = conv.layer
    res = {"capas_tinyengine": len(layer)}
    if split >= len(layer):
        raise IndexError("split_index fuera de rango")
    mac_completo = sum(int(l.get_macs()) for l in layer)
    pp = getPatchParams(layer, split, n)
    res.update(single_rf=pp["single_rf"], grain_rf=pp["grain_rf"], grain_rf_height=pp["grain_rf_height"],
               pad_l=pp["pad_l"], pad_r=pp["pad_r"], salida_etapa_h=pp["output_h"], salida_etapa_w=pp["output_w"],
               salida_etapa_c=pp["output_c"], layer_cnt=pp["layer_cnt"],
               capa_corte_op=layer[split - 1].params["op"], tflite_tensor_corte=layer[split - 1].params["output_idx"])
    PatchResizer(layer).patchResize(pp["layer_cnt"], pp["grain_rf"], pp["grain_rf_height"])
    # Tamaños (tras patchResize) de la entrada del primer parche y de la salida de la última capa del parche.
    res.update(entrada_parche_B=int(layer[0].input_tensors[0].len()),
               salida_parche_B=int(layer[split - 1].output_tensors[0].len()),
               salida_etapa_completa_B=int(layer[split].input_tensors[0].len()))
    sched = sched_cls(layer, False, False, outputTables=[], inplace=True, mem_visual_path="", VisaulizeTrainable=False)
    sched.allocator.visualize = lambda *_a, **_k: None  # sin gráficos
    sched.USE_INPLACE = True
    sched.allocateMemory()
    b = sched.buffers
    # MAC de TinyEngine: las capas del parche se ejecutan n*n veces (get_macs usa las formas ya reducidas).
    mac_parche = sum(int(l.get_macs()) for l in layer[:split])
    mac_resto = sum(int(l.get_macs()) for l in layer[split:])
    # Pico de bytes simultáneamente vivos según los rectángulos del asignador (intervalos [start, end)),
    # para separar el efecto del asignador FirstFit de las diferencias de modelado.
    vivos = [0] * (len(layer) + 1)
    for r in sched.allocator.rectangles:
        for t in range(r["start"], min(r["end"], len(layer) + 1)):
            vivos[t] += r["size"]
    # Separación del pico de vivos entre la etapa por parches (capas 0..split-1) y el resto (split..),
    # para atribuir las diferencias con la simulación a una de las dos fases.
    res.update(pico_vivos_B=int(max(vivos)), pico_vivos_etapa_B=int(max(vivos[:split])),
               pico_vivos_resto_B=int(max(vivos[split:len(layer)])), n_rectangulos=len(sched.allocator.rectangles))
    res.update(arena_B=int(b["input_output"]), im2col_B=int(b["im2col"]), kernel_B=int(b["kernel"]),
               total_B=int(b["input_output"] + b["im2col"] + b["kernel"]),
               mac_completo=mac_completo, mac_etapa_parche=mac_parche, mac_resto=mac_resto,
               mac_con_parches=mac_parche * n * n + mac_resto)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tinyengine", required=True)
    ap.add_argument("--salida", required=True)
    ap.add_argument("--n", default="2,3,4")
    ap.add_argument("modelos", nargs="+")
    a = ap.parse_args()
    sys.path.insert(0, str(pathlib.Path(a.tinyengine).resolve()))
    from code_generator.GeneralMemoryScheduler import GeneralMemoryScheduler
    from code_generator.InputResizer import PatchResizer
    from code_generator.PatchBasedUtil import getPatchParams
    from code_generator.TfliteConvertor import TfliteConvertor

    campos = ["modelo", "n_patches", "split_index", "capas_tinyengine", "arena_B", "pico_vivos_B", "pico_vivos_etapa_B",
              "pico_vivos_resto_B", "n_rectangulos", "im2col_B", "kernel_B", "total_B",
              "layer_cnt", "single_rf", "grain_rf", "grain_rf_height", "pad_l", "pad_r", "salida_etapa_h",
              "salida_etapa_w", "salida_etapa_c", "entrada_parche_B", "salida_parche_B", "salida_etapa_completa_B", "capa_corte_op", "tflite_tensor_corte", "mac_completo",
              "mac_etapa_parche", "mac_resto", "mac_con_parches", "error"]
    n_lista = [int(x) for x in a.n.split(",")]
    filas = []
    for item in a.modelos:
        nombre, ruta = item.split("=", 1)
        with contextlib.redirect_stdout(io.StringIO()):
            c = TfliteConvertor(ruta)
            c.parseOperatorInfo()
        n_capas = len(c.layer)
        for n in n_lista:
            for split in range(1, n_capas):
                fila = dict(modelo=nombre, n_patches=n, split_index=split, error="")
                try:
                    with contextlib.redirect_stdout(io.StringIO()):
                        fila.update(planificar(TfliteConvertor, GeneralMemoryScheduler,
                                               (getPatchParams, PatchResizer), ruta, n, split))
                except Exception as e:
                    fila["error"] = f"{type(e).__name__}: {str(e)[:150]}"
                filas.append(fila)
        print(nombre, n_capas, sum(1 for f in filas if f["modelo"] == nombre and not f["error"]), flush=True)
    with open(a.salida, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=campos)
        w.writeheader()
        w.writerows(filas)


if __name__ == "__main__":
    main()
