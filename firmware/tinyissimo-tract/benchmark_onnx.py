# Reproducción del benchmark host con ONNX Runtime mediante Python.
import numpy as np
import onnxruntime as ort
import time

options = ort.SessionOptions()
options.intra_op_num_threads = 1
options.inter_op_num_threads = 1
options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL

session = ort.InferenceSession(
    "models/tinyissimo-v8.onnx",
    sess_options=options,
    providers=["CPUExecutionProvider"]
)
x = np.fromfile("fixtures/input.f32", dtype="<f4").reshape(1, 3, 128, 128)
feed = {session.get_inputs()[0].name: x}

# Calentamiento
for _ in range(30):
    session.run(None, feed)

# Mediciones
times = []
for _ in range(300):
    start = time.perf_counter_ns()
    output = session.run(None, feed)
    elapsed = time.perf_counter_ns() - start
    times.append(elapsed / 1e6)

np.savetxt("benchmark_onnx.csv",
    np.column_stack((np.arange(1,301), times)),
    delimiter=",", header="iteration,latency_ms", comments="")
print("ONNX_MEAN_MS:", np.mean(times))
print("ONNX_INFERENCES_PER_SECOND:", 1000 / np.mean(times))
print("BENCHMARK_ONNX=PASS")
