"""Validación de los modelos ejecutados en el ESP32-S3 (motor `tflm-esp-nn` o `--motor`) frente al host.

Uso (PowerShell, desde lab/):
    ..\\..\\.lab-venv\\Scripts\\python.exe -m neuroyams_lab.validacion_modelos --puerto COM12 --salida <dir>
        [--imagenes datos/imagenes-validacion.json] [--webcam 5] [--repeticiones 10]

Por modelo, y separando siempre las dos clases de validación:

1. **Identidad del modelo**: el SHA-256 que el dispositivo calcula sobre su modelo embebido,
   y la entrada y la salida que prepara TFLM, frente al contrato.
2. **Validación numérica** (tensores de referencia): la entrada de la fixture del contrato
   se envía por USB; la salida del dispositivo se compara byte a byte con `salida_tflite.bin`
   y con TFLite ejecutado ahora en el host sobre la misma entrada.
3. **Rendimiento**: `Invoke()` en modo benchmark (ciclos medidos por el dispositivo) y
   ciclos por operador en modo inspección (con perfilador; no comparables con benchmark).
4. **Validación semántica** (imágenes reales): preprocesado del contrato, inferencia en el
   dispositivo y en el host, comparación byte a byte y clase predicha frente a la etiqueta.
5. **Webcam** (opcional): fotogramas reales sin etiqueta; solo equivalencia con el host.

Nada se extrapola: los tiempos del host no se comparan con los del dispositivo.
"""
from __future__ import annotations

import argparse
import csv
import json
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from .cliente import Cliente
from .comparacion import clasificar, comparar
from .fuentes import leer_imagen, sha256_archivo
from .modelos import cargar_registro
from .motores import MotorDispositivo, MotorTFLiteHost
from .preprocesado import preprocesar
from .rutas import raiz_neuroyams
from .transporte import TransporteSerie

MOTOR = "tflm-esp-nn"  # motor predeterminado; `--motor` elige otro (p. ej. rust-equivalente)
REPO = Path(__file__).resolve().parents[2]


def _git(*a, texto=True):
    try:
        r = subprocess.run(["git", *a], capture_output=True, check=True, cwd=REPO)
        return r.stdout.decode().strip() if texto else r.stdout
    except (OSError, subprocess.CalledProcessError):
        return None


def leer_fixture(num: dict) -> tuple[np.ndarray, np.ndarray, str] | None:
    """Entrada y salida de referencia de la validación numérica del contrato.

    Busca la ruta en el repositorio; si no está (p. ej. un PR sin integrar), la lee del commit
    que cita el contrato con `git show`. Devuelve (entrada, salida_ref, procedencia)."""
    ruta = num.get("entrada", "")
    if not ruta:
        return None
    d = Path(ruta).parent if ruta.endswith(".bin") else Path(ruta)
    archivos = {n: d / n for n in ("entrada.bin", "salida_tflite.bin", "formato.json")}
    if all((REPO / p).is_file() for p in archivos.values()):
        datos = {n: (REPO / p).read_bytes() for n, p in archivos.items()}
        origen = f"repositorio:{d.as_posix()}"
    elif num.get("commit"):
        datos = {n: _git("show", f"{num['commit']}:{p.as_posix()}", texto=False) for n, p in archivos.items()}
        if any(v is None for v in datos.values()):
            return None
        origen = f"git:{num['commit']}:{d.as_posix()}"
    else:
        return None
    fmt = json.loads(datos["formato.json"])
    x = np.frombuffer(datos["entrada.bin"], fmt["entrada"]["dtype"]).reshape(fmt["entrada"]["forma"])
    y = np.frombuffer(datos["salida_tflite.bin"], fmt["salida"]["dtype"]).reshape(fmt["salida"]["forma"])
    import hashlib
    for nombre, clave in (("entrada.bin", "sha256_entrada"), ("salida_tflite.bin", "sha256_salida_ref")):
        if num.get(clave) and hashlib.sha256(datos[nombre]).hexdigest() != num[clave]:
            raise ValueError(f"{nombre} de {origen} no coincide con el SHA-256 del contrato")
    return x, y, origen


def imagen_natural(im: dict) -> np.ndarray:
    """Imagen RGB uint8 natural de una entrada del manifiesto, según su `codificacion`.

    `int8_xor_0x80`: el archivo guarda el tensor int8 de upstream (píxel XOR 0x80); se deshace.
    """
    img = leer_imagen(raiz_neuroyams() / im["ruta"])
    cod = im.get("codificacion", "pixeles_uint8")
    if cod == "int8_xor_0x80":
        return img ^ np.uint8(0x80)
    if cod != "pixeles_uint8":
        raise ValueError(f"codificación desconocida: {cod}")
    return img


def bytes_upstream(im: dict) -> np.ndarray:
    """Bytes del BMP tal como los usa person_detection_test.cc: PIL `tobytes()` (como
    generate_cc_arrays.py) copiados con memcpy a un tensor int8, sin preprocesado."""
    from PIL import Image
    with Image.open(raiz_neuroyams() / im["ruta"]) as f:
        return np.frombuffer(f.tobytes(), np.int8)


def validar_modelo(c, cliente, host, rep: int, imagenes: list[dict], webcam: list[np.ndarray],
                   salida: Path, motor: str = MOTOR) -> dict:
    fila = {"modelo": c.id, "sha256_contrato": c.sha256}
    disp = MotorDispositivo(cliente, motor)
    disp.cargar(c)  # lanza ModeloNoCoincide si el SHA-256 del dispositivo no coincide
    fila["sha256_dispositivo_coincide"] = True
    host.cargar(c)
    fila["referencia_host"] = str(c.ruta_referencia_host.relative_to(raiz_neuroyams()).as_posix())
    filas_num, filas_sem = [], []

    # 2. Validación numérica con la fixture del contrato.
    fx = leer_fixture(c.validacion.get("numerica", {}))
    if fx is None:
        fila["numerica"] = "sin fixture disponible"
    else:
        x, y_ref, origen = fx
        rd = disp.inferir(x, "observacion")
        fila["arena_bytes"] = rd.memoria.get("arena_bytes")
        fila["operadores"] = disp.preparado.get("operadores")
        rh = host.inferir(x, "observacion")
        filas_num.append({"modelo": c.id, "entrada": origen,
                          "disp_igual_fixture": bool(np.array_equal(rd.salida, y_ref)),
                          "host_igual_fixture": bool(np.array_equal(rh.salida, y_ref)),
                          **{f"disp_vs_host_{k}": v for k, v in comparar(rd.salida, rh.salida, c).items()
                             if k in ("identica", "elementos_distintos", "max_abs_dif_q", "top1_igual")}})
        fila["numerica"] = "identica" if filas_num[-1]["disp_igual_fixture"] else "DIFERENTE"

        # 3. Rendimiento: benchmark (sin perfilador) e inspección (con perfilador).
        rb = disp.inferir(x, "benchmark", rep)
        cm = rb.extra.get("ciclos_motor") or []
        fila |= {"benchmark_repeticiones": len(cm),
                 "invoke_ciclos_mediana": int(np.median(cm)) if cm else None,
                 "invoke_us_mediana": round(float(np.median(cm)) / 240.0, 1) if cm else None,
                 "llamada_ciclos_mediana": int(np.median(rb.ciclos)) if rb.ciclos else None,
                 "salida_benchmark_igual": bool(np.array_equal(rb.salida, y_ref))}
        ref_us = c.validacion.get("numerica", {}).get("invoke_us_mediana_medida")
        fila["invoke_us_mediana_1chan_pr68"] = ref_us
        ri = disp.inferir(x, "inspeccion")
        ops = ri.por_operador or []
        with open(salida / f"operadores_{c.id}.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=["indice", "operador", "ciclos"])
            w.writeheader()
            w.writerows(ops)
        fila |= {"inspeccion_operadores_perfilados": len(ops),
                 "inspeccion_suma_ops_ciclos": int(sum(o["ciclos"] for o in ops)),
                 "inspeccion_invoke_ciclos": (ri.extra.get("ciclos_motor") or [None])[0],
                 "salida_inspeccion_igual": bool(np.array_equal(ri.salida, y_ref))}

    # 4. Validación semántica con imágenes reales (y 5. webcam, sin etiqueta).
    fuentes = [(im["ruta"], imagen_natural(im), im) for im in imagenes]
    fuentes += [(f"webcam:{k}", f, {"persona": None}) for k, f in enumerate(webcam)]
    for ruta, img, meta in fuentes:
        t, pasos = preprocesar(img, c)
        rd, rh = disp.inferir(t, "observacion"), host.inferir(t, "observacion")
        cmp_ = comparar(rd.salida, rh.salida, c)
        top = clasificar(rd.salida, c, 3)
        esperado = None
        if meta.get("persona") is not None and c.salida.get("indice_positivo") is not None:
            esperado = c.salida["indice_positivo"] if meta["persona"] else 1 - c.salida["indice_positivo"]
        filas_sem.append({
            "modelo": c.id, "imagen": ruta, "sha256_imagen": meta.get("sha256"),
            "preprocesado": c.entrada.get("estado_preprocesado", "documentado"),
            "pasos": " | ".join(f"{p['paso']}:{p.get('formula') or p.get('interpolacion') or p.get('a') or ''}"
                                for p in pasos),
            "disp_vs_host_identica": cmp_["identica"], "max_abs_dif_q": cmp_.get("max_abs_dif_q"),
            "top1_dispositivo": top[0]["etiqueta"], "top1_probabilidad": round(top[0]["probabilidad"], 4),
            "probabilidad_origen": top[0]["probabilidad_origen"],
            "top3_dispositivo": "; ".join(f"{x['etiqueta']} ({x['probabilidad']:.3f})" for x in top),
            "etiqueta_esperada": None if esperado is None else c.salida["etiquetas"][esperado],
            "acierto": None if esperado is None else top[0]["indice"] == esperado,
            "salida_q_dispositivo": " ".join(map(str, rd.salida.reshape(-1)[:8].tolist())),
        })
    # Reproducción de la prueba de upstream (bytes crudos, sin preprocesado del contrato).
    filas_up = []
    for im in imagenes:
        pu = im.get("prueba_upstream")
        if not pu or pu["modelo"] != c.id:
            continue
        x = bytes_upstream(im).reshape(c.entrada["forma"])
        rd, rh = disp.inferir(x, "observacion"), host.inferir(x, "observacion")
        top = clasificar(rd.salida, c, 2)
        filas_up.append({"modelo": c.id, "imagen": im["ruta"], "entrada": "bytes crudos (memcpy, como "
                         "person_detection_test.cc)", "esperado": pu["esperado"],
                         "top1_dispositivo": top[0]["etiqueta"], "acierto": top[0]["etiqueta"] == pu["esperado"],
                         "salida_q_dispositivo": " ".join(map(str, rd.salida.reshape(-1).tolist())),
                         "disp_vs_host_identica": comparar(rd.salida, rh.salida)["identica"]})
    fila["prueba_upstream"] = (f"{sum(f['acierto'] for f in filas_up)}/{len(filas_up)}" if filas_up else None)
    fila["semantica_imagenes"] = len([f for f in filas_sem if not f["imagen"].startswith("webcam")])
    fila["semantica_aciertos"] = sum(1 for f in filas_sem if f["acierto"])
    fila["semantica_con_etiqueta"] = sum(1 for f in filas_sem if f["acierto"] is not None)
    fila["disp_vs_host_identicas"] = f"{sum(f['disp_vs_host_identica'] for f in filas_sem)}/{len(filas_sem)}"
    return {"fila": fila, "numerica": filas_num, "semantica": filas_sem, "upstream": filas_up}


def _csv(ruta: Path, filas: list[dict]):
    if not filas:
        return
    claves = list(dict.fromkeys(k for f in filas for k in f))
    with open(ruta, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=claves)
        w.writeheader()
        w.writerows(filas)


def capturar_webcam(n: int, indice: int, destino: Path) -> list[np.ndarray]:
    import cv2
    from .fuentes import FuenteWebcam
    f = FuenteWebcam(indice)
    try:
        for _ in range(5):  # descarta los primeros fotogramas (exposición automática)
            f.leer()
        cuadros = [f.leer().imagen for _ in range(n)]
    finally:
        f.cerrar()
    destino.mkdir(parents=True, exist_ok=True)
    for k, im in enumerate(cuadros):
        cv2.imwrite(str(destino / f"webcam_{k:02d}.png"), cv2.cvtColor(im, cv2.COLOR_RGB2BGR))
    return cuadros


def principal(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--puerto", required=True)
    ap.add_argument("--salida", type=Path, required=True)
    ap.add_argument("--imagenes", type=Path, default=Path(__file__).parents[1] / "datos/imagenes-validacion.json")
    ap.add_argument("--webcam", type=int, default=0, help="fotogramas de la webcam (0: no se usa)")
    ap.add_argument("--indice-webcam", type=int, default=0)
    ap.add_argument("--repeticiones", type=int, default=10)
    ap.add_argument("--modelos", nargs="*", help="ids de contrato (por defecto, todos los del dispositivo)")
    ap.add_argument("--motor", default=MOTOR, help="motor neuronal del dispositivo (tflm-esp-nn, rust-equivalente, rust-optimizado)")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    a.salida.mkdir(parents=True, exist_ok=True)
    imagenes = json.loads(a.imagenes.read_text(encoding="utf-8"))["imagenes"] if a.imagenes else []
    for im in imagenes:
        if sha256_archivo(raiz_neuroyams() / im["ruta"]) != im["sha256"]:
            raise ValueError(f"SHA-256 de {im['ruta']} distinto del manifiesto")
    webcam = capturar_webcam(a.webcam, a.indice_webcam, a.salida / "webcam") if a.webcam else []
    inicio = datetime.now(timezone.utc).isoformat()
    cliente = Cliente(TransporteSerie(a.puerto), dir_sesion=a.salida / "sesion", reconectar=False)
    host = MotorTFLiteHost()
    resultados = []
    try:
        cliente.conectar()
        en_disp = {m["nombre"] for m in cliente.identidad.get("modelos", []) if m["motor"] == a.motor}
        contratos = [c for c in cargar_registro() if c.id_dispositivo in en_disp
                     and (not a.modelos or c.id in a.modelos)]
        for c in contratos:
            print(f"== {c.id}")
            r = validar_modelo(c, cliente, host, a.repeticiones, imagenes, webcam, a.salida, a.motor)
            print("  " + json.dumps(r["fila"], ensure_ascii=False, default=str))
            for f in r["upstream"]:
                print(f"  upstream {f['imagen'][-16:]}: {f['top1_dispositivo']} [{f['salida_q_dispositivo']}] "
                      f"esperado={f['esperado']} disp==host={f['disp_vs_host_identica']}")
            for f in r["semantica"]:
                print(f"  {f['imagen'][-40:]:>40}: {f['top1_dispositivo']} ({f['top1_probabilidad']}) "
                      f"esperado={f['etiqueta_esperada']} disp==host={f['disp_vs_host_identica']}")
            resultados.append(r)
        telemetria = cliente.telemetria()
        identidad = dict(cliente.identidad)
        estadisticas = vars(cliente.dec.stats).copy() | {"reintentos_fragmento_host": cliente.reintentos}
    finally:
        cliente.cerrar()
        host.cerrar()
    _csv(a.salida / "modelos.csv", [r["fila"] for r in resultados])
    _csv(a.salida / "numerica.csv", [f for r in resultados for f in r["numerica"]])
    _csv(a.salida / "semantica.csv", [f for r in resultados for f in r["semantica"]])
    _csv(a.salida / "prueba_upstream.csv", [f for r in resultados for f in r["upstream"]])
    manifiesto = {
        "inicio_utc": inicio, "fin_utc": datetime.now(timezone.utc).isoformat(), "puerto": a.puerto,
        "identidad": identidad, "telemetria_final": telemetria, "decodificador_host": estadisticas,
        "commit_host": _git("rev-parse", "HEAD"), "arbol_sucio": bool(_git("status", "--porcelain")),
        "python": sys.version, "sistema": platform.platform(), "repeticiones": a.repeticiones,
        "motor": a.motor,
        "imagenes": imagenes, "webcam_fotogramas": len(webcam),
        "contratos": {r["fila"]["modelo"]: r["fila"]["sha256_contrato"] for r in resultados},
        "nota": "Validación numérica (fixtures) y semántica (imágenes reales) separadas. Ciclos medidos "
                "por el dispositivo con CCOUNT; invoke_us = ciclos/240 MHz. Las probabilidades de modelos "
                "que dan logits se calculan con softmax en el host. N de imágenes muy pequeño: no es una "
                "medida de exactitud del modelo."}
    (a.salida / "manifiesto.json").write_text(json.dumps(manifiesto, indent=1, ensure_ascii=False, default=str),
                                              encoding="utf-8")
    ok = all(r["fila"].get("numerica") == "identica" for r in resultados)
    print(f"modelos {len(resultados)} · numérica {'identica' if ok else 'CON DIFERENCIAS'} · {a.salida}")
    return 0 if ok and resultados else 1


if __name__ == "__main__":
    raise SystemExit(principal())
