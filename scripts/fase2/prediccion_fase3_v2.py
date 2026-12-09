"""PT3.0-bis: predicción refutable de los ciclos del motor Rust optimizado v2 en la placa, ANTES de medirlo.

Base de la predicción:
- [M-placa] ciclos por paso del optimizado v1 en el arranque 1 de la Fase III (`por_paso.csv`) para los pasos
  cuyos kernels no cambian en la v2 (QUANTIZE, MAX_POOL, MEAN, FC, SOFTMAX, ADD y la CONV que conserva la
  ruta v1), y la relación ciclos_motor / suma de pasos de la v1 (sobrecarga del perfilador).
- [P] el CPI de la v1 en las capas CONV/DW grandes, contado en el desensamblado (`diagnostico_v1.py`): 1,50-1,70.
- [H] el presupuesto de instrucciones del diseño de la v2 (docs/fase2/optimizada-v2.md, §2), por salida, por
  píxel, por bloque de 16 carriles y por fila. Se toma un margen de -10 %/+20 % sobre ese presupuesto y un CPI en
  [1,35; 1,80].
- [M-placa + P] coste fijo de las capas pequeñas (<= 49 píxeles de salida): el exceso de la v1 sobre 1,6 x sus
  instrucciones modeladas (diagnostico-v1.csv; cachés frías de pesos en flash y prólogo), sumado con un factor
  0,5 (mínimo), 0,9 (central) y 1,2 (máximo).

Uso (Python de la biblioteca estándar):
    python -I scripts/fase2/prediccion_fase3_v2.py --aot <aot-b3> --por-paso <por_paso.csv> \
        --resumen <resumen.csv> --diagnostico results/fases/fase2/v2/diagnostico-v1.csv \
        --salida results/fases/fase2/prediccion-fase3-v2.json
"""
import argparse
import csv
import json
import math

CPI = (1.35, 1.80)
MARGEN_INSTR = (0.90, 1.20)
MODELOS = ["colabnas-k2-c3", "wv-anas-benalla", "wv-benx13"]


def nv_accx(p):
    kh, kw = p["kernel"]
    return kh * math.ceil(kw * p["forma_entrada"][3] / 16)


def instr_conv_accx(p):
    """Presupuesto de instrucciones de `optimizado::conv_accx` (diseño §2.2)."""
    fe, fs = p["forma_entrada"], p["forma_salida"]
    kh, kw = p["kernel"]
    cin, cout = fe[3], fs[3]
    H, W = fs[1], fs[2]
    P = H * W
    nv = nv_accx(p)
    filas = tuple(p["pad"]) != (0, 0) or (kh, kw) != (1, 1)
    por_salida = nv + 22  # MAC ACCX, 4 cargas de parámetros, rur, 8 de recuantización, clamp, s8i, bucle
    por_pixel = 5 * nv + 20  # ventanas no alineadas (3 por vector) y direcciones
    copia = H * kh * (95 + 0.625 * fe[2] * cin) if filas else 0
    return P * cout * por_salida + P * por_pixel + copia + 200, dict(ruta="accx_conv", nv=nv,
                                                                      modo="filas" if filas else "directo")


def instr_dw_anillo(p):
    """Presupuesto de instrucciones de `optimizado::dw_anillo` (diseño §2.3)."""
    fe, fs = p["forma_entrada"], p["forma_salida"]
    kh, kw = p["kernel"]
    sh, sw = p["stride"]
    C = fe[3]
    c16 = math.ceil(C / 16) * 16
    B = c16 // 16
    H, W = fs[1], fs[2]
    P = H * W
    Wp = (W - 1) * sw + kw
    filas_cargadas = (H - 1) * sh + kh
    por_bloque = kh * (2 * kw + 6) + 73  # MAC con cargas fusionadas, volcado y desempaquetado por palabras
    por_salida = 18
    por_columna = C / 2 + (c16 - C) / 4 + 6
    return (P * B * por_bloque + P * C * por_salida + filas_cargadas * Wp * por_columna + H * (20 + 4 * kh) + 200,
            dict(ruta="dw_anillo", c16=c16))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--aot", required=True)
    ap.add_argument("--por-paso", required=True)
    ap.add_argument("--resumen", required=True)
    ap.add_argument("--diagnostico", required=True, help="results/fases/fase2/v2/diagnostico-v1.csv")
    ap.add_argument("--salida", required=True)
    a = ap.parse_args()
    exceso = {}
    for r in csv.DictReader(open(a.diagnostico, encoding="utf-8")):
        if int(r["P"]) <= 49:
            exceso[(r["modelo"], int(r["paso"]))] = max(0.0, int(r["ciclos_v1"]) - 1.6 * int(r["instr_modelo"]))
    med = {}
    for r in csv.DictReader(open(a.por_paso, encoding="utf-8")):
        med[(r["motor"], r["modelo"], int(r["paso"]))] = int(r["ciclos"])
    res = {}
    for r in csv.DictReader(open(a.resumen, encoding="utf-8")):
        res[(r["motor"], r["modelo"])] = r
    salida = {
        "titulo": "PT3.0-bis: predicción refutable de los ciclos del motor Rust optimizado v2 en la placa",
        "fecha_registro": "2026-12-09",
        "estado": "registrada en un commit propio ANTES de implementar la v2 y de cualquier medición de la v2; "
                  "las cifras [H] no son mediciones",
        "issue": 87,
        "script": "scripts/fase2/prediccion_fase3_v2.py",
        "bases": {
            "M_placa": "ciclos por paso del optimizado v1 y de TFLM, Fase III arranque 1 (2026-12-09), modo inspeccion",
            "P": "CPI de la v1 en CONV/DW grandes 1,50-1,70 (diagnostico_v1.py sobre el ELF B3)",
            "H": "presupuesto de instrucciones del diseño v2 con margen {}-{} y CPI {}-{}".format(*MARGEN_INSTR, *CPI),
        },
        "refutacion": "la predicción queda refutada para un modelo si la mediana de ciclos_motor del optimizado v2 "
                      "en la placa cae fuera de [min, max]; se informa también si la v2 queda por encima o por "
                      "debajo de TFLM + ESP-NN",
        "modelos": {},
    }
    for mod in MODELOS:
        man = json.load(open(f"{a.aot}/{mod}/manifiesto-optimizada.json", encoding="utf-8"))
        pasos = []
        lo = hi = cen = 0.0
        for p in man["pasos"]:
            v1 = med[("rust-optimizado", mod, p["paso"])]
            tflm = sum(med.get(("tflm-esp-nn", mod, i), 0) for i in p["indices"])
            if p["ruta"] == "pie_conv" and nv_accx(p) <= 6:
                instr, info = instr_conv_accx(p)
            elif p["ruta"] == "pie_dw":
                instr, info = instr_dw_anillo(p)
            else:
                instr, info = None, dict(ruta=p["ruta"] if p["ruta"] != "pie_conv" else "pie_conv (v1, nv > 6)")
            if instr is None:
                c_lo, c_hi, c_cen = 0.95 * v1, 1.05 * v1, v1
            else:
                c_lo = instr * MARGEN_INSTR[0] * CPI[0]
                c_hi = instr * MARGEN_INSTR[1] * CPI[1]
                c_cen = instr * 1.55
                fijo = exceso.get((mod, p["paso"]), 0.0)
                c_lo, c_cen, c_hi = c_lo + 0.5 * fijo, c_cen + 0.9 * fijo, c_hi + 1.2 * fijo
                info["fijo_capa_pequena"] = round(fijo)
            lo, hi, cen = lo + c_lo, hi + c_hi, cen + c_cen
            pasos.append(dict(paso=p["paso"], operador=p["operador"], **info, ciclos_v1_medidos=v1,
                              ciclos_tflm_medidos=tflm, instrucciones_presupuesto=None if instr is None else round(instr),
                              ciclos_v2_min=round(c_lo), ciclos_v2_central=round(c_cen), ciclos_v2_max=round(c_hi)))
        r1 = res[("rust-optimizado", mod)]
        rel = float(r1["ciclos_mediana"]) / float(r1["suma_pasos"])
        rel_rango = (min(rel, 0.975), max(rel, 0.995))
        tflm_motor = float(res[("tflm-esp-nn", mod)]["ciclos_mediana"])
        v1_motor = float(r1["ciclos_mediana"])
        mn, mx, ce = lo * rel_rango[0], hi * rel_rango[1], cen * rel
        salida["modelos"][mod] = dict(
            ciclos_motor_tflm_medidos=tflm_motor, ciclos_motor_v1_medidos=v1_motor,
            relacion_motor_suma_pasos_v1=round(rel, 4),
            ciclos_motor_v2=dict(min=round(mn), central=round(ce), max=round(mx)),
            v2_sobre_tflm=dict(min=round(mn / tflm_motor, 3), central=round(ce / tflm_motor, 3), max=round(mx / tflm_motor, 3)),
            v2_sobre_v1=dict(min=round(mn / v1_motor, 3), central=round(ce / v1_motor, 3), max=round(mx / v1_motor, 3)),
            pasos=pasos)
        print(f"{mod}: v2 [{mn/1e6:.2f}, {mx/1e6:.2f}] M (central {ce/1e6:.2f}); TFLM {tflm_motor/1e6:.2f} M; "
              f"v1 {v1_motor/1e6:.2f} M; v2/TFLM [{mn/tflm_motor:.2f}, {mx/tflm_motor:.2f}]")
    salida["memoria_H"] = ("arena de la v2 entre la de la v1 - 64 B y la de la v1 + 1024 B: DW con el mismo scratch; "
                           "CONV con filas de entrada de holgura >= 16 B para las cargas no alineadas")
    with open(a.salida, "w", encoding="utf-8") as f:
        json.dump(salida, f, ensure_ascii=False, indent=1)
        f.write("\n")


if __name__ == "__main__":
    main()
