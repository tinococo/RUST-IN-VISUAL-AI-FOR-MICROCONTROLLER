"""Validación del protocolo en el dispositivo y medición del enlace USB.

Uso (PowerShell, desde lab/):
    ..\\..\\.lab-venv\\Scripts\\python.exe -m neuroyams_lab.validacion_placa --puerto COM12 --salida <dir>
    ...validacion_placa --simulador --salida <dir>      # misma batería contra el simulador

Comprueba la identidad, el eco y el ping, los tensores de ida y vuelta (motor
`identidad`), el motor `estadisticas` frente a la referencia de numpy, la
telemetría y los errores esperados. Después mide el caudal del host al
dispositivo (SUMIDERO) y la latencia de ida y vuelta (ECO) por tamaño de carga.
Los tiempos del enlace se miden en el host; los ciclos de los motores los mide
el dispositivo con CCOUNT. Con `--simulador` todo lleva la marca SIMULADO.
"""
from __future__ import annotations

import argparse
import csv
import json
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from .cliente import Cliente, ErrorDispositivo
from .simulador import motor_estadisticas
from .transporte import TransporteSerie, TransporteSimulado, detectar_puertos

TAMANOS = (16, 64, 256, 1024, 4096, 8192, 16384)
FORMAS = [((1, 8, 8, 3), np.int8), ((1, 96, 96, 3), np.int8), ((1, 64, 64, 3), np.uint8),
          ((1, 160, 160, 3), np.int8), ((1, 320, 240, 3), np.uint8)]


def _git(*a):
    try:
        return subprocess.run(["git", *a], capture_output=True, text=True, check=True,
                              cwd=Path(__file__).parent).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def validar(c: Cliente, rng: np.random.Generator) -> list[dict]:
    pruebas = []

    def anotar(nombre, ok, **datos):
        pruebas.append({"prueba": nombre, "correcto": bool(ok), **datos})
        print(f"[{'OK' if ok else 'FALLO'}] {nombre} {datos if datos else ''}")

    ident = c.identidad
    anotar("identidad", ident.get("protocolo") == 1, origen=ident.get("origen"),
           commit=ident.get("commit"), psram_bytes=ident.get("psram_bytes"),
           simulado=ident.get("simulado"))
    carga = rng.integers(0, 256, 200, dtype=np.uint8).tobytes()
    anotar("ping", c.ping(carga) > 0)
    anotar("eco_16384", c.ping_eco(bytes(rng.integers(0, 256, 16384, dtype=np.uint8))) > 0)
    for motor in ("identidad", "estadisticas"):
        c.configurar("observacion", motor)
        for forma, dt in FORMAS:
            info = np.iinfo(dt)
            x = rng.integers(info.min, info.max + 1, forma, dtype=dt)
            x.flat[:4] = [info.min, info.max, info.min, 0]  # garantiza saturaciones
            i = c.enviar_tensor(x)
            r, meta, y = c.inferir(i, repeticiones=5)
            esperado = x if motor == "identidad" else motor_estadisticas(x, np.dtype(dt).name)
            ok = y is not None and meta["crc_correcto"] and np.array_equal(y, esperado)
            anotar(f"{motor}_{np.dtype(dt).name}_{'x'.join(map(str, forma))}", ok,
                   bytes=x.nbytes, ciclos_mediana=int(np.median(r["ciclos"])),
                   tiempo_us_mediana=float(np.median(r["tiempo_us"])),
                   sintetico=r.get("sintetico"), origen=r.get("origen"))
    c.configurar("observacion", "estadisticas")
    i = c.enviar_tensor(np.zeros((1, 4, 4, 2), np.float32))
    try:
        c.inferir(i)
        anotar("error_dtype_no_admitido", False)
    except ErrorDispositivo as e:
        anotar("error_dtype_no_admitido", e.carga.get("codigo") == "dtype_no_admitido")
    try:
        c.configurar("benchmark", "motor_inexistente")
        anotar("error_motor_desconocido", False)
    except ErrorDispositivo as e:
        anotar("error_motor_desconocido", e.carga.get("codigo") == "motor_desconocido")
    tel = c.telemetria()
    anotar("telemetria", tel.get("errores_crc") == 0, **{k: tel.get(k) for k in (
        "origen", "uptime_us", "sram_libre", "sram_minima", "psram_libre", "tramas_rx",
        "tramas_tx", "errores_crc", "tramas_perdidas")})
    return pruebas


def principal(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--puerto")
    g.add_argument("--simulador", action="store_true")
    ap.add_argument("--salida", type=Path, required=True)
    ap.add_argument("--repeticiones", type=int, default=50)
    ap.add_argument("--semilla", type=int, default=20261206)
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # consola cp1252 de Windows
    a.salida.mkdir(parents=True, exist_ok=True)
    tr = TransporteSimulado() if a.simulador else TransporteSerie(a.puerto)
    puerto = next((vars(p) for p in detectar_puertos() if p.dispositivo == a.puerto), None)
    c = Cliente(tr, dir_sesion=a.salida / "sesion", reconectar=False)
    inicio = datetime.now(timezone.utc).isoformat()
    try:
        c.conectar()
        pruebas = validar(c, np.random.default_rng(a.semilla))
        enlace = c.medir_enlace(TAMANOS, a.repeticiones)
        stats = vars(c.dec.stats).copy()
        stats["reintentos_fragmento_host"] = c.reintentos
    finally:
        c.cerrar()
    for f in enlace:
        eco = (f" · ECO mediana {f['eco_rtt_s_mediana']*1e3:7.3f} ms"
               if f["eco_rtt_s_mediana"] is not None else "")
        print(f"enlace {f['modo']:<15} {f['bytes_carga']:>6} B: H→D "
              f"{f['sumidero_bytes_s']/1e3:9.1f} kB/s · perdidas {f['tramas_perdidas_disp']}{eco}")
    with open(a.salida / "enlace.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(enlace[0]))
        w.writeheader()
        w.writerows(enlace)
    with open(a.salida / "pruebas.csv", "w", newline="", encoding="utf-8") as fh:
        claves = sorted({k for p in pruebas for k in p}, key=lambda k: (k != "prueba", k))
        w = csv.DictWriter(fh, fieldnames=claves)
        w.writeheader()
        w.writerows(pruebas)
    manifiesto = {
        "inicio_utc": inicio, "fin_utc": datetime.now(timezone.utc).isoformat(),
        "origen": tr.origen, "puerto": puerto, "identidad": c.identidad,
        "commit_host": _git("rev-parse", "HEAD"), "arbol_sucio": bool(_git("status", "--porcelain")),
        "python": sys.version, "sistema": platform.platform(), "semilla": a.semilla,
        "repeticiones_enlace": a.repeticiones, "tamanos": TAMANOS,
        "decodificador_host": stats, "pruebas_superadas": sum(p["correcto"] for p in pruebas),
        "pruebas_total": len(pruebas),
        "nota": "Caudal y latencia del enlace medidos en el host con time.perf_counter; incluyen "
                "el procesamiento del firmware y del cliente. Los ciclos de los motores los mide el "
                "dispositivo con CCOUNT. Con origen 'simulador' nada es medición de hardware."}
    (a.salida / "manifiesto.json").write_text(json.dumps(manifiesto, indent=1, ensure_ascii=False,
                                                         default=str), encoding="utf-8")
    print(f"pruebas {manifiesto['pruebas_superadas']}/{manifiesto['pruebas_total']} · {a.salida}")
    return 0 if manifiesto["pruebas_superadas"] == manifiesto["pruebas_total"] else 1


if __name__ == "__main__":
    raise SystemExit(principal())
