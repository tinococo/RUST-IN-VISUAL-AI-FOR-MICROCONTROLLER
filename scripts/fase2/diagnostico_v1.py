"""Diagnóstico cuantitativo de la v1 del motor Rust optimizado (Fase II, segunda iteración).

Modelo de instrucciones dinámicas de `optimizado::conv::conv` y `optimizado::dw::dw` tal como los compiló el
build B3 (`D:/nyb/b3/neuroyams_lab_fw_idf.elf`), construido a partir del recuento de instrucciones por región
del desensamblado (`xtensa-esp32s3-elf-objdump`, ESP-IDF v5.5.4, esp-14.2.0_20260121), y contraste con los
ciclos por paso medidos en la placa (Fase III, arranque 1, modo `inspeccion`).

Uso (Python de la biblioteca estándar):
    python -I scripts/fase2/diagnostico_v1.py --aot <aot-b3> --por-paso <por_paso.csv> --dis-conv conv_v1.s \
        --dis-dw dw_v1.s [--csv salida.csv]

Las regiones (direcciones del ELF B3) se cuentan del desensamblado; si el ELF cambia, las direcciones no valen.
"""
import argparse
import csv
import json
import math
import re

# Regiones del conv v1 (inicio inclusive, fin exclusive). Comentario: qué hace cada una.
REG_CONV = {
    "bloque_cabecera": (0x4204E8BC, 0x4204E940),  # avance de punteros, comprobaciones, ee.zero.qacc
    "fila_copia": (0x4204E954, 0x4204E987),  # selección de fila (ruta con copia), con comprobaciones de límites
    "fila_comun": (0x4204E9B4, 0x4204E9E1),
    "tramo_prep": (0x4204EA5A, 0x4204EAAC),  # min(), comprobaciones de los dos tramos de slices
    "tramo_mac": (0x4204EAAC, 0x4204EABB),  # vldbc + vld + vmulas + addi + bnez (por término)
    "tramo_post": (0x4204EABB, 0x4204EAE1),
    "volcado_final": (0x4204ECFA, 0x4204ED2E),  # 4 ee.st.qacc_* y preparación
    "desempaquetar_mitad": (0x4204ED2E, 0x4204EE57),  # 20 l8ui + desplazamientos, por cada mitad de QACC
    "volcado_final_cola": (0x4204EE57, 0x4204EE62),
    "suma_parcial": (0x4204EE62, 0x4204EF12),  # acc[j] += carr[j], 16 carriles en la pila
    "recuant_prologo": (0x4204EF12, 0x4204EF3E),
    "recuant_canal_a": (0x4204EF3E, 0x4204EF99),  # SRDHM (mull/mulsh/src), RDBPOT, zp, clamp, s8i
    "recuant_canal_b": (0x4204EF99, 0x4204EFDA),  # 4 comprobaciones de límites, cargas, mull
    "volcado_medio": (0x4204EAE1, 0x4204EB13),
    "guardar_acc": (0x4204E9E4, 0x4204EA5A),
    "sumar_acc": (0x4204EC4A, 0x4204ECFA),
    "fila_salida": (0x4204E754, 0x4204E7BA),
    "copia_fila": (0x4204E7BA, 0x4204E7E1),
    "copia_columna": (0x4204E81C, 0x4204E863),
    "copia_llamada": (0x4204E803, 0x4204E81C),
    "columna_salida": (0x4204E889, 0x4204E8BC),
}
REG_DW = {
    "bloque_cabecera": (0x4204F556, 0x4204F5D2),
    "fila_prep": (0x4204F601, 0x4204F65C),
    "fila_prep2": (0x4204F5D2, 0x4204F5DB),
    "fila_mac": (0x4204F5DB, 0x4204F5EA),  # vld.xp + vld.xp + vmulas + addi + bnez (por toma)
    "fila_post": (0x4204F5EA, 0x4204F601),
    "volcado": (0x4204F65C, 0x4204F698),
    "desempaquetar_mitad": (0x4204F698, 0x4204F7BE),
    "volcado_cola": (0x4204F7BE, 0x4204F7F0),
    "recuant_canal_a": (0x4204F7F0, 0x4204F847),
    "recuant_canal_b": (0x4204F847, 0x4204F891),
    "copia_fila": (0x4204F411, 0x4204F44C),
    "copia_columna": (0x4204F44C, 0x4204F4DB),
    "fila_salida": (0x4204F3AF, 0x4204F411),
}
# memcpy/memset de la ROM (esp32s3_rev0_rom.elf, 0x40056f44 y 0x400570c8) con n <= 48 bytes: entry + 10-20
# instrucciones + retw. Se toma 20 como valor central [estimación estática, no medida].
I_MEMCPY = 20


def contar(dis_path):
    ins = []
    for l in open(dis_path, encoding="utf-8", errors="replace"):
        m = re.match(r"^([0-9a-f]{8}):\s+[0-9a-f]+\s+(\S+)", l)
        if m:
            ins.append(int(m.group(1), 16))
    return lambda a, b: sum(1 for x in ins if a <= x < b)


def tramos_conv(kh, fila_terms, tramo):
    """Simula el bucle de tramos del conv v1: devuelve (llamadas mac_difusion, volcados intermedios)."""
    en, llamadas, medios = 0, 0, 0
    for r in range(kh):
        t0 = 0
        while t0 < fila_terms:
            n = min(fila_terms - t0, tramo - en)
            llamadas += 1
            en += n
            t0 += n
            if en == tramo and (r + 1 < kh or t0 < fila_terms):
                medios += 1
                en = 0
    return llamadas, medios


def modelo_conv(p, n):
    fe, fs = p["forma_entrada"], p["forma_salida"]
    kh, kw = p["kernel"]
    sh, sw = p["stride"]
    cin, cout = fe[3], fs[3]
    H, W = fs[1], fs[2]
    P = H * W
    B = math.ceil(cout / 16)
    T = kh * kw * cin
    llamadas, medios = tramos_conv(kh, kw * cin, p["tramo"])
    ancho_rel = (W - 1) * sw + kw
    alto_rel = (H - 1) * sh + kh
    copia = tuple(p["pad"]) != (0, 0) or ancho_rel > fe[2] or alto_rel > fe[1]
    r = {k: n(*v) for k, v in REG_CONV.items()}
    i_fila = (r["fila_copia"] if copia else r["fila_copia"]) // 2 + r["fila_comun"]
    i_tramo = r["tramo_prep"] + r["tramo_post"] // 2
    i_volc = r["volcado_final"] + 2 * r["desempaquetar_mitad"] + r["volcado_final_cola"]
    i_rq = r["recuant_canal_a"] + r["recuant_canal_b"] - 6  # 4 ramas no tomadas de 3 -> 2 instrucciones
    comp = {
        "mac": P * B * T * r["tramo_mac"],
        "control_bloque": P * B * (r["bloque_cabecera"] + kh * i_fila + llamadas * i_tramo + r["recuant_prologo"]),
        "volcado_desempaquetado": P * B * (i_volc + medios * (r["volcado_medio"] + 2 * r["desempaquetar_mitad"]))
        + P * B * (min(medios, 1) * (r["guardar_acc"] + r["suma_parcial"]) + max(medios - 1, 0) * r["sumar_acc"]),
        "recuantizacion": P * cout * i_rq,
        "copias": (H * (r["fila_salida"] + kh * (r["copia_fila"] + ancho_rel * (r["copia_columna"] // 2 + r["copia_llamada"] + I_MEMCPY))))
        if copia
        else 0,
        "bucle_salida": P * r["columna_salida"] + H * r["fila_salida"] // 2,
    }
    macs = P * cout * T
    carriles_utiles = cout / (16 * B)
    return comp, macs, carriles_utiles, dict(P=P, B=B, T=T, llamadas=llamadas, medios=medios, copia=copia)


def modelo_dw(p, n):
    fe, fs = p["forma_entrada"], p["forma_salida"]
    kh, kw = p["kernel"]
    sh, sw = p["stride"]
    ch = fe[3]
    H, W = fs[1], fs[2]
    P = H * W
    c16 = math.ceil(ch / 16) * 16
    B = c16 // 16
    ancho_rel = (W - 1) * sw + kw
    r = {k: n(*v) for k, v in REG_DW.items()}
    i_rq = r["recuant_canal_a"] + r["recuant_canal_b"] - 8
    memset = 1 if c16 > ch else 0
    comp = {
        "mac": P * B * kh * kw * r["fila_mac"],
        "control_bloque": P * B * (r["bloque_cabecera"] + kh * (r["fila_prep"] - 10 + r["fila_prep2"] + r["fila_post"])),
        "volcado_desempaquetado": P * B * (r["volcado"] + 2 * r["desempaquetar_mitad"] + r["volcado_cola"]),
        "recuantizacion": P * ch * i_rq,
        "copias": H * (r["fila_salida"] + kh * (r["copia_fila"] + ancho_rel * (r["copia_columna"] // 2 + (1 + memset) * (I_MEMCPY + 3)))),
        "bucle_salida": 0,
    }
    macs = P * ch * kh * kw
    return comp, macs, ch / c16, dict(P=P, B=B, T=kh * kw, llamadas=kh, medios=0, copia=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--aot", required=True)
    ap.add_argument("--por-paso", required=True)
    ap.add_argument("--dis-conv", required=True)
    ap.add_argument("--dis-dw", required=True)
    ap.add_argument("--csv")
    a = ap.parse_args()
    nc, nd = contar(a.dis_conv), contar(a.dis_dw)
    med = {}
    for row in csv.DictReader(open(a.por_paso, encoding="utf-8")):
        med[(row["motor"], row["modelo"], int(row["paso"]))] = int(row["ciclos"])
    filas = []
    for mod in ["colabnas-k2-c3", "wv-anas-benalla", "wv-benx13"]:
        man = json.load(open(f"{a.aot}/{mod}/manifiesto-optimizada.json", encoding="utf-8"))
        for p in man["pasos"]:
            if p["ruta"] not in ("pie_conv", "pie_dw"):
                continue
            comp, macs, util, g = (modelo_conv if p["ruta"] == "pie_conv" else modelo_dw)(p, nc if p["ruta"] == "pie_conv" else nd)
            ciclos = med[("rust-optimizado", mod, p["paso"])]
            tflm = sum(med.get(("tflm-esp-nn", mod, i), 0) for i in p["indices"])
            total = sum(comp.values())
            filas.append(dict(modelo=mod, paso=p["paso"], operador=p["operador"], ruta=p["ruta"], macs=macs,
                              carriles_utiles=round(util, 3), ciclos_v1=ciclos, ciclos_tflm=tflm,
                              instr_modelo=total, cpi=round(ciclos / total, 3),
                              **{f"i_{k}": v for k, v in comp.items()}, **{k: v for k, v in g.items()}))
    cols = list(filas[0].keys())
    if a.csv:
        with open(a.csv, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=cols)
            w.writeheader()
            w.writerows(filas)
    # Resumen
    for f in filas:
        print(f"{f['modelo'][:8]:8} {f['paso']:2} {f['operador'][:12]:12} cic={f['ciclos_v1']:8d} instr={f['instr_modelo']:8d} CPI={f['cpi']:.2f} "
              + " ".join(f"{k[2:6]}={100*f[k]/f['instr_modelo']:4.1f}%" for k in cols if k.startswith("i_")))
    for ruta in ("pie_conv", "pie_dw"):
        sel = [f for f in filas if f["ruta"] == ruta]
        cpis = sorted(f["cpi"] for f in sel)
        tot_c = sum(f["ciclos_v1"] for f in sel)
        tot_i = sum(f["instr_modelo"] for f in sel)
        print(f"{ruta}: {len(sel)} capas, CPI agregado={tot_c/tot_i:.3f}, mediana={cpis[len(cpis)//2]:.3f}, min={cpis[0]:.3f}, max={cpis[-1]:.3f}")
        for k in [c for c in cols if c.startswith("i_")]:
            print(f"   {k:28} {100*sum(f[k] for f in sel)/tot_i:5.1f} % de las instrucciones")


if __name__ == "__main__":
    main()
