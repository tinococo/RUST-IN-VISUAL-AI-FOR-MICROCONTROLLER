#!/usr/bin/env python
"""Evalúa en el host la exactitud de los TFLite de Wake Vision sobre la partición `test`.

Protocolos de preprocesado (solo cambia la geometría; ambos pasan píxeles en [0, 255]):
  zoo      Replica `model_zoo/test.py` de upstream/Wake_Vision@bab1ce4:
           decode_image(channels=C) + tf.image.resize(bilinear, sin antialias,
           sin conservar la relación de aspecto) + entrada uint8 con
           `image / scale + zero_point` y cast a uint8 (truncamiento).
  articulo Apéndice G del artículo: float32, resize bilinear para que el lado
           más corto cubra la entrada del modelo y recorte central. No se
           normaliza a [-1, 1], porque estos TFLite uint8 definen su propia
           correspondencia con scale/zero_point.

Privacidad: las imágenes contienen personas. Solo se procesan en memoria; nunca
se escriben, ni se imprimen, ni se guardan nombres de archivo de imagen.
Salidas: solo agregados (CSV) y procedencia.

Uso típico:
  python -I scripts/vision/evaluar_wake_vision.py --limite 500 --salida <dir>
  python -I scripts/vision/evaluar_wake_vision.py            # evaluación completa
"""
import argparse
import csv
import glob
import json
import math
import os
import platform
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
import numpy as np
import pyarrow
import pyarrow.parquet as pq
import tensorflow as tf

RAIZ_LAB = "D:/investigacion/NEUROYAMS-LAB"
DATOS_POR_DEFECTO = RAIZ_LAB + "/datasets/wake-vision/test"
UPSTREAM = RAIZ_LAB + "/upstream/Wake_Vision"
MODELOS_3CHAN = ("colabnas-k2-c3,colabnas-k4-c5,colabnas-k8-c5,wv-anas-benalla,wv-apighetti,"
                 "wv-benx13,wv-cezar,wv-mohammad-hallaq,wv-samy,wv-ymac,mobilenetv2-wv")


def wilson(k, n, z=1.96):
    """Intervalo de Wilson al 95 % para una proporción k/n."""
    if n == 0:
        return float("nan"), float("nan")
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def leer_config_test_py(ruta):
    """Extrae de los bloques comentados de test.py (image_size, color_mode) por archivo."""
    cfg, tam, color = {}, None, None
    for linea in open(ruta, encoding="utf-8"):
        m = re.match(r"#image_size\s*=\s*\((\d+)\s*,\s*(\d+)\)", linea)
        if m:
            tam = (int(m.group(1)), int(m.group(2)))
        m = re.match(r"#color_mode\s*=\s*'(\w+)'", linea)
        if m:
            color = m.group(1)
        m = re.match(r"#path_to_tflite_model\s*=\s*'([^']+)'", linea)
        if m and tam and color:
            cfg[m.group(1)] = {"image_size": list(tam), "color_mode": color}
    return cfg


def clave_test_py(basename, cfg):
    """Busca el archivo en test.py (el de anas_benalla figura con prefijo '0_')."""
    for k in (basename, "0_" + basename):
        if k in cfg:
            return k
    return None


def preprocesar(img_u8, proto, H, W):
    """img_u8: tensor uint8 HxWxC. Devuelve float32 HxWxC (valores en [0, 255])."""
    if proto == "zoo":
        return tf.image.resize(img_u8, (H, W), "bilinear").numpy()
    # articulo: lado más corto cubre la entrada, luego recorte central
    h, w = int(img_u8.shape[0]), int(img_u8.shape[1])
    s = max(H / h, W / w)
    nh, nw = max(H, int(round(h * s))), max(W, int(round(w * s)))
    img = tf.image.resize(tf.cast(img_u8, tf.float32), (nh, nw), "bilinear").numpy()
    t, l = (nh - H) // 2, (nw - W) // 2
    return img[t:t + H, l:l + W, :]


def procesar_imagen(datos, grupos, canales):
    """Decodifica una vez por número de canales y preprocesa una vez por grupo.

    Devuelve {grupo: float32 HxWxC} o None si la decodificación falla."""
    dec = {}
    for c in canales:
        try:
            dec[c] = tf.io.decode_image(datos, channels=c, expand_animations=False)
        except tf.errors.InvalidArgumentError:
            dec[c] = None
    salida = {}
    for g in grupos:
        proto, H, W, C = g
        salida[g] = None if dec[C] is None else preprocesar(dec[C], proto, H, W)
    return salida


def crear_interprete(ruta, resolvedor):
    """`defecto`: resolvedor por defecto (con XNNPACK), como test.py. `builtin_ref`:
    kernels de referencia, un hilo; es el que reproduce bit a bit el ESP32-S3."""
    if resolvedor == "builtin_ref":
        return tf.lite.Interpreter(
            ruta, num_threads=1,
            experimental_op_resolver_type=tf.lite.experimental.OpResolverType.BUILTIN_REF)
    return tf.lite.Interpreter(ruta)


class ModeloTFLite:
    def __init__(self, nombre, ruta, protocolos, resolvedores=("defecto",)):
        self.nombre, self.ruta = nombre, ruta
        self.resolvedores = list(resolvedores)
        self.interps = {r: crear_interprete(ruta, r) for r in self.resolvedores}
        for it in self.interps.values():
            it.allocate_tensors()
        interp0 = self.interps[self.resolvedores[0]]
        self.entrada = interp0.get_input_details()[0]
        self.salida = interp0.get_output_details()[0]
        if self.entrada["dtype"] != np.uint8:
            raise SystemExit(f"{nombre}: entrada {self.entrada['dtype'].__name__}; "
                             "test.py solo cubre entrada uint8")
        _, self.H, self.W, self.C = [int(x) for x in self.entrada["shape"]]
        self.escala = np.float32(self.entrada["quantization"][0])
        self.zp = np.float32(self.entrada["quantization"][1])
        self.fuera_de_rango = 0
        # por (protocolo, resolvedor) y lote: (int8 con -1 = no decodificada, etiquetas)
        self.pred = {(p, r): [] for p in protocolos for r in self.resolvedores}
        # por protocolo y lote: bool, tensor de salida distinto del primer resolvedor (solo si hay varios)
        self.tdist = {(p, r): [] for p in protocolos for r in self.resolvedores[1:]}

    def predecir(self, img):
        """Réplica de test.py: image/scale + zp, cast uint8 (trunca), argmax o umbral.

        Devuelve {resolvedor: (clase, tensor de salida)}; la entrada se prepara una sola vez."""
        x = img / self.escala + self.zp
        if x.min() < 0 or x.max() >= 256:
            self.fuera_de_rango += 1
            x = np.clip(x, 0, 255)
        x = x.astype(np.uint8)[None]
        res = {}
        for r, it in self.interps.items():
            it.set_tensor(self.entrada["index"], x)
            it.invoke()
            p = it.get_tensor(self.salida["index"]).copy()
            if p.shape[1] > 1:
                cl = int(p.argmax())
            else:
                cl = 1 if (p / 255. >= .5).all() else 0
            res[r] = (cl, p)
        return res


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--datos", default=DATOS_POR_DEFECTO)
    ap.add_argument("--modelos", default=MODELOS_3CHAN, help="nombres del manifiesto separados por comas")
    ap.add_argument("--protocolos", default="zoo,articulo")
    ap.add_argument("--resolvedores", default="defecto",
                    help="lista de `defecto,builtin_ref`; todos se evalúan en la misma pasada")
    ap.add_argument("--limite", type=int, default=None, help="máximo de imágenes (pruebas)")
    ap.add_argument("--salida", default=None)
    ap.add_argument("--manifiesto", default=None)
    args = ap.parse_args()

    repo = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    salida = args.salida or os.path.join(repo, "results/fases/fase1/fase1-3chan/exactitud-wake-vision")
    manifiesto = args.manifiesto or os.path.join(repo, "results/modelos/inventario-modelos/manifiesto.csv")
    protocolos = args.protocolos.split(",")
    resolvedores = args.resolvedores.split(",")
    if not set(resolvedores) <= {"defecto", "builtin_ref"} or len(set(resolvedores)) != len(resolvedores):
        raise SystemExit("--resolvedores admite `defecto` y `builtin_ref`, sin repetir")
    multi = resolvedores != ["defecto"]  # solo entonces cambia el esquema de los CSV
    sumas = os.path.join(args.datos, "SHA256SUMS")
    if args.limite is None and not os.path.isfile(sumas):
        raise SystemExit("No existe SHA256SUMS: la descarga no ha terminado; "
                         "la evaluación completa se niega a ejecutarse.")
    os.makedirs(salida, exist_ok=True)

    ficheros = sorted(f for f in glob.glob(os.path.join(args.datos, "*.parquet")))
    filas_por_parquet = {os.path.basename(f): pq.ParquetFile(f).metadata.num_rows for f in ficheros}

    filas_man = {r["nombre"]: r for r in csv.DictReader(open(manifiesto, encoding="utf-8"))}
    cfg_test = leer_config_test_py(os.path.join(UPSTREAM, "model_zoo/test.py"))
    modelos = []
    for n in args.modelos.split(","):
        modelos.append(ModeloTFLite(n, os.path.join(RAIZ_LAB, filas_man[n]["ruta"]), protocolos, resolvedores))
    grupos = sorted({(p, m.H, m.W, m.C) for m in modelos for p in protocolos})
    canales = sorted({g[3] for g in grupos})

    # Contadores por (modelo, protocolo)
    cont = {(m.nombre, p, r): dict(tp=0, fp=0, tn=0, fn=0, nodec=0, etq_inv=0)
            for m in modelos for p in protocolos for r in resolvedores}
    t_modelo = {(m.nombre, p): 0.0 for m in modelos for p in protocolos}  # s de predecir (todos los resolvedores)
    n_filas = 0
    t0 = time.time()
    hilos = ThreadPoolExecutor(max_workers=os.cpu_count() or 4)
    parar = False
    for f in ficheros:
        pf = pq.ParquetFile(f)
        for lote in pf.iter_batches(batch_size=128, columns=["image", "person"]):
            imgs = lote.column("image").field("bytes").to_pylist()
            etqs = lote.column("person").to_pylist()
            if args.limite is not None and n_filas + len(imgs) > args.limite:
                imgs, etqs = imgs[:args.limite - n_filas], etqs[:args.limite - n_filas]
                parar = True
            res = list(hilos.map(lambda d: procesar_imagen(d, grupos, canales), imgs))
            for m in modelos:
                for p in protocolos:
                    vs = {r: np.full(len(imgs), -1, dtype=np.int8) for r in resolvedores}
                    td = {r: np.zeros(len(imgs), dtype=bool) for r in resolvedores[1:]}
                    cs = {r: cont[(m.nombre, p, r)] for r in resolvedores}
                    for i, (r_img, y) in enumerate(zip(res, etqs)):
                        img = r_img[(p, m.H, m.W, m.C)]
                        if y not in (0, 1):
                            for c in cs.values():
                                c["etq_inv"] += 1
                            continue
                        if img is None:
                            for c in cs.values():
                                c["nodec"] += 1
                            continue
                        t1 = time.time()
                        prs = m.predecir(img)
                        t_modelo[(m.nombre, p)] += time.time() - t1
                        for r, (pr, _) in prs.items():
                            vs[r][i] = pr
                            cs[r]["tp" if (pr, y) == (1, 1) else "fp" if (pr, y) == (1, 0)
                                  else "tn" if (pr, y) == (0, 0) else "fn"] += 1
                        for r in resolvedores[1:]:
                            td[r][i] = not np.array_equal(prs[r][1], prs[resolvedores[0]][1])
                    et = np.array(etqs, dtype=np.int8)
                    for r in resolvedores:
                        m.pred[(p, r)].append((vs[r], et))
                    for r in resolvedores[1:]:
                        m.tdist[(p, r)].append(td[r])
            n_filas += len(imgs)
            if n_filas % 1024 < 128 or parar:
                print(f"[{time.time() - t0:7.1f}s] filas procesadas: {n_filas}", flush=True)
            if parar:
                break
        if parar:
            break
    hilos.shutdown()
    t_total = time.time() - t0

    # exactitud.csv
    campos = ["modelo", "protocolo"] + (["resolvedor"] if multi else []) + ["H", "W", "C", "test_py_H", "test_py_W", "test_py_color",
              "difiere_de_test_py", "filas_leidas", "n", "aciertos", "exactitud", "wilson95_inf",
              "wilson95_sup", "tp", "fp", "tn", "fn", "no_decodificadas", "etiquetas_invalidas",
              "entradas_fuera_de_rango"]
    desc = []
    with open(os.path.join(salida, "exactitud.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, campos, lineterminator="\n")
        w.writeheader()
        for m in modelos:
            base = os.path.basename(m.ruta)
            k = clave_test_py(base, cfg_test)
            t = cfg_test.get(k)
            col = "grayscale" if m.C == 1 else "rgb"
            if t is None:
                dif = "sin_declaracion_en_test_py"
            else:
                dif = "si" if (t["image_size"] != [m.H, m.W] or t["color_mode"] != col) else "no"
            if dif != "no":
                desc.append({"modelo": m.nombre, "archivo": base, "tflite": [m.H, m.W, col],
                             "test_py": t, "estado": dif})
            for p, r in [(p, r) for p in protocolos for r in resolvedores]:
                c = cont[(m.nombre, p, r)]
                n = c["tp"] + c["fp"] + c["tn"] + c["fn"]
                ac = c["tp"] + c["tn"]
                lo, hi = wilson(ac, n)
                w.writerow(dict(
                    modelo=m.nombre, protocolo=p, **({"resolvedor": r} if multi else {}), H=m.H, W=m.W, C=m.C,
                    test_py_H=t["image_size"][0] if t else "", test_py_W=t["image_size"][1] if t else "",
                    test_py_color=t["color_mode"] if t else "", difiere_de_test_py=dif,
                    filas_leidas=n_filas, n=n, aciertos=ac,
                    exactitud=f"{ac / n:.6f}" if n else "", wilson95_inf=f"{lo:.6f}",
                    wilson95_sup=f"{hi:.6f}", tp=c["tp"], fp=c["fp"], tn=c["tn"], fn=c["fn"],
                    no_decodificadas=c["nodec"], etiquetas_invalidas=c["etq_inv"],
                    entradas_fuera_de_rango=m.fuera_de_rango))

    # discordancias.csv (solo si están ambos protocolos)
    if "zoo" in protocolos and "articulo" in protocolos:
        with open(os.path.join(salida, "discordancias.csv"), "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh, lineterminator="\n")
            w.writerow(["modelo", "n_comparables", "discordancias", "fraccion_discordante",
                        "zoo_acierta_articulo_falla", "zoo_falla_articulo_acierta",
                        "cambia_pero_ambos_aciertan_o_fallan"])
            for m in modelos:
                vz = np.concatenate([a for a, _ in m.pred[("zoo", resolvedores[0])]])
                va = np.concatenate([a for a, _ in m.pred[("articulo", resolvedores[0])]])
                y = np.concatenate([b for _, b in m.pred[("zoo", resolvedores[0])]])
                ok = (vz >= 0) & (va >= 0)
                dis = ok & (vz != va)
                n = int(ok.sum())
                zc, ac_ = vz == y, va == y
                w.writerow([m.nombre, n, int(dis.sum()), f"{dis.sum() / n:.6f}" if n else "",
                            int((dis & zc & ~ac_).sum()), int((dis & ~zc & ac_).sum()),
                            int((dis & ~(zc ^ ac_)).sum())])

    # resolvedores.csv: cada resolvedor adicional frente al primero (referencia), por modelo y protocolo
    if multi and len(resolvedores) > 1:
        ref = resolvedores[0]
        with open(os.path.join(salida, "resolvedores.csv"), "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh, lineterminator="\n")
            w.writerow(["modelo", "protocolo", "referencia", "comparado", "n_comparables",
                        "clase_distinta", "referencia_acierta_comparado_falla",
                        "referencia_falla_comparado_acierta", "clase_distinta_ambos_fallan",
                        "tensor_distinto", "tensor_distinto_misma_clase", "salida_elementos"])
            for m in modelos:
                for p in protocolos:
                    for r in resolvedores[1:]:
                        v0 = np.concatenate([a for a, _ in m.pred[(p, ref)]])
                        v1 = np.concatenate([a for a, _ in m.pred[(p, r)]])
                        y = np.concatenate([b for _, b in m.pred[(p, ref)]])
                        td = np.concatenate(m.tdist[(p, r)])
                        ok = (v0 >= 0) & (v1 >= 0)
                        dis = ok & (v0 != v1)
                        c0, c1 = v0 == y, v1 == y
                        w.writerow([m.nombre, p, ref, r, int(ok.sum()), int(dis.sum()),
                                    int((dis & c0 & ~c1).sum()), int((dis & ~c0 & c1).sum()),
                                    int((dis & ~c0 & ~c1).sum()), int((ok & td).sum()),
                                    int((ok & td & ~dis).sum()), int(m.salida["shape"][-1])])

    # tiempos por modelo y protocolo (solo informativo; no se extrapola a MCU)
    if multi:
        with open(os.path.join(salida, "tiempos.csv"), "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh, lineterminator="\n")
            w.writerow(["modelo", "protocolo", "resolvedores", "segundos_predecir_total"])
            for (nm, p), t in t_modelo.items():
                w.writerow([nm, p, "+".join(resolvedores), f"{t:.1f}"])

    # procedencia.json y copia de SHA256SUMS
    sha = {}
    if os.path.isfile(sumas):
        for linea in open(sumas, encoding="utf-8"):
            partes = linea.split()
            if len(partes) >= 2:
                sha[os.path.basename(partes[-1].lstrip("*"))] = partes[0]
        open(os.path.join(salida, "parquet-sha256.txt"), "w", encoding="utf-8", newline="\n").write(
            open(sumas, encoding="utf-8").read())
    prov_datos = os.path.join(args.datos, "procedencia.json")
    commit = os.popen(f'git -C "{UPSTREAM}" rev-parse HEAD').read().strip()
    prov = {
        "dataset": "Harvard-Edge/Wake-Vision, partición test",
        "procedencia_descarga": json.load(open(prov_datos, encoding="utf-8")) if os.path.isfile(prov_datos) else None,
        "parquet": [{"archivo": os.path.basename(f), "filas": filas_por_parquet[os.path.basename(f)],
                     "sha256": sha.get(os.path.basename(f))} for f in ficheros],
        "filas_totales_en_parquet": sum(filas_por_parquet.values()),
        "filas_evaluadas": n_filas,
        "limite": args.limite,
        "resolvedores": {r: ("tf.lite.Interpreter(ruta), resolvedor por defecto con XNNPACK" if r == "defecto" else
                             "tf.lite.Interpreter(ruta, num_threads=1, experimental_op_resolver_type="
                             "OpResolverType.BUILTIN_REF)") for r in resolvedores},
        "esquema": {"columnas_usadas": ["image.bytes", "person"], "etiqueta_positiva": "person == 1"},
        "upstream": {"repositorio": "Wake_Vision", "commit": commit},
        "versiones": {"tensorflow": tf.__version__, "pyarrow": pyarrow.__version__,
                      "numpy": np.__version__, "python": platform.python_version()},
        "config_declarada_test_py": cfg_test,
        "discrepancias_con_test_py": desc,
        "diferencias_conocidas": [
            "test.py (vía download_and_build_wake_vision_dataset.py) lee data[1:-1] del CSV de test, "
            "es decir descarta la última fila; aquí se evalúan todas las filas del parquet.",
            "test.py recorre el conjunto con shuffle (seed=11); aquí el orden es el de los parquet y "
            "los resultados son agregados, independientes del orden.",
            "Para salidas de 1 elemento se usa la regla de test.py: pred/255 >= 0.5 sobre el valor uint8 "
            "crudo, sin desquantizar.",
            "Entrada uint8: image/scale + zero_point y cast a uint8 con truncamiento (no redondeo).",
        ],
        "protocolos": {"zoo": "réplica de test.py", "articulo": "resize bilinear al lado más corto + recorte central (apéndice G, sin normalizar a [-1, 1])"},
        "segundos_ejecucion": round(t_total, 1),
        "comandos": [" ".join([os.path.basename(sys.executable), "-I"] + sys.argv)],
    }
    json.dump(prov, open(os.path.join(salida, "procedencia.json"), "w", encoding="utf-8", newline="\n"),
              indent=2, ensure_ascii=False)
    print(f"Terminado: {n_filas} filas en {t_total:.1f} s. Salida: {salida}")


if __name__ == "__main__":
    main()
