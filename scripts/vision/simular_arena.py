"""Simula asignación estática de activaciones con vidas inclusivas por paso."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import platform
from collections import Counter
from dataclasses import dataclass
from itertools import combinations
from pathlib import Path

import networkx as nx
import ortools
from ortools.sat.python import cp_model


@dataclass(frozen=True)
class Tensor:
    nombre: str
    inicio: int
    fin: int
    bytes: int


def leer(ruta):
    with ruta.open(encoding="utf-8-sig", newline="") as archivo:
        filas = list(csv.DictReader(archivo))
    tensores = []
    nombres = set()
    for f in filas:
        if f["tensor"] in nombres:
            raise ValueError(f"Tensor duplicado: {f['tensor']}")
        nombres.add(f["tensor"])
        if f["clase"] in {"constante", "inicializador"}:
            continue
        if f["clase"] not in {"activación", "entrada"}:
            raise ValueError(f"Clase desconocida: {f['clase']}")
        t = Tensor(f["tensor"], int(f["productor"]), int(f["ultimo_uso"]), int(f["bytes"]))
        consumidores = json.loads(f["consumidores"])
        if t.bytes < 0 or t.inicio < 0 or t.fin < t.inicio:
            raise ValueError(f"Vida o tamaño inválido: {t}")
        if consumidores and (min(consumidores) < t.inicio or max(consumidores) != t.fin):
            raise ValueError(f"Consumidores y vida incompatibles: {t}")
        if t.bytes:
            tensores.append(t)
    if not tensores:
        raise ValueError("Se requiere al menos una entrada o activación con datos")
    return tensores


def alinear(n, unidad):
    if unidad < 1:
        raise ValueError("La alineación debe ser positiva")
    return ((n + unidad - 1) // unidad) * unidad


def coexisten(a, b):
    return max(a.inicio, b.inicio) <= min(a.fin, b.fin)


def volumen(tensores, unidad):
    eventos = Counter()
    for t in tensores:
        eventos[t.inicio] += alinear(t.bytes, unidad)
        eventos[t.fin + 1] -= alinear(t.bytes, unidad)
    total = pico = 0
    for paso in sorted(eventos):
        total += eventos[paso]
        pico = max(pico, total)
    return pico


def verificar(tensores, offsets, unidad):
    if set(tensores) != set(offsets):
        raise ValueError("El plan debe contener exactamente las reservas solicitadas")
    for t in tensores:
        if offsets[t] < 0 or offsets[t] % unidad:
            raise ValueError(f"Offset inválido: {t}")
    for a, b in combinations(tensores, 2):
        if coexisten(a, b) and max(offsets[a], offsets[b]) < min(
            offsets[a] + alinear(a.bytes, unidad), offsets[b] + alinear(b.bytes, unidad)
        ):
            raise ValueError(f"Solapamiento: {a.nombre}, {b.nombre}")
    return max((offsets[t] + alinear(t.bytes, unidad) for t in tensores), default=0)


def colocar(orden, unidad, reutilizar=True):
    offsets = {}
    final = 0
    for t in orden:
        ancho = alinear(t.bytes, unidad)
        posicion = final
        if reutilizar:
            posicion = 0
            ocupados = sorted((p, p + alinear(s.bytes, unidad))
                              for s, p in offsets.items() if coexisten(t, s))
            for izquierda, derecha in ocupados:
                if posicion + ancho <= izquierda:
                    break
                posicion = max(posicion, derecha)
        offsets[t] = posicion
        final = max(final, posicion + ancho)
    return offsets


def conflictos(tensores):
    grafo = nx.Graph()
    grafo.add_nodes_from(tensores)
    grafo.add_edges_from((a, b) for a, b in combinations(tensores, 2) if coexisten(a, b))
    return grafo


def resolver(grafo, unidad, guia, limite):
    tensores = list(grafo.nodes)
    modelo = cp_model.CpModel()
    superior = verificar(tensores, guia, unidad) // unidad
    inferior = volumen(tensores, unidad) // unidad
    ancho = {t: alinear(t.bytes, unidad) // unidad for t in tensores}
    offset = {t: modelo.new_int_var(0, superior - ancho[t], f"o{i}")
              for i, t in enumerate(tensores)}
    arena = modelo.new_int_var(inferior, superior, "arena")
    for t in tensores:
        modelo.add(offset[t] + ancho[t] <= arena)
        modelo.add_hint(offset[t], guia[t] // unidad)
    modelo.add_hint(arena, superior)
    for a, b in grafo.edges:
        orden = modelo.new_bool_var("")
        modelo.add(offset[a] + ancho[a] <= offset[b]).only_enforce_if(orden)
        modelo.add(offset[b] + ancho[b] <= offset[a]).only_enforce_if(orden.Not())
        modelo.add_hint(orden, int(guia[a] < guia[b]))
    modelo.minimize(arena)
    solver = cp_model.CpSolver()
    solver.parameters.max_deterministic_time = limite
    solver.parameters.num_search_workers = 1
    solver.parameters.random_seed = 42
    estado = solver.solve(modelo)
    nombre = solver.status_name(estado)
    plan = None
    if estado in {cp_model.OPTIMAL, cp_model.FEASIBLE}:
        plan = {t: solver.value(o) * unidad for t, o in offset.items()}
    cota = max(inferior, math.ceil(solver.best_objective_bound)) * unidad
    return plan, nombre, cota, solver.response_stats()


def csv_guardar(ruta, filas):
    with ruta.open("w", encoding="utf-8", newline="") as f:
        tabla = csv.DictWriter(f, fieldnames=filas[0])
        tabla.writeheader()
        tabla.writerows(filas)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tensores", type=Path)
    parser.add_argument("destino", type=Path)
    parser.add_argument("--alineacion", type=int, default=16)
    parser.add_argument("--limite", type=float, default=10.0,
                        help="Presupuesto en unidades de tiempo determinista del solver")
    args = parser.parse_args()
    if args.limite <= 0:
        parser.error("El límite debe ser positivo")
    ts = leer(args.tensores)
    u = args.alineacion
    cronologico = sorted(ts, key=lambda t: (t.inicio, -t.bytes, t.nombre))
    tamano = sorted(ts, key=lambda t: (-alinear(t.bytes, u), t.inicio, t.nombre))
    planes = {
        "sin_reuso": colocar(cronologico, u, reutilizar=False),
        "intervalos_cronologicos": colocar(cronologico, u),
        "greedy_por_tamano": colocar(tamano, u),
    }
    mejor = min(planes.values(), key=lambda p: verificar(ts, p, u))
    grafo = conflictos(ts)
    plan_cp, estado, cota, log = resolver(grafo, u, mejor, args.limite)
    if plan_cp is not None:
        planes["cp_sat"] = plan_cp
    resumen, ubicaciones = [], []
    cota_volumen = volumen(ts, u)
    referencia = verificar(ts, planes["sin_reuso"], u)
    for metodo, plan in planes.items():
        arena = verificar(ts, plan, u)
        resumen.append(dict(metodo=metodo, arena_B=arena, ahorro_vs_sin_reuso_B=referencia-arena,
                            exceso_sobre_cota_B=arena-cota_volumen))
        for t, desplazamiento in plan.items():
            ubicaciones.append(dict(metodo=metodo, tensor=t.nombre, inicio=t.inicio, fin=t.fin,
                                    bytes=t.bytes, reservados_B=alinear(t.bytes, u), offset_B=desplazamiento))
    destino = args.destino
    destino.mkdir(parents=True, exist_ok=True)
    csv_guardar(destino / "resumen.csv", resumen)
    csv_guardar(destino / "offsets.csv", ubicaciones)
    (destino / "solver.txt").write_text(log, encoding="utf-8")
    metadatos = dict(python=platform.python_version(), ortools=ortools.__version__, networkx=nx.__version__,
                     pares_en_conflicto=grafo.number_of_edges(),
                     hash_csv=hashlib.sha256(args.tensores.read_bytes()).hexdigest(),
                     alineacion_B=u, tensores=len(ts), pico_logico_B=volumen(ts,1),
                     cota_volumen_alineado_B=cota_volumen, estado_cp_sat=estado,
                     cota_cp_sat_B=cota, limite_determinista=args.limite)
    (destino / "configuracion.json").write_text(json.dumps(metadatos, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(metadatos, ensure_ascii=False))
    print(resumen)


if __name__ == "__main__":
    main()
