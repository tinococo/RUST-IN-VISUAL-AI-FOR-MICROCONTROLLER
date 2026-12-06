"""Resume las líneas NY,1,HEAP de F3 (protocolo del PR #71, §4.3) en CSV.

Uso:
    python scripts/vision/resumir_f3.py

Lee results/mcu-arena-tflm-esp32s3/f2/registros/<orden>-<config>__arranque<k>.txt,
las mismas capturas que F2. Solo las imágenes compiladas con el bloque F3 emiten HEAP.
Escribe en results/mcu-arena-tflm-esp32s3/f3/:
- heap.csv: una fila por línea HEAP (configuración, arranque, ciclo, modelo y etapa).
- diferencias.csv: por configuración, arranque, ciclo y modelo, las diferencias de heap
  libre interno y en PSRAM entre etapas (antes → tras_constructor → tras_allocate →
  tras_invoke) y la marca de agua mínima de la pila.
- doble_nucleo.csv: la reserva de esp_nn_dual_core_enable() (antes/tras_doble_nucleo).
H3a se acepta en una configuración si todas sus diferencias son 0 B. Se refuta con una
diferencia que se repita en 3 arranques.
"""
import csv
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
RES = RAIZ / "results/mcu-arena-tflm-esp32s3"
LINEA = re.compile(r"NY,1,HEAP,(.*)$")
ETAPAS = ("antes", "tras_constructor", "tras_allocate", "tras_invoke")


def campos(resto):
    d = {}
    for par in resto.strip().split(","):
        if "=" in par:
            k, v = par.split("=", 1)
            d[k] = v
    return d


def escribir(ruta, filas):
    if not filas:
        return
    ruta.parent.mkdir(parents=True, exist_ok=True)
    claves = list(dict.fromkeys(k for f in filas for k in f))
    with open(ruta, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=claves)
        w.writeheader()
        w.writerows(filas)


def main():
    filas = []
    for ruta in sorted((RES / "f2" / "registros").glob("*__arranque*.txt")):
        config, arranque = ruta.stem.split("__")
        for linea in ruta.read_text(encoding="utf-8", errors="replace").splitlines():
            m = LINEA.search(linea)
            if m:
                d = campos(m.group(1))
                filas.append(dict(config=config, arranque=arranque, **d))
    escribir(RES / "f3" / "heap.csv", filas)

    grupos = {}
    for f in filas:
        if f["modelo"] == "-":
            continue
        grupos.setdefault((f["config"], f["arranque"], f["ciclo"], f["modelo"]), {})[f["etapa"]] = f
    dif = []
    for (c, a, ciclo, m), e in sorted(grupos.items()):
        if not all(x in e for x in ETAPAS):
            continue
        fila = dict(config=c, arranque=a, ciclo=ciclo, modelo=m)
        for x, y in zip(ETAPAS, ETAPAS[1:]):
            for mem in ("interna", "psram"):
                fila[f"d_{mem}_{x}__{y}_B"] = int(e[y][f"libre_{mem}_B"]) - int(e[x][f"libre_{mem}_B"])
        fila["d_interna_total_B"] = int(e["tras_invoke"]["libre_interna_B"]) - int(e["antes"]["libre_interna_B"])
        fila["d_psram_total_B"] = int(e["tras_invoke"]["libre_psram_B"]) - int(e["antes"]["libre_psram_B"])
        fila["pila_libre_min_B"] = min(int(e[x]["pila_libre_min_B"]) for x in ETAPAS)
        fila["minima_interna_B"] = e["tras_invoke"]["minima_interna_B"]
        dif.append(fila)
    escribir(RES / "f3" / "diferencias.csv", dif)

    dn = {}
    for f in filas:
        if f["etapa"] in ("antes_doble_nucleo", "tras_doble_nucleo"):
            dn.setdefault((f["config"], f["arranque"]), {})[f["etapa"]] = f
    filas_dn = []
    for (c, a), e in sorted(dn.items()):
        if len(e) == 2:
            filas_dn.append(dict(config=c, arranque=a,
                                 reserva_interna_B=int(e["antes_doble_nucleo"]["libre_interna_B"])
                                 - int(e["tras_doble_nucleo"]["libre_interna_B"]),
                                 reserva_psram_B=int(e["antes_doble_nucleo"]["libre_psram_B"])
                                 - int(e["tras_doble_nucleo"]["libre_psram_B"])))
    escribir(RES / "f3" / "doble_nucleo.csv", filas_dn)
    print(f"HEAP: {len(filas)} líneas; diferencias: {len(dif)} grupos; doble núcleo: {len(filas_dn)}")


if __name__ == "__main__":
    main()
