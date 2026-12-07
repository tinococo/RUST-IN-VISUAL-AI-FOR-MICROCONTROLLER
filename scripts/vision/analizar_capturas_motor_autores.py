"""Extrae de las capturas brutas las cabeceras de flash, las latencias y STACK_PEAK; resume por arranque.

Uso: python analizar_capturas_motor_autores.py <dir> A1 A2 A3 A4 B1 B2 B3 B4 > resumen-capturas.json
Salida JSON por stdout.
"""
import json
import re
import statistics as st
import sys
from pathlib import Path

d = Path(sys.argv[1])
res = {}
for nombre in sys.argv[2:]:
    t = (d / f"{nombre}.raw.txt").read_bytes().decode("utf-8", "replace")
    inf = [int(x) for x in re.findall(r"Inference done in (\d+) ms", t)]
    pk = [int(x) for x in re.findall(r"STACK_PEAK:(\d+)", t)]
    tot = sorted(set(int(x) for x in re.findall(r"STACK_TOTAL:(\d+)", t)))
    cab = [l.strip() for l in t.splitlines()
           if re.search(r"mode:|SPI Speed|SPI Mode|SPI Flash Size|ESP-ROM|rst:|boot:0x|clock div|esp-hal|ESP-IDF", l)]
    r = {"n_inferencias": len(inf), "latencias_ms": inf, "stack_peak": sorted(set(pk)),
         "stack_total": tot, "cabecera": cab,
         "analysis_done": "ANALYSIS_DONE" in t, "power_start": "POWER_MEASUREMENT_START" in t,
         "panico": bool(re.search(r"panic|Exception|Guru|abort", t, re.I))}
    # Todas las capturas terminan en la iteración 50 (ANALYSIS_DONE): se numera hacia atrás,
    # porque en algunos arranques se perdió el principio de la salida.
    iters = list(range(51 - len(inf), 51))
    r["iteraciones"] = iters
    v = [x for i, x in zip(iters, inf) if 2 <= i <= 50]
    if v:
        med = st.median(v)
        r.update({"iter_2_50_n": len(v), "mediana": med, "min": min(v), "max": max(v),
                  "media": round(st.mean(v), 3), "dispersion_rel": round((max(v) - min(v)) / med, 5),
                  "iter1": inf[0] if iters[0] == 1 else None})
    res[nombre] = r
print(json.dumps(res, ensure_ascii=False, indent=1))
