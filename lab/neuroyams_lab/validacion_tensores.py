"""Validación byte a byte de los modelos embebidos con tensores de referencia ya calculados.

Uso (PowerShell, desde lab/):
    ..\\..\\.lab-venv\\Scripts\\python.exe -m neuroyams_lab.validacion_tensores --puerto COM12 --salida <dir>
        [--modelos ...] [--repeticiones 5] [--nanou-tensores <dir>]
    ... --motor-host --salida <dir>      (ensayo en seco: BUILTIN_REF en el host, sin placa)

Fuentes de tensores:
1. Wake Vision y ColabNAS: `results/fases/fase1/fase1-3chan-placa/tensores/<modelo>/<caso>/` con
   `entrada.bin`, `salida_tflite.bin` y `formato.json`; los SHA-256 de `SHA256SUMS` se
   comprueban antes de usar cada archivo.
2. Nano-U TinyAgri (opcional): un subdirectorio por imagen con `entrada.bin` y
   `salida_nanou-tinyagri.bin` (BUILTIN_REF, el mismo criterio de `preparar_lotes_tinyagri.py`).
   Los nombres de las imágenes no se escriben en las salidas: se usan índices.
3. Modelos de control: identidad e inferencia de humo con entrada de ceros frente a BUILTIN_REF.

Código de salida: 0 si todo es idéntico, 1 si hay alguna diferencia o no se validó nada.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from .cliente import Cliente
from .modelos import cargar_registro
from .motores import MotorDispositivo, MotorTFLiteHost
from .transporte import TransporteSerie
from .validacion_modelos import MOTOR, REPO, _csv, _git

DIR_TENSORES = REPO / "results/fases/fase1/fase1-3chan-placa/tensores"
MODELOS_TENSORES = ["colabnas-k2-c3", "colabnas-k4-c5", "colabnas-k8-c5", "wv-anas-benalla",
                    "wv-apighetti", "wv-benx13", "wv-mohammad-hallaq", "wv-samy", "wv-ymac"]
MODELOS_NANOU = ["nanou-tinyagri"]
MODELOS_CONTROL = ["mcunet-in0", "micronets-vww2-oficial", "person-detect-tflm"]


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def leer_sumas(ruta: Path) -> dict[str, str]:
    """`SHA256SUMS` -> {ruta relativa: sha256}."""
    sumas = {}
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        if linea.strip():
            h, n = linea.split(None, 1)
            sumas[n.strip().lstrip("*")] = h
    return sumas


def casos_wv_colabnas(modelo: str, dir_tensores: Path, sumas: dict[str, str]) -> list[dict]:
    """Casos de `casos.csv` con los tres archivos verificados contra `SHA256SUMS`."""
    casos = []
    with open(dir_tensores / modelo / "casos.csv", newline="", encoding="utf-8") as fh:
        for f in csv.DictReader(fh):
            datos = {}
            for n in ("entrada.bin", "salida_tflite.bin", "formato.json"):
                rel = f"{modelo}/{f['caso']}/{n}"
                b = (dir_tensores / rel).read_bytes()
                if sumas.get(rel) != _sha(b):
                    raise ValueError(f"SHA-256 de {rel} distinto del de SHA256SUMS")
                datos[n] = b
            casos.append({"caso": f["caso"], "categoria": f.get("categoria", ""),
                          "entrada": datos["entrada.bin"], "referencia": datos["salida_tflite.bin"],
                          "formato": json.loads(datos["formato.json"])})
    return casos


def casos_nanou(modelo: str, dir_nanou: Path) -> list[dict]:
    """Un caso por subdirectorio; el nombre se descarta y solo queda el índice."""
    casos = []
    for i, d in enumerate(sorted(p for p in dir_nanou.iterdir() if p.is_dir())):
        casos.append({"caso": f"n{i:03d}", "categoria": "imagen_test",
                      "entrada": (d / "entrada.bin").read_bytes(),
                      "referencia": (d / f"salida_{modelo}.bin").read_bytes(), "formato": None})
    return casos


def casos_humo(c, ref: MotorTFLiteHost) -> list[dict]:
    """Entrada de ceros y su salida BUILTIN_REF en el host."""
    x = np.zeros(c.entrada["forma"], c.entrada["dtype"])
    r = ref.inferir(x, "observacion")
    return [{"caso": "humo_ceros", "categoria": "humo", "entrada": x.tobytes(),
             "referencia": np.asarray(r.salida).tobytes(), "formato": None}]


def bytes_distintos(a: bytes, b: bytes) -> int:
    n = min(len(a), len(b))
    d = int(np.count_nonzero(np.frombuffer(a[:n], np.uint8) != np.frombuffer(b[:n], np.uint8)))
    return d + abs(len(a) - len(b))


def validar_modelo(c, motor, rep: int, casos: list[dict], fuente: str, host: bool) -> tuple[list, dict]:
    """Devuelve (filas por caso, fila de resumen)."""
    motor.cargar(c)  # en el dispositivo lanza ModeloNoCoincide si el SHA-256 no coincide
    dt_e, dt_s = np.dtype(c.entrada["dtype"]), np.dtype(c.salida["dtype"])
    filas, cm_todos, arenas = [], [], set()
    for k in casos:
        fmt = k["formato"]
        if fmt and (fmt["entrada"]["dtype"] != c.entrada["dtype"]
                    or list(fmt["entrada"]["forma"]) != list(c.entrada["forma"])
                    or fmt["salida"]["dtype"] != c.salida["dtype"]
                    or list(fmt["salida"]["forma"]) != list(c.salida["forma"])):
            raise ValueError(f"{c.id}/{k['caso']}: formato.json distinto del contrato")
        x = np.frombuffer(k["entrada"], dt_e).reshape(c.entrada["forma"])
        r = motor.inferir(x, "observacion")
        sal = np.asarray(r.salida)
        obtenida = sal.astype(dt_s, copy=False).tobytes() if sal.dtype != dt_s else sal.tobytes()
        nd = bytes_distintos(obtenida, k["referencia"])
        arena = (r.memoria or {}).get("arena_bytes")
        if arena is not None:
            arenas.add(arena)
        cm = []
        if not host:
            rb = motor.inferir(x, "benchmark", rep)
            cm = [int(v) for v in (rb.extra.get("ciclos_motor") or [])]
            cm_todos += cm
        filas.append({"modelo": c.id, "fuente": fuente, "caso": k["caso"], "categoria": k["categoria"],
                      "bytes_salida": len(k["referencia"]), "identica": nd == 0, "bytes_distintos": nd,
                      "ciclos_invoke_mediana": int(np.median(cm)) if cm else None,
                      "ciclos_invoke_min": min(cm) if cm else None,
                      "ciclos_invoke_max": max(cm) if cm else None,
                      "arena_bytes": arena})
    resumen = {"modelo": c.id, "fuente": fuente, "sha256_contrato": c.sha256,
               "sha256_identidad_coincide": True, "forma_entrada": c.entrada["forma"],
               "dtype_entrada": c.entrada["dtype"], "forma_salida": c.salida["forma"],
               "dtype_salida": c.salida["dtype"], "casos": len(filas),
               "casos_identicos": sum(f["identica"] for f in filas),
               "bytes_distintos_total": sum(f["bytes_distintos"] for f in filas),
               "todo_identico": all(f["identica"] for f in filas) and bool(filas),
               "repeticiones": rep if not host else None,
               "ciclos_invoke_mediana": int(np.median(cm_todos)) if cm_todos else None,
               "ciclos_invoke_min": min(cm_todos) if cm_todos else None,
               "ciclos_invoke_max": max(cm_todos) if cm_todos else None,
               "arena_bytes": max(arenas) if arenas else None}
    return filas, resumen


def principal(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--puerto", help="puerto serie del ESP32-S3 (p. ej. COM12)")
    g.add_argument("--motor-host", action="store_true", help="ensayo en seco: BUILTIN_REF en el host")
    ap.add_argument("--salida", type=Path, required=True)
    ap.add_argument("--modelos", nargs="*", help="ids de contrato (por defecto, todos los aplicables)")
    ap.add_argument("--repeticiones", type=int, default=5)
    ap.add_argument("--nanou-tensores", type=Path, help="directorio con un subdirectorio por imagen")
    ap.add_argument("--dir-tensores", type=Path, default=DIR_TENSORES)
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    a.salida.mkdir(parents=True, exist_ok=True)
    inicio = datetime.now(timezone.utc).isoformat()
    sumas = leer_sumas(a.dir_tensores / "SHA256SUMS")
    registro = {c.id: c for c in cargar_registro()}
    host_ref = MotorTFLiteHost()
    cliente = None
    identidad = {"motor": "tflite-builtin-ref-host", "nota": "ensayo en seco, sin dispositivo"}
    try:
        if a.motor_host:
            motor, en_disp = host_ref, None
        else:
            cliente = Cliente(TransporteSerie(a.puerto), dir_sesion=a.salida / "sesion", reconectar=False)
            cliente.conectar()
            identidad = dict(cliente.identidad)
            motor = MotorDispositivo(cliente, MOTOR)
            en_disp = {m["nombre"] for m in identidad.get("modelos", []) if m["motor"] == MOTOR}
        plan = [(m, "tensores_wv_colabnas") for m in MODELOS_TENSORES]
        if a.nanou_tensores:
            plan += [(m, "nanou_tinyagri") for m in MODELOS_NANOU]
        plan += [(m, "humo_ceros") for m in MODELOS_CONTROL]
        todas, resumenes, omitidos = [], [], []
        for id_, fuente in plan:
            c = registro.get(id_)
            if a.modelos and id_ not in a.modelos:
                continue
            if c is None or not c.presente or (en_disp is not None and c.id_dispositivo not in en_disp):
                omitidos.append(id_)
                print(f"-- {id_}: omitido (sin contrato, sin archivo o no está en el dispositivo)")
                continue
            if fuente == "tensores_wv_colabnas":
                casos = casos_wv_colabnas(id_, a.dir_tensores, sumas)
            elif fuente == "nanou_tinyagri":
                casos = casos_nanou(id_, a.nanou_tensores)
            else:
                host_ref.cargar(c)
                casos = casos_humo(c, host_ref)
            print(f"== {id_} ({fuente}, {len(casos)} casos)")
            filas, res = validar_modelo(c, motor, a.repeticiones, casos, fuente, a.motor_host)
            print(f"   idénticos {res['casos_identicos']}/{res['casos']}  arena={res['arena_bytes']}  "
                  f"ciclos Invoke mediana={res['ciclos_invoke_mediana']}")
            todas += filas
            resumenes.append(res)
    finally:
        if cliente is not None:
            cliente.cerrar()
        host_ref.cerrar()
    _csv(a.salida / "validacion-tensores.csv", todas)
    _csv(a.salida / "resumen.csv", resumenes)
    ok = bool(resumenes) and all(r["todo_identico"] for r in resumenes)
    (a.salida / "procedencia.json").write_text(json.dumps({
        "inicio_utc": inicio, "fin_utc": datetime.now(timezone.utc).isoformat(),
        "puerto_o_host": "motor host BUILTIN_REF" if a.motor_host else a.puerto,
        "identidad_firmware": identidad, "commit_repositorio": _git("rev-parse", "HEAD"),
        "arbol_sucio": bool(_git("status", "--porcelain")),
        "argumentos": {k: str(v) for k, v in vars(a).items() if k != "nanou_tensores"}
                      | {"nanou_tensores": bool(a.nanou_tensores)},
        "omitidos": omitidos, "todo_identico": ok,
        "nota": "Comparación byte a byte del tensor cuantizado. Ciclos medidos por el dispositivo; "
                "el modo host no informa ciclos ni arena."}, indent=1, ensure_ascii=False, default=str),
        encoding="utf-8")
    print(f"modelos {len(resumenes)} · {'TODO IDÉNTICO' if ok else 'CON DIFERENCIAS'} · {a.salida}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(principal())
