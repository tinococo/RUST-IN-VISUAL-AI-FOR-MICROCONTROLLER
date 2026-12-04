"""Contrasta los picos simulados con la memoria pico publicada por TinyEngine.

Fuente de publicado_tinyengine.csv: tabla «Peak Memory (SRAM)» del README de
mit-han-lab/tinyengine@47bb283ce9d7e33c6fea623b3792726046dc9cfa, medida por sus
autores en STM32H743 (512 KB SRAM). La unidad kB del README no especifica si
es 1000 o 1024 B; aquí se usa 1000 B. Uso: python contrastar_tinyengine.py
"""
import csv
import json
from pathlib import Path

DIR = Path(__file__).resolve().parent
filas = []
for p in csv.DictReader(open(DIR / "publicado_tinyengine.csv", encoding="utf-8")):
    r = json.loads((DIR / p["modelo_analizado"] / "resumen.json").read_text(encoding="utf-8"))
    kb = lambda b: round(b / 1000, 1)
    te = float(p["TinyEngine_kB"])
    filas.append(dict(
        modelo=p["net_id_publicado"], pico_logico_kB=kb(r["pico_logico_B"]), TFLM_publicado_kB=p["TFLM_kB"],
        pico_pad_y_dw_kB=kb(r["pico_pad_y_dw_B"]), TinyEngine_publicado_kB=p["TinyEngine_kB"],
        simulado_sobre_TinyEngine=round(r["pico_pad_y_dw_B"] / 1000 / te, 3),
        operador_pico_base=r["operador_pico"]))
with open(DIR / "contraste_tinyengine.csv", "w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=filas[0])
    w.writeheader()
    w.writerows(filas)
for f in filas:
    print(" | ".join(str(v) for v in f.values()))
