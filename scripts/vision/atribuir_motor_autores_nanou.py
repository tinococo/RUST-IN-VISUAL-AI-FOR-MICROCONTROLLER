"""Atribución por paso del motor Rust de los autores de Nano-U frente a TFLM + ESP-NN.

Entradas:
- `--icount`: registro de gdb con el contador de instrucciones ICOUNT de Xtensa
  leído en la entrada de `predict_quantized` (línea `PQ n`), de cada
  `predict_inner::step_k` (`Sk n`) y al volver a `main` (`FIN n`). Lo produce
  QEMU (`qemu-system-xtensa` esp_develop_9.2.2, `-icount shift=0,sleep=off`)
  con el ELF `analysis` de los autores sin modificar. Son instrucciones
  ejecutadas en el emulador, no ciclos de la placa.
- `--modelo`: el .tflite (para la forma y los MAC de cada operador; paso k = operador k-1).
- `--ciclos-capa` y `--operadores`: perfiles de la placa del PR #79
  (`56868ce:results/fases/fase1/fase1-3chan-placa/ciclos-por-capa.csv` y
  `e43f226:results/fases/fase1/fase1-3chan-placa/operadores.csv`), TFLM + ESP-NN a 240 MHz.

Salida: CSV por paso y JSON con los agregados por familia.

Uso:
    ../.tflite-venv/Scripts/python.exe -I scripts/vision/atribuir_motor_autores_nanou.py \
        --icount <gdb-icount.log> --modelo <tflite> --ciclos-capa <csv> --operadores <csv> \
        --salida results/fases/fase1/fase1-nanou-motor-autores --sufijo entrada-cero
"""
import argparse
import csv
import json
import re
from pathlib import Path

import numpy as np
import tensorflow as tf


def leer_icount(ruta):
    marcas = {}
    for linea in Path(ruta).read_text(encoding="utf-8", errors="replace").splitlines():
        m = re.match(r"^(PQ|FIN|S(\d+)) (\d+)$", linea.strip())
        if m:
            marcas[m.group(1)] = int(m.group(3))
    return marcas


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--icount", required=True)
    ap.add_argument("--modelo", required=True)
    ap.add_argument("--ciclos-capa", required=True)
    ap.add_argument("--operadores", required=True)
    ap.add_argument("--salida", required=True)
    ap.add_argument("--sufijo", required=True)
    a = ap.parse_args()

    marcas = leer_icount(a.icount)
    it = tf.lite.Interpreter(model_path=a.modelo)
    it.allocate_tensors()
    det = {d["index"]: d for d in it.get_tensor_details()}
    ops = [o for o in it._get_ops_details() if o["op_name"] != "DELEGATE"]

    placa = {}
    with open(a.operadores, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["modelo"] == "nanou-tinyagri" and r["configuracion"] == "nanou":
                placa[int(r["indice"])] = float(r["ciclos_mediana"])
    rutas = {}
    with open(a.ciclos_capa, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["modelo"] == "nanou-tinyagri":
                rutas[int(r["paso"]) - 1] = r["ruta"]

    n = len(ops)
    filas = []
    for k in range(1, n + 1):
        op = ops[k - 1]
        ini = marcas[f"S{k}"]
        fin = marcas[f"S{k + 1}"] if k < n else marcas["FIN"]
        entrada = tuple(int(x) for x in det[op["inputs"][0]]["shape"])
        salida = tuple(int(x) for x in det[op["outputs"][0]]["shape"])
        mac = 0
        if op["op_name"] in ("CONV_2D", "DEPTHWISE_CONV_2D"):
            w = det[op["inputs"][1]]["shape"]
            kh, kw = int(w[1]), int(w[2])
            cin = entrada[3] if op["op_name"] == "CONV_2D" else 1
            mac = int(np.prod(salida[1:])) * kh * kw * cin
        elementos = int(np.prod(salida[1:]))
        instr = fin - ini
        ciclos_tflm = placa.get(k - 1)
        filas.append(dict(
            paso=k, operador=op["op_name"], entrada="x".join(map(str, entrada[1:])),
            salida="x".join(map(str, salida[1:])), MAC=mac, elementos_salida=elementos,
            instr_qemu=instr, instr_por_elemento=round(instr / elementos, 2),
            instr_por_MAC=round(instr / mac, 2) if mac else "",
            ruta_esp_nn=rutas.get(k - 1, "tflm (sin MAC)"),
            ciclos_tflm_esp_nn=int(ciclos_tflm) if ciclos_tflm is not None else "",
            ciclos_por_MAC_esp_nn=round(ciclos_tflm / mac, 2) if (mac and ciclos_tflm) else "",
            instr_motor_por_ciclo_esp_nn=round(instr / ciclos_tflm, 2) if ciclos_tflm else ""))

    out = Path(a.salida)
    out.mkdir(parents=True, exist_ok=True)
    with open(out / f"instrucciones-por-paso-{a.sufijo}.csv", "w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=list(filas[0]))
        wr.writeheader()
        wr.writerows(filas)

    total_pasos = sum(f["instr_qemu"] for f in filas)
    total = marcas["FIN"] - marcas["PQ"]
    fam = {}
    for f in filas:
        clave = f["operador"]
        fam.setdefault(clave, dict(instr=0, ciclos_tflm=0, MAC=0, pasos=0))
        fam[clave]["instr"] += f["instr_qemu"]
        fam[clave]["ciclos_tflm"] += f["ciclos_tflm_esp_nn"] or 0
        fam[clave]["MAC"] += f["MAC"]
        fam[clave]["pasos"] += 1
    for v in fam.values():
        v["fraccion_instr"] = round(v["instr"] / total, 4)
    resumen = dict(
        instr_predict_quantized=total,
        instr_pasos=total_pasos,
        instr_fuera_de_pasos=total - total_pasos,
        fuera_de_pasos="prólogo de predict_quantized hasta la entrada de step_1 (PQ->S1)",
        ultimo_paso_incluye="step_35 y la descuantización a f32 de predict_quantized hasta volver a main",
        familias=fam,
        ciclos_tflm_esp_nn_suma_operadores=int(sum(placa.values())),
    )
    (out / f"instrucciones-por-paso-{a.sufijo}.json").write_text(
        json.dumps(resumen, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(resumen, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
