# Reproduce el resumen de escalabilidad de los CSV locales.
import numpy as np

for n in [96, 128, 192, 256]:
    rust = np.loadtxt(f"scaling/{n}/benchmark_rust.csv", skiprows=1)
    onnx = np.loadtxt(f"scaling/{n}/benchmark_onnx.csv", skiprows=1)
    print(f"\n===== {n}x{n} =====")
    for name, t in [("RUST", rust), ("ONNX", onnx)]:
        print(name)
        print("MEDIA_MS:", np.mean(t))
        print("P50_MS:", np.percentile(t, 50))
        print("P95_MS:", np.percentile(t, 95))
        print("P99_MS:", np.percentile(t, 99))
        print("IPS:", 1000 / np.mean(t))
    print("SPEEDUP_RUST:", np.mean(onnx)/np.mean(rust))
