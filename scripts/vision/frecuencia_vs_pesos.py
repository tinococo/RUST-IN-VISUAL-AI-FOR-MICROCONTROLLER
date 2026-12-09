"""Relaciona el cociente de ciclos 240/160 MHz por operador (H2b) con los bytes de
pesos que cada operador lee de la flash.

Uso (con el entorno .tflite-venv, que tiene TensorFlow 2.15.1):
    python scripts/vision/frecuencia_vs_pesos.py --lab <dir que contiene upstream/>

Hipótesis H1 de la sección 4.2 del protocolo del PR #71: «los ciclos aumentan con la
frecuencia por la latencia fija, en ns, de la flash a 80 MHz y de la PSRAM». En este
firmware la arena está en RAM interna (CABECERA arena_interna=1) y los modelos en
flash (.rodata, MODELO dir=0x3c…). Si H1 es cierta, r = ciclos(240)/ciclos(160) debe
crecer con la intensidad de lectura de flash del operador: bytes de pesos constantes
por cada 1000 ciclos.

Es una prueba correlacional sobre la medición de 1chan (f2/ratio-por-operador.csv,
configuración 4-cpu160). No demuestra dónde ocurre cada acceso: no hay contadores de
fallos de caché.

Escribe results/runtime/mcu-arena-tflm-esp32s3/f2/frecuencia-vs-pesos.csv y
frecuencia-vs-pesos-robustez.csv, e imprime las correlaciones de Spearman por modelo.
No se dan p-valores: los operadores de un mismo modelo no son independientes.
"""
import argparse
import csv
from pathlib import Path

from tensorflow.lite.python import schema_py_generated as fb

RAIZ = Path(__file__).resolve().parents[2]
RES = RAIZ / "results/runtime/mcu-arena-tflm-esp32s3/f2"
MODELOS = {
    "mcunet-in0": "upstream/mcunet-release/mcunet-10fps_imagenet.tflite",
    "micronets-vww2-oficial": "upstream/mlzoo-micronets/vww2_50_50_INT8.tflite",
    "person-detect-tflm": "RUST-IN-VISUAL-AI-FOR-MICROCONTROLLER/.vision-data/person_detect.tflite",
}


def bytes_por_operador(ruta):
    """Por operador: (bytes de tensores constantes, forma del tensor de pesos o None)."""
    m = fb.Model.GetRootAsModel(ruta.read_bytes(), 0)
    g = m.Subgraphs(0)
    filas = []
    for i in range(g.OperatorsLength()):
        op = g.Operators(i)
        pesos = 0
        forma = None
        for k in range(op.InputsLength()):
            t = op.Inputs(k)
            if t < 0:
                continue
            b = m.Buffers(g.Tensors(t).Buffer())
            pesos += b.DataLength()
            if k == 1 and b.DataLength() > 0:
                forma = tuple(g.Tensors(t).ShapeAsNumpy().tolist())
        filas.append((pesos, forma))
    return filas


def rangos(v):
    orden = sorted(range(len(v)), key=lambda i: v[i])
    r = [0.0] * len(v)
    i = 0
    while i < len(v):
        j = i
        while j + 1 < len(v) and v[orden[j + 1]] == v[orden[i]]:
            j += 1
        for k in range(i, j + 1):
            r[orden[k]] = (i + j) / 2 + 1
        i = j + 1
    return r


def spearman(x, y):
    rx, ry = rangos(x), rangos(y)
    n = len(x)
    mx, my = sum(rx) / n, sum(ry) / n
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = (sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** 0.5
    return num / den if den else float("nan")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lab", required=True, type=Path)
    ap.add_argument("--umbral", type=float, default=0.01,
                    help="fracción mínima de los ciclos del modelo para incluir un operador")
    a = ap.parse_args()
    filas = [f for f in csv.DictReader(open(RES / "ratio-por-operador.csv", encoding="utf-8"))
             if f["config"] == "4-cpu160"]
    salida, robustez = [], []
    for modelo, rel in MODELOS.items():
        pesos = bytes_por_operador(a.lab / rel)
        formas = [f for _, f in pesos]
        pesos = [p for p, _ in pesos]
        fm = [f for f in filas if f["modelo"] == modelo]
        total = sum(float(f["ciclos_base"]) for f in fm)
        sel = []
        for f in fm:
            c240 = float(f["ciclos_base"])
            c160 = float(f["ciclos_config"])
            i = int(f["indice"])
            fila = dict(modelo=modelo, indice=i, op=f["op"], ciclos_240=int(c240), ciclos_160=int(c160),
                        r_240_sobre_160=round(c240 / c160, 4), fraccion_ciclos=round(c240 / total, 5),
                        pesos_B=pesos[i], pesos_B_por_kciclo=round(1000 * pesos[i] / c240, 3),
                        pesos_B_por_kciclo_160=round(1000 * pesos[i] / c160, 3),
                        conv_1x1=int(f["op"] == "CONV_2D" and formas[i] is not None and len(formas[i]) == 4
                                     and formas[i][1] == 1 and formas[i][2] == 1))
            salida.append(fila)
            if c240 / total >= a.umbral:
                sel.append(fila)
        r = [f["r_240_sobre_160"] for f in sel]
        rho = spearman([f["pesos_B_por_kciclo"] for f in sel], r)
        # Robustez (revisión de 1chan, PR #73): x y r comparten c240 en la medida principal,
        # lo que induce una correlación espuria negativa. Se repite con x sin c240 y solo
        # dentro de las CONV_2D 1x1, para controlar en parte el tamaño espacial.
        rho_abs = spearman([f["pesos_B"] for f in sel], r)
        rho_160 = spearman([f["pesos_B_por_kciclo_160"] for f in sel], r)
        s11 = [f for f in sel if f["conv_1x1"]]
        rho_11 = spearman([f["pesos_B_por_kciclo"] for f in s11], [f["r_240_sobre_160"] for f in s11])             if len(s11) >= 4 else float("nan")
        robustez.append(dict(modelo=modelo, operadores=len(sel), rho_pesos_por_kciclo_240=round(rho, 3),
                             rho_pesos_absolutos=round(rho_abs, 3), rho_pesos_por_kciclo_160=round(rho_160, 3),
                             operadores_conv_1x1=len(s11), rho_conv_1x1=round(rho_11, 3)))
        print(f"{modelo}: {len(sel)} operadores >= {a.umbral:.0%} de los ciclos; Spearman(pesos/kciclo240, r) = "
              f"{rho:.3f}; (pesos, r) = {rho_abs:.3f}; (pesos/kciclo160, r) = {rho_160:.3f}; "
              f"solo CONV_2D 1x1 (n={len(s11)}) = {rho_11:.3f}")
    with open(RES / "frecuencia-vs-pesos.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(salida[0]))
        w.writeheader()
        w.writerows(salida)
    with open(RES / "frecuencia-vs-pesos-robustez.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(robustez[0]))
        w.writeheader()
        w.writerows(robustez)


if __name__ == "__main__":
    main()
