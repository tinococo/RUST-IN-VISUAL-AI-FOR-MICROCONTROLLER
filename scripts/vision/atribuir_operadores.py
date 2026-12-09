"""Atribuye las muestras de CPU a tipos de operador de Tract y las contrasta con el perfil
instrumentado.

Reglas de atribución (por muestra; la primera que se cumple):
1. «pila»: el marco más cercano a la hoja de la forma `<tract_*::X as tract_core::ops::EvalOp>::eval*`
   da el tipo de operador X.
2. «hoja»: la pila está truncada (no llega a ntdll) y la hoja (o el primer marco de usuario si la
   muestra está en el kernel de Windows) es un kernel de ensamblador de
   tract-linalg sin `.pdata`. `fma_mmm_*` → OptMatMul y `fma_sigmoid_*` → ElementWiseOp. Es una
   inferencia por el código fuente de Tract 0.21.20 (solo OptMatMul invoca los kernels MMM en
   este grafo y solo el Sigmoid del SiLU usa `fma_sigmoid`), no una observación del llamador.
3. «plan»: la pila pasa por `SimpleState` pero por ningún operador (planificación, gestión de
   valores y liberación entre nodos).
4. «fuera»: el resto (bucle de prueba, clonado de la entrada, sistema).

Entradas: <dir> de simbolizar_muestras.py (usa pilas.txt.gz) y, opcionalmente, el perfil
instrumentado (`tiempos.csv` y `grafo.csv` de results/runtime/runtime-v8/tract) para comparar.
Salidas: operadores.csv, operador_hojas.csv, llamadores_sistema.csv, kernel_por_operador.csv.
Uso: python -I scripts/vision/atribuir_operadores.py <dir> [<tiempos.csv> <grafo.csv>]
"""
import collections
import csv
import gzip
import math
import pathlib
import re
import statistics
import sys

ENVOLTORIO = re.compile(r"^(<?(alloc|core|std)::|__rust|<?&?\[|<alloc|<core|<std)")
PATRON_OP = re.compile(r"^<tract_\w+::(?:\w+::)*(\w+) as tract_core::ops::EvalOp>::eval")


def es_kernel(f):
    return f.startswith("[ntoskrnl") or re.match(r"^\[[^\]]+\.sys\]", f, re.I) is not None


def operador(marcos_hoja_a_raiz):
    for f in marcos_hoja_a_raiz:
        m = PATRON_OP.match(f)
        if m:
            return m.group(1), "pila"
    # Si la muestra cayó en el kernel de Windows (solo ETW), la regla de la hoja se aplica al
    # primer marco de usuario: p. ej. un fallo de página provocado por un kernel MMM.
    hoja = next((f for f in marcos_hoja_a_raiz if not es_kernel(f)), marcos_hoja_a_raiz[0])
    truncada = not marcos_hoja_a_raiz[-1].lower().startswith("[ntdll")
    if truncada and hoja.startswith("fma_mmm_"):
        return "OptMatMul", "hoja"
    if truncada and hoja.startswith("fma_sigmoid_"):
        return "ElementWiseOp", "hoja"
    if any("tract_core::plan::SimpleState" in f for f in marcos_hoja_a_raiz):
        return "(plan)", "plan"
    return "(fuera)", "fuera"


def main():
    d = pathlib.Path(sys.argv[1])
    ops, metodo = collections.Counter(), collections.Counter()
    hojas = collections.defaultdict(collections.Counter)
    # Para hojas del sistema (memcpy, heap, llamadas al sistema): primer marco de Tract o ndarray
    # que las provoca, saltando envoltorios de la biblioteca estándar.
    llamadores = collections.Counter()
    # Muestras en modo kernel (hoja en ntoskrnl o un controlador): solo existen en trazas ETW.
    kernel = collections.Counter()
    kernel_hojas = collections.defaultdict(collections.Counter)
    n = 0
    with gzip.open(d / "pilas.txt.gz", "rt", encoding="utf-8") as fh:
        for l in fh:
            pila, c = l.rstrip("\n").rsplit(" ", 1)
            c = int(c)
            marcos = list(reversed(pila.split(";")))
            op, met = operador(marcos)
            ops[op] += c
            metodo[(op, met)] += c
            hojas[op][marcos[0]] += c
            if es_kernel(marcos[0]):
                kernel[op] += c
                # Primer marco de usuario bajo el kernel: qué provocó la entrada al kernel.
                usuario = next((f for f in marcos if not es_kernel(f)), "?")
                kernel_hojas[op][(marcos[0], usuario)] += c
            if marcos[0].startswith("["):
                ll = next((f for f in marcos[1:] if not f.startswith("[") and not ENVOLTORIO.match(f)), "?")
                llamadores[(op, marcos[0], ll)] += c
            n += c
    instr = {}
    if len(sys.argv) == 4:
        tipo = {r["id"]: r["operador"] for r in csv.DictReader(open(sys.argv[3], encoding="utf-8"))}
        por_rep = collections.defaultdict(collections.Counter)
        for r in csv.DictReader(open(sys.argv[2], encoding="utf-8")):
            por_rep[r["repeticion"]][tipo[r["id"]]] += int(r["ns"])
        tipos = {t for c in por_rep.values() for t in c}
        tot = [sum(c.values()) for c in por_rep.values()]
        for t in tipos:
            # Fracción de la suma de intervalos de nodos, mediana entre repeticiones.
            instr[t] = statistics.median(c[t] / s for c, s in zip(por_rep.values(), tot))
    # Nombres del perfil instrumentado (etiquetas de Tract) frente a los tipos Rust del muestreo.
    equivalencia = {"OptMatMul": "OptMatMul", "OptMatMulPack": "OptMatMulPack", "Pad": "Pad",
                    "Resize": "Resize", "Softmax": "Softmax", "LazyIm2Col": "LazyIm2colSpec",
                    "OptMaxPool": "OptMaxPool", "MaxPool": "MaxPool", "TypedConcat": "Concat",
                    "OptBinUnicast": "OptBinUnicast", "ElementWiseOp": "Sigmoid"}
    with open(d / "operadores.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["operador", "muestras", "fraccion", "ic95_inf", "ic95_sup", "por_pila", "por_hoja",
                    "fraccion_instrumentada", "fraccion_kernel_del_operador"])
        # Denominador: muestras dentro de la inferencia (se excluye «(fuera)»: carga del modelo,
        # optimización, clonado de la entrada y bucle de prueba), para comparar fuentes con
        # ventanas de captura distintas (muestreador: solo el bucle; ETW: todo el proceso).
        n_inf = n - ops["(fuera)"]
        for op, c in ops.most_common():
            if op == "(fuera)":
                continue
            p = c / n_inf
            e = 1.96 * math.sqrt(p * (1 - p) / n_inf)
            fi = instr.get(equivalencia.get(op, op))
            w.writerow([op, c, f"{p:.4f}", f"{p - e:.4f}", f"{p + e:.4f}", metodo[(op, "pila")],
                        metodo[(op, "hoja")], "" if fi is None else f"{fi:.4f}", f"{kernel[op] / c:.4f}"])
    with open(d / "operador_hojas.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["operador", "hoja", "muestras", "fraccion_del_operador"])
        for op, c in ops.most_common():
            for h, k in hojas[op].most_common(8):
                w.writerow([op, h, k, f"{k / c:.4f}"])
    with open(d / "kernel_por_operador.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["operador", "hoja_kernel", "marco_usuario", "muestras"])
        for op in kernel:
            for (h, u), k in kernel_hojas[op].most_common(6):
                w.writerow([op, h, u, k])
    with open(d / "llamadores_sistema.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["operador", "hoja_sistema", "llamador", "muestras"])
        for (op, h, ll), c in llamadores.most_common():
            w.writerow([op, h, ll, c])
    print("n", n, "en_inferencia", n_inf)
    for op, c in ops.most_common(15):
        if op == "(fuera)":
            continue
        fi = instr.get(equivalencia.get(op, op))
        print(f"{op:16s} {c / n_inf:7.2%}  kernel={kernel[op] / c:6.2%}  instrumentado={'' if fi is None else f'{fi:.2%}'}")
    if instr:
        print("tipos instrumentados:", sorted(instr, key=lambda t: -instr[t])[:14])


if __name__ == "__main__":
    main()
