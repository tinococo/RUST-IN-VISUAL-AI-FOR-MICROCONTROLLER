"""Resume los registros NY,1 de F1 y F2 (protocolo del PR #71) en CSV.

Uso:
    python scripts/vision/resumir_f1_f2.py

Lee results/runtime/mcu-arena-tflm-esp32s3/f1/registros/<config>__arranque<k>.txt y
f2/registros/<orden>-<config>__arranque<k>.txt. Cada archivo es la captura
íntegra de un arranque (espflash monitor reinicia el chip al abrir el puerto).
Escribe:
- f1/casos.csv: por modelo, caso y arena, las salidas idénticas sobre el total.
- f1/resumen.csv: por archivo, modelo y arena, la línea LOTE.
- f2/tiempos.csv: una fila por TIEMPO (configuración, arranque, ciclo, modelo).
- f2/operadores.csv: por configuración, modelo y operador, la mediana de las
  medianas en caliente de todos los ciclos, su rango y la invocación en frío.
- f2/resumen.csv: por configuración y modelo, la mediana de ciclos en caliente,
  el cociente frente a la base inicial, cuántos ciclos tienen la invocación 0
  como la más lenta, la arena y el resultado de F1.
- f2/ratio-por-operador.csv: cociente por operador de cada configuración frente
  a la base inicial, y la dispersión de la base entre ciclos (H2a).
Los ciclos incompletos (sin FIN) se descartan.
"""
import csv
import re
import statistics as st
from collections import defaultdict
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
RES = RAIZ / "results/runtime/mcu-arena-tflm-esp32s3"
LINEA = re.compile(r"^NY,1,([A-Z_]+),(.*)$")


def campos(resto):
    d = {}
    for par in resto.split(","):
        if "=" in par:
            k, v = par.split("=", 1)
            d[k] = v
    return d


def leer(ruta):
    """Eventos por ciclo completo (con FIN) de un archivo de un arranque."""
    ciclos = defaultdict(list)
    completos = set()
    for linea in ruta.read_text(encoding="utf-8", errors="replace").splitlines():
        m = LINEA.match(linea.strip())
        if not m:
            continue
        tipo, d = m.group(1), campos(m.group(2))
        if "ciclo" not in d:
            continue
        ciclos[d["ciclo"]].append((tipo, d))
        if tipo == "FIN":
            completos.add(d["ciclo"])
    return {c: ev for c, ev in ciclos.items() if c in completos}


def escribir(ruta, filas):
    if not filas:
        return
    cab = []
    for f in filas:
        for k in f:
            if k not in cab:
                cab.append(k)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with open(ruta, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cab, lineterminator="\n")
        w.writeheader()
        w.writerows(filas)
    print(f"{ruta.relative_to(RAIZ)}: {len(filas)} filas")


def f1(directorio, destino):
    casos = defaultdict(lambda: dict(total=0, identicas=0, entrada_ok=0, max_dif=0, arranques=set()))
    lotes = []
    for ruta in sorted(directorio.glob("*__arranque*.txt")):
        config, arranque = ruta.stem.split("__")
        for ciclo, ev in leer(ruta).items():
            for tipo, d in ev:
                if tipo == "CASO":
                    c = casos[(config, d["modelo"], d["orden"], d["caso"], d["arena"])]
                    c["total"] += 1
                    c["identicas"] += int(d["identica"])
                    c["entrada_ok"] += int(d["entrada_ok"])
                    c["max_dif"] = max(c["max_dif"], int(d["max_abs_dif"]))
                    c["arranques"].add(arranque)
                elif tipo == "LOTE":
                    lotes.append(dict(config=config, arranque=arranque, ciclo=ciclo, **{
                        k: v for k, v in d.items() if k != "ciclo"}))
    filas = [dict(config=k[0], modelo=k[1], orden=int(k[2]), caso=k[3], arena=k[4],
                  arranques=len(v["arranques"]), salidas=v["total"], identicas=v["identicas"],
                  entrada_ok=v["entrada_ok"], max_abs_dif_max=v["max_dif"])
             for k, v in casos.items()]
    filas.sort(key=lambda f: (f["config"], f["modelo"], f["arena"], f["orden"]))
    escribir(destino / "casos.csv", filas)
    escribir(destino / "resumen.csv", lotes)
    return filas, lotes


def f2():
    d2 = RES / "f2"
    tiempos, ops, arenas = [], defaultdict(list), defaultdict(set)
    fria = defaultdict(list)
    for ruta in sorted((d2 / "registros").glob("*__arranque*.txt")):
        config, arranque = ruta.stem.split("__")
        for ciclo, ev in leer(ruta).items():
            temp = {}
            for tipo, d in ev:
                if tipo == "CABECERA" and d.get("seccion") == "condiciones":
                    temp["temp_c_inicio"] = d.get("temp_c_inicio")
                    temp["cpu_variante"] = d.get("variante")
                if tipo == "FIN":
                    temp["temp_c_fin"] = d.get("temp_c_fin")
            for tipo, d in ev:
                if tipo == "TIEMPO":
                    tiempos.append(dict(config=config, arranque=arranque, ciclo=int(ciclo), modelo=d["modelo"],
                                        invocaciones=d["invocaciones"], us_mediana=d["us_mediana"],
                                        ciclos_min=d["ciclos_min"], ciclos_mediana=d["ciclos_mediana"],
                                        ciclos_max=d["ciclos_max"],
                                        invocacion_fria_ciclos=d.get("invocacion_fria_ciclos"),
                                        invocacion_mas_lenta=d.get("invocacion_mas_lenta"),
                                        ciclos_por_invocacion=d.get("ciclos_por_invocacion"), **temp))
                elif tipo == "OP":
                    ops[(config, d["modelo"], int(d["indice"]), d["op"])].append(int(d["ciclos"]))
                    fria[(config, d["modelo"], int(d["indice"]), d["op"])].append(int(d["ciclos_fria"]))
                elif tipo == "ARENA" and d.get("interprete") == "MicroInterpreter":
                    arenas[(config, d["modelo"], "arena_used_bytes")].add(d["arena_used_bytes"])
                elif tipo == "ARENA" and d.get("interprete") == "RecordingMicroInterpreter":
                    arenas[(config, d["modelo"], "head_B")].add(d["head_B"])
                elif tipo == "MINIMA":
                    arenas[(config, d["modelo"], "arena_minima_B")].add(d["arena_minima_B"])
    escribir(d2 / "tiempos.csv", tiempos)
    filas_op = []
    for k, v in ops.items():
        med = st.median(v)
        filas_op.append(dict(config=k[0], modelo=k[1], indice=k[2], op=k[3], ciclos_observados=len(v),
                             mediana_de_medianas=med, min_mediana=min(v), max_mediana=max(v),
                             cv_entre_ciclos=round(st.pstdev(v) / med, 5) if med else "",
                             fria_mediana=st.median(fria[k])))
    filas_op.sort(key=lambda f: (f["config"], f["modelo"], f["indice"]))
    escribir(d2 / "operadores.csv", filas_op)

    configs = sorted({t["config"] for t in tiempos})
    base = next((c for c in configs if c.endswith("base-inicio")), None)
    modelos = sorted({t["modelo"] for t in tiempos})
    f1_res = {}
    for ruta in sorted((d2 / "registros").glob("*__arranque*.txt")):
        config = ruta.stem.split("__")[0]
        for ciclo, ev in leer(ruta).items():
            for tipo, d in ev:
                if tipo == "LOTE":
                    r = f1_res.setdefault((config, d["modelo"]), [0, 0])
                    r[0] += int(d["identicos"])
                    r[1] += int(d["casos"])
    resumen = []
    med_base = {}
    for c in configs:
        for m in modelos:
            ts = [t for t in tiempos if t["config"] == c and t["modelo"] == m]
            if not ts:
                continue
            med = st.median(int(t["ciclos_mediana"]) for t in ts)
            if c == base:
                med_base[m] = med
            lenta0 = sum(1 for t in ts if t["invocacion_mas_lenta"] == "0")
            r = f1_res.get((c, m), [0, 0])
            resumen.append(dict(
                config=c, modelo=m, ciclos=len(ts), ciclos_mediana=med,
                us_mediana=st.median(int(t["us_mediana"]) for t in ts),
                fria_mediana=st.median(int(t["invocacion_fria_ciclos"]) for t in ts),
                ciclos_con_inv0_mas_lenta=f"{lenta0}/{len(ts)}",
                arena_used_bytes=";".join(sorted(arenas.get((c, m, "arena_used_bytes"), []))),
                head_B=";".join(sorted(arenas.get((c, m, "head_B"), []))),
                arena_minima_B=";".join(sorted(arenas.get((c, m, "arena_minima_B"), []))),
                f1_identicos=f"{r[0]}/{r[1]}" if r[1] else ""))
    for f in resumen:
        b = med_base.get(f["modelo"])
        f["cociente_vs_base_inicio"] = round(f["ciclos_mediana"] / b, 4) if b else ""
    escribir(d2 / "resumen.csv", resumen)

    if base:
        bop = {(f["modelo"], f["indice"]): f for f in filas_op if f["config"] == base}
        ratios = []
        for f in filas_op:
            if f["config"] == base:
                continue
            b = bop.get((f["modelo"], f["indice"]))
            if not b or not b["mediana_de_medianas"]:
                continue
            ratios.append(dict(config=f["config"], modelo=f["modelo"], indice=f["indice"], op=f["op"],
                               ciclos_base=b["mediana_de_medianas"], ciclos_config=f["mediana_de_medianas"],
                               cociente_config_sobre_base=round(f["mediana_de_medianas"] / b["mediana_de_medianas"], 4),
                               cv_base_entre_ciclos=b["cv_entre_ciclos"]))
        escribir(d2 / "ratio-por-operador.csv", ratios)


def main():
    f1(RES / "f1" / "registros", RES / "f1")
    if (RES / "f2" / "registros").exists():
        f1(RES / "f2" / "registros", RES / "f2" / "f1")
        f2()


if __name__ == "__main__":
    main()
