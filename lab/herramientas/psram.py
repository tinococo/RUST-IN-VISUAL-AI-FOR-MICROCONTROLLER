r"""PSRAM libre tras N inferencias consecutivas (comprueba que el dispositivo no retiene tensores).

Uso, desde lab/:  ..\..\.lab-venv\Scripts\python.exe herramientas/psram.py <identidad|tflm-esp-nn> <N>
Requiere la placa en COM12, reservada para este experimento.
"""
import sys, numpy as np
sys.path.insert(0, '.')
from neuroyams_lab.cliente import Cliente
from neuroyams_lab.motores import MotorDispositivo
from neuroyams_lab.modelos import cargar_registro
from neuroyams_lab.transporte import TransporteSerie
motor, n = sys.argv[1], int(sys.argv[2])
c = Cliente(TransporteSerie("COM12"), reconectar=False); c.conectar()
print(c.identidad["firmware"], c.identidad["commit"])
m = MotorDispositivo(c, motor)
if motor == "tflm-esp-nn":
    k = next(x for x in cargar_registro() if x.id == "person-detect-tflm"); m.cargar(k)
    x = np.zeros((1, 96, 96, 1), np.int8)
else:
    m.cargar(None); x = np.random.default_rng(0).integers(-128, 128, (1, 96, 96, 3), dtype=np.int8)
ps = []
for i in range(n):
    r = m.inferir(x, "observacion"); ps.append(r.memoria["psram_libre"])
print("psram_libre:", ps[:6], "...", ps[-3:], "caida_total", ps[0] - ps[-1], "min", min(ps))
c.cerrar()
