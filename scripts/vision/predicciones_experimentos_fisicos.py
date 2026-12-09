"""Tablas de predicción para los experimentos físicos F1-F3 (sin inventar latencias).

Uso (cualquier Python 3 con la biblioteca estándar):
    python -I scripts/vision/predicciones_experimentos_fisicos.py

Une, para mcunet-in0, micronets-vww2-oficial y person-detect-tflm:
- arena predicha: results/runtime/arena-tflm-esp-nn/arena-por-modelo.csv (PR #59, head por caché) y
  results/runtime/arena-tflm-persistente/arena-minima-por-modelo.csv (PR #64, total y mínima);
- ruta de ESP-NN y MAC por capa: results/runtime/kernels-esp-nn/rutas-por-capa.csv, con la función
  final prevista en las variantes de doble núcleo y caché de datos de 32 KB;
- ciclos por operador MEDIDOS en la placa por el PR #68 (rama no integrada, commit fijado en
  PR68_COMMIT), leídos con `git show`: sirven de línea base de F2, no son una predicción.

Salidas en results/protocolos/protocolo-experimentos-fisicos/:
- predicciones-arena.csv: lo que F3 y la repetición de F1 deben reproducir al byte.
- linea-base-por-capa.csv: capa, MAC, ruta prevista por configuración y ciclos medidos (#68).
- linea-base-por-ruta.csv: agregado por modelo y ruta (ciclos/MAC medidos en #68).
"""
import csv
import io
import subprocess
from collections import defaultdict
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
DESTINO = RAIZ / "results/protocolos/protocolo-experimentos-fisicos"
MODELOS = ["mcunet-in0", "micronets-vww2-oficial", "person-detect-tflm"]
PR68_COMMIT = "956d0208ff957bb1b75cc01a4555f762955557d9"
PR68_OPERADORES = "results/runtime/mcu-arena-tflm-esp32s3/operadores.csv"


def leer(ruta):
    return list(csv.DictReader(open(RAIZ / ruta, encoding="utf-8")))


def escribir(nombre, filas):
    with open(DESTINO / nombre, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)


def principal():
    DESTINO.mkdir(parents=True, exist_ok=True)
    a59 = {r["modelo"]: r for r in leer("results/runtime/arena-tflm-esp-nn/arena-por-modelo.csv")}
    a64 = {r["modelo"]: r for r in leer("results/runtime/arena-tflm-persistente/arena-minima-por-modelo.csv")}
    filas = []
    for m in MODELOS:
        filas.append(dict(
            modelo=m, sha256=a64[m]["sha256"],
            pred_arena_used_bytes_B=a64[m]["requisito_final_B"],
            pred_arena_minima_B=a64[m]["arena_minima_estimada_B"],
            pred_cola_final_B=a64[m]["cola_persistente_final_B"],
            pred_head_cache64K_B=a59[m]["arena_greedy_64K_B"],
            pred_head_cache32K_B=a59[m]["arena_greedy_32K_B"],
            pred_head_ansi_c_B=a59[m]["arena_greedy_sin_scratch_B"],
            scratch_max_64K_B=a59[m]["scratch_max_64K_B"], scratch_max_32K_B=a59[m]["scratch_max_32K_B"],
            fase_limitante=a64[m]["fase_limitante"],
            fuente="#59 arena-por-modelo.csv; #64 arena-minima-por-modelo.csv",
            nota=("#68 midió al byte en la placa requisito_final_B, head 64K, cola y arena mínima; head ANSI C solo en QEMU; "
                  "head 32K y ANSI C en la placa: sin medir")))
    escribir("predicciones-arena.csv", filas)

    texto = subprocess.run(["git", "-C", str(RAIZ), "show", f"{PR68_COMMIT}:{PR68_OPERADORES}"],
                           capture_output=True, text=True, check=True, encoding="utf-8").stdout
    ciclos = {}
    for r in csv.DictReader(io.StringIO(texto)):
        if r["entorno"] == "placa-espnn":
            ciclos[(r["modelo"], int(r["indice"]) + 1)] = (r["op"], int(r["ciclos"]), r["ciclo"])
    total = defaultdict(int)
    for (m, _), (_, c, _) in ciclos.items():
        total[m] += c
    capas, agregado = [], defaultdict(lambda: [0, 0, 0])
    for r in leer("results/runtime/kernels-esp-nn/rutas-por-capa.csv"):
        m = r["modelo"]
        if m not in MODELOS:
            continue
        paso = int(r["paso"])
        op, c, ciclo = ciclos[(m, paso)]
        assert op == r["operador"], (m, paso, op, r["operador"])
        mac = int(r["MAC"] or 0)
        capas.append(dict(
            modelo=m, paso=paso, operador=op, MAC=mac, kernel=r["kernel"], stride=r["stride"],
            ruta=r["ruta"], funcion_final=r["funcion_final"], clase=r["clase"],
            funcion_doble_nucleo=r["funcion_final_doble_nucleo"], funcion_cache_32KB=r["funcion_final_cache_32KB"],
            ciclos_medidos_pr68=c, ciclo_registro_pr68=ciclo,
            ciclos_por_MAC_pr68=round(c / mac, 3) if mac else "",
            fraccion_ciclos_modelo=round(c / total[m], 5)))
        k = (m, op, r["ruta"])
        agregado[k][0] += 1
        agregado[k][1] += mac
        agregado[k][2] += c
    escribir("linea-base-por-capa.csv", capas)
    resumen = []
    for (m, op, ruta), (n, mac, c) in sorted(agregado.items(), key=lambda kv: (kv[0][0], -kv[1][2])):
        resumen.append(dict(modelo=m, operador=op, ruta=ruta, capas=n, MAC=mac, ciclos_medidos_pr68=c,
                            ciclos_por_MAC_pr68=round(c / mac, 3) if mac else "",
                            fraccion_ciclos_modelo=round(c / total[m], 4)))
    for m in MODELOS:
        cub = sum(c for (mm, _, _), (_, _, c) in agregado.items() if mm == m)
        resumen.append(dict(modelo=m, operador="RESTO", ruta="operadores fuera de rutas-por-capa.csv",
                            capas="", MAC="", ciclos_medidos_pr68=total[m] - cub, ciclos_por_MAC_pr68="",
                            fraccion_ciclos_modelo=round((total[m] - cub) / total[m], 4)))
    escribir("linea-base-por-ruta.csv", resumen)
    for r in resumen:
        print(r["modelo"], r["operador"], r["ruta"], r["capas"], r["ciclos_por_MAC_pr68"], r["fraccion_ciclos_modelo"])


if __name__ == "__main__":
    principal()
