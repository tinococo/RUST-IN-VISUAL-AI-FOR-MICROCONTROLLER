"""Genera el informe local a partir de mediciones individuales y verifica invariantes."""
import csv
import json
from collections import defaultdict
from html import escape
from pathlib import Path
from statistics import mean, median, stdev

import numpy as np

DIR = Path(__file__).resolve().parent


def leer(nombre):
    with (DIR / nombre).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def guardar(nombre, filas):
    with (DIR / nombre).open("w", encoding="utf-8", newline="") as f:
        tabla = csv.DictWriter(f, fieldnames=filas[0])
        tabla.writeheader()
        tabla.writerows(filas)


def tabla(filas):
    def fila(valores, etiqueta):
        return "<tr>" + "".join(f"<{etiqueta}>{escape(str(v))}</{etiqueta}>" for v in valores) + "</tr>"
    return "<table><thead>" + fila(filas[0], "th") + "</thead><tbody>" + "".join(
        fila(f.values(), "td") for f in filas) + "</tbody></table>"


def principal():
    latencias = []
    for motor, archivo, columna, factor in [
        ("Tract", "tract/latencias.csv", "latency_ms", 1),
        ("ONNX Runtime CPU", "onnx/latencias.csv", "ns", 1e-6),
    ]:
        tiempos = [float(r[columna]) * factor for r in leer(archivo)]
        assert len(tiempos) == 300 and min(tiempos) > 0
        fila = dict(motor=motor, n=len(tiempos), media_ms=mean(tiempos), DE_ms=stdev(tiempos),
                    P50_ms=median(tiempos), P95_ms=np.percentile(tiempos, 95),
                    P99_ms=np.percentile(tiempos, 99), inferencias_s=1000/mean(tiempos))
        latencias.append({k: round(v, 4) if isinstance(v, float) else v for k,v in fila.items()})
    guardar("latencias.csv", latencias)
    fases = leer("memoria/fases-fases.csv")
    clases = leer("memoria/atribucion.csv")
    pico = int(next(r["heap_pico_B"] for r in fases if r["fase"] == "inferencia"))
    assert sum(int(r["bytes_en_pico_global"]) for r in clases) == pico
    validaciones = leer("tract/validacion-intermedia.csv")
    assert len(validaciones) == 128 and all(int(r["fuera_tolerancia"]) == 0 for r in validaciones)
    suma = defaultdict(list)
    for fila in leer("onnx/operadores.csv"):
        suma[fila["id"],fila["nodo"],fila["operador"]].append(int(fila["us"]))
    assert all(len(v) == 30 for v in suma.values())
    perfil = [dict(id=i, nodo=n, operador=o, n=len(v), mediana_us=median(v))
              for (i,n,o),v in suma.items()]
    perfil.sort(key=lambda f: -f["mediana_us"])
    guardar("onnx/perfil_nodos.csv", perfil)
    paneles = defaultdict(list)
    for r in leer("kernels/paneles.csv"):
        paneles[r["nombre"],r["paneles"],r["bytes_scratch_panel"]].append(int(r["ns"]))
    assert len(paneles) == 8 and all(len(v) == 30 for v in paneles.values())
    barridos = [dict(nodo=n, paneles=p, scratch_B=b, mediana_ns=median(v)) for (n,p,b),v in paneles.items()]
    guardar("kernels/barridos.csv", barridos)
    bloques = leer("kernels/resumen.csv")
    ort = json.loads((DIR/"onnx/resumen.json").read_text())
    cuerpo = [
        '<!doctype html><html lang="es"><meta charset="utf-8"><title>TinyissimoYOLO V8 · evaluación de runtime</title>',
        '<style>body{font:16px/1.55 system-ui;color:#183335;max-width:1100px;margin:3em auto;padding:0 1em}table{display:block;overflow:auto;border-collapse:collapse}th,td{border:1px solid #ccd6d5;padding:.45em;text-align:left}a{color:#075d81}summary{cursor:pointer}meter{width:44%}</style><main>',
        '<h1>TinyissimoYOLO V8 · ejecución en CPU</h1><p>Entrada FP32 de 128 × 128, lote unitario, pesos sin entrenar. Windows 11 Home 26300, Intel Core i7-13650HX. Las mediciones corresponden al host.</p>',
        '<h2>Qué impide atribuir los 768 KiB a la primera SiLU</h2><p>En el ONNX materializado, tres salidas de 262 144 B coinciden en el producto. Tract conserva el tensor de Conv, calcula Sigmoid en otra reserva y escribe Mul sobre la dirección de Conv. Las interfaces exponen dos buffers que suman 524 288 B. El máximo observado del heap durante inferencia llega en el padding de la convolución siguiente.</p>',
        '<h2>Memoria medida</h2><p>Heap solicitado al asignador global de Rust. El máximo absoluto durante inferencia fue '
        + f'{pico:,} B. La base al inicio contiene el plan, los pesos, la entrada y el estado. Windows mide además páginas residentes y memoria privada del proceso; el máximo residente es acumulativo.</p>',
        tabla(fases), '<h3>Composición en el instante del pico</h3>', tabla(clases),
        '<p>El scratch identificado es la caché MMM que pudo aislarse al destruirla. Otros temporales y paneles opacos pueden estar en «resto». Los máximos individuales de cada clase pueden ocurrir en instantes distintos.</p>',
        # Añadido el 2026-12-04 (agente de apoyo): desglose por reserva de memoria/vivos_en_pico.py.
        '<h3>Reservas vivas en el pico</h3><p>En el instante del pico conviven la salida de la primera SiLU, '
        'un ArrayD temporal de 278 784 B y el Tensor de salida del mismo tamaño, ambos creados por el Pad del bloque 1. '
        'En tract-core 0.21.20, Pad::eval_t rellena un ArrayD y Tensor::from_datum lo copia a un Tensor alineado. '
        'La última línea es una simulación sobre la misma traza que omite esos temporales; no mide un runtime modificado.</p>',
        tabla(leer("memoria/vivos_en_pico.csv")),
        '<pre>' + escape((DIR / "memoria/vivos_en_pico.txt").read_text(encoding="utf-8").splitlines()[-1]) + '</pre>',
        '<h2>Grafo ejecutado</h2><p>313 nodos ONNX dan lugar a 547 nodos en el grafo Tract. El evaluador visita 435 por inferencia y los otros 112 son constantes. Aparecen 102 OptMatMul, 51 OptMatMulPack y 39 LazyIm2col. De las 34 etiquetas ONNX preservadas, dos son constantes. Las correspondencias basadas sólo en nombres son indicios de procedencia. Se validaron las 32 salidas FP32 observables en cuatro entradas, incluida la salida final, con atol=1e-4 y rtol=1e-3.</p>',
        '<h2>Latencia del benchmark</h2><p>30 calentamientos y 300 observaciones por motor, en ejecuciones separadas, sin profiler. Tract usa el ejecutor por defecto de un hilo y ONNX Runtime CPU usa un hilo intra e inter. La llamada Python incluye la frontera de la API. En Rust se prepara la copia de entrada antes del cronómetro. Las tandas se ejecutaron en momentos diferentes, sin afinidad fijada; la frecuencia y la carga de otros procesos no se controlaron.</p>',
        tabla(latencias), '<p>La primera llamada e inicialización tienen registros propios. ORT registró '
        + f'{ort["primera_ns"]/1e6:.3f} ms y {ort["carga_ns"]/1e6:.3f} ms respectivamente. Véase también <a href="compilacion/validacion.txt">la primera llamada en Rust</a>.</p>',
        '<h2>Perfil por operador</h2><p>Tract mide eval con reloj monotónico en 30 pasadas tras cinco calentamientos. ORT registra eventos kernel_time en las últimas 30 de 60 pasadas. Sus fusiones y fronteras de medición difieren. La suma de eventos instrumentados no estima la latencia externa.</p>',
        '<details><summary>Diez nodos de mayor mediana en ONNX Runtime (µs)</summary>'+tabla(perfil[:10])+'</details>',
        '<details><summary>Diez nodos de mayor mediana en Tract (ns)</summary>'+tabla(sorted(leer("tract/perfil_nodos.csv"),key=lambda r:-float(r["mediana_ns"]))[:10])+'</details>',
        '<h2>Productos y paneles en C2f</h2><p>Cada uno de los bloques 4 y 6 contiene seis convoluciones de origen. El plan ejecuta diez productos por bloque y comparte algunos preparadores. El subtotal cuenta cada nodo una vez. pack incluye los preparadores explícitos y la construcción de descriptores. Los paneles diferidos se materializan dentro de MMM. Los porcentajes del bloque usan como denominador la suma instrumentada del grafo.</p>',
        tabla(bloques), '<details><summary>Microbenchmark del empaquetado diferido</summary><p>Con el descriptor y las activaciones reales de cada nodo, se visita una vez cada panel reutilizando un buffer alineado. 30 calentamientos y 30 barridos. Este ensayo aísla el coste de un barrido caliente. El número de visitas y el estado de caché de la inferencia pueden diferir.</p>'+tabla(barridos)+'</details>',
        '<h2>Conclusión experimental</h2><p>La reutilización de la salida de Conv ya elimina una materialización en la primera SiLU. Antes de proponer una fusión adicional conviene estudiar el padding y los temporales vivos durante la transición al bloque 1. Los C2f 4 y 6 comparten la carga nominal de convolución, pero difieren en tiempo, paneles y kernels. Las cifras permiten diseñar pruebas de localidad y empaquetado. La exactitud de detección, la RAM física del MCU y los ciclos Xtensa siguen pendientes.</p>',
        '<h2>Evidencia reproducible</h2><ul>'
    ]
    for ruta in sorted(DIR.rglob("*")):
        if ruta.is_file() and ruta.suffix in {".csv",".gz",".md",".txt",".json",".ps1"}:
            rel = escape(ruta.relative_to(DIR).as_posix())
            cuerpo.append(f'<li><a href="{rel}">{rel}</a></li>')
    (DIR/"informe.html").write_text("\n".join(cuerpo)+"</ul></main></html>", encoding="utf-8")


if __name__ == "__main__":
    principal()
