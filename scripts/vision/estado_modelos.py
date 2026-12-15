"""Matriz de estado real de cada modelo (punto 14 de la etapa 2).

Combina el manifiesto físico, el análisis TFLite auditado, el planificador real de
TinyEngine y la evidencia de los PR #41-#47. Estados: pendiente, parcial, validado,
bloqueado y no aplicable. Una celda solo es «validado» si hay una comprobación
contra una referencia independiente; generar CSV de operadores no basta.

Salidas: <dir>/estado-modelos.csv y, opcionalmente, una página Markdown con la matriz por modelo.
Uso: python -I scripts/vision/estado_modelos.py --raiz . --csv <csv> [--md <md>]
     python -I scripts/vision/estado_modelos.py --desde-csv <csv> --md <md>   (solo reescribe el Markdown)
"""
import argparse
import csv
import json
import pathlib

COLUMNAS = ["archivo_fisico", "pesos_entrenados", "arquitectura", "matematica", "grafo", "memoria_simulada",
            "validacion_rust", "latencia", "memoria_real", "kernels", "ensamblador", "exactitud", "esp32s3"]
TITULOS = ["Archivo físico", "Pesos entrenados", "Arquitectura", "Matemática", "Grafo", "Memoria simulada",
           "Validación Rust", "Latencia", "Memoria real", "Kernels", "Ensamblador", "Exactitud", "ESP32-S3"]
ICONO = {"validado": "✅", "parcial": "🟡", "pendiente": "⚪", "bloqueado": "⛔", "no aplicable": "—"}


def v8():
    return {
        "archivo_fisico": ("validado", "ONNX regenerado desde el YAML oficial; SHA-256 en el manifiesto"),
        "pesos_entrenados": ("bloqueado", "No hay pesos publicados; pesos aleatorios"),
        "arquitectura": ("validado", "PR #44: reconstrucción YAML→ONNX verificada"),
        "matematica": ("validado", "PR #44: 839 392 parámetros y 44 901 120 MAC de convolución"),
        "grafo": ("validado", "PR #44/#45: 313 nodos ONNX; 547 nodos de Tract, 435 evaluados"),
        "memoria_simulada": ("validado", "PR #47: arena CP-SAT de 786 432 B con óptimo certificado"),
        "validacion_rust": ("validado", "PR #41/#42/#45: 8064 valores y 128/128 intermedias dentro de tolerancia (Tract)"),
        "latencia": ("parcial", "PR #45 y perfil sin instrumentar (ETW y muestreador propio, núcleo P): solo host x86-64"),
        "memoria_real": ("parcial", "Heap de host (PR #45), fallos de página y VirtualAlloc exactos por ETW; no es RAM del MCU"),
        "kernels": ("parcial", "Kernels x86-64 ejecutados identificados por muestreo (fma_mmm 16x6, 24x4, 8x8 y fma_sigmoid)"),
        "ensamblador": ("parcial", "Bucles internos AVX2/FMA desensamblados con Capstone; falta ELF Xtensa LX7"),
        "exactitud": ("bloqueado", "Sin pesos entrenados"),
        "esp32s3": ("pendiente", "Sin binario Xtensa ni medición física"),
    }


def variante(nombre):
    return {
        "archivo_fisico": ("validado", "ONNX regenerado (semilla 42); SHA-256 en el manifiesto"),
        "pesos_entrenados": ("bloqueado", "No hay pesos publicados; pesos aleatorios"),
        "arquitectura": ("validado", "PR #46: reconstrucción desde el código oficial"),
        "matematica": ("parcial", "PR #46: pico lógico; faltan ecuaciones por bloque"),
        "grafo": ("parcial", "Grafo ONNX (PR #46) y grafo optimizado de Tract volcado; falta su análisis por bloque"),
        "memoria_simulada": ("parcial", "PR #46: pico lógico de activaciones; falta la arena"),
        "validacion_rust": ("validado", "PR #46: 17 664 valores dentro de tolerancia (pesos aleatorios)"),
        "latencia": ("parcial", "Perfil sin instrumentar en host (ETW y muestreador propio, núcleo P)"),
        "memoria_real": ("parcial", "Fallos de página y VirtualAlloc exactos en host; no es RAM del MCU"),
        "kernels": ("parcial", "Kernels x86-64 ejecutados identificados por muestreo"),
        "ensamblador": ("parcial", "Bucles internos AVX2/FMA desensamblados; falta Xtensa LX7"),
        "exactitud": ("bloqueado", "Sin pesos entrenados"),
        "esp32s3": ("pendiente", ""),
    }


def reconstruccion(raiz):
    """Evidencia de results/modelos/reconstruccion-arquitecturas: resumen por modelo y cifras publicadas contrastadas."""
    base = raiz / "results/modelos/reconstruccion-arquitecturas"
    if not (base / "resumen.csv").exists():
        return {}, {}
    res = {r["modelo"]: r for r in csv.DictReader(open(base / "resumen.csv", encoding="utf-8"))}
    cifras = {}
    for r in csv.DictReader(open(base / "contraste-cifras-publicadas.csv", encoding="utf-8")):
        cifras.setdefault(r["modelo"], []).append(r)
    return res, cifras


def arquitectura_y_matematica(nombre, recon, cifras, previa_arq, previa_mat):
    """Sustituye las celdas de arquitectura y matemática cuando hay contraste con una referencia oficial."""
    r = recon.get(nombre, {})
    arq, mat = previa_arq, previa_mat
    coinc = r.get("coincidencias_config", "")
    if coinc and coinc.split("/")[0] == coinc.split("/")[1]:
        arq = ("validado", f"Secuencia de {coinc.split('/')[1]} unidades igual a la configuración JSON oficial "
                           f"{r['config_oficial']} (reconstruccion-arquitecturas)")
    elif r.get("contraste_manual_valida") == "True":
        arq = ("validado", "Secuencia de bloques contrastada a mano: " + r["contraste_manual"])
    elif r and r.get("clase", "").startswith(("directa", "familia")):
        arq = ("parcial", f"{r['bloques']} bloques, {r['residuales']} residuales, {r['bloques_se']} SE y campo receptivo "
                          "reconstruidos; " + (r.get("contraste_manual") or "sin configuración oficial con la que contrastar"))
    filas = cifras.get(nombre, [])
    metricas = {f["metrica"] for f in filas}
    usadas = [f for f in filas if f["metrica"] != "capas" and
              not (f["metrica"] == "parametros" and "parametros_pytorch_desde_json" in metricas)]
    if usadas:
        texto = "; ".join(f"{f['metrica']} {float(f['reconstruido']):.6g} frente a {float(f['publicado']):.6g}"
                          for f in usadas)
        mat = ("validado", "Coincide al redondeo publicado: " + texto) if all(f["coincide_al_redondeo"] == "True"
                                                                             for f in usadas) else               ("parcial", "No coincide al redondeo publicado: " + texto)
    return arq, mat


def tflite(fila, resumen, plan):
    te = plan.get(fila["nombre"])
    if te:
        mem = ("validado", f"Simulación = arena real de TinyEngine ({te} B)")
    else:
        mem = ("parcial", "Pico lógico y políticas simuladas; TinyEngine no admite el modelo")
    mac = ("validado", "MAC iguales a la tabla oficial de MCUNet") if fila["nombre"].startswith("mcunet-in") or \
        fila["nombre"] in ("mcunet-vww0-oficial", "mcunet-vww1-oficial", "mcunet-vww2-oficial") else \
        ("parcial", f"MAC {resumen.get('MAC_total', '?')} y parámetros sin referencia publicada contrastada")
    return {
        "archivo_fisico": ("validado", f"SHA-256 {fila['sha256'][:12]}…, adquisición reproducible"),
        "pesos_entrenados": ("validado", fila["estado_entrenamiento"]),
        "arquitectura": ("parcial", "Reconstrucción a nivel de grafo; falta contrastar con la arquitectura publicada"),
        "matematica": mac,
        "grafo": ("parcial", f"{resumen.get('operadores', '?')} operadores; plan del intérprete = flatbuffer; faltan offsets e interferencias"),
        "memoria_simulada": mem,
        "validacion_rust": (("parcial", "tract-tflite 0.23.11 ejecuta el modelo pero difiere de TFLite: redondeo de la recuantización (ver validacion-rust-tflite.md)")
                            if fila["nombre"].startswith("nanou") else
                            ("bloqueado", "Ningún motor Rust probado lo carga (MicroFlow 89ad16d; tract-tflite 0.21.20 y 0.23.11)")),
        "latencia": ("pendiente", ""), "memoria_real": ("pendiente", ""), "kernels": ("pendiente", ""),
        "ensamblador": ("pendiente", ""),
        "exactitud": ("pendiente", "Sin evaluación sobre el dataset"),
        "esp32s3": ("pendiente", ""),
    }


def bloqueada(motivo):
    return {c: ("bloqueado", motivo) for c in COLUMNAS}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raiz", help="raíz del repositorio; recalcula los estados y escribe --csv")
    ap.add_argument("--csv", help="CSV de salida (con --raiz)")
    ap.add_argument("--desde-csv", help="lee los estados de este CSV en lugar de recalcularlos")
    ap.add_argument("--md", help="opcional: página Markdown con la matriz y la evidencia por modelo")
    a = ap.parse_args()
    if a.desde_csv:
        filas = list(csv.DictReader(open(a.desde_csv, encoding="utf-8")))
        if a.md:
            escribir_md(filas, a.md, a.desde_csv)
        return
    if not (a.raiz and a.csv):
        ap.error("indica --raiz y --csv, o --desde-csv")
    raiz = pathlib.Path(a.raiz)
    recon, cifras = reconstruccion(raiz)
    man = list(csv.DictReader(open(raiz / "results/modelos/inventario-modelos/manifiesto.csv", encoding="utf-8")))
    plan = {r["modelo"]: r["arena_B"] for r in csv.DictReader(open(raiz / "results/runtime/auditoria-politicas/tinyengine-plan.csv", encoding="utf-8"))
            if r["inplace"] == "True" and not r["error"]}
    filas = []
    for f in man:
        n = f["nombre"]
        if n == "tinyissimo-v8":
            est = v8()
        elif n.startswith("tinyissimo-"):
            est = variante(n)
        elif n == "mcubench":
            est = bloqueada("Sin fuente oficial de modelos (repositorio de Deeplite eliminado)")
            est["matematica"] = ("parcial", "Solo evidencia bibliográfica (arXiv:2409.18866)")
        elif n == "styolo-stresnet":
            est = bloqueada("Licencia SLA0044, cláusula 4: solo dispositivos ST")
            est["arquitectura"] = ("pendiente", "Análisis permitido a partir del artículo (arXiv:2601.05364)")
        else:
            res = json.load(open(raiz / "results/modelos/tinyai-tflite-auditado" / n / "resumen.json", encoding="utf-8"))
            est = tflite(f, res, plan)
            est["arquitectura"], est["matematica"] = arquitectura_y_matematica(n, recon, cifras, est["arquitectura"],
                                                                                est["matematica"])
        fila = dict(modelo=n, familia=f["familia"], interfaz=f["precision_interfaz"] or "—")
        for c in COLUMNAS:
            fila[c], fila[c + "_evidencia"] = est[c]
        filas.append(fila)
    campos = ["modelo", "familia", "interfaz"] + [x for c in COLUMNAS for x in (c, c + "_evidencia")]
    with open(a.csv, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=campos)
        w.writeheader()
        w.writerows(filas)
    if a.md:
        escribir_md(filas, a.md, a.csv)


def _celda(texto):
    return (texto or "").replace("|", "\\|").replace("\n", " ")


def escribir_md(filas, ruta, origen):
    """Página Markdown: leyenda, matriz compacta por familia, recuento y evidencia de cada celda."""
    familias = sorted({f["familia"] for f in filas})
    leyenda = " · ".join(f"{v} {k}" for k, v in ICONO.items())
    origen = pathlib.PurePath(origen).as_posix()
    if "results/" in origen:
        origen = origen[origen.index("results/"):]
    out = ["# Matriz de estado por modelo", "",
           f"Generada por `scripts/vision/estado_modelos.py` a partir de `{origen}`. "
           "Corresponde al inventario de la Fase I; no recoge los resultados finales de los motores, "
           "que están en [Estado de las Fases II y III](../fase2/estado-fase2-fase3.md).", "",
           f"**Leyenda:** {leyenda}. La evidencia de cada celda está en la sección de cada familia.", "",
           "## Matriz", ""]
    cab = ["Modelo", "Familia", "Interfaz"] + TITULOS
    out += ["| " + " | ".join(cab) + " |", "|" + "---|" * len(cab)]
    for fam in familias:
        for f in (x for x in filas if x["familia"] == fam):
            out.append("| " + " | ".join([f"`{f['modelo']}`", _celda(f["familia"]), _celda(f["interfaz"])]
                                         + [ICONO[f[c]] for c in COLUMNAS]) + " |")
    out += ["", "## Recuento por dimensión", "",
            "| Dimensión | " + " | ".join(f"{v} {k}" for k, v in ICONO.items()) + " |",
            "|---|" + "---:|" * len(ICONO)]
    for c, t in zip(COLUMNAS, TITULOS):
        out.append(f"| {t} | " + " | ".join(str(sum(f[c] == e for f in filas)) for e in ICONO) + " |")
    out += ["", "## Evidencia por familia"]
    for fam in familias:
        out += ["", f"### {fam}"]
        for f in (x for x in filas if x["familia"] == fam):
            out += ["", f"#### `{f['modelo']}`", "", "| Dimensión | Estado | Evidencia |", "|---|---|---|"]
            for c, t in zip(COLUMNAS, TITULOS):
                out.append(f"| {t} | {ICONO[f[c]]} {f[c]} | {_celda(f[c + '_evidencia']) or '—'} |")
    pathlib.Path(ruta).parent.mkdir(parents=True, exist_ok=True)
    pathlib.Path(ruta).write_text("\n".join(out) + "\n", encoding="utf-8")
    print(json.dumps({c: {e: sum(f[c] == e for f in filas) for e in ICONO if any(f[c] == e for f in filas)}
                      for c in COLUMNAS}, ensure_ascii=False))

if __name__ == "__main__":
    main()
