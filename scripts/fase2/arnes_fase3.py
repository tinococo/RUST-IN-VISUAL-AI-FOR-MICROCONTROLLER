"""Arnés de medición de la Fase III (PT4): tres motores x tres modelos de Wake Vision.

Compara `tflm-esp-nn`, `rust-equivalente` y `rust-optimizado` sobre colabnas-k2-c3,
wv-anas-benalla y wv-benx13 a través del protocolo USB v1 (reutiliza `Cliente` y
`MotorDispositivo` de `lab/neuroyams_lab`; no duplica el protocolo).

Uso (desde la raíz del repositorio):
    <lab-venv>/python scripts/fase2/arnes_fase3.py --puerto COMx [--arranque 1]
    <lab-venv>/python scripts/fase2/arnes_fase3.py --simulador

Descubre con IDENTIDAD qué motores y modelos ofrece el dispositivo: mide los que hay y
registra como `no_disponible` los que faltan (nunca estima). Para cada motor y modelo:
  1. CONFIGURAR en `benchmark`.
  2. Equivalencia: cada fixture una vez, byte a byte contra la salida BUILTIN_REF.
  3. Latencia: k = 11 invocaciones en 8 entradas; la primera se informa aparte como fría.
     Se usa `ciclos_motor` (Invoke() medido por el dispositivo). Dispersión (max - min)/mediana,
     marcada si supera el 2 %.
  4. CONFIGURAR en `inspeccion`: ciclos por paso.
  5. Memoria: lo que informe el motor (arena, scratch, pila_bytes si existe).
  6. Exactitud top-1 en las 500 de Wake Vision con intervalo de Wilson.

Fixtures (formato cerrado, lo genera el PT1.3):
  - `results/fases/fase2/fixtures/<modelo>/sinteticas.csv` (`indice,nombre,semilla,sha256_entrada,
    sha256_salida`) y `sinteticas/<NN>/{entrada.bin,salida.bin}`.
  - `--fixtures-wv` (fuera del repositorio): `<modelo>/indice.csv` (`n,sha256_entrada,etiqueta,
    sha256_salida`) y `<nnn>/{entrada.bin,salida.bin}`.

PRIVACIDAD: ninguna salida contiene nombres de imagen ni rutas de imágenes de Wake Vision;
solo el índice `n` y el SHA-256.

Con `--simulador` todo lleva el origen `simulador` y los ciclos son sintéticos: no son
mediciones de hardware.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import statistics
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "lab"))

import numpy as np  # noqa: E402

from neuroyams_lab.cliente import Cliente  # noqa: E402
from neuroyams_lab.modelos import cargar_registro  # noqa: E402
from neuroyams_lab.motores import MotorDispositivo  # noqa: E402
from neuroyams_lab.transporte import TransporteSerie, TransporteSimulado  # noqa: E402

MOTORES = ("tflm-esp-nn", "rust-equivalente", "rust-optimizado")
MODELOS = ("colabnas-k2-c3", "wv-anas-benalla", "wv-benx13")
UMBRAL_DISPERSION = 0.02
DIR_WV_DEFECTO = Path("D:/investigacion/NEUROYAMS-LAB/tmp-fase2/fixtures-wv")
DIR_SINTETICAS_DEFECTO = REPO / "results/fases/fase2/fixtures"


def wilson(k, n, z=1.96):
    """Intervalo de Wilson al 95 % para k/n.

    Transcrito de `scripts/vision/evaluar_wake_vision.py:47-55` (`wilson`); ese módulo
    importa tensorflow y pyarrow al cargarse, por lo que no se importa aquí.
    """
    if n == 0:
        return float("nan"), float("nan")
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _git(*a):
    try:
        r = subprocess.run(["git", *a], capture_output=True, check=True, cwd=REPO)
        return r.stdout.decode().strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def _csv(ruta: Path, filas: list[dict], claves: list[str] | None = None):
    claves = claves or list(dict.fromkeys(k for f in filas for k in f))
    with open(ruta, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=claves, extrasaction="ignore")
        w.writeheader()
        w.writerows(filas)


# ---------------------------------------------------------------- fixtures

def _leer_bin(ruta: Path, sha_esperado: str, que: str) -> bytes:
    b = ruta.read_bytes()
    if _sha(b) != sha_esperado:
        # El mensaje no incluye la ruta: en Wake Vision solo se cita el índice.
        raise ValueError(f"SHA-256 de {que} distinto del del índice")
    return b


def cargar_sinteticas(dir_fix: Path, modelo: str) -> list[dict] | None:
    idx = dir_fix / modelo / "sinteticas.csv"
    if not idx.is_file():
        return None
    casos = []
    with open(idx, newline="", encoding="utf-8") as fh:
        for f in csv.DictReader(fh):
            i = int(f["indice"])
            d = dir_fix / modelo / "sinteticas" / f"{i:02d}"
            casos.append({"id": i, "nombre": f["nombre"],
                          "entrada": _leer_bin(d / "entrada.bin", f["sha256_entrada"],
                                               f"{modelo}/sintetica {i} entrada"),
                          "referencia": _leer_bin(d / "salida.bin", f["sha256_salida"],
                                                  f"{modelo}/sintetica {i} salida"),
                          "sha_entrada": f["sha256_entrada"], "etiqueta": None})
    return casos


def cargar_wv(dir_wv: Path, modelo: str) -> list[dict] | None:
    idx = dir_wv / modelo / "indice.csv"
    if not idx.is_file():
        return None
    casos = []
    with open(idx, newline="", encoding="utf-8") as fh:
        for f in csv.DictReader(fh):
            n = int(f["n"])
            d = dir_wv / modelo / f"{n:03d}"
            casos.append({"id": n, "nombre": "",
                          "entrada": _leer_bin(d / "entrada.bin", f["sha256_entrada"],
                                               f"{modelo}/wv n={n} entrada"),
                          "referencia": _leer_bin(d / "salida.bin", f["sha256_salida"],
                                                  f"{modelo}/wv n={n} salida"),
                          "sha_entrada": f["sha256_entrada"], "etiqueta": int(f["etiqueta"])})
    return casos


def _sha_indice(ruta: Path) -> str | None:
    return _sha(ruta.read_bytes()) if ruta.is_file() else None


# ---------------------------------------------------------------- medición

def _mediana(v):
    return float(statistics.median(v)) if v else None


def medir_motor_modelo(cliente, c, motor_nombre: str, sint, wv, args, ctx) -> dict:
    """Mide un motor sobre un modelo. Devuelve filas y agregados (sin tocar disco)."""
    motor = MotorDispositivo(cliente, motor_nombre)
    motor.cargar(c)  # ModeloNoCoincide si el SHA-256 del dispositivo no es el del contrato
    dt_e = np.dtype(c.entrada["dtype"])
    forma = c.entrada["forma"]
    r = {"equivalencia": [], "medidas": [], "por_paso": [], "salidas": {}, "origen": None,
         "memoria": None, "top1": None}

    def a_x(k):
        if len(k["entrada"]) != int(np.prod(forma)) * dt_e.itemsize:
            raise ValueError(f"{c.id}: la entrada del fixture {k['id']} no tiene el tamaño del contrato")
        return np.frombuffer(k["entrada"], dt_e).reshape(forma)

    # 1-2. benchmark y equivalencia
    for fuente, casos in (("sintetica", sint), ("wake_vision", wv)):
        if not casos:
            continue
        filas, aciertos, aciertos_ref, shas = [], 0, 0, []
        for k in casos:
            res = motor.inferir(a_x(k), "benchmark", 1)
            r["origen"] = res.origen
            if r["memoria"] is None and res.memoria:
                r["memoria"] = dict(res.memoria)
            salida = np.asarray(res.salida).tobytes()
            nd = _bytes_distintos(salida, k["referencia"])
            shas.append(_sha(salida))
            filas.append({"id": k["id"], "identica": nd == 0, "bytes_distintos": nd})
            if fuente == "wake_vision":
                aciertos += int(int(np.argmax(np.frombuffer(salida, np.uint8))) == k["etiqueta"])
                aciertos_ref += int(int(np.argmax(np.frombuffer(k["referencia"], np.uint8)))
                                    == k["etiqueta"])
        r["salidas"][fuente] = shas
        r["equivalencia"].append({
            "fuente": fuente, "n": len(filas), "identicas": sum(f["identica"] for f in filas),
            "bytes_distintos_total": sum(f["bytes_distintos"] for f in filas),
            "primera_discrepancia": next((f["id"] for f in filas if not f["identica"]), None)})
        if fuente == "wake_vision":
            lo, hi = wilson(aciertos, len(casos))
            r["top1"] = {"k": aciertos, "n": len(casos), "k_ref": aciertos_ref,
                         "ic_inf": lo, "ic_sup": hi}

    # 3. latencia: k invocaciones en las primeras `entradas_latencia` sintéticas
    lat = (sint or wv or [])[:args.entradas_latencia]
    for k in lat:
        res = motor.inferir(a_x(k), "benchmark", args.k)
        r["origen"] = res.origen
        cm = res.extra.get("ciclos_motor")
        tot = res.ciclos or []
        tus = res.tiempos_us or []
        for j in range(args.k):
            r["medidas"].append({
                "fuente": "sintetica" if sint else "wake_vision", "entrada": k["id"],
                "repeticion": j + 1, "fria": j == 0,
                "ciclos_motor": int(cm[j]) if cm and j < len(cm) else None,
                "ciclos_llamada": int(tot[j]) if j < len(tot) else None,
                "tiempo_us": tus[j] if j < len(tus) else None})
        if r["memoria"] is None and res.memoria:
            r["memoria"] = dict(res.memoria)

    # 4. inspección: ciclos por paso con la primera entrada
    if lat:
        res = motor.inferir(a_x(lat[0]), "inspeccion", 1)
        cm = res.extra.get("ciclos_motor")
        r["ciclos_inspeccion"] = int(cm[0]) if cm else None
        for i, op in enumerate(res.por_operador or []):
            r["por_paso"].append({"paso": i, "indice": op.get("indice"),
                                  "operador": op.get("operador"), "ciclos": op.get("ciclos")})
    # 5. memoria del ACK de CONFIGURAR si el resultado no la trajo
    if r["memoria"] is None and motor.preparado:
        r["memoria"] = dict(motor.preparado.get("memoria") or {}) or None
    return r


def _bytes_distintos(a: bytes, b: bytes) -> int:
    n = min(len(a), len(b))
    d = int(np.count_nonzero(np.frombuffer(a[:n], np.uint8) != np.frombuffer(b[:n], np.uint8)))
    return d + abs(len(a) - len(b))


def _estadisticas_latencia(medidas: list[dict]) -> dict:
    """Mediana y dispersión de las repeticiones no frías de un arranque, motor y modelo."""
    cal = [m["ciclos_motor"] for m in medidas if not m["fria"] and m["ciclos_motor"] is not None]
    fria = [m["ciclos_motor"] for m in medidas if m["fria"] and m["ciclos_motor"] is not None]
    if not cal:
        return {"ciclos_mediana": None, "ciclos_min": None, "ciclos_max": None, "dispersion": None,
                "dispersion_marcada": None, "ciclos_fria_mediana": _mediana(fria),
                "n_calientes": 0, "dispersion_max_por_entrada": None}
    med = statistics.median(cal)
    disp = (max(cal) - min(cal)) / med if med else None
    por_entrada = {}
    for m in medidas:
        if not m["fria"] and m["ciclos_motor"] is not None:
            por_entrada.setdefault(m["entrada"], []).append(m["ciclos_motor"])
    d_ent = [(max(v) - min(v)) / statistics.median(v) for v in por_entrada.values()
             if statistics.median(v)]
    return {"ciclos_mediana": float(med), "ciclos_min": min(cal), "ciclos_max": max(cal),
            "dispersion": disp, "dispersion_marcada": bool(disp is not None and disp > UMBRAL_DISPERSION),
            "ciclos_fria_mediana": _mediana(fria), "n_calientes": len(cal),
            "dispersion_max_por_entrada": max(d_ent) if d_ent else None}


def ejecutar(cliente, args, contratos: dict, dir_salida: Path) -> dict:
    """Recorre motores x modelos y escribe las salidas. Devuelve un resumen para la consola."""
    ident = cliente.identidad
    motores_disp = {m["nombre"]: m for m in ident.get("motores", [])}
    modelos_disp = {(m["motor"], m["nombre"]) for m in ident.get("modelos", [])}
    medidas, equiv, resumen, memoria, por_paso = [], [], [], [], []
    salidas = {}  # (modelo, fuente) -> {motor: [sha por fixture]}
    shas_indices = {}
    for modelo in args.modelos:
        c = contratos.get(modelo)
        if c is None:
            print(f"-- {modelo}: sin contrato en lab/modelos")
            continue
        sint = cargar_sinteticas(args.fixtures_sinteticas, modelo)
        wv = cargar_wv(args.fixtures_wv, modelo)
        shas_indices[modelo] = {
            "sinteticas.csv": _sha_indice(args.fixtures_sinteticas / modelo / "sinteticas.csv"),
            "indice_wv.csv": _sha_indice(args.fixtures_wv / modelo / "indice.csv")}
        for motor in args.motores:
            base = {"arranque": args.arranque, "motor": motor, "modelo": modelo}
            if motor not in motores_disp or (motor, c.id_dispositivo) not in modelos_disp:
                motivo = ("el dispositivo no ofrece el motor" if motor not in motores_disp
                          else "el dispositivo no ofrece el modelo con este motor")
                print(f"-- {motor}/{modelo}: no disponible ({motivo})")
                resumen.append(base | {"estado": "no_disponible", "motivo": motivo})
                continue
            if not sint and not wv:
                resumen.append(base | {"estado": "sin_fixtures", "motivo": "no hay fixtures del modelo"})
                continue
            print(f"== {motor}/{modelo}")
            try:
                r = medir_motor_modelo(cliente, c, motor, sint, wv, args, None)
            except Exception as e:  # el error literal queda registrado; no se oculta
                print(f"   ERROR: {type(e).__name__}: {e}")
                resumen.append(base | {"estado": "error", "motivo": f"{type(e).__name__}: {e}"})
                continue
            origen = r["origen"] or ident.get("origen")
            base["origen"] = origen
            for m in r["medidas"]:
                medidas.append(base | m)
            for p in r["por_paso"]:
                por_paso.append(base | p)
            for e in r["equivalencia"]:
                equiv.append(base | e)
            for fuente, shas in r["salidas"].items():
                salidas.setdefault((modelo, fuente), {})[motor] = shas
            mem = r["memoria"] or {}
            arena, scr = mem.get("arena_bytes"), mem.get("scratch_bytes")
            memoria.append(base | {
                "arena_total": mem.get("arena_total"), "arena_bytes": arena, "scratch_bytes": scr,
                "persistente_bytes": mem.get("persistente_bytes"), "pila_bytes": mem.get("pila_bytes"),
                "arena_mas_scratch": (arena + scr) if arena is not None and scr is not None else None,
                "sram_libre": mem.get("sram_libre"),
                "arena_cabe": (arena + (scr or 0) <= mem["arena_total"]
                               if arena is not None and mem.get("arena_total") else None),
                "pila_cabe": (mem["pila_bytes"] <= 16384 - 1024
                              if mem.get("pila_bytes") is not None else None)})
            est = _estadisticas_latencia(r["medidas"])
            suma = sum(p["ciclos"] or 0 for p in r["por_paso"]) if r["por_paso"] else None
            ci = r.get("ciclos_inspeccion")
            fila = base | {"estado": "medido", "motivo": ""} | est | {
                "ciclos_inspeccion": ci, "suma_pasos": suma,
                "suma_pasos_sobre_inspeccion": (suma / ci) if suma is not None and ci else None,
                "sobrecarga_perfilador": ((ci / est["ciclos_mediana"]) - 1)
                if ci and est["ciclos_mediana"] else None}
            if r["top1"]:
                t = r["top1"]
                fila |= {"top1_k": t["k"], "top1_n": t["n"], "top1": t["k"] / t["n"],
                         "top1_ic_inf": t["ic_inf"], "top1_ic_sup": t["ic_sup"],
                         "top1_k_referencia": t["k_ref"]}
            resumen.append(fila)
            e0 = [f"{e['fuente']} {e['identicas']}/{e['n']}" for e in r["equivalencia"]]
            print(f"   idénticas: {', '.join(e0)} · ciclos mediana={est['ciclos_mediana']} "
                  f"dispersión={est['dispersion']}")
    # Equivalencia entre motores: una fixture coincide si todos los motores medidos dan el mismo SHA.
    for e in equiv:
        otros = salidas.get((e["modelo"], e["fuente"]), {})
        if len(otros) < 2:
            e["entre_motores_identicas"] = None
            e["motores_comparados"] = len(otros)
            continue
        listas = list(otros.values())
        e["motores_comparados"] = len(otros)
        e["entre_motores_identicas"] = sum(len({l[i] for l in listas}) == 1 for i in range(len(listas[0])))
    cols_med = ["arranque", "origen", "motor", "modelo", "fuente", "entrada", "repeticion", "fria",
                "ciclos_motor", "ciclos_llamada", "tiempo_us"]
    _csv(dir_salida / "medidas.csv", medidas, cols_med)
    _csv(dir_salida / "equivalencia.csv", equiv,
         ["arranque", "origen", "motor", "modelo", "fuente", "n", "identicas", "bytes_distintos_total",
          "primera_discrepancia", "motores_comparados", "entre_motores_identicas"])
    _csv(dir_salida / "resumen.csv", resumen)
    _csv(dir_salida / "memoria.csv", memoria, ["arranque", "origen", "motor", "modelo", "arena_total",
         "arena_bytes", "scratch_bytes", "persistente_bytes", "pila_bytes", "arena_mas_scratch",
         "sram_libre", "arena_cabe", "pila_cabe"])
    _csv(dir_salida / "por_paso.csv", por_paso,
         ["arranque", "origen", "motor", "modelo", "paso", "indice", "operador", "ciclos"])
    return {"medidos": sum(f["estado"] == "medido" for f in resumen),
            "no_disponibles": sum(f["estado"] == "no_disponible" for f in resumen),
            "errores": sum(f["estado"] == "error" for f in resumen), "indices": shas_indices}


def principal(argv=None, transporte=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    g = ap.add_mutually_exclusive_group(required=transporte is None)
    g.add_argument("--puerto", help="puerto serie del ESP32-S3 (p. ej. COM12)")
    g.add_argument("--simulador", action="store_true")
    ap.add_argument("--arranque", type=int, default=1, help="etiqueta del arranque (los criterios piden 2)")
    ap.add_argument("--salida", type=Path, help="por defecto results/fases/fase3/<fecha UTC>")
    ap.add_argument("--modelos", nargs="*", default=list(MODELOS))
    ap.add_argument("--motores", nargs="*", default=list(MOTORES))
    ap.add_argument("--fixtures-sinteticas", type=Path, default=DIR_SINTETICAS_DEFECTO)
    ap.add_argument("--fixtures-wv", type=Path, default=DIR_WV_DEFECTO)
    ap.add_argument("--k", type=int, default=11, help="invocaciones por entrada (la primera es la fría)")
    ap.add_argument("--entradas-latencia", type=int, default=8)
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    inicio = datetime.now(timezone.utc)
    if a.salida is None:
        suf = "" if a.arranque == 1 else f"-arranque{a.arranque}"
        a.salida = REPO / "results/fases/fase3" / (inicio.strftime("%Y-%m-%d") + suf)
    a.salida.mkdir(parents=True, exist_ok=True)
    contratos = {c.id: c for c in cargar_registro(verificar=False)}
    if transporte is None:
        transporte = TransporteSimulado() if a.simulador else TransporteSerie(a.puerto)
    cliente = Cliente(transporte, dir_sesion=a.salida / "sesion", reconectar=False)
    try:
        cliente.conectar()
        ident = dict(cliente.identidad)
        res = ejecutar(cliente, a, contratos, a.salida)
    finally:
        cliente.cerrar()
    (a.salida / "procedencia.json").write_text(json.dumps({
        "inicio_utc": inicio.isoformat(), "fin_utc": datetime.now(timezone.utc).isoformat(),
        "origen": ident.get("origen"), "simulado": bool(ident.get("simulado") or
                                                         ident.get("origen") == "simulador"),
        "identidad": ident, "commit_repositorio": _git("rev-parse", "HEAD"),
        "arbol_sucio": bool(_git("status", "--porcelain")),
        "commit_firmware": ident.get("commit"), "componentes": ident.get("componentes"),
        "sha256_modelos_dispositivo": {f"{m['motor']}/{m['nombre']}": m.get("sha256")
                                       for m in ident.get("modelos", [])},
        "sha256_modelos_contrato": {k: contratos[k].sha256 for k in a.modelos if k in contratos},
        "sha256_indices_fixtures": res["indices"],
        "argumentos": {k: str(v) for k, v in vars(a).items()},
        "resultado": {k: v for k, v in res.items() if k != "indices"},
        "nota": "Ciclos = ciclos_motor medido por el dispositivo (Invoke()). La fría es la primera "
                "invocación de cada lote de k, no la primera tras el arranque. Con origen "
                "'simulador' nada es medición de hardware. Sin nombres de imagen ni rutas de "
                "imágenes de Wake Vision."}, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    print(f"medidos {res['medidos']} · no disponibles {res['no_disponibles']} · "
          f"errores {res['errores']} · {a.salida}")
    return 0 if res["errores"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(principal())
