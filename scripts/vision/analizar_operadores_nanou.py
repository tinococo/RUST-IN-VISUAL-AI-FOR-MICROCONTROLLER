"""Análisis estático de los operadores sin MAC de Nano-U (RESIZE_NEAREST_NEIGHBOR y MAX_POOL_2D).

Lee el flatbuffer con el esquema de TFLite (`schema_py_generated` de TF 2.15) y,
para cada operador sin MAC:
- opciones (`align_corners`, `half_pixel_centers`; filtro, stride y padding);
- si la entrada y la salida comparten escala y zero point (si no, el kernel
  necesitaría recuantizar; los de TFLM no lo hacen);
- bytes leídos y escritos, píxeles de salida y llamadas por píxel según el
  desensamblado de `resize_nearest_neighbor.cc.obj` (documentado en
  docs/model-analysis/fase1-nanou.md);
- para RESIZE, compara el índice de `GetNearestNeighbor` emulado en float32
  (`reference/resize_nearest_neighbor.h:29-48` de tflite-micro c30ea54c) con la
  división entera `(o * in) // out` en todas las coordenadas de salida.

Además compara la máscara binaria (q > zp de salida) de TFLite y de tract sobre
volcados existentes (`--volcados nombre=<dir tflite>,<dir tract>`).

Uso (.tflite-venv):
    python -I scripts/vision/analizar_operadores_nanou.py --modelo nombre=ruta.tflite [...]
        [--volcados nombre=<dir tflite>,<dir tract> ...] --salida results/fases/fase1/fase1-nanou
"""

import argparse
import csv
import json
from pathlib import Path

import numpy as np
from tensorflow.lite.python import schema_py_generated as sch

NOMBRES = {v: k for k, v in vars(sch.BuiltinOperator).items() if not k.startswith("_")}
PADDING = {v: k for k, v in vars(sch.Padding).items() if not k.startswith("_")}


def indice_tflm(o, n_in, n_out, align, half):
    """GetNearestNeighbor en float32, como en el ESP32-S3 (FPU de precisión simple)."""
    f32 = np.float32
    scale = f32(n_in - 1) / f32(n_out - 1) if (align and n_out > 1) else f32(n_in) / f32(n_out)
    off = f32(0.5) if half else f32(0.0)
    v = (f32(o) + off) * f32(scale)
    r = int(np.round(v)) if align else int(np.floor(v))  # TfLiteRound redondea lejos de cero; v >= 0
    r = min(r, n_in - 1)
    return max(0, r) if half else r


def cuant(t):
    q = t.Quantization()
    if q is None or q.ScaleLength() == 0:
        return None, None
    return float(q.Scale(0)), int(q.ZeroPoint(0))


def analizar(nombre, ruta):
    buf = Path(ruta).read_bytes()
    m = sch.Model.GetRootAsModel(buf, 0)
    g = m.Subgraphs(0)
    filas = []
    for i in range(g.OperatorsLength()):
        op = g.Operators(i)
        oc = m.OperatorCodes(op.OpcodeIndex())
        code = max(oc.BuiltinCode(), oc.DeprecatedBuiltinCode())
        tipo = NOMBRES[code]
        if tipo not in ("RESIZE_NEAREST_NEIGHBOR", "MAX_POOL_2D"):
            continue
        ti, to = g.Tensors(op.Inputs(0)), g.Tensors(op.Outputs(0))
        fi, fo = list(ti.ShapeAsNumpy()), list(to.ShapeAsNumpy())
        (si, zi), (so, zo) = cuant(ti), cuant(to)
        fila = dict(modelo=nombre, paso=i + 1, operador=tipo, entrada=fi, salida=fo,
                    escala_entrada=si, zp_entrada=zi, escala_salida=so, zp_salida=zo,
                    misma_cuantizacion=(si == so and zi == zo),
                    bytes_entrada=int(np.prod(fi)), bytes_salida=int(np.prod(fo)),
                    pixeles_salida=int(fo[1] * fo[2]), filas_salida=int(fo[1]))
        opt = op.BuiltinOptions()
        if tipo == "RESIZE_NEAREST_NEIGHBOR":
            o = sch.ResizeNearestNeighborOptions()
            o.Init(opt.Bytes, opt.Pos)
            align, half = bool(o.AlignCorners()), bool(o.HalfPixelCenters())
            tam = g.Tensors(op.Inputs(1))
            datos_tam = m.Buffers(tam.Buffer()).DataAsNumpy().view(np.int32).tolist()
            coinciden = all(
                indice_tflm(y, fi[1], fo[1], align, half) == (y * fi[1]) // fo[1] for y in range(fo[1])
            ) and all(indice_tflm(x, fi[2], fo[2], align, half) == (x * fi[2]) // fo[2] for x in range(fo[2]))
            fila.update(align_corners=align, half_pixel_centers=half, tensor_size=datos_tam,
                        factor=[fo[1] // fi[1], fo[2] // fi[2]],
                        indice_float32_igual_a_division_entera=coinciden,
                        # Desensamblado (b-espnn, -O2): por píxel de salida, 1 llamada a floorf y 1 a memcpy
                        # de `profundidad` bytes; por fila, la escala se recalcula con __divsf3.
                        llamadas_floorf=fila["pixeles_salida"], llamadas_memcpy=fila["pixeles_salida"],
                        bytes_por_memcpy=int(fo[3]))
        else:
            o = sch.Pool2DOptions()
            o.Init(opt.Bytes, opt.Pos)
            fila.update(filtro=[o.FilterHeight(), o.FilterWidth()], stride=[o.StrideH(), o.StrideW()],
                        padding=PADDING[o.Padding()], canales=int(fi[3]),
                        ruta_esp_nn=("esp_nn_max_pool_s8_esp32s3" if fi[3] % 4 == 0 else "esp_nn_max_pool_s8_ansi"),
                        comparaciones=int(np.prod(fo)) * o.FilterHeight() * o.FilterWidth())
        filas.append(fila)
    return filas


def mascaras(nombre, dir_tfl, dir_tract):
    indice = json.loads((Path(dir_tfl) / "indice.json").read_text(encoding="utf-8"))
    sal = indice[-1]
    zp = int(sal["zero_point"][0])
    a = np.frombuffer((Path(dir_tfl) / f"{sal['indice']}.bin").read_bytes(), np.int8).astype(int)
    b = np.frombuffer((Path(dir_tract) / f"{sal['indice']}.bin").read_bytes(), np.int8).astype(int)
    return dict(modelo=nombre, entrada="fixture pseudoaleatoria (semilla 0) del PR #52", valores=a.size,
                valores_iguales=int((a == b).sum()), dif_max=int(np.abs(a - b).max()), zp_salida=zp,
                pixeles_mascara_distintos=int(((a > zp) != (b > zp)).sum()),
                pixeles_frente_tflite=int((a > zp).sum()), pixeles_frente_tract=int((b > zp).sum()))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--modelo", action="append", required=True)
    ap.add_argument("--volcados", action="append", default=[])
    ap.add_argument("--salida", required=True)
    a = ap.parse_args()
    out = Path(a.salida)
    out.mkdir(parents=True, exist_ok=True)
    filas = []
    for par in a.modelo:
        n, r = par.split("=", 1)
        filas += analizar(n, r)
    campos = []
    for f in filas:
        campos += [k for k in f if k not in campos]
    with open(out / "operadores-sin-mac.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        w.writerows(filas)
    res = [mascaras(p.split("=", 1)[0], *p.split("=", 1)[1].split(",")) for p in a.volcados]
    if res:
        with open(out / "mascara-tract-fixture.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(res[0]))
            w.writeheader()
            w.writerows(res)
    for f in filas:
        print({k: f[k] for k in f if k in ("modelo", "paso", "operador", "misma_cuantizacion", "align_corners",
                                           "half_pixel_centers", "factor", "indice_float32_igual_a_division_entera",
                                           "ruta_esp_nn", "filtro", "stride", "padding")})
    for r in res:
        print(r)


if __name__ == "__main__":
    main()
