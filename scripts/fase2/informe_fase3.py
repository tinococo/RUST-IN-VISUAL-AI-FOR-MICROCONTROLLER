"""Informe de la Fase III (PT4): lee uno o varios `results/fases/fase3/<fecha>/` y genera `informe.md` y SVG.

Uso:
    python scripts/fase2/informe_fase3.py results/fases/fase3/2026-12-10 [otro_dir ...]
        [--salida <dir>] [--tamanos tamanos.csv] [--prediccion results/fases/fase2/prediccion-fase3.json]

Separa lo medido en placa de lo simulado: cada tabla de un origen `simulador` lleva la marca
SIMULADO, y los ciclos del simulador son sintéticos (no son mediciones de hardware).

Formatos opcionales:
  - `--tamanos`: CSV con columnas `variante,text_rodata_bytes,data_bss_bytes` (B0..B3, §7.7).
    Los deltas B1-B0, B2-B1 y B3-B2 se atribuyen a tflm-esp-nn, rust-equivalente y
    rust-optimizado. Son globales (los tres modelos van en el mismo binario).
  - `--prediccion`: JSON de PT3.0, `{"predicciones": [{"modelo", "motor", "metrica", "min",
    "max", "central"}]}` con `metrica` = `ciclos_motor` o `arena_mas_scratch`. Si el archivo
    tiene otra forma, el informe lo dice y no contrasta nada.

matplotlib es opcional: sin él se genera `informe.md` y se omiten los SVG (queda anotado).
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MOTORES = ("tflm-esp-nn", "rust-equivalente", "rust-optimizado")
ARCHIVOS = ("medidas", "equivalencia", "resumen", "memoria", "por_paso")
DELTAS = (("tflm-esp-nn", "B1", "B0"), ("rust-equivalente", "B2", "B1"), ("rust-optimizado", "B3", "B2"))


def _num(v):
    if v in (None, ""):
        return None
    if v in ("True", "False"):
        return v == "True"
    try:
        f = float(v)
        return int(f) if f.is_integer() and "." not in v and "e" not in v.lower() else f
    except ValueError:
        return v


def leer_dir(d: Path) -> dict:
    datos = {}
    for n in ARCHIVOS:
        ruta = d / f"{n}.csv"
        datos[n] = []
        if ruta.is_file():
            with open(ruta, newline="", encoding="utf-8") as fh:
                datos[n] = [{k: _num(v) for k, v in f.items()} for f in csv.DictReader(fh)]
    p = d / "procedencia.json"
    datos["procedencia"] = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}
    datos["dir"] = d
    return datos


def grupo_de(origen) -> str:
    return "SIMULADO" if origen == "simulador" else "PLACA"


def _f(v, d=0, sufijo=""):
    if v is None or v == "":
        return "—"
    if isinstance(v, bool):
        return "sí" if v else "no"
    if isinstance(v, (int, float)):
        return f"{v:,.{d}f}".replace(",", " ") + sufijo
    return str(v)


def _pct(v, d=2):
    return "—" if v is None else f"{100 * v:.{d}f} %"


def tabla(cab: list[str], filas: list[list]) -> str:
    if not filas:
        return "_Sin datos._\n"
    out = ["| " + " | ".join(cab) + " |", "|" + "|".join("---" for _ in cab) + "|"]
    out += ["| " + " | ".join(str(x) for x in f) + " |" for f in filas]
    return "\n".join(out) + "\n"


def reunir(dirs: list[Path]) -> dict:
    """Junta las filas de todos los directorios y las clasifica por grupo (PLACA o SIMULADO)."""
    todo = {n: [] for n in ARCHIVOS}
    procs = []
    for d in dirs:
        x = leer_dir(d)
        procs.append({"dir": d, **x["procedencia"]})
        origen_dir = x["procedencia"].get("origen")
        for n in ARCHIVOS:
            for f in x[n]:
                f["_dir"] = d.name
                f.setdefault("origen", origen_dir)
                if not f.get("origen"):
                    f["origen"] = origen_dir
                f["grupo"] = grupo_de(f["origen"])
                todo[n].append(f)
    todo["procedencia"] = procs
    return todo


def _mediana_arranques(filas, clave):
    v = [f[clave] for f in filas if f.get(clave) is not None]
    return statistics.median(v) if v else None


def _cociente(res_grupo, modelo, motor, arranque):
    """Mediana del motor / mediana de TFLM, en el mismo arranque."""
    def mediana(m):
        return next((f["ciclos_mediana"] for f in res_grupo if f["modelo"] == modelo and f["motor"] == m
                     and f["arranque"] == arranque and f.get("ciclos_mediana") is not None), None)
    a, b = mediana(motor), mediana("tflm-esp-nn")
    return a / b if a is not None and b else None


def seccion_flash(ruta: Path | None) -> str:
    if ruta is None:
        return ("_No se entregó `--tamanos`: la comparación de flash (§7.7, builds B0–B3) queda "
                "pendiente. No se estima._\n")
    with open(ruta, newline="", encoding="utf-8") as fh:
        t = {f["variante"]: {k: _num(v) for k, v in f.items()} for f in csv.DictReader(fh)}
    filas = []
    for motor, b, a in DELTAS:
        if b in t and a in t:
            tr = t[b]["text_rodata_bytes"] - t[a]["text_rodata_bytes"]
            db = t[b]["data_bss_bytes"] - t[a]["data_bss_bytes"]
            filas.append([motor, f"{b} − {a}", _f(tr), _f(db)])
        else:
            filas.append([motor, f"{b} − {a}", "no disponible", "no disponible"])
    return ("Fuente: " + f"`{ruta.name}`" + ". Los tres modelos comparten el binario: el delta es "
            "del motor con sus modelos y pesos, no por modelo.\n\n"
            + tabla(["motor", "delta", ".text + .rodata (flash, B)", ".data + .bss (DRAM, B)"], filas))


def seccion_prediccion(ruta: Path | None, res, mem) -> str:
    if ruta is None or not ruta.is_file():
        return ("_No existe `results/fases/fase2/prediccion-fase3.json` (PT3.0): no hay contraste con "
                "predicción._\n")
    try:
        preds = json.loads(ruta.read_text(encoding="utf-8"))["predicciones"]
    except (KeyError, ValueError, TypeError):
        return f"_`{ruta.name}` no tiene la forma esperada (`predicciones`): no se contrasta._\n"
    filas = []
    for p in preds:
        grupo = [f for f in (res if p.get("metrica") == "ciclos_motor" else mem)
                 if f["modelo"] == p.get("modelo") and f["motor"] == p.get("motor")]
        clave = "ciclos_mediana" if p.get("metrica") == "ciclos_motor" else "arena_mas_scratch"
        m = _mediana_arranques(grupo, clave)
        dentro = None if m is None or p.get("min") is None or p.get("max") is None \
            else p["min"] <= m <= p["max"]
        grupos = sorted({f["grupo"] for f in grupo}) or ["—"]
        filas.append([p.get("modelo"), p.get("motor"), p.get("metrica"), _f(p.get("central")),
                      f"{_f(p.get('min'))} – {_f(p.get('max'))}", _f(m), _f(dentro), "/".join(grupos)])
    return tabla(["modelo", "motor", "métrica", "central", "intervalo predicho", "medido",
                  "dentro", "origen"], filas)


def construir_md(datos: dict, tamanos, prediccion, svgs: dict, nota_svg: str | None) -> str:
    md = ["# Informe de la Fase III: tres motores sobre tres modelos de Wake Vision\n"]
    md.append("Fuente: arnés `scripts/fase2/arnes_fase3.py`. Ciclos = `ciclos_motor` (Invoke() medido "
              "por el dispositivo). **Lo medido en placa y lo simulado se separan**; el simulador "
              "usa un coste sintético y no mide hardware.\n")
    md.append("## Procedencia\n")
    md.append(tabla(["directorio", "origen", "arranque(s)", "inicio UTC", "commit del repositorio",
                     "commit del firmware", "árbol sucio"],
                    [[p["dir"].name, p.get("origen", "—"),
                      ",".join(sorted({str(f["arranque"]) for f in datos["resumen"]
                                       if f["_dir"] == p["dir"].name})) or "—",
                      p.get("inicio_utc", "—"), (p.get("commit_repositorio") or "—")[:12],
                      p.get("commit_firmware") or "—", _f(p.get("arbol_sucio"))]
                     for p in datos["procedencia"]]))
    for grupo in ("PLACA", "SIMULADO"):
        res = [f for f in datos["resumen"] if f["grupo"] == grupo]
        if not res:
            continue
        eq = [f for f in datos["equivalencia"] if f["grupo"] == grupo]
        mem = [f for f in datos["memoria"] if f["grupo"] == grupo]
        etq = "SIMULADO" if grupo == "SIMULADO" else "medido en placa"
        md.append(f"\n# Resultados ({etq})\n")
        if grupo == "SIMULADO":
            md.append("> **SIMULADO**: ninguna cifra de esta sección es una medición de hardware ni "
                      "puede extrapolarse al ESP32-S3.\n")
        modelos = sorted({f["modelo"] for f in res})
        for modelo in modelos:
            rm = [f for f in res if f["modelo"] == modelo]
            md.append(f"\n## {modelo} ({etq})\n")
            md.append(f"### Disponibilidad ({etq})\n")
            md.append(tabla(["motor", "arranque", "estado", "motivo"],
                            [[f["motor"], f["arranque"], f["estado"], f.get("motivo") or ""]
                             for f in sorted(rm, key=lambda f: (f["motor"], f["arranque"]))]))
            md.append(f"### Equivalencia byte a byte frente a BUILTIN_REF ({etq})\n")
            md.append(tabla(["motor", "arranque", "fuente", "n", "idénticas", "bytes distintos",
                             "idénticas entre motores"],
                            [[f["motor"], f["arranque"], f["fuente"], f["n"], f["identicas"],
                              f["bytes_distintos_total"],
                              "—" if f.get("entre_motores_identicas") is None
                              else f"{f['entre_motores_identicas']}/{f['n']}"]
                             for f in eq if f["modelo"] == modelo]))
            md.append(f"### Exactitud top-1 en Wake Vision, IC de Wilson al 95 % ({etq})\n")
            md.append(tabla(["motor", "arranque", "aciertos", "n", "top-1", "IC 95 %",
                             "aciertos de BUILTIN_REF"],
                            [[f["motor"], f["arranque"], _f(f.get("top1_k")), _f(f.get("top1_n")),
                              _pct(f.get("top1")), f"{_pct(f.get('top1_ic_inf'))} – "
                              f"{_pct(f.get('top1_ic_sup'))}" if f.get("top1") is not None else "—",
                              _f(f.get("top1_k_referencia"))]
                             for f in rm if f["estado"] == "medido"]))
            md.append(f"### Latencia, ciclos del motor ({etq})\n")
            filas = []
            for f in sorted(rm, key=lambda f: (f["motor"], f["arranque"])):
                if f["estado"] != "medido":
                    continue
                q = _cociente(res, modelo, f["motor"], f["arranque"])
                marca = " **MARCADA (> 2 %)**" if f.get("dispersion_marcada") else ""
                filas.append([f["motor"], f["arranque"], _f(f.get("ciclos_mediana")),
                              _f(f.get("ciclos_fria_mediana")), _pct(f.get("dispersion")) + marca,
                              f"{_f(f.get('ciclos_min'))} – {_f(f.get('ciclos_max'))}",
                              "—" if q is None else f"{q:.3f}"])
            md.append(tabla(["motor", "arranque", "mediana", "fría (mediana)", "dispersión",
                             "mín – máx", "cociente frente a TFLM"], filas))
            md.append("Mediana y dispersión sobre las repeticiones no frías; el cociente se calcula "
                      "en el mismo arranque, sin umbral de superioridad.\n")
            md.append(f"### Atribución por paso ({etq})\n")
            md.append(tabla(["motor", "arranque", "ciclos en inspección", "suma de los pasos",
                             "suma / total", "sobrecarga del perfilador"],
                            [[f["motor"], f["arranque"], _f(f.get("ciclos_inspeccion")),
                              _f(f.get("suma_pasos")), _pct(f.get("suma_pasos_sobre_inspeccion"), 1),
                              _pct(f.get("sobrecarga_perfilador"), 1)]
                             for f in rm if f["estado"] == "medido"]))
            md.append(f"### Memoria ({etq})\n")
            md.append(tabla(["motor", "arranque", "arena (B)", "scratch (B)", "arena + scratch (B)",
                             "pila (B)", "arena total (B)", "arena cabe", "pila cabe"],
                            [[f["motor"], f["arranque"], _f(f.get("arena_bytes")), _f(f.get("scratch_bytes")),
                              _f(f.get("arena_mas_scratch")), _f(f.get("pila_bytes")), _f(f.get("arena_total")),
                              _f(f.get("arena_cabe")), _f(f.get("pila_cabe"))]
                             for f in mem if f["modelo"] == modelo]))
        md.append(f"\n## Contraste con la predicción de PT3.0 ({etq})\n")
        md.append(seccion_prediccion(prediccion, res, mem))
        for nombre, ruta in svgs.get(grupo, {}).items():
            md.append(f"\n![{nombre} ({etq})]({ruta})\n")
    md.append("\n## Flash\n")
    md.append(seccion_flash(tamanos))
    if nota_svg:
        md.append(f"\n_{nota_svg}_\n")
    md.append("\n## Limitaciones\n")
    md.append("- La «fría» es la primera invocación de cada lote de k, no la primera tras el arranque.\n"
              "- Los criterios piden 2 arranques: solo se informan los directorios entregados.\n"
              "- Nada de lo marcado SIMULADO es medición de hardware.\n")
    return "\n".join(md)


# ---------------------------------------------------------------- gráficos

COLORES = {"tflm-esp-nn": "#4c78a8", "rust-equivalente": "#f58518", "rust-optimizado": "#54a24b"}


def graficos(datos: dict, salida: Path) -> tuple[dict, str | None]:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return {}, "matplotlib no está instalado: se omiten los SVG."
    svgs: dict[str, dict] = {}
    for grupo in ("PLACA", "SIMULADO"):
        res = [f for f in datos["resumen"] if f["grupo"] == grupo and f["estado"] == "medido"]
        mem = [f for f in datos["memoria"] if f["grupo"] == grupo]
        etq = "SIMULADO" if grupo == "SIMULADO" else "placa"
        modelos = sorted({f["modelo"] for f in res})
        if not modelos:
            continue
        sufijo = grupo.lower()

        def barras(valor, titulo, ylab, nombre, rango=None):
            fig, ax = plt.subplots(figsize=(8, 4.2))
            w = 0.26
            hay = False
            for j, motor in enumerate(MOTORES):
                xs, ys, lo, hi = [], [], [], []
                for i, m in enumerate(modelos):
                    filas = [f for f in valor if f["modelo"] == m and f["motor"] == motor]
                    v = _mediana_arranques(filas, valor_clave[nombre])
                    if v is None:
                        continue
                    xs.append(i + (j - 1) * w)
                    ys.append(v)
                    if rango:
                        mn = min(f[rango[0]] for f in filas if f.get(rango[0]) is not None)
                        mx = max(f[rango[1]] for f in filas if f.get(rango[1]) is not None)
                        lo.append(max(v - mn, 0))
                        hi.append(max(mx - v, 0))
                if xs:
                    hay = True
                    ax.bar(xs, ys, w, label=motor, color=COLORES[motor],
                           yerr=[lo, hi] if rango else None, capsize=3, ecolor="#333333")
            if not hay:
                plt.close(fig)
                return None
            ax.set_xticks(range(len(modelos)), modelos)
            ax.set_ylabel(ylab)
            ax.set_title(f"{titulo} ({etq.upper() if grupo == 'SIMULADO' else etq})")
            ax.spines[["top", "right"]].set_visible(False)
            ax.grid(axis="y", alpha=0.3)
            ax.legend(frameon=False)
            ruta = salida / f"{nombre}-{sufijo}.svg"
            fig.tight_layout()
            fig.savefig(ruta, format="svg")
            plt.close(fig)
            return ruta.name

        valor_clave = {"latencia": "ciclos_mediana", "memoria": "arena_mas_scratch"}
        svgs[grupo] = {}
        r = barras(res, "Latencia (ciclos del motor): mediana y rango mín–máx",
                   "ciclos del motor", "latencia", ("ciclos_min", "ciclos_max"))
        if r:
            svgs[grupo]["Latencia por modelo y motor"] = r
        r = barras(mem, "Memoria: arena + scratch", "bytes", "memoria")
        if r:
            svgs[grupo]["Memoria por modelo y motor"] = r
    return svgs, None


def principal(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("directorios", nargs="+", type=Path)
    ap.add_argument("--salida", type=Path, help="por defecto, el primer directorio")
    ap.add_argument("--tamanos", type=Path)
    ap.add_argument("--prediccion", type=Path, default=REPO / "results/fases/fase2/prediccion-fase3.json")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    salida = a.salida or a.directorios[0]
    salida.mkdir(parents=True, exist_ok=True)
    datos = reunir(a.directorios)
    if not datos["resumen"]:
        print("No hay resumen.csv en los directorios indicados.")
        return 1
    svgs, nota = graficos(datos, salida)
    (salida / "informe.md").write_text(construir_md(datos, a.tamanos, a.prediccion, svgs, nota),
                                       encoding="utf-8")
    print(f"informe: {salida / 'informe.md'} · SVG: {sum(len(v) for v in svgs.values())}")
    return 0


if __name__ == "__main__":
    raise SystemExit(principal())
