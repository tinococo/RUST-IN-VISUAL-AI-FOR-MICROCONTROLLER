# Estadísticas descriptivas de las mediciones individuales.
import numpy as np

rust = np.loadtxt("benchmark_rust.csv", delimiter=",", skiprows=1)[:,1]
onnx = np.loadtxt("benchmark_onnx.csv", delimiter=",", skiprows=1)[:,1]

for name, t in [("RUST", rust), ("ONNX", onnx)]:
    print("\n=====", name, "=====")
    print("MEDIA_MS:", np.mean(t))
    print("MIN_MS:", np.min(t))
    print("MAX_MS:", np.max(t))
    print("DESVIACION_MS:", np.std(t))
    print("P50_MS:", np.percentile(t, 50))
    print("P95_MS:", np.percentile(t, 95))
    print("P99_MS:", np.percentile(t, 99))
    print("IPS:", 1000 / np.mean(t))

print("\nSPEEDUP_RUST:", np.mean(onnx) / np.mean(rust))
