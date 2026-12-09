"""Matriz comparativa de cierre de la Fase I: datos, fronteras de Pareto y puntuación (1chan).

Uso (Python 3 con la biblioteca estándar, desde la raíz del repositorio):
    python -I scripts/vision/matriz_comparativa_fase1.py

No mide nada: une resultados ya publicados en `main` y escribe en
`results/fases/fase1/fase1-matriz-comparativa/`:

- matriz.csv: una fila por artefacto medido en la placa (latencia, ciclos, arena, F1,
  exactitud, reparto por operador y por ruta de ESP-NN, metadatos).
- rutas-por-modelo.csv: ciclos/MAC y fracción de ciclos por ruta de ESP-NN para todos
  los modelos medidos (perfil medido unido al despacho estático del PR #61 y del PR #76).
- pareto.csv: fronteras de Pareto por tarea (sin mezclar tareas).
- puntuacion.csv: puntuación de los candidatos elegibles con los pesos declarados abajo
  y dos análisis de sensibilidad.

Fuentes (todas en `main`):
- results/fases/fase1/mcu-fase1-1chan/{resumen,arena-contraste,operadores}.csv         PR #78, 1ec886b
- results/fases/fase1/fase1-3chan-placa/{resumen,arena-contraste,operadores}.csv       PR #79, 5d1a5c6
- results/runtime/mcu-arena-tflm-esp32s3/f2/{resumen,operadores}.csv (1-base-inicio) PR #68 §9 y PR #73
- results/runtime/kernels-esp-nn/rutas-por-capa.csv                                PR #61
- results/fases/fase1/fase1-3chan/kernels-esp-nn/rutas-por-capa.csv y sintetico/       PR #76, 136f466
- results/fases/fase1/fase1-3chan/exactitud-wake-vision/exactitud.csv                  PR #76 (7a5dd76)
- results/fases/fase1/fase1-3chan-placa/nanou-tinyagri-181/exactitud-placa.json        PR #79 (e827eae, 29a0e61)
- results/fases/fase1/fase1-matriz-comparativa/metadatos.csv                           este PR (columna fuente)
- results/fases/fase1/fase1-matriz-comparativa/exactitud-builtin-ref.csv               copia de las filas zoo de BUILTIN_REF del PR #84 (096f4b7), aún sin integrar

Los ciclos son medidos; la ruta y la clase de cada capa son la predicción del despacho
estático (PR #61), como en `scripts/vision/ciclos_por_capa_placa.py` (PR #79).
"""
import csv
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
R = RAIZ / "results"
SALIDA = R / "fase1-matriz-comparativa"

# Arena estática interna máxima que enlaza el firmware generalizado (PR #78, §3).
ARENA_INTERNA_MAX_B = 254448

# Operadores con envoltorio de ESP-NN en esp-tflite-micro 131773e
# (tensorflow/lite/micro/kernels/esp_nn/: add, batch_matmul, conv, depthwise_conv,
# fully_connected, hard_swish, logistic, mul, pad, pooling, quantize, reduce, softmax,
# transpose). RESHAPE no calcula. El resto va a la referencia de TFLM.
OPS_ESP_NN = {"ADD", "BATCH_MATMUL", "CONV_2D", "DEPTHWISE_CONV_2D", "FULLY_CONNECTED",
              "HARD_SWISH", "LOGISTIC", "MUL", "PAD", "AVERAGE_POOL_2D", "MAX_POOL_2D",
              "QUANTIZE", "MEAN", "SOFTMAX", "TRANSPOSE", "RESHAPE"}

# Pesos de la puntuación (orden del usuario: moderno > rápido > compatible > sin Rust;
# después, utilidad para el paper y riesgo). Ver docs/model-analysis/fase1-matriz-comparativa.md.
PESOS = {"moderno": 4, "rapido": 3, "compatible": 3, "sin_rust": 2, "utilidad": 1, "riesgo": 1}
SENSIBILIDAD = {
    "pesos_iguales": {k: 1 for k in PESOS},
    "utilidad_x3": {**PESOS, "utilidad": 3},
    # Umbral para la propuesta conjunta con Nano-U: sin el criterio Rust y utilidad x2.
    "sin_rust_0_utilidad_x2": {**PESOS, "sin_rust": 0, "utilidad": 2},
}


def leer(ruta):
    with open(ruta, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def fnum(x):
    return float(x) if x not in (None, "") else None


def cargar_placa():
    """Latencia, ciclos, arena y F1 por modelo (una configuración por modelo)."""
    placa = {}
    for base, pr in ((R / "mcu-fase1-1chan", "PR #78 (1ec886b)"),
                     (R / "fase1-3chan-placa", "PR #79 (5d1a5c6; medición e43f226)")):
        arena = {a["modelo"]: a for a in leer(base / "arena-contraste.csv")}
        for r in leer(base / "resumen.csv"):
            m = r["modelo"]
            placa[m] = {
                "configuracion": r["configuracion"], "arena_ubicacion": r["arena_ubicacion"],
                "invoke_ms": float(r["invoke_ms_mediana"]),
                "invoke_ciclos": float(r["invoke_ciclos_mediana"]),
                "arena_B": int(arena[m]["arena_used_bytes_MicroInterpreter"]),
                "arena_minima_B": int(arena[m]["arena_minima_medida_B"]),
                "f1": f"{r['f1_identicos']}/{r['f1_casos_x_arena_x_arranque']}",
                "f1_exacto": r["f1_identicos"] == r["f1_casos_x_arena_x_arranque"],
                "fuente_placa": f"{pr}: {base.relative_to(RAIZ).as_posix()}/resumen.csv",
                "firmware": "generalizado (PR #78)",
            }
    for r in leer(R / "mcu-arena-tflm-esp32s3/f2/resumen.csv"):
        if r["config"] != "1-base-inicio":
            continue
        ide, tot = r["f1_identicos"].split("/")
        placa[r["modelo"]] = {
            "configuracion": "f2-base", "arena_ubicacion": "interna",
            "invoke_ms": float(r["us_mediana"]) / 1000.0,
            "invoke_ciclos": float(r["ciclos_mediana"]),
            "arena_B": int(r["arena_used_bytes"]), "arena_minima_B": int(r["arena_minima_B"]),
            "f1": r["f1_identicos"], "f1_exacto": ide == tot,
            "fuente_placa": "PR #68 §9 (9c1867f): results/runtime/mcu-arena-tflm-esp32s3/f2/resumen.csv, 1-base-inicio",
            "firmware": "PR #68 (F2 base)",
        }
    return placa


def cargar_operadores():
    """Ciclos en caliente por (modelo, índice): {modelo: {indice: (op, ciclos)}}."""
    ops = defaultdict(dict)
    for base in (R / "mcu-fase1-1chan", R / "fase1-3chan-placa"):
        for r in leer(base / "operadores.csv"):
            ops[r["modelo"]][int(r["indice"])] = (r["op"], float(r["ciclos_mediana"]))
    for r in leer(R / "mcu-arena-tflm-esp32s3/f2/operadores.csv"):
        if r["config"] == "1-base-inicio":
            ops[r["modelo"]][int(r["indice"])] = (r["op"], float(r["mediana_de_medianas"]))
    return ops


def cargar_rutas():
    rutas = {}
    for p in (R / "kernels-esp-nn/rutas-por-capa.csv",
              R / "fase1-3chan/kernels-esp-nn/rutas-por-capa.csv",
              R / "fase1-3chan/sintetico/kernels-esp-nn/rutas-por-capa.csv"):
        for r in leer(p):
            rutas[(r["modelo"], int(r["paso"]))] = r
    return rutas


def unir_rutas(ops, rutas):
    """Une perfil y despacho (índice del perfil = paso - 1), con comprobación de operador."""
    filas = []
    for m, por_indice in sorted(ops.items()):
        total = sum(c for _, c in por_indice.values())
        agg = defaultdict(lambda: [0, 0.0, 0.0, ""])
        for i, (op, c) in por_indice.items():
            d = rutas.get((m, i + 1))
            if d is None:
                continue
            if d["operador"] != op:
                sys.exit(f"desajuste {m} índice {i}: perfil {op} frente a despacho {d['operador']}")
            a = agg[d["ruta"]]
            a[0] += 1
            a[1] += float(d["MAC"] or 0)
            a[2] += c
            a[3] = d["clase"]
        for ruta, (n, mac, c, clase) in sorted(agg.items()):
            filas.append({"modelo": m, "ruta": ruta, "clase": clase, "capas": n, "MAC": int(mac),
                          "ciclos": round(c), "ciclos_por_MAC": round(c / mac, 4) if mac else "",
                          "fraccion_ciclos": round(c / total, 4)})
    return filas


def cargar_exactitud():
    ex = {}
    for r in leer(R / "fase1-3chan/exactitud-wake-vision/exactitud.csv"):
        ex[(r["modelo"], r["protocolo"])] = (float(r["exactitud"]), float(r["wilson95_inf"]),
                                             float(r["wilson95_sup"]))
    # Exactitud con BUILTIN_REF (PR #84): copia versionada en este PR hasta que se integre el #84.
    for r in leer(SALIDA / "exactitud-builtin-ref.csv"):
        ex[(r["modelo"], "builtin_ref")] = (float(r["exactitud_builtin_ref"]),)
    j = json.loads((R / "fase1-3chan-placa/nanou-tinyagri-181/exactitud-placa.json").read_text(encoding="utf-8"))
    return ex, j["metricas"]


def frente(puntos, minimizar, maximizar):
    """Devuelve {modelo: lista de dominadores}; lista vacía = en la frontera."""
    res = {}
    for a in puntos:
        dom = []
        for b in puntos:
            if a is b:
                continue
            no_peor = all(b[k] <= a[k] for k in minimizar) and all(b[k] >= a[k] for k in maximizar)
            mejor = any(b[k] < a[k] for k in minimizar) or any(b[k] > a[k] for k in maximizar)
            if no_peor and mejor:
                dom.append(b["modelo"])
        res[a["modelo"]] = dom
    return res


def main():
    SALIDA.mkdir(parents=True, exist_ok=True)
    meta = {r["modelo"]: r for r in leer(SALIDA / "metadatos.csv")}
    placa = cargar_placa()
    ops = cargar_operadores()
    rutas_f = unir_rutas(ops, cargar_rutas())
    ex, nanou = cargar_exactitud()

    faltan = set(placa) - set(meta)
    if faltan:
        sys.exit(f"modelos medidos sin metadatos: {sorted(faltan)}")

    # Comprobación cruzada con ciclos-por-ruta.csv de 3chan (PR #79, 56868ce).
    ref = {(r["modelo"], r["ruta"]): float(r["fraccion_ciclos_invoke"])
           for r in leer(R / "fase1-3chan-placa/ciclos-por-ruta.csv")}
    for f in rutas_f:
        k = (f["modelo"], f["ruta"])
        if k in ref and abs(ref[k] - f["fraccion_ciclos"]) > 2e-4:
            sys.exit(f"no reproduce 56868ce en {k}: {f['fraccion_ciclos']} frente a {ref[k]}")

    lentas = defaultdict(float)     # rutas mixtas, C genérico o referencia de TFLM
    for f in rutas_f:
        if f["clase"] != "SIMD/asm":
            lentas[f["modelo"]] += f["fraccion_ciclos"]

    filas = []
    for m, p in placa.items():
        tot = sum(c for _, c in ops[m].values())
        por_op = defaultdict(float)
        for op, c in ops[m].values():
            por_op[op] += c
        frac = sorted(((c / tot, op) for op, c in por_op.items()), reverse=True)
        sin_espnn = sum(c for op, c in por_op.items() if op not in OPS_ESP_NN) / tot
        ref_tflm = sum(f["fraccion_ciclos"] for f in rutas_f
                       if f["modelo"] == m and f["ruta"].endswith("tflm_referencia"))
        zoo = ex.get((m, "zoo"))
        art = ex.get((m, "articulo"))
        bref = ex.get((m, "builtin_ref"))
        fila = {"modelo": m, **{k: meta[m][k] for k in ("familia_plan", "familia_arquitectonica",
                                                         "clase", "tarea", "paper_corpus", "anio_paper",
                                                         "entrada", "licencia", "motor_rust",
                                                         "dataset_exactitud")},
                **{k: p[k] for k in ("configuracion", "arena_ubicacion", "firmware", "f1")},
                "invoke_ms": round(p["invoke_ms"], 2), "invoke_ciclos": int(round(p["invoke_ciclos"])),
                "arena_B": p["arena_B"], "arena_minima_B": p["arena_minima_B"],
                "cabe_arena_interna": int(p["arena_B"] <= ARENA_INTERNA_MAX_B),
                "exactitud_zoo": zoo[0] if zoo else "", "wilson_zoo": f"{zoo[1]}-{zoo[2]}" if zoo else "",
                "exactitud_articulo": art[0] if art else "",
                "exactitud_builtin_ref": bref[0] if bref else "",
                "miou_placa": round(nanou["miou"], 4) if m == "nanou-tinyagri" else "",
                "f1_seg_placa": round(nanou["f1"], 4) if m == "nanou-tinyagri" else "",
                "fraccion_ciclos_rutas_lentas": round(lentas.get(m, 0.0), 4) if m in {f["modelo"] for f in rutas_f} else "",
                "fraccion_ciclos_sin_espnn_o_ref_tflm": round(sin_espnn + ref_tflm, 4),
                "operadores_principales": "; ".join(f"{op} {v:.3f}" for v, op in frac[:4]),
                "fuente_placa": p["fuente_placa"], "fuente_meta": meta[m]["fuente"]}
        filas.append(fila)
    filas.sort(key=lambda f: (f["clase"], f["tarea"], f["arena_ubicacion"], f["invoke_ms"]))
    escribir(SALIDA / "matriz.csv", filas)
    escribir(SALIDA / "rutas-por-modelo.csv", rutas_f)

    # ---- Fronteras de Pareto por tarea --------------------------------------------
    por = {f["modelo"]: f for f in filas}
    pareto = []

    def anotar(tarea, criterio, puntos, mins, maxs, nota=""):
        for m, dom in frente(puntos, mins, maxs).items():
            pareto.append({"tarea": tarea, "criterio": criterio, "modelo": m,
                           "en_frontera": int(not dom), "dominado_por": " ".join(sorted(dom)), "nota": nota})

    wv = [f for f in filas if f["tarea"] == "vww-wake-vision"]
    for prot in ("zoo", "articulo"):
        pts = [{"modelo": f["modelo"], "lat": f["invoke_ms"], "arena": f["arena_B"],
                "acc": f[f"exactitud_{prot}"]} for f in wv]
        interna = [q for q in pts if por[q["modelo"]]["arena_ubicacion"] == "interna"]
        anotar("vww-wake-vision", f"latencia-exactitud ({prot}; solo RAM interna)", interna, ["lat"], ["acc"])
        anotar("vww-wake-vision", f"latencia-arena-exactitud ({prot}; solo RAM interna)", interna,
               ["lat", "arena"], ["acc"])
        anotar("vww-wake-vision", f"arena-exactitud ({prot}; todas: la arena no depende de la ubicación)",
               pts, ["arena"], ["acc"])
    binarios = [f for f in filas if f["tarea"] in ("vww-wake-vision", "vww-coco") and f["arena_ubicacion"] == "interna"]
    anotar("deteccion-personas-binaria (Wake Vision + VWW)", "latencia-arena (solo RAM interna; sin exactitud)",
           [{"modelo": f["modelo"], "lat": f["invoke_ms"], "arena": f["arena_B"]} for f in binarios],
           ["lat", "arena"], [], "VWW y Wake Vision son datasets distintos: no se mezcla la exactitud")
    imn = [f for f in filas if f["tarea"] == "imagenet" and f["arena_ubicacion"] == "interna"]
    anotar("imagenet", "latencia-arena (solo RAM interna; exactitud bloqueada)",
           [{"modelo": f["modelo"], "lat": f["invoke_ms"], "arena": f["arena_B"]} for f in imn], ["lat", "arena"], [])
    seg = [f for f in filas if f["tarea"] == "segmentacion-tinyagri"]
    anotar("segmentacion-tinyagri", "latencia-arena-mIoU (único candidato)",
           [{"modelo": f["modelo"], "lat": f["invoke_ms"], "arena": f["arena_B"], "acc": f["miou_placa"]} for f in seg],
           ["lat", "arena"], ["acc"])
    escribir(SALIDA / "pareto.csv", pareto)

    # ---- Puntuación -----------------------------------------------------------------
    frontera_lat_acc = {q["modelo"] for q in pareto if q["en_frontera"] and
                        q["criterio"] in ("latencia-exactitud (zoo; solo RAM interna)", "latencia-arena-mIoU (único candidato)")}
    elegibles = [f for f in filas if f["cabe_arena_interna"] and f["arena_ubicacion"] == "interna"
                 and f["clase"] != "C" and f["tarea"] != "segmentacion-botanicgarden"]
    lmax = max(f["invoke_ms"] for f in elegibles)
    lmin = min(f["invoke_ms"] for f in elegibles)
    tareas = defaultdict(int)
    for f in elegibles:
        tareas[f["tarea"]] += 1
    acc_tarea = defaultdict(list)
    for f in elegibles:
        a = f["exactitud_zoo"] if f["exactitud_zoo"] != "" else f["miou_placa"]
        if a != "":
            acc_tarea[f["tarea"]].append(a)
    punt = []
    for f in elegibles:
        a = f["exactitud_zoo"] if f["exactitud_zoo"] != "" else f["miou_placa"]
        accs = acc_tarea[f["tarea"]]
        pos = 1.0 if a != "" and max(accs) == min(accs) else ((a - min(accs)) / (max(accs) - min(accs)) if a != "" else 0.0)
        lic = f["licencia"].lower()
        c = {
            "moderno": 1.0 if int(f["anio_paper"]) >= 2024 else 0.0,
            "rapido": math.log(lmax / f["invoke_ms"]) / math.log(lmax / lmin),
            "compatible": (float(f["f1"].split("/")[0] == f["f1"].split("/")[1])
                           + (1.0 - (f["fraccion_ciclos_rutas_lentas"] or 0.0))) / 2,
            "sin_rust": 0.0 if f["motor_rust"].startswith("si") else 1.0,
            # Media de: exactitud registrada; en la frontera latencia-exactitud de su tarea;
            # única tarea entre los elegibles; posición de su exactitud dentro de su tarea.
            "utilidad": (float(a != "") + float(f["modelo"] in frontera_lat_acc)
                         + float(tareas[f["tarea"]] == 1) + pos) / 4,
            # Media de: licencia (1 clara, 0,5 pesos sin licencia explícita, 0 sin licencia
            # o no registrada); dataset de exactitud accesible; fracción de ciclos en
            # operadores con kernel de ESP-NN (ni sin envoltorio ni referencia de TFLM).
            "riesgo": (licencia_puntos(lic)
                       + (0.0 if f["dataset_exactitud"].startswith(("bloqueado", "no registrado", "nunca")) else 1.0)
                       + (1.0 - f["fraccion_ciclos_sin_espnn_o_ref_tflm"])) / 3,
        }
        fila = {"modelo": f["modelo"], "familia_arquitectonica": f["familia_arquitectonica"], "tarea": f["tarea"],
                "invoke_ms": f["invoke_ms"], **{f"c_{k}": round(v, 3) for k, v in c.items()}}
        fila["total"] = round(sum(PESOS[k] * c[k] for k in PESOS), 3)
        for nombre, w in SENSIBILIDAD.items():
            fila[f"total_{nombre}"] = round(sum(w[k] * c[k] for k in w), 3)
        punt.append(fila)
    punt.sort(key=lambda r: -r["total"])
    for i, r in enumerate(punt, 1):
        r["puesto"] = i
    escribir(SALIDA / "puntuacion.csv", punt)

    # Selección voraz de tres familias distintas (una plaza por familia), por cada esquema.
    for col in ["total"] + [f"total_{n}" for n in SENSIBILIDAD]:
        vistas, sel = set(), []
        for r in sorted(punt, key=lambda r: -r[col]):
            if r["familia_arquitectonica"] not in vistas:
                vistas.add(r["familia_arquitectonica"])
                sel.append(f"{r['modelo']} ({r[col]})")
            if len(sel) == 3:
                break
        print(f"{col}: " + "; ".join(sel))
    print(f"{len(filas)} artefactos, {len(rutas_f)} filas de ruta, {len(pareto)} filas de Pareto, "
          f"{len(punt)} candidatos elegibles (latencia de {lmin} a {lmax} ms)")


def licencia_puntos(lic):
    if "sin licencia explícita" in lic:
        return 0.5
    if "sin licencia" in lic or "no registrada" in lic:
        return 0.0
    return 1.0


def escribir(ruta, filas):
    with open(ruta, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0].keys()), lineterminator="\n")
        w.writeheader()
        w.writerows(filas)


if __name__ == "__main__":
    main()
