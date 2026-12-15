"""Prepara la entrada de WV-Anas-Benalla con el preprocesado del LAB (contrato)."""
import numpy as np, cv2
import os, sys
from pathlib import Path
REPO = Path(__file__).resolve().parents[3]                       # raíz del repositorio
sys.path.insert(0, str(REPO / "lab"))
from neuroyams_lab.rutas import raiz_neuroyams                  # NEUROYAMS_LAB_RAIZ o la carpeta superior del repositorio
from neuroyams_lab.modelos import cargar_contrato
from neuroyams_lab.preprocesado import preprocesar
from neuroyams_lab.fuentes import leer_imagen
c = cargar_contrato(REPO / "lab" / "modelos" / "wv-anas-benalla.json")
img = leer_imagen(raiz_neuroyams() / "upstream/tflite-micro/tensorflow/lite/micro/examples/person_detection/testdata/person.bmp") ^ np.uint8(0x80)  # el BMP de TFLM guarda el tensor int8 (píxel XOR 0x80)
r = preprocesar(img, c)
t = r[0] if isinstance(r, tuple) else getattr(r, "tensor", r)
t = np.asarray(t); print(type(r), t.shape, t.dtype)
np.save("entrada.npy", t); cv2.imwrite("original.png", cv2.cvtColor(img, cv2.COLOR_RGB2BGR))
