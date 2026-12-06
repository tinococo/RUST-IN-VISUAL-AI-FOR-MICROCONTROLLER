r"""Experimento controlado sobre la pérdida de tramas host → dispositivo en el USB-Serial-JTAG.

Hipótesis (2026-12-06): en la etapa 1, los bytes alterados al inicio de las tramas perdidas
eran paquetes de transferencias de control USB con su CRC16 válido (`SET_LINE_CODING`,
`GET_LINE_CODING`, `SET_CONTROL_LINE_STATE`, datos de line coding y paquetes de longitud cero).
El host los generaba sin querer: `TransporteSerie.leer()` asignaba `ser.timeout` en cada
lectura, y pyserial 3.5 en Windows llama entonces a `SetCommState`.

Condiciones, intercaladas por rondas en orden aleatorio con semilla:

| Condición | Modo | Reconfiguración del puerto durante la ráfaga |
|---|---|---|
| `A_lectura_reconfigura_rafaga` | ráfaga | `leer()` asigna el timeout en cada llamada (comportamiento anterior) |
| `B_sin_reconfigurar_rafaga` | ráfaga | ninguna |
| `C_inyeccion_setcommstate_rafaga` | ráfaga | un hilo llama a `_reconfigure_port()` (SetCommState) cada `--periodo-ms` |
| `D_inyeccion_clrdtr_rafaga` | ráfaga | un hilo asigna `dtr = False` (EscapeCommFunction CLRDTR) cada `--periodo-ms` |
| `E_lectura_reconfigura_parada` | parada y espera | como A |
| `F_sin_reconfigurar_parada` | parada y espera | ninguna |
| `G_inyeccion_setcommstate_parada` | parada y espera | como C |

En `rafaga` solo la última trama pide ACK. En `parada_y_espera` cada trama pide ACK y **no se
reenvía**: una trama perdida cuenta como ACK ausente. Las tramas son `SUMIDERO` (el dispositivo
las descarta tras comprobar el CRC). Se miden los contadores del decodificador del dispositivo
(`TELEMETRIA`) antes y después de cada ráfaga.

Uso, desde `lab/` y con COM12 libre y reservado:

    ..\..\.lab-venv\Scripts\python.exe -m neuroyams_lab.experimento_usb --puerto COM12 ^
        --salida D:\investigacion\NEUROYAMS-LAB\lab-ejecuciones\esp32s3\usb\<dir> --rondas 10

Este experimento no cambia el protocolo: la aplicación sigue exigiendo ACK por fragmento y CRC.
"""
from __future__ import annotations

import argparse
import csv
import json
import platform
import random
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

from .cliente import Cliente
from .protocolo import Bandera, Tipo
from .transporte import TransporteSerie, detectar_puertos

CONDICIONES: dict[str, tuple[str, bool, str | None]] = {
    "A_lectura_reconfigura_rafaga": ("rafaga", True, None),
    "B_sin_reconfigurar_rafaga": ("rafaga", False, None),
    "C_inyeccion_setcommstate_rafaga": ("rafaga", False, "setcommstate"),
    "D_inyeccion_clrdtr_rafaga": ("rafaga", False, "clrdtr"),
    "E_lectura_reconfigura_parada": ("parada_y_espera", True, None),
    "F_sin_reconfigurar_parada": ("parada_y_espera", False, None),
    "G_inyeccion_setcommstate_parada": ("parada_y_espera", False, "setcommstate"),
}

def crc16_usb(datos: bytes) -> int:
    """CRC-16/USB de un paquete DATA (polinomio 0x8005 reflejado, inicial y XOR final 0xFFFF)."""
    c = 0xFFFF
    for b in datos:
        c ^= b
        for _ in range(8):
            c = (c >> 1) ^ 0xA001 if c & 1 else c >> 1
    return c ^ 0xFFFF


PETICIONES_CDC = {0x20: "SET_LINE_CODING", 0x21: "GET_LINE_CODING", 0x22: "SET_CONTROL_LINE_STATE"}


def clasificar_prefijo(b: bytes) -> tuple[str | None, int]:
    """Busca al inicio de `b` un paquete DATA de USB completo: k bytes y su CRC16 (k ≤ 10).

    Devuelve la descripción y los bytes que ocupa con el CRC, o `(None, 0)` si no hay
    ninguno. Un paquete de longitud cero se reconoce por su CRC `00 00`.
    """
    for k in range(10, -1, -1):
        if len(b) < k + 2 or crc16_usb(b[:k]).to_bytes(2, "little") != b[k:k + 2]:
            continue
        d = b[:k]
        if k == 8:
            req = PETICIONES_CDC.get(d[1], f"bRequest=0x{d[1]:02x}")
            return f"SETUP {req} (bmRequestType=0x{d[0]:02x})", 10
        if k == 7:
            return f"DATOS line coding {int.from_bytes(d[:4], 'little')} baudios", 9
        if k == 0:
            return "paquete de longitud cero (fase de estado)", 2
        return f"DATOS {k} B", k + 2
    return None, 0


CONTADORES = ("tramas_rx", "tramas_perdidas", "errores_crc", "cabeceras_invalidas",
              "timeouts", "bytes_consola", "bytes_rx")


def _inyector(ser, tipo: str, periodo_s: float, parar: threading.Event, cuenta: list[int]):
    while not parar.is_set():
        if tipo == "setcommstate":
            ser._reconfigure_port()  # GetCommState + SetCommState (pyserial 3.5, Windows)
        elif tipo == "clrdtr":
            ser.dtr = False  # EscapeCommFunction(CLRDTR); RTS sigue en False: no reinicia
        cuenta[0] += 1
        parar.wait(periodo_s)


def rafaga(c: Cliente, tr: TransporteSerie, nombre: str, n_tramas: int, carga: bytes,
           periodo_s: float, timeout_ack_s: float) -> dict:
    modo, reconf, iny = CONDICIONES[nombre]
    antes = c.telemetria()
    r0 = tr.reconfiguraciones
    tr.reconfigurar_en_lectura = reconf
    parar, cuenta, hilo = threading.Event(), [0], None
    if iny:
        hilo = threading.Thread(target=_inyector, args=(tr.ser, iny, periodo_s, parar, cuenta),
                                daemon=True)
        hilo.start()
    acks_ausentes = 0
    t0 = time.perf_counter()
    try:
        for i in range(n_tramas):
            if modo == "parada_y_espera" or i == n_tramas - 1:
                try:
                    c._peticion(Tipo.SUMIDERO, carga, Bandera.REQUIERE_ACK, timeout=timeout_ack_s)
                except TimeoutError:
                    acks_ausentes += 1
            else:
                c._enviar(Tipo.SUMIDERO, carga)
        dt = time.perf_counter() - t0
    finally:
        parar.set()
        if hilo:
            hilo.join()
        tr.reconfigurar_en_lectura = False
    reconf_lectura = tr.reconfiguraciones - r0
    time.sleep(0.4)  # deja vencer el timeout de trama incompleta del dispositivo (250 ms)
    despues = c.telemetria()
    dif = {k: despues[k] - antes[k] for k in CONTADORES}
    # tramas_rx incluye la petición TELEMETRIA posterior
    recibidas = dif["tramas_rx"] - 1
    return {
        "condicion": nombre, "modo": modo, "reconfigura_en_lectura": reconf,
        "inyeccion": iny or "", "tramas_enviadas": n_tramas, "bytes_carga": len(carga),
        "sumidero_recibidas": recibidas, "tramas_no_recibidas": n_tramas - recibidas,
        "acks_ausentes": acks_ausentes,
        "operaciones_control_host": reconf_lectura + cuenta[0],
        "reconfiguraciones_lectura": reconf_lectura, "inyecciones": cuenta[0],
        "duracion_s": dt, "caudal_bytes_s": n_tramas * len(carga) / dt,
        **{f"disp_{k}": v for k, v in dif.items()},
    }


def resumir(filas: list[dict]) -> list[dict]:
    res = []
    for nombre in CONDICIONES:
        fs = [f for f in filas if f["condicion"] == nombre]
        if not fs:
            continue
        env = sum(f["tramas_enviadas"] for f in fs)
        noreci = sum(f["tramas_no_recibidas"] for f in fs)
        ops = sum(f["operaciones_control_host"] for f in fs)
        res.append({
            "condicion": nombre, "rafagas": len(fs), "tramas_enviadas": env,
            "tramas_no_recibidas": noreci, "tasa_no_recibidas": noreci / env,
            "rafagas_con_perdidas": sum(f["tramas_no_recibidas"] > 0 for f in fs),
            "acks_ausentes": sum(f["acks_ausentes"] for f in fs),
            "disp_tramas_perdidas": sum(f["disp_tramas_perdidas"] for f in fs),
            "disp_errores_crc": sum(f["disp_errores_crc"] for f in fs),
            "disp_cabeceras_invalidas": sum(f["disp_cabeceras_invalidas"] for f in fs),
            "disp_bytes_consola": sum(f["disp_bytes_consola"] for f in fs),
            "operaciones_control_host": ops,
            "no_recibidas_por_operacion": (noreci / ops) if ops else None,
            "caudal_kB_s_mediana": sorted(f["caudal_bytes_s"] for f in fs)[len(fs) // 2] / 1e3,
        })
    return res


def _escribir_csv(ruta: Path, filas: list[dict]):
    with open(ruta, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)


def principal(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--puerto", required=True)
    ap.add_argument("--salida", type=Path, required=True)
    ap.add_argument("--rondas", type=int, default=10)
    ap.add_argument("--tramas", type=int, default=50, help="tramas por ráfaga")
    ap.add_argument("--bytes", type=int, default=16384, help="bytes de carga por trama")
    ap.add_argument("--periodo-ms", type=float, default=10.0, help="periodo de inyección")
    ap.add_argument("--timeout-ack", type=float, default=1.0)
    ap.add_argument("--condiciones", nargs="*", default=list(CONDICIONES))
    ap.add_argument("--semilla", type=int, default=20261206)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # consola cp1252 de Windows
    a = ap.parse_args(argv)
    a.salida.mkdir(parents=True, exist_ok=True)
    import serial

    puerto = next((vars(p) for p in detectar_puertos() if p.dispositivo == a.puerto), None)
    tr = TransporteSerie(a.puerto)
    c = Cliente(tr, dir_sesion=None, reconectar=False)
    rng = random.Random(a.semilla)
    carga = random.Random(a.bytes).randbytes(a.bytes)
    filas, orden = [], []
    inicio = datetime.now(timezone.utc).isoformat()
    try:
        identidad = c.conectar()
        for r in range(a.rondas):
            conds = list(a.condiciones)
            rng.shuffle(conds)
            for nombre in conds:
                f = rafaga(c, tr, nombre, a.tramas, carga, a.periodo_ms / 1e3, a.timeout_ack)
                f["ronda"] = r
                filas.append(f)
                orden.append(nombre)
                print(f"ronda {r} {nombre:<34} no recibidas {f['tramas_no_recibidas']:>3}/"
                      f"{f['tramas_enviadas']} · ops control {f['operaciones_control_host']:>4} · "
                      f"crc {f['disp_errores_crc']} · perdidas {f['disp_tramas_perdidas']} · "
                      f"{f['caudal_bytes_s'] / 1e3:6.1f} kB/s", flush=True)
        stats_host = vars(c.dec.stats).copy()
    finally:
        c.cerrar()
    fin = datetime.now(timezone.utc).isoformat()
    _escribir_csv(a.salida / "rafagas.csv", filas)
    res = resumir(filas)
    _escribir_csv(a.salida / "resumen.csv", res)
    manifiesto = {
        "experimento": "experimento_usb", "inicio_utc": inicio, "fin_utc": fin,
        "argumentos": {k: (str(v) if isinstance(v, Path) else v) for k, v in vars(a).items()},
        "condiciones": {k: dict(zip(("modo", "reconfigura_en_lectura", "inyeccion"), v))
                        for k, v in CONDICIONES.items()},
        "orden": orden, "identidad": identidad, "puerto": puerto,
        "host": {"sistema": platform.platform(), "python": platform.python_version(),
                 "pyserial": serial.__version__},
        "estadisticas_decodificador_host": stats_host,
    }
    (a.salida / "manifiesto.json").write_text(json.dumps(manifiesto, indent=2, ensure_ascii=False),
                                              encoding="utf-8")
    print()
    for f in res:
        print(f"{f['condicion']:<34} {f['tramas_no_recibidas']:>4}/{f['tramas_enviadas']} "
              f"({100 * f['tasa_no_recibidas']:5.2f} %) · ops {f['operaciones_control_host']:>5} · "
              f"crc {f['disp_errores_crc']} · {f['caudal_kB_s_mediana']:6.1f} kB/s")
    return 0


if __name__ == "__main__":
    raise SystemExit(principal())
