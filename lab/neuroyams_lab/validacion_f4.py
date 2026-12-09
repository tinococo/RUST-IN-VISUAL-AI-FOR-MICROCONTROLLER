r"""F4: los 96 casos de referencia de 1chan (PR #71) a través de NEUROYAMS LAB.

Protocolo: `docs/model-analysis/protocolo-experimentos-fisicos.md` §4.4 de 1chan (commit 6363783).

- **Hipótesis H4:** los mismos 96 casos, enviados por USB con el protocolo v1 al firmware TFLM
  de NEUROYAMS LAB, dan salidas idénticas a `salida_tflite.bin` y a las de F1 con los tensores
  embebidos.
- **Condición:** cada `TENSOR_FRAGMENTO` con `REQUIERE_ACK` y parada y espera, y
  `TENSOR_RECIBIDO.correcto = true` (CRC-32 de todo el tensor). Es lo que hace siempre
  `Cliente.enviar_tensor`.
- **Aceptación:** 96/96 casos correctos e idénticos; `errores_crc`, `tramas_perdidas` y
  `timeouts` del dispositivo a 0, o con una explicación; salidas iguales byte a byte a las de F1.

Cada caso se envía de nuevo antes de cada inferencia (`--inferencias` por caso). Entre ciclos,
el chip se reinicia por RTS (`--ciclos`), como los dos encendidos de F1. El lote de salidas
de un modelo es la concatenación de las 32 salidas en el orden de `casos.csv`; su SHA-256 se
compara con `procedencia.json` y con el de F1 que citan los contratos (`ampliada_f1`).

Uso, desde `lab/` y con COM12 libre:

    ..\..\.lab-venv\Scripts\python.exe -m neuroyams_lab.validacion_f4 --puerto COM12 ^
        --tensores D:\investigacion\NEUROYAMS-LAB\CLAUDE1-WORKSPACE\results\protocolo-experimentos-fisicos\tensores ^
        --salida D:\investigacion\NEUROYAMS-LAB\lab-ejecuciones\esp32s3\f4\<dir>
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import platform
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from .cliente import Cliente
from .modelos import cargar_registro
from .motores import MotorDispositivo
from .transporte import TransporteSerie, reiniciar_chip_rts

MOTOR = "tflm-esp-nn"
MODELOS = ("mcunet-in0", "micronets-vww2-oficial", "person-detect-tflm")
CONTADORES = ("errores_crc", "tramas_perdidas", "timeouts", "cabeceras_invalidas", "bytes_consola")


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def comprobar_sumas(dir_tensores: Path) -> int:
    """Equivale a `sha256sum -c SHA256SUMS`. Devuelve el número de archivos comprobados."""
    n = 0
    for linea in (dir_tensores / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        if not linea.strip():
            continue
        h, ruta = linea.split(maxsplit=1)
        ruta = ruta.lstrip("*")
        if sha256((dir_tensores / ruta).read_bytes()) != h:
            raise ValueError(f"SHA-256 distinto en {ruta}")
        n += 1
    return n


def leer_casos(dir_modelo: Path) -> list[dict]:
    casos = sorted(csv.DictReader(open(dir_modelo / "casos.csv", encoding="utf-8")),
                   key=lambda f: int(f["orden"]))
    for f in casos:
        d = dir_modelo / f["caso"]
        f["entrada"] = (d / "entrada.bin").read_bytes()
        f["salida_ref"] = (d / "salida_tflite.bin").read_bytes()
        if sha256(f["entrada"]) != f["sha256_entrada"] or sha256(f["salida_ref"]) != f["sha256_salida"]:
            raise ValueError(f"{d}: SHA-256 distinto de casos.csv")
    return casos


def reiniciar_por_rts(cliente: Cliente, espera_s: float = 15.0) -> dict:
    """Reinicia el chip con RTS (DTR en bajo: arranca la aplicación) y espera al nuevo HOLA."""
    uptime0 = cliente.telemetria()["uptime_us"]
    n0 = cliente.conexiones
    reiniciar_chip_rts(cliente.tr.ser)
    t0 = time.perf_counter()
    while cliente.conexiones == n0 and time.perf_counter() - t0 < espera_s:
        try:
            cliente.ping(timeout=0.5)
        except Exception:
            pass
        time.sleep(0.2)
    if cliente.conexiones == n0:
        raise TimeoutError("el dispositivo no volvió a saludar tras el reinicio por RTS")
    uptime1 = cliente.telemetria()["uptime_us"]
    return {"uptime_antes_s": uptime0 / 1e6, "uptime_despues_s": uptime1 / 1e6,
            "s_hasta_hola": time.perf_counter() - t0, "reiniciado": uptime1 < uptime0}


def validar_modelo(cliente: Cliente, contrato, casos: list[dict], ciclo: int, inferencias: int,
                   ref_procedencia: str, ref_f1: str | None) -> tuple[list[dict], dict]:
    disp = MotorDispositivo(cliente, MOTOR)
    disp.cargar(contrato)  # ModeloNoCoincide si el SHA-256 del modelo en la placa no es el del contrato
    forma = tuple(contrato.entrada["forma"])
    antes = cliente.telemetria()
    reintentos0 = cliente.reintentos
    filas, lote, arena = [], {k: bytearray() for k in range(inferencias)}, set()
    for f in casos:
        x = np.frombuffer(f["entrada"], dtype=np.int8).reshape(forma)
        y_ref = np.frombuffer(f["salida_ref"], dtype=np.int8)
        for k in range(inferencias):
            fila = {"ciclo": ciclo, "modelo": contrato.id, "orden": int(f["orden"]), "caso": f["caso"],
                    "categoria": f["categoria"], "inferencia": k}
            try:
                r = disp.inferir(x, "observacion")  # reenvía la entrada (TENSOR_* con ACK y CRC)
            except IOError as e:  # TENSOR_RECIBIDO.correcto = false
                filas.append(fila | {"correcto": False, "error": str(e)})
                continue
            y = np.asarray(r.salida, dtype=np.int8).reshape(-1)
            arena.add((r.memoria or {}).get("arena_bytes"))
            ciclos = r.ciclos[0] if isinstance(r.ciclos, list) and r.ciclos else r.ciclos
            lote[k] += y.tobytes()
            dif = np.abs(y.astype(np.int16) - y_ref.astype(np.int16))
            filas.append(fila | {
                "correcto": True, "identica": bool(np.array_equal(y, y_ref)),
                "elementos_distintos": int((dif > 0).sum()), "max_abs_dif": int(dif.max()),
                "sha256_disp": sha256(y.tobytes()), "sha256_ref": f["sha256_salida"],
                "argmax_disp": int(y.argmax()), "argmax_ref": int(f["salida_argmax"]),
                "ciclos_invoke": ciclos, "error": ""})
    despues = cliente.telemetria()
    fs = [f for f in filas if f.get("correcto")]
    resumen = {
        "ciclo": ciclo, "modelo": contrato.id, "casos": len(casos), "inferencias_por_caso": inferencias,
        "inferencias": len(filas), "correctas": len(fs), "identicas": sum(f["identica"] for f in fs),
        "max_abs_dif_max": max((f["max_abs_dif"] for f in fs), default=None),
        "arena_bytes": ";".join(str(v) for v in sorted(arena, key=str)),
        **{f"sha256_lote_inferencia_{k}": sha256(bytes(b)) for k, b in lote.items()},
        "sha256_lote_procedencia": ref_procedencia, "sha256_lote_f1": ref_f1 or "",
        "lotes_iguales_procedencia": all(sha256(bytes(b)) == ref_procedencia for b in lote.values()),
        "lotes_iguales_f1": (all(sha256(bytes(b)) == ref_f1 for b in lote.values()) if ref_f1 else None),
        "reintentos_fragmento_host": cliente.reintentos - reintentos0,
        **{f"disp_{c}": despues[c] - antes[c] for c in CONTADORES},
    }
    return filas, resumen


def _csv(ruta: Path, filas: list[dict]):
    if not filas:
        return
    claves = list(dict.fromkeys(k for f in filas for k in f))
    with open(ruta, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=claves)
        w.writeheader()
        w.writerows(filas)


def principal(argv=None) -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # consola cp1252 de Windows
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--puerto", required=True)
    ap.add_argument("--tensores", type=Path, required=True,
                    help="results/protocolos/protocolo-experimentos-fisicos/tensores del PR #71")
    ap.add_argument("--salida", type=Path, required=True)
    ap.add_argument("--inferencias", type=int, default=3, help="inferencias por caso y ciclo")
    ap.add_argument("--ciclos", type=int, default=2, help="ciclos separados por un reinicio por RTS")
    ap.add_argument("--modelos", nargs="*", default=list(MODELOS))
    a = ap.parse_args(argv)
    a.salida.mkdir(parents=True, exist_ok=True)

    n_sumas = comprobar_sumas(a.tensores)
    procedencia = json.loads((a.tensores / "procedencia.json").read_text(encoding="utf-8"))
    contratos = {c.id: c for c in cargar_registro()}
    casos = {m: leer_casos(a.tensores / m) for m in a.modelos}
    print(f"SHA256SUMS: {n_sumas} archivos correctos; casos: "
          + ", ".join(f"{m} {len(v)}" for m, v in casos.items()), flush=True)

    # reconectar=True: si el reinicio retirase el puerto USB, el cliente lo reabre
    cliente = Cliente(TransporteSerie(a.puerto), dir_sesion=None, reconectar=True)
    filas, resumenes, reinicios = [], [], []
    inicio = datetime.now(timezone.utc).isoformat()
    try:
        cliente.conectar()
        identidad = dict(cliente.identidad)
        for ciclo in range(a.ciclos):
            if ciclo > 0:
                reinicios.append(reiniciar_por_rts(cliente))
                print(f"reinicio por RTS: {reinicios[-1]}", flush=True)
            for m in a.modelos:
                c = contratos[m]
                ref_f1 = c.validacion.get("numerica", {}).get("ampliada_f1", {}).get(
                    "sha256_lote_salidas_disp")
                fs, res = validar_modelo(cliente, c, casos[m], ciclo, a.inferencias,
                                         procedencia["modelos"][m]["sha256_lote_salidas"], ref_f1)
                filas += fs
                resumenes.append(res)
                print(f"ciclo {ciclo} {m:<24} correctas {res['correctas']}/{res['inferencias']} · "
                      f"idénticas {res['identicas']} · max_abs_dif {res['max_abs_dif_max']} · "
                      f"lote=procedencia {res['lotes_iguales_procedencia']} · lote=F1 {res['lotes_iguales_f1']} · "
                      f"crc {res['disp_errores_crc']} perdidas {res['disp_tramas_perdidas']} "
                      f"timeouts {res['disp_timeouts']} reintentos {res['reintentos_fragmento_host']}",
                      flush=True)
        estadisticas_host = vars(cliente.dec.stats).copy() | {"reintentos_fragmento_host": cliente.reintentos}
        telemetria = cliente.telemetria()
    finally:
        cliente.cerrar()
    _csv(a.salida / "casos.csv", filas)
    _csv(a.salida / "resumen.csv", resumenes)
    total = sum(r["inferencias"] for r in resumenes)
    identicas = sum(r["identicas"] for r in resumenes)
    aceptada = (identicas == total and all(r["lotes_iguales_procedencia"] for r in resumenes)
                and all(r["lotes_iguales_f1"] is not False for r in resumenes)
                and all(r[f"disp_{c}"] == 0 for r in resumenes for c in ("errores_crc", "tramas_perdidas", "timeouts")))
    manifiesto = {
        "experimento": "F4 (protocolo de 1chan §4.4)", "inicio_utc": inicio,
        "fin_utc": datetime.now(timezone.utc).isoformat(),
        "argumentos": {k: (str(v) if isinstance(v, Path) else v) for k, v in vars(a).items()},
        "tensores": {"archivos_sha256_comprobados": n_sumas,
                     "origen": "CLAUDE1-WORKSPACE, commit 6363783 (PR #71)"},
        "identidad": identidad, "reinicios": reinicios, "telemetria_final": telemetria,
        "estadisticas_decodificador_host": estadisticas_host,
        "host": {"sistema": platform.platform(), "python": platform.python_version()},
        "inferencias": total, "identicas": identicas, "h4_aceptada": aceptada,
    }
    (a.salida / "manifiesto.json").write_text(json.dumps(manifiesto, indent=1, ensure_ascii=False, default=str),
                                              encoding="utf-8")
    print(f"\nF4: {identicas}/{total} inferencias idénticas · H4 {'ACEPTADA' if aceptada else 'NO ACEPTADA'}")
    return 0 if aceptada else 1


if __name__ == "__main__":
    raise SystemExit(principal())
