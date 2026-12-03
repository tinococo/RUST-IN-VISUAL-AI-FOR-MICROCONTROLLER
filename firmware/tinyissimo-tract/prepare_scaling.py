# Reproduce la serie de escalabilidad FP32 suministrada al operador.
# Ejecutar desde el directorio del proyecto host.
import os
import sys
import copy
import time
import hashlib
from pathlib import Path

upstream = Path(r"D:\investigacion\NEUROYAMS-LAB\upstream\TinyissimoYOLO")
sys.path.insert(0, str(upstream))
import torch
import numpy as np
import onnxruntime as ort
from ultralytics import YOLO

root = Path.cwd()
torch.manual_seed(42)
torch.set_num_threads(1)
base = YOLO(str(upstream / "ultralytics/cfg/models/tinyissimo/tinyissimo-v8.yaml"))
options = ort.SessionOptions()
options.intra_op_num_threads = 1
options.inter_op_num_threads = 1
options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL

for n in [96, 128, 192, 256]:
    print(f"\n===== RESOLUCION {n}x{n} =====")
    folder = root / "scaling" / str(n)
    folder.mkdir(parents=True, exist_ok=True)
    model = copy.deepcopy(base)
    net = model.model.cpu().eval()
    rng = np.random.default_rng(42)
    x = rng.random((1, 3, n, n), dtype=np.float32)
    macs = []
    def count_macs(module, inputs, output):
        kh, kw = module.kernel_size
        macs.append(output.numel() * (module.in_channels // module.groups) * kh * kw)
    hooks = [layer.register_forward_hook(count_macs) for layer in net.modules()
             if isinstance(layer, torch.nn.Conv2d)]
    with torch.no_grad():
        reference = net(torch.from_numpy(x))
    for hook in hooks:
        hook.remove()
    if isinstance(reference, (tuple, list)):
        reference = reference[0]
    reference = reference.detach().cpu().numpy()
    print("MACS_CONV:", sum(macs))
    os.chdir(folder)
    model.model.yaml_file = f"tinyissimo-v8-{n}.yaml"
    model.model.yaml["yaml_file"] = model.model.yaml_file
    try:
        path = Path(model.export(format="onnx", imgsz=n, opset=13,
            simplify=False, dynamic=False, device="cpu")).resolve()
    finally:
        os.chdir(root)
    session = ort.InferenceSession(str(path), sess_options=options,
        providers=["CPUExecutionProvider"])
    feed = {session.get_inputs()[0].name: x}
    actual = session.run(None, feed)[0]
    assert actual.shape == reference.shape
    assert np.isfinite(actual).all()
    assert np.allclose(actual, reference, atol=1e-4, rtol=1e-3)
    (folder / "model.onnx").write_bytes(path.read_bytes())
    x.astype("<f4").tofile(folder / "input.f32")
    actual.astype("<f4").tofile(folder / "reference.f32")
    print("SALIDA:", actual.shape)
    print("SHA256:", hashlib.sha256(path.read_bytes()).hexdigest())
    print("ONNX_VALIDATION=PASS")
    for _ in range(30):
        session.run(None, feed)
    times = []
    for _ in range(300):
        start = time.perf_counter_ns()
        session.run(None, feed)
        times.append((time.perf_counter_ns()-start)/1e6)
    np.savetxt(folder / "benchmark_onnx.csv", times, delimiter=",",
        header="latency_ms", comments="")
    print("ONNX_MEAN_MS:", np.mean(times))
    print("ONNX_P95_MS:", np.percentile(times, 95))
    print("ONNX_IPS:", 1000 / np.mean(times))
print("\nSCALING_ONNX=PASS")
