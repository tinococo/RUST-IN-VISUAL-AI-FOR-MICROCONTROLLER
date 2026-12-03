"""Reproduce el procedimiento de exportación FP32 en el repositorio upstream.
Ejecutar desde la raíz de TinyissimoYOLO, con su entorno Python.
Los pesos se inicializan aleatoriamente; no constituye entrenamiento.
"""
import hashlib
from collections import Counter
from pathlib import Path

import numpy as np
import onnx
import onnxruntime as ort
import torch
from ultralytics import YOLO

torch.manual_seed(42)
torch.set_num_threads(1)
model = YOLO("ultralytics/cfg/models/tinyissimo/tinyissimo-v8.yaml")
net = model.model.cpu().eval()
model.info()
print("PARAMETROS:", sum(p.numel() for p in net.parameters()))

macs, hooks = [], []
def count_macs(module, inputs, output):
    kh, kw = module.kernel_size
    macs.append(output.numel() * (module.in_channels // module.groups) * kh * kw)

for layer in net.modules():
    if isinstance(layer, torch.nn.Conv2d):
        hooks.append(layer.register_forward_hook(count_macs))
x = torch.rand(1, 3, 128, 128)
with torch.no_grad():
    y = net(x)
for hook in hooks:
    hook.remove()
if isinstance(y, (tuple, list)):
    y = y[0]
reference = y.detach().cpu().numpy()
assert np.isfinite(reference).all()
print("ENTRADA:", tuple(x.shape))
print("SALIDA:", reference.shape)
print("MACS_CONV:", sum(macs))
print("PYTORCH_INFERENCE=PASS")

path = Path(model.export(format="onnx", imgsz=128, opset=13,
    simplify=False, dynamic=False, device="cpu"))
graph = onnx.load(str(path))
onnx.checker.check_model(graph)
for op, count in Counter(n.op_type for n in graph.graph.node).most_common():
    print(op, count)
print("TOTAL_NODOS:", len(graph.graph.node))
print("TAMANO_BYTES:", path.stat().st_size)
print("SHA256:", hashlib.sha256(path.read_bytes()).hexdigest())

options = ort.SessionOptions()
options.intra_op_num_threads = 1
options.inter_op_num_threads = 1
session = ort.InferenceSession(str(path), sess_options=options,
    providers=["CPUExecutionProvider"])
inp = session.get_inputs()[0]
actual = session.run(None, {inp.name: x.numpy()})[0]
assert actual.shape == reference.shape
assert np.isfinite(actual).all()
error = np.abs(actual-reference)
print("ERROR_MAXIMO:", error.max())
print("ERROR_MEDIO:", error.mean())
folder = Path("neuroyams-fixtures")
folder.mkdir(exist_ok=True)
x.numpy().astype("<f4").tofile(folder / "input.f32")
reference.astype("<f4").tofile(folder / "reference_pytorch.f32")
actual.astype("<f4").tofile(folder / "reference_onnx.f32")
print("MODELO:", path.resolve())
print("FIXTURES:", folder.resolve())
passed = np.allclose(actual, reference, atol=1e-4, rtol=1e-3)
print("ONNX_VALIDATION=" + ("PASS" if passed else "FAIL"))
assert passed, "Diferencia numerica excesiva"
