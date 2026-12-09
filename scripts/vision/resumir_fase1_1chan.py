"""Resume los registros NY,1 de la Fase I de 1chan (Issue #18) en CSV.

Uso:
    python scripts/vision/resumir_fase1_1chan.py [--resultados results/fases/fase1/fase1-3chan-placa]

--resultados elige la carpeta (por defecto results/fases/fase1/mcu-fase1-1chan). 3chan lo
usa con results/fases/fase1/fase1-3chan-placa, que tiene la misma estructura.
    python scripts/vision/resumir_fase1_1chan.py

Lee results/fases/fase1/mcu-fase1-1chan/registros/<configuracion>__arranque<k>.txt (captura
íntegra de un arranque con herramientas/capturar_arranque.py) y
results/fases/fase1/mcu-fase1-1chan/predicciones.csv (fijado antes de medir). Escribe en
results/fases/fase1/mcu-fase1-1chan/:
- arena-contraste.csv: por configuración y modelo, la arena medida (valores
  únicos en todos los ciclos completos) frente a los PR #59 y #64, con las
  diferencias en B (medido − predicho).
- equivalencia.csv: por configuración, arranque, ciclo y modelo, la salida de la
  fixture (MicroInterpreter, RecordingMicroInterpreter y arena mínima) y las
  líneas LOTE de F1 (arena normal y mínima).
- tiempos.csv: una fila por línea TIEMPO.
- operadores.csv: por configuración, modelo y operador, la mediana entre ciclos
  de la mediana en caliente, su rango y la invocación en frío.
- resumen.csv: por modelo, la arena, F1 acumulado y el Invoke mediano.
Los ciclos incompletos (sin FIN) se descartan.
"""
import argparse
import csv
import re
import statistics as st
from collections import defaultdict
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
RES = RAIZ / "results/fases/fase1/mcu-fase1-1chan"
LINEA = re.compile(r"NY,1,([A-Z_]+),(.*)$")
NOMBRE = re.compile(r"^(?P<config>.+)__arranque(?P<k>\d+)")


def campos(resto):
    d = {}
    for par in resto.strip().split(","):
        if "=" in par:
            k, v = par.split("=", 1)
            d[k] = v
    return d


def leer(ruta):
    """Eventos por ciclo completo (con FIN) de un arranque."""
    ciclos = defaultdict(list)
    completos = set()
    for linea in ruta.read_text(encoding="utf-8", errors="replace").splitlines():
        m = LINEA.search(linea.strip())
        if not m:
            continue
        tipo, d = m.group(1), campos(m.group(2))
        if "ciclo" not in d:
            continue
        ciclos[d["ciclo"]].append((tipo, d))
        if tipo == "FIN":
            completos.add(d["ciclo"])
    return {c: ev for c, ev in ciclos.items() if c in completos}


def escribir(nombre, filas):
    if not filas:
        return
    with open(RES / nombre, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)


def unico(valores):
    v = sorted(set(valores))
    return v[0] if len(v) == 1 else "/".join(v) if v else ""


def main():
    pred = {r["modelo"]: r for r in csv.DictReader(open(RES / "predicciones.csv", encoding="utf-8"))}
    arena = defaultdict(lambda: defaultdict(list))
    equiv, tiempos, ops = [], [], defaultdict(list)
    f1 = defaultdict(lambda: [0, 0, 0])            # (config, modelo) -> casos, validos, identicos
    fixture = defaultdict(lambda: [0, 0])           # (config, modelo) -> idénticas, total
    arranques = defaultdict(set)
    for ruta in sorted((RES / "registros").glob("*__arranque*.txt")):
        m = NOMBRE.match(ruta.stem)
        config, k = m.group("config"), int(m.group("k"))
        for ciclo, ev in sorted(leer(ruta).items(), key=lambda x: int(x[0])):
            uptime = next((d.get("uptime_us") for t, d in ev if t == "CABECERA" and "uptime_us" in d), "")
            ubic = next((d.get("arena_ubicacion") for t, d in ev if t == "CABECERA" and "arena_ubicacion" in d), "")
            por_modelo = defaultdict(dict)
            for t, d in ev:
                mod = d.get("modelo")
                if t == "ARENA":
                    a = arena[(config, mod)]
                    a["ubicacion"].append(ubic)
                    if d["interprete"] == "MicroInterpreter":
                        a["used_mi"].append(d["arena_used_bytes"])
                    else:
                        a["used_rec"].append(d["arena_used_bytes"])
                        a["head"].append(d["head_B"])
                        a["cola_rec"].append(d["cola_B"])
                elif t == "MINIMA":
                    a = arena[(config, mod)]
                    a["minima"].append(d["arena_minima_B"])
                    a["falla16"].append(d["falla_con_16_B_menos"])
                elif t == "SALIDA":
                    por_modelo[mod][d["interprete"]] = d["identica"]
                    fixture[(config, mod)][0] += int(d["identica"])
                    fixture[(config, mod)][1] += 1
                elif t == "MINIMA_INVOKE":
                    por_modelo[mod]["minima"] = d["identica"]
                    fixture[(config, mod)][0] += int(d["identica"])
                    fixture[(config, mod)][1] += 1
                elif t == "LOTE":
                    por_modelo[mod][f"lote_{d['arena']}"] = f"{d['identicos']}/{d['casos']}"
                    por_modelo[mod][f"lote_{d['arena']}_validos"] = d["validos"]
                    por_modelo[mod][f"lote_{d['arena']}_max_abs_dif"] = d["max_abs_dif_max"]
                    acc = f1[(config, mod)]
                    acc[0] += int(d["casos"])
                    acc[1] += int(d["validos"])
                    acc[2] += int(d["identicos"])
                elif t == "TIEMPO":
                    arranques[(config, mod)].add(k)
                    tiempos.append(dict(configuracion=config, arranque=k, ciclo=ciclo, uptime_us_cabecera=uptime,
                                        modelo=mod, arena_ubicacion=ubic, invocaciones=d["invocaciones"],
                                        us_min=d["us_min"], us_mediana=d["us_mediana"], us_max=d["us_max"],
                                        ciclos_mediana=d["ciclos_mediana"],
                                        invocacion_fria_ciclos=d["invocacion_fria_ciclos"],
                                        invocacion_mas_lenta=d["invocacion_mas_lenta"],
                                        salidas_identicas_entre_invocaciones=d["salidas_identicas_entre_invocaciones"]))
                elif t == "OP":
                    ops[(config, mod, int(d["indice"]), d["op"])].append(
                        (int(d["ciclos"]), int(d["ciclos_min"]), int(d["ciclos_max"]), int(d["ciclos_fria"])))
            for mod, v in por_modelo.items():
                equiv.append(dict(configuracion=config, arranque=k, ciclo=ciclo, modelo=mod,
                                  fixture_MicroInterpreter=v.get("MicroInterpreter", ""),
                                  fixture_Recording=v.get("RecordingMicroInterpreter", ""),
                                  fixture_arena_minima=v.get("minima", ""),
                                  f1_normal_identicos=v.get("lote_normal", ""),
                                  f1_normal_validos=v.get("lote_normal_validos", ""),
                                  f1_minima_identicos=v.get("lote_minima", ""),
                                  f1_minima_validos=v.get("lote_minima_validos", ""),
                                  f1_max_abs_dif=max([v.get("lote_normal_max_abs_dif", ""),
                                                      v.get("lote_minima_max_abs_dif", "")])))
    filas_arena, resumen = [], []
    for (config, mod), a in sorted(arena.items()):
        p = pred[mod]
        mi, head, mn = unico(a["used_mi"]), unico(a["head"]), unico(a["minima"])
        dif = lambda med, pr: int(med) - int(pr) if med.isdigit() else ""
        cola_mi = int(mi) - int(head) if mi.isdigit() and head.isdigit() else ""
        filas_arena.append(dict(
            configuracion=config, modelo=mod, arena_ubicacion=unico(a["ubicacion"]), ciclos=len(a["used_mi"]),
            arena_used_bytes_MicroInterpreter=mi, arena_used_bytes_Recording=unico(a["used_rec"]),
            head_B=head, cola_Recording_B=unico(a["cola_rec"]), cola_MicroInterpreter_B=cola_mi,
            arena_minima_medida_B=mn, falla_con_16_B_menos=unico(a["falla16"]),
            pred59_head_64K_B=p["pred59_head_64K_B"], pred64_requisito_final_B=p["pred64_requisito_final_B"],
            pred64_cola_persistente_final_B=p["pred64_cola_persistente_final_B"],
            pred64_arena_minima_estimada_B=p["pred64_arena_minima_estimada_B"],
            dif_head_B=dif(head, p["pred59_head_64K_B"]), dif_total_B=dif(mi, p["pred64_requisito_final_B"]),
            dif_cola_B=(cola_mi - int(p["pred64_cola_persistente_final_B"])) if cola_mi != "" else "",
            dif_minima_B=dif(mn, p["pred64_arena_minima_estimada_B"])))
        fa = filas_arena[-1]
        tm = [t for t in tiempos if t["configuracion"] == config and t["modelo"] == mod]
        med_us = st.median(int(t["us_mediana"]) for t in tm) if tm else ""
        med_c = st.median(int(t["ciclos_mediana"]) for t in tm) if tm else ""
        c, v, i = f1[(config, mod)]
        resumen.append(dict(
            modelo=mod, configuracion=config, arena_ubicacion=fa["arena_ubicacion"],
            arranques=len(arranques[(config, mod)]), ciclos=len(tm),
            dif_total_B=fa["dif_total_B"], dif_head_B=fa["dif_head_B"], dif_cola_B=fa["dif_cola_B"],
            dif_minima_B=fa["dif_minima_B"],
            f1_casos_x_arena_x_arranque=c, f1_validos=v, f1_identicos=i,
            fixture_identicas=f"{fixture[(config, mod)][0]}/{fixture[(config, mod)][1]}",
            invoke_us_mediana=med_us, invoke_ms_mediana=round(med_us / 1000, 2) if med_us != "" else "",
            invoke_ciclos_mediana=med_c,
            invoke_us_mediana_min_ciclos=min(int(t["us_mediana"]) for t in tm) if tm else "",
            invoke_us_mediana_max_ciclos=max(int(t["us_mediana"]) for t in tm) if tm else ""))
    filas_ops = []
    for (config, mod, idx, op), v in sorted(ops.items()):
        meds = [x[0] for x in v]
        filas_ops.append(dict(configuracion=config, modelo=mod, indice=idx, op=op, ciclos=len(v),
                              ciclos_mediana=st.median(meds), ciclos_min=min(x[1] for x in v),
                              ciclos_max=max(x[2] for x in v), ciclos_fria_mediana=st.median(x[3] for x in v)))
    escribir("arena-contraste.csv", filas_arena)
    escribir("equivalencia.csv", equiv)
    escribir("tiempos.csv", tiempos)
    escribir("operadores.csv", filas_ops)
    escribir("resumen.csv", resumen)
    for r in resumen:
        print(r)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--resultados", default="results/fases/fase1/mcu-fase1-1chan",
                    help="carpeta con predicciones.csv y registros/, relativa a la raíz del repositorio")
    RES = RAIZ / ap.parse_args().resultados
    main()
