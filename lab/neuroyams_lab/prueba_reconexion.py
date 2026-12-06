"""Prueba de recuperación ante una desconexión USB del ESP32-S3 durante una sesión de inferencia.

Uso (desde lab/):
    ..\\..\\.lab-venv\\Scripts\\python.exe -m neuroyams_lab.prueba_reconexion --puerto COM12 \\
        --salida <dir> [--modo rts|manual] [--ciclos 3]

1. Conecta con reconexión automática y ejecuta `person-detect-tflm` (motor `tflm-esp-nn`)
   sobre una imagen real; guarda la salida de referencia.
2. Provoca o espera una desconexión:
   - `rts`: reinicia el chip con la línea RTS del USB-Serial-JTAG (la secuencia de reinicio
     de esptool). El periférico USB se reinicia y Windows retira el puerto y lo vuelve a
     enumerar. **No es una desconexión del cable**, aunque el host ve la misma desaparición
     del dispositivo.
   - `manual`: pide desenchufar y volver a enchufar el cable (desconexión física real).
3. Mide cuánto tarda el cliente en detectar la desconexión, en reabrir el puerto y en
   completar HOLA, y comprueba que el dispositivo se reinició (uptime menor).
4. Repite la inferencia con el mismo `MotorDispositivo`: debe reconfigurar el modelo (el
   dispositivo perdió su estado) y dar una salida idéntica byte a byte.
"""
from __future__ import annotations

import argparse
import json
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from .cliente import Cliente
from .modelos import cargar_registro
from .motores import MotorDispositivo
from .preprocesado import preprocesar
from .transporte import TransporteSerie
from .validacion_modelos import imagen_natural

MODELO = "person-detect-tflm"


def principal(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--puerto", required=True)
    ap.add_argument("--salida", type=Path, required=True)
    ap.add_argument("--modo", choices=("rts", "manual"), default="rts")
    ap.add_argument("--ciclos", type=int, default=3)
    ap.add_argument("--espera", type=float, default=60.0, help="s máximos por fase")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    a.salida.mkdir(parents=True, exist_ok=True)

    eventos: list[dict] = []
    cambio = threading.Event()

    def al_estado(s: str):
        eventos.append({"t": time.perf_counter(), "estado": s})
        cambio.set()

    manifiesto = json.loads((Path(__file__).parents[1] / "datos/imagenes-validacion.json")
                            .read_text(encoding="utf-8"))
    im = next(i for i in manifiesto["imagenes"] if i["ruta"].endswith("/person.bmp"))
    c = next(k for k in cargar_registro() if k.id == MODELO)
    x, _ = preprocesar(imagen_natural(im), c)

    cliente = Cliente(TransporteSerie(a.puerto), dir_sesion=a.salida / "sesion", al_estado=al_estado,
                      reconectar=True)
    filas = []
    try:
        cliente.conectar()
        motor = MotorDispositivo(cliente, "tflm-esp-nn")
        motor.cargar(c)
        ref = motor.inferir(x, "observacion").salida.copy()
        print(f"referencia: {ref.reshape(-1).tolist()}")
        for k in range(a.ciclos):
            uptime0 = cliente.telemetria().get("uptime_us")
            preparado_antes = motor.preparado
            n0, eventos_previos = cliente.conexiones, len(eventos)
            t0 = time.perf_counter()
            if a.modo == "rts":
                ser = cliente.tr.ser
                ser.dtr = False
                ser.rts = True   # EN a nivel bajo: reinicio
                time.sleep(0.2)
                ser.rts = False
            else:
                print(f"[ciclo {k}] Desenchufe el cable USB del ESP32-S3, espere 3 s y vuelva a enchufarlo.")
            limite = t0 + a.espera
            while cliente.conexiones == n0 and time.perf_counter() < limite:
                # Un reinicio sin desconexión USB solo se detecta cuando el dispositivo responde:
                # se le interroga periódicamente (PING), como haría la aplicación al inferir.
                try:
                    cliente.ping(timeout=0.5)
                except Exception:  # noqa: BLE001 - se espera DispositivoReiniciado o Desconectado
                    pass
                cambio.wait(0.2)
                cambio.clear()
            t_hola = time.perf_counter()
            nuevos = eventos[eventos_previos:]
            t_desc = next((e["t"] for e in nuevos if e["estado"].startswith(("desconectado",
                                                                                "dispositivo reiniciado"))), None)
            t_reab = next((e["t"] for e in nuevos if e["estado"] == "reconectado"), None)
            fila = {"ciclo": k, "modo": a.modo, "reconectado": cliente.conexiones > n0,
                    "s_hasta_detectar": None if t_desc is None else round(t_desc - t0, 3),
                    "s_hasta_reabrir": None if t_reab is None else round(t_reab - t0, 3),
                    "s_hasta_hola": round(t_hola - t0, 3) if cliente.conexiones > n0 else None,
                    "estados": [e["estado"] for e in nuevos], "uptime_antes_us": uptime0}
            if fila["reconectado"]:
                fila["uptime_despues_us"] = cliente.telemetria().get("uptime_us")
                fila["dispositivo_reiniciado"] = (fila["uptime_despues_us"] is not None and uptime0 is not None
                                                  and fila["uptime_despues_us"] < uptime0)
                r = motor.inferir(x, "observacion")
                fila |= {"salida": r.salida.reshape(-1).tolist(),
                         "salida_identica": bool(np.array_equal(r.salida, ref)),
                         "reconfigurado": motor.preparado is not preparado_antes,
                         "modelo_preparado": (motor.preparado or {}).get("modelo"),
                         "arena_bytes": (r.memoria or {}).get("arena_bytes")}
            print(json.dumps(fila, ensure_ascii=False))
            filas.append(fila)
            if not fila["reconectado"]:
                break
        resumen = {"reintentos_fragmento_host": cliente.reintentos,
                   "reinicios_detectados_por_sesion": cliente.reinicios_detectados,
                   "decodificador_host": vars(cliente.dec.stats).copy(), "identidad": dict(cliente.identidad)}
    finally:
        cliente.cerrar()
    ok = bool(filas) and all(f["reconectado"] and f.get("salida_identica") for f in filas)
    (a.salida / "reconexion.json").write_text(json.dumps({
        "fecha_utc": datetime.now(timezone.utc).isoformat(), "puerto": a.puerto, "modo": a.modo,
        "modelo": MODELO, "imagen": im["ruta"], "referencia": ref.reshape(-1).tolist(), "ciclos": filas,
        "correcto": ok, **resumen,
        "nota": "modo rts: reinicio del chip por RTS (reenumeración USB), no desconexión del cable"
        if a.modo == "rts" else "modo manual: desconexión física del cable"}, indent=1, ensure_ascii=False,
        default=str), encoding="utf-8")
    print(f"{'correcto' if ok else 'FALLO'}: {sum(f['reconectado'] for f in filas)}/{len(filas)} reconexiones")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(principal())
