"""Prepara los lotes de F1 (protocolo del PR #71) para embeberlos con .incbin.

Uso:
    python preparar_lotes.py --tensores <dir tensores/> --salida <dir fuera del repositorio>

<dir tensores/> es results/protocolos/protocolo-experimentos-fisicos/tensores (rama
investigacion/protocolo-experimentos-fisicos). Para cada modelo concatena los 32
casos en el orden de casos.csv y escribe:
- <modelo>_entradas.bin y <modelo>_salidas.bin: lote crudo (int8);
- <modelo>_casos.txt: una línea por caso, "orden,caso,sha256_entrada,sha256_salida",
  que el firmware usa para verificar la entrada que carga.
Comprueba el SHA-256 de cada caso contra casos.csv y el de cada lote contra
procedencia.json; aborta ante cualquier diferencia. Equivale a
`tensores_referencia_fisicos.py --lote`, sin regenerar los tensores.

--modelos (Fase I de 1chan) elige los modelos; por defecto, los 3 del PR #71.
Con --tensores results/fases/fase1/mcu-fase1-1chan/tensores --modelos <...> prepara los
lotes de la lista de modelos de ese directorio.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path

MODELOS = ["mcunet-in0", "micronets-vww2-oficial", "person-detect-tflm"]


def sha(b):
    return hashlib.sha256(b).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tensores", required=True, type=Path)
    ap.add_argument("--salida", required=True, type=Path)
    ap.add_argument("--modelos", nargs="+", default=MODELOS)
    a = ap.parse_args()
    proc = json.loads((a.tensores / "procedencia.json").read_text(encoding="utf-8"))
    a.salida.mkdir(parents=True, exist_ok=True)
    resumen = {}
    for m in a.modelos:
        filas = list(csv.DictReader(open(a.tensores / m / "casos.csv", encoding="utf-8")))
        filas.sort(key=lambda f: int(f["orden"]))
        ent, sal, lineas = bytearray(), bytearray(), []
        for f in filas:
            e = (a.tensores / m / f["caso"] / "entrada.bin").read_bytes()
            s = (a.tensores / m / f["caso"] / "salida_tflite.bin").read_bytes()
            assert sha(e) == f["sha256_entrada"], (m, f["caso"], "entrada")
            assert sha(s) == f["sha256_salida"], (m, f["caso"], "salida")
            ent += e
            sal += s
            lineas.append(f"{f['orden']},{f['caso']},{f['sha256_entrada']},{f['sha256_salida']}")
        pm = proc["modelos"][m]
        assert sha(ent) == pm["sha256_lote_entradas"] and len(ent) == pm["bytes_lote_entradas"], (m, "lote entradas")
        assert sha(sal) == pm["sha256_lote_salidas"] and len(sal) == pm["bytes_lote_salidas"], (m, "lote salidas")
        (a.salida / f"{m}_entradas.bin").write_bytes(ent)
        (a.salida / f"{m}_salidas.bin").write_bytes(sal)
        (a.salida / f"{m}_casos.txt").write_bytes(("\n".join(lineas) + "\n").encode("ascii"))
        resumen[m] = dict(casos=len(filas), sha256_lote_entradas=sha(ent), sha256_lote_salidas=sha(sal),
                          sha256_casos_txt=sha((a.salida / f"{m}_casos.txt").read_bytes()))
    print(json.dumps(resumen, indent=1))


if __name__ == "__main__":
    main()
