"""Modelo de trabajo y movimiento de datos por tipo de operador de Tract, contrastado con el
tiempo muestreado.

Para cada nodo del grafo optimizado (`grafo.csv` del binario instrumentado del PR #45) calcula,
según el código fuente de Tract 0.21.20 (citado en el informe), los elementos procesados y los
bytes escritos por inferencia:

- Pad: `ArrayD::from_elem` escribe la salida con relleno (memset), `assign` copia el interior
  (lectura y escritura de la entrada) y `into_tensor`/`Tensor::from_datum` vuelve a copiar la salida
  completa a un búfer alineado (memcpy). Escritura = 2·salida + entrada.
- Sigmoid: si la entrada está compartida (SiLU: la leen Sigmoid y Mul), `TValue::into_tensor`
  hace una copia profunda antes del cálculo en sitio. Escritura = 2·tamaño.
- Resize: separable por ejes; cada eje con escala ≠ 1 recorre su salida intermedia con
  `ArrayD::from_shape_fn` (índices IxDyn) y hace 2 lecturas indexadas por elemento.
- Softmax: una distribución por cada combinación de los ejes no reducidos; si el eje reducido
  no es contiguo usa el camino genérico de ndarray (4 recorridos de la vista por distribución).

Con la fracción muestreada `f` y la latencia media `L` sin perfilador, el tiempo por inferencia
es `f·L`; de ahí ns por elemento y GB/s efectivos. Es una estimación: supone que la fracción de
muestras equivale a la fracción del tiempo de pared del hilo.

Uso: python -I scripts/vision/cuantificar_operadores.py <grafo.csv> <operadores.csv> <latencia_ms> <salida.csv>
"""
import csv
import math
import sys


def forma(s):
    """'F32:1,16,66,66' -> (bytes_por_elemento, [dims])"""
    tipo, dims = s.split(":", 1)
    tam = {"F32": 4, "F16": 2, "I8": 1, "U8": 1, "I32": 4, "I64": 8}.get(tipo)
    if tam is None or not dims:
        return None, []
    return tam, [int(x) for x in dims.split(",") if x]


def main():
    grafo, ops_csv, lat_ms, salida = sys.argv[1], sys.argv[2], float(sys.argv[3]), sys.argv[4]
    g = list(csv.DictReader(open(grafo, encoding="utf-8")))
    por_id = {r["id"]: r for r in g}
    consumidores = {}
    for r in g:
        for e in filter(None, r["entradas_id_slot"].split("|")):
            consumidores.setdefault(e.split(".")[0], []).append(r["id"])
    acum = {}

    def sumar(tipo, nodos=0, elementos=0, escritos=0, leidos=0, extra=None):
        a = acum.setdefault(tipo, dict(nodos=0, elementos=0, bytes_escritos=0, bytes_leidos=0, notas=set()))
        a["nodos"] += nodos
        a["elementos"] += elementos
        a["bytes_escritos"] += escritos
        a["bytes_leidos"] += leidos
        if extra:
            a["notas"].add(extra)

    for r in g:
        op = r["operador"]
        tb, so = forma(r["salidas_tipo_forma"])
        if tb is None:
            continue
        n_out = math.prod(so)
        ent = [e.split(".")[0] for e in filter(None, r["entradas_id_slot"].split("|"))]
        tbi, si = forma(por_id[ent[0]]["salidas_tipo_forma"]) if ent else (None, [])
        n_in = math.prod(si) if si else 0
        if op == "Pad":
            sumar("Pad", 1, n_out, tb * (2 * n_out + n_in), tb * (n_in + n_out))
        elif op == "Sigmoid":
            compartida = len(consumidores.get(ent[0], [])) > 1
            esc = tb * n_out * (2 if compartida else 1)
            sumar("ElementWiseOp", 1, n_out, esc, tb * n_out * (2 if compartida else 1),
                  "entrada compartida: copia profunda" if compartida else None)
        elif op == "Resize":
            # Ejes recorridos en orden; cada eje con escala != 1 genera una salida intermedia.
            dims = list(si)
            evaluados = 0
            for k, (a, b) in enumerate(zip(si, so)):
                if a != b:
                    dims[k] = b
                    evaluados += math.prod(dims)
            sumar("Resize", 1, evaluados, tb * evaluados, tb * 2 * evaluados,
                  f"{'x'.join(map(str, si))}->{'x'.join(map(str, so))}")
        elif op == "Softmax":
            eje = int(r["implementacion"].split("Axis: [")[1].split("]")[0])
            contiguo = eje == len(so) - 1
            n_dist = n_out // so[eje]
            sumar("Softmax", 1, n_out, tb * 2 * n_out, tb * 3 * n_out,
                  f"{n_dist} distribuciones de {so[eje]}; eje {'contiguo' if contiguo else f'con stride {math.prod(so[eje + 1:])}'}")
    frac = {r["operador"]: float(r["fraccion"]) for r in csv.DictReader(open(ops_csv, encoding="utf-8"))}
    with open(salida, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["operador", "nodos", "elementos", "bytes_escritos", "bytes_leidos", "fraccion_muestreada",
                    "tiempo_us", "ns_por_elemento", "GBps_escritura", "notas"])
        for tipo, a in acum.items():
            f = frac.get(tipo, 0.0)
            t_us = f * lat_ms * 1e3
            w.writerow([tipo, a["nodos"], a["elementos"], a["bytes_escritos"], a["bytes_leidos"], f"{f:.4f}",
                        f"{t_us:.1f}", f"{t_us * 1e3 / a['elementos']:.2f}" if a["elementos"] else "",
                        f"{a['bytes_escritos'] / (t_us * 1e3):.2f}" if t_us else "", "; ".join(sorted(a["notas"]))])
            print(tipo, a["nodos"], a["elementos"], a["bytes_escritos"], f"{t_us:.0f} us",
                  f"{t_us * 1e3 / max(a['elementos'], 1):.2f} ns/elem", "; ".join(sorted(a["notas"]))[:90])


if __name__ == "__main__":
    main()
