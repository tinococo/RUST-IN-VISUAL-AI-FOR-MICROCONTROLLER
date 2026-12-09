"""PT3.0: predicción refutable de la Fase III (ciclos y memoria) por modelo y motor, ANTES de medir.

Uso (Python de la biblioteca estándar):
    python -I scripts/fase2/prediccion_fase3.py \
        --manifiestos D:/investigacion/NEUROYAMS-LAB/tmp-fase2/aot \
        --fase1 results/fases/fase2/inventario/ciclos-fase1-por-capa.csv \
        --placa results/fases/fase1/fase1-3chan-placa/resumen.csv \
        --desensamblado <kernels-ref.dis> \
        --salida results/fases/fase2/prediccion-fase3.json

Bases:
- [M] ciclos por capa y de Invoke() de TFLM + ESP-NN en la placa (PR #79, `56868ce`; firmware de medición
  `tflm-esp-nn-arena`, no el del LAB) y CPI efectivo 1,38 de un motor Rust escalar en esta placa (PR #81, P6).
- [P] instrucciones por iteración de los bucles internos de `neuroyams_kernels::referencia` (desensamblado del
  build xtensa *release*, sin LTO para poder desensamblar el rlib): el script las vuelve a contar y aborta si
  no coinciden con las constantes de abajo.
- [H] todo lo demás: sobrecargas por salida, CPI y costes de las rutas optimizadas (diseño §5, revisado).

Toda cifra de salida es [H]: una predicción, no una medición.
"""
import argparse
import csv
import json
import math
import re
from pathlib import Path

MODELOS = ["colabnas-k2-c3", "wv-anas-benalla", "wv-benx13"]

# --- [P] Instrucciones de los bucles internos de la referencia (recontadas desde el desensamblado) -----------
BUCLES_REF = {
    # función: (inicio, fin, instrucciones) del bucle interno; ver comprobar_desensamblado()
    "conv6conv2d": ("0x257", "0x28b", 21),          # bucle de canales de entrada: 1 MAC
    "conv6conv2d_toma": ("0x213", "0x297", 52),     # bucle de toma (kx) con el de canales dentro
    "depthwise9depthwise": ("0x2a1", "0x2ed", 31),  # bucle de toma en la imagen: 1 MAC
    "depthwise9depthwise_fila": ("0x265", "0x2cd", 42),
    "fully_connected15fully_connected": ("0x130", "0x159", 17),
    "add3add": ("0x137", "0x2ba", 153),             # un elemento
    "pool8max_pool": ("0x1b1", "0x1ca", 11),        # una toma de la ventana
    "requantize16requantize_u8_s8": ("0x28", "0x3d", 9),   # camino xor 0x80, un elemento
    "mean7mean_hw": ("0x1fd", "0x215", 11),         # un elemento
    "pad3pad": ("0x18f", "0x1b2", 15),              # copia de un elemento
}

# --- [H] Parámetros de coste (intervalos [bajo, alto]) -------------------------------------------------------
CPI_ESCALAR = (1.05, 1.60)   # ancla [M]: 1,38 (PR #81, incluía copias desde flash)
CPI_PIE = (1.00, 1.50)
SOBRECARGA_SALIDA_REF = (70, 110)   # MBQM literal (SRDHM de 45 instr. [P], RDBPOT, clamp, store, bucles)
TOMA_FUERA_REF = (7, 10)            # toma omitida por estar fuera de la imagen
REQ_OPT = (16, 28)                  # recuantización escalar con SRDHM suelo (13 instr. [P]), zp, clamp y store
DUMP_UNPACK = (30, 50)              # zero.qacc + volcado de QACC (4) + desempaquetado de 16 carriles + bucle
INSTR_TERMINO_PIE = (2, 3)          # vldbc.8 + vmulas(.ld) [+ vld.128] por término y bloque de 16 canales
INSTR_TOMA_DW_PIE = (2, 4)          # vld.128 entrada + vmulas.ld por toma y bloque
COPIA_FILA_DW = (4, 8)              # por píxel y bloque de 16 canales al copiar filas con relleno de canales


def leer_csv(ruta):
    with open(ruta, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def comprobar_desensamblado(ruta):
    """Recuenta las instrucciones de cada bucle de BUCLES_REF en el desensamblado y aborta si difieren."""
    texto = Path(ruta).read_text(encoding="utf-8", errors="replace").splitlines()
    funcs, actual = {}, None
    for linea in texto:
        m = re.match(r"^[0-9a-f]+ <(_R[^>]+)>:", linea)
        if m:
            actual = re.sub(r".*referencia\d+", "", m.group(1))
            funcs[actual] = []
            continue
        m = re.match(r"^\s+([0-9a-f]+):\s+[0-9a-f]+\s+\S+", linea)
        if m and actual:
            funcs[actual].append(int(m.group(1), 16))
    res = {}
    for clave, (ini, fin, n) in BUCLES_REF.items():
        f = clave.split("_toma")[0].split("_fila")[0]
        dirs = funcs[f]
        cuenta = sum(1 for a in dirs if int(ini, 16) <= a <= int(fin, 16))
        if cuenta != n:
            raise SystemExit(f"desensamblado distinto: {clave} tiene {cuenta} instrucciones, se esperaban {n}")
        res[clave] = dict(inicio=ini, fin=fin, instrucciones=cuenta)
    return res


def tomas(p):
    """Tomas dentro y fuera de la imagen sumadas sobre las posiciones de salida (exacto, como el bucle)."""
    fe, fs = p["forma_entrada"], p["forma_salida"]
    kh, kw = p["kernel"]
    sh, sw = p["stride"]
    ph, pw = p["pad_arriba_izq"]
    dentro_y = [sum(1 for ky in range(kh) if 0 <= y * sh - ph + ky < fe[1]) for y in range(fs[1])]
    dentro_x = [sum(1 for kx in range(kw) if 0 <= x * sw - pw + kx < fe[2]) for x in range(fs[2])]
    dentro = sum(a * b for a in dentro_y for b in dentro_x)
    total = fs[1] * fs[2] * kh * kw
    filas_dentro = sum(dentro_y) * fs[2]
    return dentro, total - dentro, filas_dentro


def bloques16(c):
    return math.ceil(c / 16)


def instr_equivalente(p):
    """[lo, hi] instrucciones de la referencia escalar para un paso."""
    op = p["operador"]
    fs = p["forma_salida"]
    fe = p["forma_entrada"]
    if op == "CONV_2D":
        dentro, fuera, _ = tomas(p)
        cin, cout = fe[3], fs[3]
        por_toma = (52 - 21) + 21 * cin
        return tuple(cout * (fs[1] * fs[2] * o + dentro * por_toma + fuera * t)
                     for o, t in zip(SOBRECARGA_SALIDA_REF, TOMA_FUERA_REF))
    if op == "DEPTHWISE_CONV_2D":
        dentro, fuera, filas = tomas(p)
        c = fs[3]
        return tuple(c * (fs[1] * fs[2] * o + filas * (42 - 31) + dentro * 31 + fuera * t)
                     for o, t in zip(SOBRECARGA_SALIDA_REF, TOMA_FUERA_REF))
    n_sal = math.prod(fs)
    if op == "MAX_POOL_2D":
        taps = p["ventana"][0] * p["ventana"][1]
        base = n_sal * (30 + 11 * taps)
        return (0.9 * base, 1.3 * base)
    if op == "QUANTIZE":
        return (9 * n_sal, 12 * n_sal)
    if op == "PAD":
        return (15 * n_sal, 20 * n_sal)
    if op == "ADD":
        return (153 * n_sal, 170 * n_sal)
    if op == "MEAN":
        n = math.prod(fe)
        return (11 * n + 80 * fs[-1], 14 * n + 120 * fs[-1])
    if op == "FULLY_CONNECTED":
        mac = p["profundidad"] * p["salidas"]
        return (17 * mac + 70 * p["salidas"], 20 * mac + 110 * p["salidas"])
    if op == "SOFTMAX":
        return (800, 4000)
    raise ValueError(op)


def ruta_optimizada(modelo, p):
    """Ruta planificada en la variante optimizada (diseño §5, revisado en PT3.0)."""
    op = p["operador"]
    if op == "CONV_2D":
        return "pie_conv"            # O3 (1x1, C_in % 8 != 0), O6 y O7: carriles = canales de salida
    if op == "DEPTHWISE_CONV_2D":
        return "pie_dw"              # O4 y O7: carriles = canales, filas con relleno de canales y espacial
    if op == "PAD":
        return "fusionado"           # O5: relleno virtual -o_x en el consumidor
    if op == "QUANTIZE":
        return "quantize_swar"       # O9 (fusión) o SWAR xor 0x80808080
    if op == "SOFTMAX":
        return "softmax_tabla"       # O1
    if op == "MAX_POOL_2D":
        return "maxpool_swar"        # O2
    if op == "ADD":
        return "add_escalar"         # O8
    return "escalar_opt"             # MEAN y FC (O7 escalar)


def instr_optimizada(p, ruta):
    op = p["operador"]
    fs, fe = p["forma_salida"], p["forma_entrada"]
    if ruta == "pie_conv":
        kh, kw = p["kernel"]
        terminos = kh * kw * fe[3]
        pix = fs[1] * fs[2]
        nb = bloques16(fs[3])
        # Si el Lema A no garantiza carriles de 20 bits, se parte en tramos de términos: cota de 2 tramos.
        tramos = 1 if terminos * 128 * 128 < (1 << 19) else 2
        filas = kh * 2 if kh > 1 else 0   # copia de filas con relleno espacial (k > 1)
        return tuple(pix * nb * (terminos * t + tramos * d) + math.prod(fs) * r + pix * f
                     for t, d, r, f in zip(INSTR_TERMINO_PIE, DUMP_UNPACK, REQ_OPT, (filas * 2, filas * 6)))
    if ruta == "pie_dw":
        kh, kw = p["kernel"]
        pix = fs[1] * fs[2]
        nb = bloques16(fs[3])
        c16 = nb * 16 != fe[3] or p.get("padding") == "SAME"
        ancho = fe[2] + 2 * p["pad_arriba_izq"][1]
        copia = (fs[1] * kh * ancho * nb if c16 else 0)
        return tuple(pix * nb * (kh * kw * t + kh * 5 + d) + math.prod(fs) * r + copia * c
                     for t, d, r, c in zip(INSTR_TOMA_DW_PIE, DUMP_UNPACK, REQ_OPT, COPIA_FILA_DW))
    n_sal = math.prod(fs)
    if ruta == "fusionado":
        return (0, 0)
    if ruta == "quantize_swar":
        return (1.0 * n_sal / 4 * 4, 1.0 * n_sal / 4 * 7 + 20)
    if ruta == "softmax_tabla":
        return (15, 45)
    if ruta == "maxpool_swar":
        return (n_sal * 2.5, n_sal * 12 + 200)   # 4 carriles por palabra; C = 2, 4 o 6
    if ruta == "add_escalar":
        return (25 * n_sal, 45 * n_sal)
    if ruta == "escalar_opt":
        if op == "MEAN":
            n = math.prod(fe)
            return (4 * n + 25 * fs[-1], 8 * n + 40 * fs[-1])
        if op == "FULLY_CONNECTED":
            mac = p["profundidad"] * p["salidas"]
            return (5 * mac + 25 * p["salidas"], 10 * mac + 40 * p["salidas"])
    raise ValueError((op, ruta))


def ciclos(instr, cpi):
    return (instr[0] * cpi[0], instr[1] * cpi[1])


def central(iv):
    return math.sqrt(iv[0] * iv[1])


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--manifiestos", type=Path, required=True)
    ap.add_argument("--fase1", type=Path, required=True)
    ap.add_argument("--placa", type=Path, required=True)
    ap.add_argument("--desensamblado", type=Path, required=True)
    ap.add_argument("--salida", type=Path, required=True)
    a = ap.parse_args()

    bucles = comprobar_desensamblado(a.desensamblado)
    capas = {}
    for f in leer_csv(a.fase1):
        capas[(f["modelo"], int(f["indice"]))] = f
    invoke = {}
    for f in leer_csv(a.placa):
        if f["modelo"] in MODELOS and f["configuracion"] == "interna":
            invoke[f["modelo"]] = float(f["invoke_ciclos_mediana"])

    modelos = {}
    for m in MODELOS:
        man = json.loads((a.manifiestos / m / "manifiesto-equivalente.json").read_text(encoding="utf-8"))
        filas = []
        tot = {"tflm": [0, 0], "eq": [0, 0], "opt": [0, 0]}
        for p in man["pasos"]:
            k = p["indice"]
            f1 = capas[(m, k)]
            c_tflm = float(f1["ciclos_mediana"])
            eq = ciclos(instr_equivalente(p), CPI_ESCALAR)
            ruta = ruta_optimizada(m, p)
            opt_i = instr_optimizada(p, ruta)
            opt = ciclos(opt_i, CPI_PIE if ruta.startswith("pie") else CPI_ESCALAR)
            filas.append(dict(
                paso=k, operador=p["operador"], ruta_esp_nn=f1["ruta_esp_nn"], mac=int(f1["MAC"]),
                ciclos_tflm_fase1_M=c_tflm,
                equivalente_H=[round(eq[0]), round(eq[1])],
                ruta_optimizada=ruta, optimizacion=f1["optimizacion"],
                optimizada_H=[round(opt[0]), round(opt[1])]))
            for clave, iv in (("eq", eq), ("opt", opt)):
                tot[clave][0] += iv[0]
                tot[clave][1] += iv[1]
        inv = invoke[m]
        suma_ops = sum(float(capas[(m, p["indice"])]["ciclos_mediana"]) for p in man["pasos"])
        tflm_iv = (0.95 * inv, 1.08 * inv)
        eq_iv, opt_iv = tuple(tot["eq"]), tuple(tot["opt"])
        modelos[m] = dict(
            invoke_tflm_fase1_ciclos_M=inv, suma_operadores_fase1_ciclos_M=suma_ops,
            arena_equivalente_P=man["plan_memoria"]["arena_bytes"],
            pesos_equivalente_bytes_P=man["pesos"]["bytes"],
            predicciones=dict(
                tflm_esp_nn=dict(ciclos_H=[round(tflm_iv[0]), round(tflm_iv[1])], central=round(inv)),
                rust_equivalente=dict(ciclos_H=[round(eq_iv[0]), round(eq_iv[1])], central=round(central(eq_iv)),
                                      cociente_frente_a_tflm_H=[round(eq_iv[0] / tflm_iv[1], 2),
                                                                round(eq_iv[1] / tflm_iv[0], 2)]),
                rust_optimizado=dict(ciclos_H=[round(opt_iv[0]), round(opt_iv[1])],
                                     central=round(central(opt_iv)),
                                     cociente_frente_a_tflm_H=[round(opt_iv[0] / tflm_iv[1], 2),
                                                               round(opt_iv[1] / tflm_iv[0], 2)])),
            capas=filas)

    salida = dict(
        titulo="PT3.0: predicción refutable de la Fase III (ciclos y memoria) por modelo y motor",
        fecha_registro="2026-12-08",
        estado="registrada en un commit propio ANTES de implementar la variante optimizada y de cualquier "
               "medición de la Fase III; ninguna cifra [H] es una medición",
        issue=87,
        script="scripts/fase2/prediccion_fase3.py",
        bases=dict(
            M=["ciclos por capa e Invoke() de TFLM + ESP-NN en la placa, PR #79 y 56868ce "
               "(results/fases/fase2/inventario/ciclos-fase1-por-capa.csv, results/fases/fase1/fase1-3chan-placa/resumen.csv); "
               "firmware de medición tflm-esp-nn-arena, NO el del LAB",
               "CPI efectivo 1,38 de un motor Rust escalar (MicroFlow/Nano-U) en esta placa, PR #81, P6"],
            P=dict(descripcion="instrucciones por iteración de los bucles internos de neuroyams_kernels::referencia, "
                               "recontadas del desensamblado (cargo +esp build --release --target "
                               "xtensa-esp32s3-none-elf -Zbuild-std=core con CARGO_PROFILE_RELEASE_LTO=false; "
                               "xtensa-esp32s3-elf-objdump -d del .o del rlib)",
                   bucles=bucles),
            H=dict(cpi_escalar=CPI_ESCALAR, cpi_pie=CPI_PIE, sobrecarga_salida_referencia=SOBRECARGA_SALIDA_REF,
                   toma_fuera_referencia=TOMA_FUERA_REF, recuantizacion_optimizada=REQ_OPT,
                   volcado_y_desempaquetado_qacc=DUMP_UNPACK, instr_por_termino_pie=INSTR_TERMINO_PIE,
                   instr_por_toma_dw_pie=INSTR_TOMA_DW_PIE, copia_fila_dw=COPIA_FILA_DW,
                   tflm_en_el_lab="Invoke() de la Fase I x [0,95; 1,08]: otro binario, misma placa y caché")),
        rutas_optimizada=dict(
            pie_conv="CONV con carriles = 16 canales de salida (relleno con pesos 0), entrada difundida con "
                     "ee.vldbc.8, ee.vmulas.s8.qacc, sesgo plegado b + o_x*sum(w) con relleno virtual -o_x, "
                     "volcado de QACC y desempaquetado de carriles de 20 bits, recuantización escalar con SRDHM suelo",
            pie_dw="DEPTHWISE con carriles = 16 canales sobre filas copiadas con relleno de canales (C % 16 != 0) "
                   "y espacial (-o_x), sesgo plegado, misma recuantización",
            fusionado="PAD fusionado en el consumidor (O5)",
            quantize_swar="xor 0x80 en palabras de 32 bits, o fusión en el consumidor (O9)",
            softmax_tabla="SOFTMAX de 2 clases por tabla de d = max - min (O1)",
            maxpool_swar="MAX_POOL en SWAR de 32 bits con comparación con sesgo (O2)",
            add_escalar="ADD escalar con constantes plegadas y SRDHM suelo (O8)",
            escalar_opt="MEAN y FC escalares con SRDHM suelo (O7)"),
        memoria_H=dict(
            rust_equivalente=dict(
                arena="= arena_equivalente_P (cabeza del GreedyMemoryPlanner sin scratch, alineada a 16 B): "
                      "15 008 / 30 016 / 45 072 B; scratch 0",
                pila_bytes=[256, 3072]),
            rust_optimizado=dict(
                arena="arena + scratch en [0,5 x arena_equivalente_P, arena_equivalente_P + 4096] B (fusiones de "
                      "PAD/QUANTIZE y filas con relleno de canales como scratch de un paso)",
                pila_bytes=[256, 4096]),
            tflm_esp_nn=dict(arena_used_bytes="18 188 / 53 484 / 107 612 B [M] (PR #79), +-1 %")),
        refutacion=[
            "Cualquier mediana de ciclos_motor de la Fase III (11 ejecuciones, 2 arranques) fuera del intervalo "
            "ciclos_H de su modelo y motor refuta la predicción de ese par.",
            "Por paso (modo inspeccion): si la ruta entregada en el manifiesto de la variante optimizada difiere de "
            "ruta_optimizada, se aplica el intervalo de la ruta entregada calculado con este mismo script en este "
            "commit; un paso fuera de su intervalo refuta el modelo de coste de esa ruta.",
            "Arena o pila fuera de memoria_H refuta la predicción de memoria.",
            "La predicción es independiente de la exactitud: la equivalencia bit a bit es un criterio, no una "
            "predicción."],
        modelos=modelos)
    a.salida.parent.mkdir(parents=True, exist_ok=True)
    a.salida.write_text(json.dumps(salida, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for m in MODELOS:
        pr = modelos[m]["predicciones"]
        print(m, {k: (v["ciclos_H"], v.get("cociente_frente_a_tflm_H")) for k, v in pr.items()})


if __name__ == "__main__":
    main()
