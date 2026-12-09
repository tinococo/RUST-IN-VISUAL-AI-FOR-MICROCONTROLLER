"""Evalúa en host los TFLite de Nano-U en el split de test de TinyAgri, replicando el código oficial.

Réplica de la evaluación oficial de Nano-U (federico-pizz/Nano-U, commit db997ca):
- orden de las imágenes: `sorted_by_frame` (`src/nanou/data.py:16-42`) y
  emparejado por nombre (`data.py:202-228`);
- preprocesado: `decode_png` con 3 canales, `/255`, `tf.image.resize` bilineal a
  60×80 y normalización `(x - 0.5) / 0.5` (`data.py:250-266`, `config/base.yaml:79-82`);
  la máscara, `decode_png` con 1 canal, `/255` y resize NEAREST;
- cuantización de la entrada y descuantización de la salida como
  `TFLitePredictor.raw` (`src/nanou/predictor.py:131-155`) y sigmoide
  (`predictor.py:27-29`);
- métricas agregadas sobre todos los píxeles con umbral 0,5
  (`src/nanou/metrics.py:147-197`): mIoU = (IoU_fondo + IoU_frente) / 2,
  precisión, recall y F1, con EPS = 1e-7.

Diferencias respecto al código oficial, declaradas:
- el intérprete se ejecuta con BUILTIN_REF (kernels de referencia) y, aparte, con
  el resolvedor por defecto (BUILTIN, el que usa el código oficial); se informa si
  ambos dan la misma salida byte a byte;
- TensorFlow 2.15.1 en lugar de 2.20.0 (el pin de Nano-U).

Además guarda, fuera del repositorio (`--tensores`), la entrada INT8 y la salida
INT8 de cada imagen para comparar otros runtimes (tract) sin repetir el preprocesado.

Uso (.tflite-venv):
    python -I scripts/vision/evaluar_nanou_tinyagri.py --datos <dir con test/img y test/mask>
        --modelo nanou-tinyagri=<ruta.tflite> [--modelo nanou-botanicgarden=<ruta>]
        --salida results/fases/fase1/fase1-nanou --tensores <dir fuera del repositorio>
"""

import argparse
import csv
import hashlib
import json
import os
import re
from pathlib import Path

import numpy as np
import tensorflow as tf

EPS = 1e-7
MEDIA = np.array([0.5, 0.5, 0.5], np.float32)
DESV = np.array([0.5, 0.5, 0.5], np.float32)
FORMA = (60, 80)


def sorted_by_frame(files):
    """Copia literal del criterio de `data.py:16-42`."""

    def get_frame_number(filename):
        name = os.path.splitext(os.path.basename(filename))[0]
        parts = name.split("_")
        if parts:
            try:
                return int(parts[-1])
            except ValueError:
                digits = re.findall(r"\d+", name)
                if digits:
                    return int(digits[-1])
        return 0

    return sorted(files, key=lambda f: (get_frame_number(f), os.path.basename(f)))


def sequence_group(path):
    """Copia de `data.py:45-70` (grupo de secuencia para el desglose)."""
    name = os.path.splitext(os.path.basename(path))[0]
    m = re.search(r"(seq_\d+)", name)
    if m:
        return m.group(1)
    m = re.match(r"(?i)^(.+)_(?:frame|f|img)?\d+$", name)
    return m.group(1) if m else name


def cargar(img_path, mask_path):
    img = tf.image.decode_png(tf.io.read_file(img_path), channels=3)
    img = tf.cast(img, tf.float32) / 255.0
    mask = tf.image.decode_png(tf.io.read_file(mask_path), channels=1)
    mask = tf.cast(mask, tf.float32) / 255.0
    img = tf.image.resize(img, FORMA, method=tf.image.ResizeMethod.BILINEAR)
    mask = tf.image.resize(mask, FORMA, method=tf.image.ResizeMethod.NEAREST_NEIGHBOR)
    img = (img - tf.constant(MEDIA)) / tf.constant(DESV)
    return img.numpy()[None], mask.numpy()[None]


def metricas(tp, fp, fn, tn):
    p = tp / (tp + fp + EPS)
    r = tp / (tp + fn + EPS)
    iou_fg = tp / (tp + fp + fn + EPS)
    iou_bg = tn / (tn + fp + fn + EPS)
    return dict(miou=0.5 * (iou_fg + iou_bg), iou_frente=iou_fg, iou_fondo=iou_bg,
                precision=p, recall=r, f1=2 * p * r / (p + r + EPS))


def interprete(ruta, ref):
    kw = {}
    if ref:
        kw["experimental_op_resolver_type"] = tf.lite.experimental.OpResolverType.BUILTIN_REF
    it = tf.lite.Interpreter(model_path=ruta, **kw)
    it.allocate_tensors()
    return it


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--datos", required=True)
    ap.add_argument("--modelo", action="append", required=True)
    ap.add_argument("--salida", required=True)
    ap.add_argument("--tensores", required=True)
    a = ap.parse_args()

    raiz = Path(a.datos) / "test"
    imgs = sorted_by_frame([str(p) for p in (raiz / "img").glob("*.png")])
    mascaras = {p.name: str(p) for p in (raiz / "mask").glob("*.png")}
    pares = [(i, mascaras[os.path.basename(i)]) for i in imgs]
    assert len(pares) == len(imgs), "imágenes sin máscara"

    salida = Path(a.salida)
    salida.mkdir(parents=True, exist_ok=True)
    tens = Path(a.tensores)
    resumen = {"imagenes": len(pares), "tensorflow": tf.__version__, "modelos": {}}
    filas = []
    modelos = dict(m.split("=", 1) for m in a.modelo)
    datos = [cargar(i, m) for i, m in pares]
    for nombre, ruta in modelos.items():
        it_ref, it_def = interprete(ruta, True), interprete(ruta, False)
        di, do = it_ref.get_input_details()[0], it_ref.get_output_details()[0]
        s_in, z_in = di["quantization"]
        s_out, z_out = do["quantization"]
        acum = np.zeros(4)
        acum_def = np.zeros(4)
        dif_def = dict(valores_iguales=0, dif_max=0, pixeles_mascara_distintos=0)
        acum_seq = {}
        iguales_ref_def = 0
        mascara_entera_igual = 0
        for (ruta_img, _), (x, m) in zip(pares, datos):
            q = np.clip(np.round(x / s_in) + z_in, -128, 127).astype(np.int8)  # predictor.py:139-143
            salidas = []
            for it in (it_ref, it_def):
                it.set_tensor(di["index"], q)
                it.invoke()
                salidas.append(it.get_tensor(do["index"]).copy())
            o, o_def = salidas
            iguales_ref_def += int(np.array_equal(o, o_def))
            logits = (o.astype(np.float32) - z_out) * s_out  # predictor.py:151
            probs = 1.0 / (1.0 + np.exp(-logits))  # predictor.py:27-29
            pred = probs > 0.5
            pred_entera = o > z_out  # máscara sin sigmoide: q > zp de salida
            mascara_entera_igual += int(np.array_equal(pred, pred_entera))
            gt = m > 0.5
            p_def = o_def > z_out
            acum_def += [np.sum(gt & p_def), np.sum(~gt & p_def), np.sum(gt & ~p_def), np.sum(~gt & ~p_def)]
            dif_def["valores_iguales"] += int((o == o_def).sum())
            dif_def["dif_max"] = max(dif_def["dif_max"], int(np.abs(o.astype(int) - o_def.astype(int)).max()))
            dif_def["pixeles_mascara_distintos"] += int((pred_entera != p_def).sum())
            c = np.array([np.sum(gt & pred), np.sum(~gt & pred), np.sum(gt & ~pred), np.sum(~gt & ~pred)], float)
            acum += c
            g = sequence_group(ruta_img)
            acum_seq[g] = acum_seq.get(g, np.zeros(4)) + c
            base = os.path.basename(ruta_img)
            d = tens / Path(base).stem
            d.mkdir(parents=True, exist_ok=True)
            (d / "entrada.bin").write_bytes(q.tobytes())
            (d / f"salida_{nombre}.bin").write_bytes(o.tobytes())
            (d / f"salida_{nombre}_defecto.bin").write_bytes(o_def.tobytes())
            filas.append(dict(modelo=nombre, imagen=base, secuencia=g, tp=int(c[0]), fp=int(c[1]),
                              fn=int(c[2]), tn=int(c[3]), salida_ref_igual_a_defecto=int(np.array_equal(o, o_def)),
                              sha256_entrada_int8=hashlib.sha256(q.tobytes()).hexdigest(),
                              sha256_salida_int8=hashlib.sha256(o.tobytes()).hexdigest()))
        resumen["modelos"][nombre] = dict(
            sha256=hashlib.sha256(Path(ruta).read_bytes()).hexdigest(),
            entrada=dict(escala=float(s_in), zp=int(z_in)), salida=dict(escala=float(s_out), zp=int(z_out)),
            conteos=dict(zip(("tp", "fp", "fn", "tn"), map(int, acum))),
            metricas=metricas(*acum),
            por_secuencia={g: metricas(*v) for g, v in sorted(acum_seq.items())},
            salidas_ref_iguales_a_resolvedor_por_defecto=iguales_ref_def,
            ref_frente_a_resolvedor_por_defecto=dict(dif_def, valores=int(o.size) * len(pares),
                                                     metricas_resolvedor_por_defecto=metricas(*acum_def)),
            mascara_sigmoide_igual_a_q_mayor_que_zp=mascara_entera_igual)
    with open(salida / "exactitud-tinyagri-por-imagen.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)
    (salida / "exactitud-tinyagri.json").write_text(json.dumps(resumen, indent=1, ensure_ascii=False), encoding="utf-8")
    for n, r in resumen["modelos"].items():
        print(n, {k: round(v, 4) for k, v in r["metricas"].items()},
              "ref=defecto:", r["salidas_ref_iguales_a_resolvedor_por_defecto"],
              "mascara entera:", r["mascara_sigmoide_igual_a_q_mayor_que_zp"])
        print("  REF frente a defecto:", r["ref_frente_a_resolvedor_por_defecto"])


if __name__ == "__main__":
    main()
