"""Reconstruye vidas de reservas y clasifica las que poseen salidas FP32 o scratch MMM."""
import csv
import gzip
import shutil
import sys
from collections import Counter
from pathlib import Path


def leer(ruta):
    with ruta.open(encoding="utf-8", newline="") as archivo:
        return list(csv.DictReader(archivo))


def escribir(ruta, filas):
    with ruta.open("w", encoding="utf-8", newline="") as archivo:
        tabla = csv.DictWriter(archivo, filas[0].keys())
        tabla.writeheader()
        tabla.writerows(filas)


def analizar(destino):
    fases = leer(destino / "fases-traza.csv")
    inferencia = next(f for f in fases if f["fase"] == "inferencia")
    inicio = int(inferencia["heap_inicio_B"])
    datos = destino / "eventos.csv"
    if datos.exists():
        with datos.open("rb") as entrada, (destino / "eventos.csv.gz").open("wb") as salida:
            with gzip.GzipFile(filename="", mode="wb", fileobj=salida, mtime=0) as gz:
                shutil.copyfileobj(entrada, gz)
    with gzip.open(destino / "eventos.csv.gz", "rt", newline="") as archivo:
        eventos = list(csv.DictReader(archivo))
    # Cada reutilización de una dirección cuenta como una asignación independiente.
    reservas = {}
    activas = {}
    cambios = []
    for paso, evento in enumerate(eventos):
        tipo, ptr, cantidad = (int(evento[k]) for k in ("tipo", "direccion", "bytes"))
        nodo = evento["nodo"]
        if tipo == 1:
            assert ptr not in activas
            activas[ptr] = paso
            reservas[paso] = [cantidad, "resto", nodo]
            cambios.append((paso, paso, 1, nodo))
        elif tipo == 2:
            generacion = activas.pop(ptr, None)
            if generacion is not None:
                assert reservas[generacion][0] == cantidad
                if nodo == "liberar_scratch_mmm":
                    assert reservas[generacion][1] == "resto"
                    reservas[generacion][1] = "scratch_MMM"
            else:
                # Liberación de un objeto que ya existía al iniciar la traza.
                generacion = -1 - paso
                reservas[generacion] = [cantidad, "previo", nodo]
            cambios.append((paso, generacion, -1, nodo))
        elif tipo == 3:
            base = next((p for p, g in activas.items()
                         if p <= ptr and ptr + cantidad <= p + reservas[g][0]), None)
            if base is not None and cantidad:
                reservas[activas[base]][1] = "salida_FP32"
        else:
            raise ValueError(f"Evento desconocido {tipo}")
    categorias = Counter(previo=inicio, salida_FP32=0, scratch_MMM=0, resto=0)
    maximos = categorias.copy()
    pico = inicio
    pico_clases = categorias.copy()
    nodo_pico = "entrada"
    for paso, gen, signo, nodo in cambios:
        if nodo == "liberar_scratch_mmm":
            break
        cantidad, clase, _ = reservas[gen]
        categorias[clase] += signo * cantidad
        assert categorias[clase] >= 0
        maximos[clase] = max(maximos[clase], categorias[clase])
        total = sum(categorias.values())
        if total > pico:
            pico, pico_clases, nodo_pico = total, categorias.copy(), nodo
    assert pico == int(inferencia["heap_pico_B"])
    assert sum(categorias.values()) == int(inferencia["heap_fin_B"])
    f = next(f for f in fases if f["fase"] == "liberar_scratch_mmm")
    assert categorias["scratch_MMM"] == int(f["heap_inicio_B"]) - int(f["heap_fin_B"])
    escribir(destino / "atribucion.csv", [
        dict(clase=k, bytes_en_pico_global=pico_clases[k], pico_individual_B=maximos[k],
             bytes_al_final=categorias[k], nodo_pico_global=nodo_pico)
        for k in categorias])
    print(f"Heap pico {pico} B; {nodo_pico}; clases {dict(pico_clases)}; eventos {len(eventos)}")


if __name__ == "__main__":
    analizar(Path(sys.argv[1]))
