"""Reconstrucción funcional de las tres variantes de TinyissimoYOLO en CPU FP32."""
import argparse
import csv
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import onnx
import onnxruntime as ort
import torch


def sha(ruta):
    return hashlib.sha256(ruta.read_bytes()).hexdigest()


def ejecutar(variante, upstream, entrada, artefactos, destino):
    from ultralytics import YOLO

    yaml = upstream / f"ultralytics/cfg/models/tinyissimo/tinyissimo-{variante}.yaml"
    torch.manual_seed(42)
    modelo = YOLO(str(yaml)).model.cpu().eval()
    x = torch.from_numpy(np.fromfile(entrada, dtype="<f4").reshape(1, 3, 128, 128))
    bloques = []
    observadores = []
    for bloque in modelo.model:
        fila = dict(id=bloque.i, origen=bloque.f, modulo=type(bloque).__name__,
                    parametros=sum(p.numel() for p in bloque.parameters()), mac_conv=0)
        bloques.append(fila)

        def registrar_bloque(modulo, argumentos, salida, fila=fila):
            tensor = salida[0] if isinstance(salida, tuple) else salida
            fila["salida"] = list(tensor.shape)

        def registrar_conv(modulo, argumentos, salida, fila=fila):
            fila["mac_conv"] += salida.numel() * (modulo.in_channels // modulo.groups) * np.prod(modulo.kernel_size).item()

        observadores.append(bloque.register_forward_hook(registrar_bloque))
        for capa in bloque.modules():
            if isinstance(capa, torch.nn.Conv2d):
                observadores.append(capa.register_forward_hook(registrar_conv))
    with torch.inference_mode():
        ref = modelo(x)[0].numpy()
    for hook in observadores:
        hook.remove()
    carpeta = artefactos / variante
    carpeta.mkdir(exist_ok=True, parents=True)
    modelo.fuse(verbose=False)
    cabeza = modelo.model[-1]
    cabeza.export, cabeza.format = True, "onnx"
    with torch.inference_mode():
        torch.onnx.export(modelo, x, carpeta / "modelo.onnx", input_names=["images"],
                          output_names=["output0"], opset_version=13, do_constant_folding=True)
    ruta_modelo = carpeta / "modelo.onnx"
    onnx.checker.check_model(str(ruta_modelo))
    opciones = ort.SessionOptions()
    opciones.intra_op_num_threads = opciones.inter_op_num_threads = 1
    sesion = ort.InferenceSession(str(ruta_modelo), opciones, providers=["CPUExecutionProvider"])
    pred = sesion.run(None, {"images": x.numpy()})[0]
    assert pred.shape == ref.shape and np.isfinite(pred).all() and np.isfinite(ref).all()
    np.testing.assert_allclose(pred, ref, atol=1e-4, rtol=1e-3)
    ref.astype("<f4").tofile(carpeta / "reference_pytorch.f32")
    pred.astype("<f4").tofile(carpeta / "reference_onnx.f32")
    (carpeta / "input.f32").write_bytes(entrada.read_bytes())
    out = destino / variante
    out.mkdir(exist_ok=True, parents=True)
    with (out / "bloques.csv").open("w", encoding="utf-8", newline="") as f:
        tabla = csv.DictWriter(f, bloques[0])
        tabla.writeheader()
        tabla.writerows(bloques)
    raiz = Path(__file__).resolve().parents[2]
    subprocess.run([sys.executable, str(raiz / "results/modelos/ingenieria-tinyissimo-v8/analizar_grafo.py"),
                    str(ruta_modelo), str(carpeta), "--salida", str(out), "--nombre",
                    f"TinyissimoYOLO {variante.upper()}"], check=True)
    resumen = json.loads((out / "resumen.json").read_text(encoding="utf-8"))
    mac = sum(b["mac_conv"] for b in bloques)
    assert mac == resumen["MAC_conv"]
    return dict(variante=variante, parametros=sum(b["parametros"] for b in bloques), MAC_conv=mac,
                nodos_ONNX=resumen["nodos"], pico_logico_B=resumen["pico_activaciones_B"],
                salida=list(ref.shape), error_maximo_ORT_PyTorch=float(np.max(np.abs(ref-pred))),
                sha256_yaml=sha(yaml), sha256_onnx=sha(ruta_modelo), sha256_entrada=sha(entrada),
                sha256_pytorch=sha(carpeta / "reference_pytorch.f32"), sha256_ort=sha(carpeta / "reference_onnx.f32"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for nombre in ["upstream", "entrada", "artefactos", "destino"]:
        parser.add_argument(nombre, type=Path)
    args = parser.parse_args()
    sys.path.insert(0, str(args.upstream.resolve()))
    torch.set_num_threads(1)
    print("PyTorch", torch.__version__, "ONNX", onnx.__version__, "ORT", ort.__version__)
    filas = [ejecutar(v, args.upstream, args.entrada, args.artefactos, args.destino)
             for v in ("v1", "v1-small", "v5")]
    with (args.destino / "comparacion.csv").open("w", encoding="utf-8", newline="") as f:
        tabla = csv.DictWriter(f, filas[0])
        tabla.writeheader()
        tabla.writerows(filas)
