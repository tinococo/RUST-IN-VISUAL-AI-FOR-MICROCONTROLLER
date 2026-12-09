"""Lista las reservas creadas durante la inferencia que siguen vivas en el pico global del heap.

Uso desde la raíz: python results/runtime/runtime-v8/memoria/vivos_en_pico.py

Reproduce el pico de `fases-traza.csv` a partir de `eventos.csv.gz` (tipo 1 reserva,
2 liberación, 3 salida FP32 que abarca un intervalo) y escribe `vivos_en_pico.csv`.
Complementa a `atribuir.py`: allí se agregan clases y aquí se identifica cada reserva.
"""
import csv
import gzip
from pathlib import Path

DIR = Path(__file__).resolve().parent


def principal():
    fases = {r["fase"]: r for r in csv.DictReader((DIR / "fases-traza.csv").open(encoding="utf-8"))}
    base = int(fases["inferencia"]["heap_inicio_B"])
    pico_esperado = int(fases["inferencia"]["heap_pico_B"])
    vivas = {}          # dirección -> generación viva en esa dirección
    gen = []            # generación -> [bytes, nodo_creador, nodo_salida, nodo_liberacion]
    liberado_base = 0   # bytes de la base liberados durante la inferencia
    pico, instante = base, None
    with gzip.open(DIR / "eventos.csv.gz", "rt", encoding="utf-8") as f:
        for n, ev in enumerate(csv.DictReader(f)):
            tipo, ptr, tam, nodo = int(ev["tipo"]), int(ev["direccion"]), int(ev["bytes"]), ev["nodo"]
            if tipo == 1:
                vivas[ptr] = len(gen)
                gen.append([tam, nodo, "", ""])
            elif tipo == 2:
                if ptr in vivas:
                    gen[vivas.pop(ptr)][3] = nodo
                else:
                    liberado_base += tam
            elif tipo == 3:
                for inicio, g in vivas.items():
                    if inicio <= ptr and ptr + tam <= inicio + gen[g][0] and not gen[g][2]:
                        gen[g][2] = nodo
            total = base - liberado_base + sum(gen[g][0] for g in vivas.values())
            if total > pico:
                pico = total
                instante = (n, nodo, liberado_base, dict(vivas))
    assert pico == pico_esperado, (pico, pico_esperado)
    n, nodo, lib, foto = instante
    # La etiqueta de salida se asigna con todo el log: el evento tipo 3 de un nodo
    # se registra al terminar el nodo, después del instante del pico.
    filas = sorted(({"direccion": hex(k), "bytes": gen[g][0], "nodo_creador": gen[g][1],
                     "expuesta_como_salida_de": gen[g][2],
                     "liberada_en": gen[g][3] or "viva_al_final"} for k, g in foto.items()),
                   key=lambda r: -r["bytes"])
    with (DIR / "vivos_en_pico.csv").open("w", encoding="utf-8", newline="") as f:
        escritor = csv.DictWriter(f, fieldnames=filas[0])
        escritor.writeheader()
        escritor.writerows(filas)
    print(f"PICO_B={pico} evento={n} nodo={nodo} base={base} liberado_base={lib} "
          f"reservas_vivas_de_inferencia={len(filas)} bytes={sum(r['bytes'] for r in filas)}")
    for r in filas[:8]:
        print(r)
    contrafactual(base, gen)


def contrafactual(base, gen):
    """Repite la traza omitiendo las reservas temporales de Pad.

    Temporal de Pad: creada y liberada dentro del mismo nodo `*.pad` sin exponerse
    como salida (el ArrayD que `Tensor::from_datum` copia). Es una simulación sobre
    la secuencia registrada; no mide un runtime modificado, cuyo plan podría cambiar.
    """
    omitir = {i for i, (tam, creador, salida, libera) in enumerate(gen)
              if creador.endswith(".pad") and libera == creador and not salida}
    vivas, omitidas, g, total, pico, nodo_pico = {}, set(), 0, base, base, "entrada"
    with gzip.open(DIR / "eventos.csv.gz", "rt", encoding="utf-8") as f:
        for ev in csv.DictReader(f):
            tipo, ptr, tam = int(ev["tipo"]), int(ev["direccion"]), int(ev["bytes"])
            if tipo == 1:
                if g in omitir:
                    omitidas.add(ptr)
                else:
                    vivas[ptr] = tam
                    total += tam
                g += 1
            elif tipo == 2:
                if ptr in vivas:
                    total -= vivas.pop(ptr)
                elif ptr in omitidas:
                    omitidas.discard(ptr)
                else:
                    total -= tam  # liberación de un objeto de la base
            if total > pico:
                pico, nodo_pico = total, ev["nodo"]
    bytes_omitidos = sum(gen[i][0] for i in omitir)
    print(f"SIMULACION_SIN_TEMPORAL_PAD: reservas_omitidas={len(omitir)} bytes_omitidos={bytes_omitidos} "
          f"pico_simulado_B={pico} crecimiento_simulado_B={pico - base} nodo={nodo_pico}")


if __name__ == "__main__":
    principal()
