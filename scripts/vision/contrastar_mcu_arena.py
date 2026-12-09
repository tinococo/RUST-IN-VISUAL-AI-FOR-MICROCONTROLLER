"""Contrasta los registros NY,1 del firmware tflm-esp-nn-arena con las predicciones.

Uso:
    python scripts/vision/contrastar_mcu_arena.py

Lee results/runtime/mcu-arena-tflm-esp32s3/registros/<entorno>__*.txt (entorno:
qemu-espnn, qemu-ansi-c, placa-espnn, ...) y escribe en
results/runtime/mcu-arena-tflm-esp32s3/:
- arena-contraste.csv: arena medida frente al head del PR #59
  (arena_greedy_64K_B) y a la arena total, la cola y la arena mínima del PR #64.
- asignaciones-contraste.csv: desglose de RecordingMicroAllocator frente a los
  conceptos de persistente-por-concepto.csv del PR #64.
- equivalencia.csv: salida int8 del dispositivo frente a la referencia de host.
- tiempos.csv y operadores.csv: tiempos y ciclos por operador (solo tienen
  sentido físico en la placa; en QEMU son tiempos del emulador).
Las predicciones se leen con `git show` de las ramas publicadas, sin copiarlas.
"""
import csv
import io
import re
import subprocess
from collections import defaultdict
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
RES = RAIZ / "results/runtime/mcu-arena-tflm-esp32s3"
REG = RES / "registros"
MODELOS = ["mcunet-in0", "micronets-vww2-oficial", "person-detect-tflm"]
FUENTE59 = "origin/main:results/runtime/arena-tflm-esp-nn/arena-por-modelo.csv"
FUENTE64 = "origin/main:results/runtime/arena-tflm-persistente/"
LINEA = re.compile(r"NY,1,([A-Z_]+),(.*)$")

# Tipo de RecordingMicroAllocator -> conceptos del PR #64 que deberían sumar lo mismo.
MAPA = {
    "TfLiteEvalTensorData": ["TfLiteEvalTensor"],
    "NodeAndRegistrationArray": ["NodeAndRegistration"],
    "PersistentBufferData": ["datos_operador", "por_canal"],
    "PersistentTfLiteTensorData+PersistentTfLiteTensorQuantizationData": ["tensores_E/S"],
}


def git_csv(ref):
    texto = subprocess.run(["git", "-C", str(RAIZ), "show", ref], check=True, capture_output=True,
                           text=True, encoding="utf-8").stdout
    return list(csv.DictReader(io.StringIO(texto)))


def campos(resto):
    d = {}
    for par in resto.split(","):
        if "=" in par:
            k, v = par.split("=", 1)
            d[k] = v
    return d


def leer_registros():
    eventos = defaultdict(list)   # entorno -> [(tipo, dict)]
    for ruta in sorted(REG.glob("*__*.txt")):
        entorno = ruta.name.split("__", 1)[0]
        for linea in ruta.read_text(encoding="utf-8", errors="replace").splitlines():
            m = LINEA.search(linea.strip())
            if m:
                eventos[entorno].append((m.group(1), campos(m.group(2)), ruta.name))
    return eventos


def unicos(valores):
    v = sorted(set(valores), key=lambda x: (len(x), x))
    return ";".join(v)


def entero_unico(valores):
    s = set(valores)
    return int(next(iter(s))) if len(s) == 1 else None


def main():
    p59 = {r["modelo"]: r for r in git_csv(FUENTE59)}
    p64 = {r["modelo"]: r for r in git_csv(FUENTE64 + "arena-minima-por-modelo.csv")}
    c64 = defaultdict(dict)
    for r in git_csv(FUENTE64 + "persistente-por-concepto.csv"):
        c64[r["modelo"]][r["concepto"]] = int(r["bytes_con_alineacion"])
    eventos = leer_registros()

    filas_arena, filas_asig, filas_eq, filas_t, filas_op = [], [], [], [], []
    for entorno, evs in eventos.items():
        espnn = "ansi" not in entorno
        por = defaultdict(lambda: defaultdict(list))
        for tipo, d, archivo in evs:
            if "modelo" in d:
                por[d["modelo"]][tipo].append(d)
        for modelo in MODELOS:
            e = por.get(modelo, {})
            a_mi = [d["arena_used_bytes"] for d in e.get("ARENA", []) if d["interprete"] == "MicroInterpreter"]
            a_rec = [d for d in e.get("ARENA", []) if d["interprete"] == "RecordingMicroInterpreter"]
            mins = [d for d in e.get("MINIMA", [])]
            if not a_mi:
                continue
            usados = entero_unico(a_mi)
            head = entero_unico([d["head_B"] for d in a_rec]) if a_rec else None
            cola_rec = entero_unico([d["cola_B"] for d in a_rec]) if a_rec else None
            minima = entero_unico([d["arena_minima_B"] for d in mins]) if mins else None
            f = dict(entorno=entorno, modelo=modelo, ciclos=len(a_mi),
                     arena_used_bytes_MicroInterpreter=unicos(a_mi),
                     arena_used_bytes_Recording=unicos([d["arena_used_bytes"] for d in a_rec]),
                     head_B=head if head is not None else "",
                     cola_Recording_B=cola_rec if cola_rec is not None else "",
                     cola_MicroInterpreter_B=(usados - head) if (usados is not None and head is not None) else "",
                     arena_minima_medida_B=minima if minima is not None else "",
                     falla_con_16_B_menos=unicos([d["falla_con_16_B_menos"] for d in mins]))
            if espnn:
                q59, q64 = p59[modelo], p64[modelo]
                f.update(
                    pred59_head_64K_B=int(q59["arena_greedy_64K_B"]),
                    pred64_requisito_final_B=int(q64["requisito_final_B"]),
                    pred64_cola_persistente_final_B=int(q64["cola_persistente_final_B"]),
                    pred64_arena_minima_estimada_B=int(q64["arena_minima_estimada_B"]))
                if head is not None:
                    f["dif_head_B"] = head - f["pred59_head_64K_B"]
                if usados is not None:
                    f["dif_total_B"] = usados - f["pred64_requisito_final_B"]
                if usados is not None and head is not None:
                    f["dif_cola_B"] = (usados - head) - f["pred64_cola_persistente_final_B"]
                if minima is not None:
                    f["dif_minima_B"] = minima - f["pred64_arena_minima_estimada_B"]
                f["prediccion_total_64_exacta"] = int(f.get("dif_total_B") == 0)
            else:
                # ANSI C: los kernels no piden scratch; el head debería ser el del
                # planificador sin scratch del PR #59. Arena total sin predicción.
                f["pred59_head_sin_scratch_B"] = int(p59[modelo]["arena_greedy_sin_scratch_B"])
                if head is not None:
                    f["dif_head_B"] = head - f["pred59_head_sin_scratch_B"]
            filas_arena.append(f)

            # Desglose de RecordingMicroAllocator (último ciclo con datos).
            asig = {}
            for d in e.get("ASIGNACION", []):
                asig[d["tipo"]] = d
            for tipo, d in asig.items():
                filas_asig.append(dict(entorno=entorno, modelo=modelo, tipo=tipo,
                                       solicitados_B=d["solicitados_B"], usados_B=d["usados_B"],
                                       cuenta=d["cuenta"]))
            if espnn and asig:
                for clave, conceptos in MAPA.items():
                    tipos = clave.split("+")
                    if not all(t in asig for t in tipos):
                        continue
                    med = sum(int(asig[t]["usados_B"]) for t in tipos)
                    pred = sum(c64[modelo].get(c, 0) for c in conceptos)
                    filas_asig.append(dict(entorno=entorno, modelo=modelo, tipo=clave,
                                           usados_B=med, concepto_pr64="+".join(conceptos),
                                           pred64_B=pred, dif_B=med - pred))

            for d in e.get("SALIDA", []):
                filas_eq.append(dict(entorno=entorno, modelo=modelo, ciclo=d["ciclo"],
                                     interprete=d["interprete"], bytes=d["bytes"],
                                     coincidencias=d["coincidencias"], max_abs_dif=d["max_abs_dif"],
                                     identica=d["identica"], sha256_disp=d["sha256_disp"],
                                     sha256_ref=d["sha256_ref"]))
            for d in e.get("MINIMA_INVOKE", []):
                filas_eq.append(dict(entorno=entorno, modelo=modelo, ciclo=d["ciclo"],
                                     interprete=f"MicroInterpreter(arena={d['arena_B']})",
                                     bytes="", coincidencias="", max_abs_dif="",
                                     identica=d["identica"], sha256_disp=d["sha256_disp"], sha256_ref=""))
            for d in e.get("TIEMPO", []):
                filas_t.append(dict(entorno=entorno, modelo=modelo, **{k: v for k, v in d.items()
                                                                       if k != "modelo"}))
            ops = e.get("OP", [])
            if ops:
                ciclo = ops[0]["ciclo"]
                for d in ops:
                    if d["ciclo"] == ciclo:
                        filas_op.append(dict(entorno=entorno, modelo=modelo, ciclo=ciclo,
                                             indice=d["indice"], op=d["op"], ciclos=d["ciclos"]))

    def escribir(nombre, filas):
        if not filas:
            return
        cab = []
        for f in filas:
            for k in f:
                if k not in cab:
                    cab.append(k)
        with open(RES / nombre, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=cab, lineterminator="\n")
            w.writeheader()
            w.writerows(filas)
        print(f"{nombre}: {len(filas)} filas")

    escribir("arena-contraste.csv", filas_arena)
    escribir("asignaciones-contraste.csv", filas_asig)
    escribir("equivalencia.csv", filas_eq)
    escribir("tiempos.csv", filas_t)
    escribir("operadores.csv", filas_op)


if __name__ == "__main__":
    main()
