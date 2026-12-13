"""Compara los motores del firmware detector cuadro a cuadro.

Lee <resultados>/<motor>-<detector>-<envío>/verificacion-gui.json, toma TFLM + ESP-NN como
referencia y comprueba, para cada motor Rust, que el CRC32 de la entrada del modelo, los SHA-256
de las salidas, el conteo y las cajas coincidan. Escribe comparacion-motores.csv y
resumen-motores.json en <resultados>.
"""
import argparse
import csv
import json
import statistics
from pathlib import Path

REFERENCIA = "tflm-esp-nn"
MOTORES = [REFERENCIA, "rust-equivalente", "rust-optimizado"]
DETECTORES = {"swift": "swift-yolo-person-192", "tinyengine": "tinyengine-detection"}


def cargar(carpeta):
    datos = json.loads((carpeta / "verificacion-gui.json").read_text(encoding="utf-8"))
    return {d["resultado"]["indice"]: d["resultado"] for d in datos}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("resultados", type=Path)
    ap.add_argument("--envio", default="reducido")
    a = ap.parse_args()
    filas, resumen, fallos = [], {}, []
    for corto, modelo in DETECTORES.items():
        por_motor = {}
        for motor in MOTORES:
            carpeta = a.resultados / f"{motor}-{corto}-{a.envio}"
            if carpeta.exists():
                por_motor[motor] = cargar(carpeta)
        if REFERENCIA not in por_motor:
            continue
        ref = por_motor[REFERENCIA]
        resumen[modelo] = {}
        for motor, res in por_motor.items():
            inferencia = [r["inferencia_us"] / 1e3 for r in res.values()]
            resumen[modelo][motor] = {
                "cuadros": sorted(res),
                "personas": [res[i]["personas"] for i in sorted(res)],
                "inferencia_ms_mediana": statistics.median(inferencia),
                "postproceso_ms_mediana": statistics.median(r["postproceso_us"] / 1e3 for r in res.values()),
                "total_host_ms_mediana": statistics.median(r["total_host_ms"] for r in res.values()),
                "arena_bytes": sorted({r["arena_bytes"] for r in res.values()}),
                "cociente_inferencia_motor_tflm": (statistics.median(inferencia)
                                                 / resumen[modelo][REFERENCIA]["inferencia_ms_mediana"]
                                                 if motor != REFERENCIA else 1.0),
            }
            for i, r in sorted(res.items()):
                q = ref.get(i)
                iguales = {
                    "crc_entrada": q is not None and r["crc32_entrada_modelo"] == q["crc32_entrada_modelo"],
                    "salidas_sha256": q is not None and r["salidas_sha256"] == q["salidas_sha256"],
                    "personas": q is not None and r["personas"] == q["personas"],
                    "cajas": q is not None and r["cajas"] == q["cajas"],
                }
                if motor != REFERENCIA and not all(iguales.values()):
                    fallos.append(f"{modelo} {motor} cuadro {i}: {iguales}")
                filas.append({"modelo": modelo, "motor": motor, "cuadro": i, "personas": r["personas"],
                              "inferencia_ms": r["inferencia_us"] / 1e3,
                              "postproceso_ms": r["postproceso_us"] / 1e3,
                              "preprocesado_ms": r["preprocesado_us"] / 1e3,
                              "total_host_ms": round(r["total_host_ms"], 3),
                              "arena_bytes": r["arena_bytes"],
                              **{f"igual_{k}": v for k, v in iguales.items()}})
    with open(a.resultados / "comparacion-motores.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)
    resumen["fallos"] = fallos
    (a.resultados / "resumen-motores.json").write_text(json.dumps(resumen, indent=2, ensure_ascii=False),
                                                         encoding="utf-8")
    print(json.dumps(resumen, indent=2, ensure_ascii=False))
    return 1 if fallos else 0


if __name__ == "__main__":
    raise SystemExit(main())
