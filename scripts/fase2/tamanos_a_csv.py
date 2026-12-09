"""Convierte la tabla de tamaños de `tabla_tamanos.py` (JSON) al CSV que lee `informe_fase3.py`.

Uso: python -I scripts/fase2/tamanos_a_csv.py <tamanos.json> <salida.csv>
Columnas: variante, text_bytes, rodata_bytes, data_bytes, bss_bytes,
text_rodata_bytes (flash) y data_bss_bytes (DRAM estática).
"""
import csv
import json
import sys

entrada, salida = sys.argv[1], sys.argv[2]
tabla = json.load(open(entrada, encoding="utf-8"))
with open(salida, "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh, lineterminator="\n")
    w.writerow(["variante", "text_bytes", "rodata_bytes", "data_bytes", "bss_bytes",
                "text_rodata_bytes", "data_bss_bytes"])
    for variante in sorted(tabla):
        t = tabla[variante]
        w.writerow([variante, t[".text"], t[".rodata"], t[".data"], t[".bss"],
                    t[".text"] + t[".rodata"], t[".data"] + t[".bss"]])
