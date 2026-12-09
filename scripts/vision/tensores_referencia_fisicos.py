"""Tensores de referencia para los experimentos físicos F1 (bit-exactitud con N entradas).

Uso (en .tflite-venv, TensorFlow 2.15):
    python -I scripts/vision/tensores_referencia_fisicos.py
    python -I scripts/vision/tensores_referencia_fisicos.py --lote <dir fuera del repositorio>

Genera, para mcunet-in0, micronets-vww2-oficial y person-detect-tflm, 32 casos por
modelo en el formato de fixture ya usado por el proyecto
(`scripts/vision/analizar_tflite.py:referencia`): un directorio por caso con
`entrada.bin` (int8 crudo, orden NHWC), `salida_tflite.bin` (int8 crudo) y
`formato.json` (forma, dtype y los 64 primeros valores de la salida).

- Referencia: `tf.lite.Interpreter(num_threads=1, OpResolverType.BUILTIN_REF)` en host.
- person_detect.tflite no carga en TF 2.15.1 (quantized_dimension=3 en 14 sesgos INT32
  1-D). Se repara una copia temporal FUERA del repositorio con el mismo procedimiento de
  `scripts/vision/prepare_person_detect.py:35-48` (ese campo a 0). Escalas y datos no
  cambian. El firmware ejecuta el modelo original.
- Las entradas son deterministas: semillas de numpy.random.default_rng documentadas en
  `casos.csv`. El caso `a00` reproduce la fixture única del PR #68 (default_rng(0)).
- Estímulos naturales: solo imágenes con licencia que ya están en `upstream/`. Se
  marcan con su convención de preprocesado y su nivel de evidencia; la salida de
  referencia vale para F1 sea cual sea el preprocesado, pero solo los casos con
  preprocesado de nivel A admiten lectura semántica.

`--lote DIR` escribe además, fuera del repositorio, `<modelo>_entradas.bin` y
`<modelo>_salidas.bin` (los N casos concatenados en el orden de `casos.csv`) para
embeber el lote con `.incbin` en un firmware.

Generalización (Fase I de 1chan, Issue #18): `--modelos` (admite `nombre:N`), `--casos` y `--destino`
permiten generar los casos de otros modelos de `rutas_modelos()`. Sin esos
argumentos el resultado es el publicado en el PR #71 (3 modelos, 32 casos, mismo
destino). Con `--casos N` menor que la lista completa se toman las N-3 primeras
aleatorias (a00, a01, ...) y los tres extremos (e_zp, e_min, e_max); los modelos
con entrada float32 usan `default_rng(s).random()` (como
`scripts/vision/analizar_tflite.py:referencia`) y sus extremos son 0.0, 1.0 y 0.5
(se toman las N primeras). En los modelos sin fixture del PR #68, a00 se comprueba
contra `results/modelos/tinyai-tflite-auditado/<modelo>/fixtures`.
"""
import argparse
import csv
import gzip
import hashlib
import json
import struct
import sys
import tempfile
from pathlib import Path

import numpy as np
import tensorflow as tf

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
from arena_tflm_esp_nn import LAB, rutas_modelos  # noqa: E402

RAIZ = AQUI.parents[1]
DESTINO = RAIZ / "results/protocolos/protocolo-experimentos-fisicos/tensores"
MODELOS = ["mcunet-in0", "micronets-vww2-oficial", "person-detect-tflm"]
N_CASOS = 32
FIXTURE_68 = {  # SHA-256 de la fixture única del PR #68 (docs/model-analysis/mcu-arena-tflm-esp32s3.md §4)
    "mcunet-in0": "839fbfe8716b24dc7e149bf0bdbe993ead82b21a1106a034d868627117929918",
    "micronets-vww2-oficial": "7f2890863e013c9d50ae1505735da5f17be6174738ad7bb7a247ea82ca8d1391",
    "person-detect-tflm": "1d9b8d55b7e25aae3050d7e0e3c7361421761a6bcdd2b00647b952e638db1e6f",
}
PD_ORIGINAL = "808cfdfc0cf3a6fa6f6fa26bfa379ea97c16d5db7334637766e39c3408502e9d"
PD_REPARADO = "77cac99d46416295fc3ec9cf752dec8e0c8aafd9421475da6c86439aee22e1c4"
PD_INDICES = (33, 36, 40, 44, 48, 52, 56, 60, 64, 68, 72, 76, 80, 84)
TFLM_TESTDATA = LAB / "upstream/tflite-micro/tensorflow/lite/micro/examples/person_detection/testdata"
MCUNET_JPG = LAB / "upstream/mcunet/assets/sample_images/person_det.jpg"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def reparar_person_detect(ruta, destino):
    """Mismo procedimiento que scripts/vision/prepare_person_detect.py:35-48."""
    from tensorflow.lite.python import schema_py_generated as s
    raw = bytearray(Path(ruta).read_bytes())
    assert sha(raw) == PD_ORIGINAL
    grafo = s.Model.GetRootAsModel(raw, 0).Subgraphs(0)
    posiciones = set()
    for idx in PD_INDICES:
        t = grafo.Tensors(idx)
        q = t.Quantization()
        assert t.ShapeLength() == 1 and t.Type() == s.TensorType.INT32 and q.QuantizedDimension() == 3
        off = q._tab.Offset(16)
        assert off != 0
        posiciones.add(q._tab.Pos + off)
    for pos in posiciones:
        struct.pack_into("<i", raw, pos, 0)
    assert sha(raw) == PD_REPARADO
    destino.write_bytes(raw)
    return destino


def leer_bmp8(ruta):
    """BMP de 8 bits con paleta: devuelve los índices en orden de filas de arriba abajo,
    que es el orden de PIL `Image.tobytes()` que usa tflite-micro
    (tensorflow/lite/micro/tools/generate_cc_arrays.py:69-75)."""
    raw = Path(ruta).read_bytes()
    off, = struct.unpack_from("<I", raw, 10)
    w, h = struct.unpack_from("<ii", raw, 18)
    bpp, = struct.unpack_from("<H", raw, 28)
    assert bpp == 8 and w % 4 == 0
    pal = np.frombuffer(raw[54:off], np.uint8).reshape(-1, 4)
    assert all(pal[i, 0] == pal[i, 1] == pal[i, 2] == i for i in range(256)), "paleta no identidad"
    a = np.frombuffer(raw[off:off + w * abs(h)], np.uint8).reshape(abs(h), w)
    return (a[::-1] if h > 0 else a).copy()


def redimensionar(img_u8, alto, ancho):
    """Bilineal con antialias de TensorFlow. NO reproduce PIL/torchvision: solo genera estímulos."""
    x = tf.convert_to_tensor(img_u8[None].astype(np.float32))
    y = tf.image.resize(x, (alto, ancho), method="bilinear", antialias=True)
    return np.clip(np.rint(y.numpy()[0]), 0, 255).astype(np.uint8)


def recorte_centrado_mcunet(img_u8, res):
    """Resize(int(res*256/224)) del lado corto + CenterCrop(res), como upstream/mcunet/eval_tflite.py:35-39,
    pero con el redimensionado de TensorFlow (aproximación)."""
    h, w = img_u8.shape[:2]
    corto = int(res * 256 / 224)
    nh, nw = (corto, round(w * corto / h)) if h <= w else (round(h * corto / w), corto)
    r = redimensionar(img_u8, nh, nw)
    t, l = (nh - res) // 2, (nw - res) // 2
    return r[t:t + res, l:l + res]


def casos_float(forma, n):
    """Modelos con entrada float32: a00 = fixture de analizar_tflite.py:referencia (default_rng(0).random)."""
    casos = [(f"a{s:02d}", "aleatoria", "uniforme float32 en [0, 1) (default_rng(s).random)", s,
              np.random.default_rng(s).random(forma, dtype=np.float32)) for s in range(max(n - 3, 1))]
    casos += [(f"e_{v}", "extremo", f"todo el tensor a {v}", None, np.full(forma, float(v), np.float32))
              for v in ("0.0", "1.0", "0.5")]
    return casos[:n]


def seleccion_reducida(casos, n):
    """N-3 primeras aleatorias y los tres extremos (orden de la lista completa conservado)."""
    aleatorias = [c for c in casos if c[0].startswith("a")][:n - 3]
    extremos = [c for c in casos if c[0] in ("e_zp", "e_min", "e_max")]
    elegidos = {c[0] for c in aleatorias + extremos}
    return [c for c in casos if c[0] in elegidos]


def casos_sinteticos(forma, zp, dtype=np.int8):
    """Lista de (id, categoria, descripcion, semilla, tensor del dtype del modelo).

    Para int8 el rango es [-128, 127]; para uint8, [0, 255], con las mismas categorías,
    semillas y construcción (los extremos e_min/e_max y el punto cero e_zp se adaptan)."""
def casos_sinteticos(forma, zp):
    """Lista de (id, categoria, descripcion, semilla, tensor int8)."""
    _, h, w, c = forma
    info = np.iinfo(dtype)
    lo, hi, nd = int(info.min), int(info.max), np.dtype(dtype).name
    casos = []
    for s in range(16):
        x = np.random.default_rng(s).integers(lo, hi, size=forma, endpoint=True, dtype=dtype)
        casos.append((f"a{s:02d}", "aleatoria", f"uniforme {nd} en [{lo}, {hi}]", s, x))
    lleno = lambda v: np.full(forma, v, dtype)
    casos += [("e_zp", "extremo", f"todo el tensor al punto cero de entrada ({zp})", None, lleno(zp)),
              ("e_min", "extremo", f"todo {lo}", None, lleno(lo)),
              ("e_max", "extremo", f"todo {hi}", None, lleno(hi))]
    b = np.random.default_rng(100).integers(0, 1, size=forma, endpoint=True)
    casos.append(("b_bin", "aleatoria", f"binaria en {{{lo}, {hi}}}", 100, np.where(b == 1, hi, lo).astype(dtype)))
    r = np.random.default_rng(200).integers(-3, 3, size=forma, endpoint=True)
    casos.append(("r_baja", "aleatoria", f"punto cero ({zp}) + uniforme entera en [-3, 3], recortada", 200,
                  np.clip(zp + r, lo, hi).astype(dtype)))
    gh = np.round(np.linspace(lo, hi, w)).astype(dtype)
    gv = np.round(np.linspace(lo, hi, h)).astype(dtype)
    casos.append(("g_h", "patron", f"gradiente horizontal {lo} -> {hi}, igual en todos los canales", None,
                  np.broadcast_to(gh[None, None, :, None], forma).copy()))
    casos.append(("g_v", "patron", f"gradiente vertical {lo} -> {hi}, igual en todos los canales", None,
                  np.broadcast_to(gv[None, :, None, None], forma).copy()))
    yy, xx = np.mgrid[0:h, 0:w]
    for k in (1, 8):
        t = ((yy // k + xx // k) % 2).astype(bool)
        casos.append((f"t_{k}", "patron", f"tablero de {k} px, {lo}/{hi}", None,
                      np.broadcast_to(np.where(t, hi, lo).astype(dtype)[None, :, :, None], forma).copy()))
    for nombre, (py, px) in (("i_centro", (h // 2, w // 2)), ("i_esquina", (0, 0))):
        x = lleno(zp)
        x[0, py, px, :] = hi
        casos.append((nombre, "patron", f"punto cero con un impulso {hi} en (fila {py}, columna {px}), todos los canales",
                      None, x))
    return casos


def casos_naturales(nombre, forma):
    """Estímulos de imágenes con licencia en upstream/. Devuelve (id, categoria, descripcion, semilla, x).

    Hallazgo de 3chan (medido por él, no por este script): testdata/person.bmp guarda los bytes int8
    del tensor (píxel XOR 0x80) y testdata/no_person.bmp guarda píxeles uint8 normales;
    person_detection_test.cc:76-77 y :100-101 copia ambos con memcpy sin convertir. Aquí se decodifica
    cada archivo según su contenido: píxel de person.bmp = byte XOR 0x80; de no_person.bmp = byte.
    """
    _, h, w, c = forma
    out = []
    bmps = {n: leer_bmp8(TFLM_TESTDATA / f"{n}.bmp") for n in ("person", "no_person")}
    pix = {"person": bmps["person"] ^ 0x80, "no_person": bmps["no_person"]}  # uint8 de píxel
    if nombre == "person-detect-tflm":
        # Convención del modelo para un píxel uint8: q = p XOR 0x80 (nivel A según 3chan).
        for n in ("person", "no_person"):
            out.append((f"n_{n}", "natural_tflm",
                        f"testdata/{n}.bmp de tflite-micro (Apache-2.0) decodificado según su contenido "
                        "(hallazgo de 3chan) y q = p XOR 0x80", None,
                        (pix[n] ^ 0x80).view(np.int8).reshape(forma)))
        out.append(("n_no_person_como_test", "natural_tflm_mal_decodificado",
                    "testdata/no_person.bmp con sus bytes reinterpretados como int8, como hace "
                    "person_detection_test.cc:100-101 (entrada corrupta según 3chan); solo estímulo", None,
                    bmps["no_person"].view(np.int8).reshape(forma)))
        out.append(("n_person_doble_xor", "natural_tflm_mal_decodificado",
                    "testdata/person.bmp con XOR 0x80 sobre bytes que ya son int8 (decodificación errónea); "
                    "solo estímulo", None, (bmps["person"] ^ 0x80).view(np.int8).reshape(forma)))
    elif nombre == "mcunet-in0":
        jpg = tf.io.decode_jpeg(MCUNET_JPG.read_bytes(), channels=3).numpy()
        r = recorte_centrado_mcunet(jpg, h)
        out.append(("n_person_det", "natural_aprox",
                    "upstream/mcunet/assets/sample_images/person_det.jpg (MIT), Resize(54)+CenterCrop(48) con "
                    "redimensionado de TF (no PIL) y q = p - 128 (eval_tflite.py:60)", None,
                    (r.astype(np.int16) - 128).astype(np.int8).reshape(forma)))
        for n in ("person", "no_person"):
            r = redimensionar(np.repeat(pix[n][:, :, None], 3, axis=2), h, w)
            out.append((f"n_{n}_gris", "natural_aprox",
                        f"testdata/{n}.bmp de tflite-micro decodificado según su contenido (hallazgo de 3chan), "
                        f"gris replicado a 3 canales, redimensionado de TF a {h}x{w}, q = p - 128; solo estímulo "
                        "(sin lectura semántica)", None,
                        (r.astype(np.int16) - 128).astype(np.int8).reshape(forma)))
    elif nombre == "micronets-vww2-oficial":
        for n in ("person", "no_person"):
            r = redimensionar(pix[n][:, :, None], h, w)
            out.append((f"n_{n}_gris", "natural_sin_preprocesado",
                        f"testdata/{n}.bmp decodificado según su contenido (hallazgo de 3chan), redimensionado de "
                        f"TF a {h}x{w}, q = p - 128 como HIPÓTESIS (nivel C): solo estímulo, sin lectura semántica",
                        None, (r.astype(np.int16) - 128).astype(np.int8).reshape(forma)))
    return out


def interprete(ruta):
    it = tf.lite.Interpreter(model_path=str(ruta), num_threads=1,
                             experimental_op_resolver_type=tf.lite.experimental.OpResolverType.BUILTIN_REF)
    it.allocate_tensors()
    return it


def inferir(it, x):
    det = it.get_input_details()[0]
    it.set_tensor(det["index"], x)
    it.invoke()
    return it.get_tensor(it.get_output_details()[0]["index"]).copy()


def principal():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--lote", type=Path, help="directorio FUERA del repositorio para los lotes concatenados")
    p.add_argument("--modelos", nargs="+", default=MODELOS, help="modelos de rutas_modelos() (por defecto, los 3 del PR #71); 'nombre:N' fija N casos para ese modelo")
    p.add_argument("--casos", type=int, default=N_CASOS, help="casos por modelo (por defecto 32)")
    p.add_argument("--tflite", action="append", default=[], metavar="NOMBRE=RUTA",
                   help="modelo fuera del manifiesto (repetible); se añade a --modelos si no figura. No tiene fixture: sin caso a00 comprobado")
    p.add_argument("--destino", type=Path, default=DESTINO, help="directorio de los tensores (por defecto, el del PR #71)")
    a = p.parse_args()
    destino = a.destino.resolve()
    casos_por_modelo = {m.split(":")[0]: int(m.split(":")[1]) if ":" in m else a.casos for m in a.modelos}
    extra = {}
    for t in a.tflite:
        n, _, r = t.partition("=")
        if not n or not r or not Path(r).is_file():
            sys.exit(f"--tflite espera NOMBRE=RUTA existente, recibido: {t}")
        extra[n] = Path(r).resolve()
        casos_por_modelo.setdefault(n, a.casos)
    if a.lote and RAIZ in a.lote.resolve().parents:
        sys.exit("--lote debe estar fuera del repositorio")
    rutas = rutas_modelos()
    # Modelos del manifiesto que no figuran en arena_tflm_esp_nn.MODELOS (ColabNAS, Wake Vision comunidad...).
    filas_man = {r["nombre"]: r for r in csv.DictReader(open(RAIZ / "results/modelos/inventario-modelos/manifiesto.csv",
                                                             encoding="utf-8"))}
    for n in casos_por_modelo:
        if n not in rutas and n in filas_man:
            rutas[n] = LAB / filas_man[n]["ruta"]
    rutas.update(extra)
    proc = {"script": "scripts/vision/tensores_referencia_fisicos.py", "tensorflow": tf.__version__,
            "numpy": np.__version__,
            "interprete": "tf.lite.Interpreter(num_threads=1, OpResolverType.BUILTIN_REF)",
            "formato_caso": "entrada.bin y salida_tflite.bin: int8 crudo en orden C (NHWC); formato.json como "
                            "scripts/vision/analizar_tflite.py:referencia (valores = 64 primeros)",
            "fuentes_naturales": {
                "tflite-micro testdata": {"ruta": "upstream/tflite-micro/tensorflow/lite/micro/examples/person_detection/testdata",
                                          "licencia": "Apache-2.0",
                                          "person.bmp": sha((TFLM_TESTDATA / "person.bmp").read_bytes()),
                                          "no_person.bmp": sha((TFLM_TESTDATA / "no_person.bmp").read_bytes())},
                "mcunet person_det.jpg": {"ruta": "upstream/mcunet/assets/sample_images/person_det.jpg",
                                          "licencia": "MIT", "sha256": sha(MCUNET_JPG.read_bytes())}},
            "modelos": {}}
    resumen = []
    with tempfile.TemporaryDirectory() as tmp:
        for nombre, n_casos in casos_por_modelo.items():
            ruta = Path(rutas[nombre])
            ruta_host = (reparar_person_detect(ruta, Path(tmp) / "person_detect_reparado.tflite")
                         if nombre == "person-detect-tflm" else ruta)
            it = interprete(ruta_host)
            di, do = it.get_input_details()[0], it.get_output_details()[0]
            forma = tuple(int(v) for v in di["shape"])
            esc_i, zp_i = di["quantization"]
            esc_o, zp_o = do["quantization"]
            assert di["dtype"] == do["dtype"] and di["dtype"] in (np.int8, np.uint8, np.float32)
            dt = di["dtype"]
            if di["dtype"] == np.float32:
                casos = casos_float(forma, n_casos)
            else:
                casos = casos_sinteticos(forma, int(zp_i), dt) + (casos_naturales(nombre, forma) if dt == np.int8 else [])
            assert di["dtype"] == do["dtype"] and di["dtype"] in (np.int8, np.float32)
            if di["dtype"] == np.float32:
                casos = casos_float(forma, n_casos)
            else:
                casos = casos_sinteticos(forma, int(zp_i)) + casos_naturales(nombre, forma)
                if n_casos < len(casos):
                    casos = seleccion_reducida(casos, n_casos)
            s = 16
            while len(casos) < n_casos:  # completar con aleatorias de semilla consecutiva
                inf = np.iinfo(dt)
                x = np.random.default_rng(s).integers(int(inf.min), int(inf.max), size=forma, endpoint=True, dtype=dt)
                casos.append((f"a{s:02d}", "aleatoria", f"uniforme {np.dtype(dt).name} en [{inf.min}, {inf.max}]", s, x))
                x = np.random.default_rng(s).integers(-128, 127, size=forma, endpoint=True, dtype=np.int8)
                casos.append((f"a{s:02d}", "aleatoria", "uniforme int8 en [-128, 127]", s, x))
                s += 1
            assert len(casos) == n_casos and len({c[0] for c in casos}) == n_casos
            dm = destino / nombre
            filas, lote_e, lote_s = [], [], []
            for i, (cid, cat, desc, semilla, x) in enumerate(casos):
                assert x.shape == forma and x.dtype == di["dtype"]
                y = inferir(it, x)
                d = dm / cid
                d.mkdir(parents=True, exist_ok=True)
                (d / "entrada.bin").write_bytes(x.tobytes())
                (d / "salida_tflite.bin").write_bytes(y.tobytes())
                (d / "formato.json").write_text(json.dumps(dict(
                    entrada=dict(forma=list(forma), dtype=str(x.dtype)),
                    salida=dict(forma=[int(v) for v in y.shape], dtype=str(y.dtype),
                                valores=y.flatten().tolist()[:64]))) + "\n", encoding="utf-8")
                yf = y.flatten() if y.dtype == np.float32 else y.flatten().astype(int)
                filas.append(dict(
                    orden=i, caso=cid, categoria=cat, semilla="" if semilla is None else semilla,
                    descripcion=desc, sha256_entrada=sha(x.tobytes()), sha256_salida=sha(y.tobytes()),
                    entrada_min=x.min().item(), entrada_max=x.max().item(),
                    **({"dtype": np.dtype(dt).name} if dt == np.uint8 else {}),
                    salida_argmax=int(yf.argmax()), salida_max=yf.max().item(),
                    salida_frac_saturada=round(float(np.mean((yf == 0) | (yf == 255) if dt == np.uint8 else (yf == -128) | (yf == 127))), 4),
                    salida_argmax=int(yf.argmax()), salida_max=yf.max().item(),
                    salida_frac_saturada=round(float(np.mean((yf == -128) | (yf == 127))), 4),
                    salida_primeros=" ".join(map(str, yf[:4].tolist()))))
                lote_e.append(x.tobytes())
                lote_s.append(y.tobytes())
            # Determinismo del intérprete: repetir a00 al final.
            assert inferir(it, casos[0][4]).tobytes() == lote_s[0]
            if nombre in FIXTURE_68:
                assert sha(lote_s[0]) == FIXTURE_68[nombre], f"{nombre}: a00 no reproduce la fixture del PR #68"
                a00_fixture = dict(a00_igual_fixture_pr68=True)
            elif not (RAIZ / "results/modelos/tinyai-tflite-auditado" / nombre / "fixtures" / "entrada.bin").is_file():
                print(f"AVISO {nombre}: sin fixture en results/modelos/tinyai-tflite-auditado; a00 es solo un caso sintetico (no comprobado)")
                a00_fixture = dict(a00_igual_fixture=None, nota_a00="sin fixture; solo casos sintéticos")
            else:
                fx = RAIZ / "results/modelos/tinyai-tflite-auditado" / nombre / "fixtures"
                assert sha(lote_e[0]) == sha((fx / "entrada.bin").read_bytes()), f"{nombre}: entrada a00 distinta"
                assert sha(lote_s[0]) == sha((fx / "salida_tflite.bin").read_bytes()), f"{nombre}: salida a00 distinta"
                a00_fixture = dict(a00_igual_fixture_tinyai_tflite_auditado=True)
            with open(dm / "casos.csv", "w", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, fieldnames=list(filas[0]))
                w.writeheader()
                w.writerows(filas)
            e_cat, s_cat = b"".join(lote_e), b"".join(lote_s)
            proc["modelos"][nombre] = dict(
                ruta_modelo=(str(ruta.relative_to(LAB)) if LAB in ruta.parents else str(ruta)).replace("\\", "/"), sha256_modelo=sha(ruta.read_bytes()),
                sha256_modelo_host=sha(Path(ruta_host).read_bytes()),
                nota_host=("copia reparada temporal (quantized_dimension 3->0 en 14 sesgos INT32 1-D)"
                           if nombre == "person-detect-tflm" else "modelo original"),
                entrada=dict(forma=list(forma), escala=float(esc_i), punto_cero=int(zp_i), **({"dtype": "uint8"} if dt == np.uint8 else {})),
                salida=dict(forma=[int(v) for v in do["shape"]], escala=float(esc_o), punto_cero=int(zp_o)),
                casos=n_casos, **a00_fixture,
                salidas_distintas=len(set(lote_s)),
                sha256_lote_entradas=sha(e_cat), sha256_lote_salidas=sha(s_cat),
                bytes_lote_entradas=len(e_cat), bytes_lote_salidas=len(s_cat),
                bytes_lote_gzip=len(gzip.compress(e_cat + s_cat, mtime=0)))
            if a.lote:
                a.lote.mkdir(parents=True, exist_ok=True)
                (a.lote / f"{nombre}_entradas.bin").write_bytes(e_cat)
                (a.lote / f"{nombre}_salidas.bin").write_bytes(s_cat)
            resumen.append((nombre, len(set(lote_s)), len(e_cat) + len(s_cat)))
    if any(m.get("entrada", {}).get("dtype") == "uint8" for m in proc["modelos"].values()):
        proc["nota_dtype"] = ("modelos con entrada uint8: entrada.bin y salida_tflite.bin son uint8 crudo; "
                              "casos.csv lleva la columna dtype")
    (destino / "procedencia.json").write_text(json.dumps(proc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    # SHA256SUMS en formato de sha256sum, rutas relativas a DESTINO.
    lineas = [f"{sha(p.read_bytes())}  {p.relative_to(destino).as_posix()}"
              for p in sorted(destino.rglob("*")) if p.is_file() and p.name not in ("SHA256SUMS", ".gitattributes")]
    (destino / "SHA256SUMS").write_text("\n".join(lineas) + "\n", encoding="utf-8", newline="\n")
    for r in resumen:
        print("%s: salidas distintas %d/%d, %d B" % (r[0], r[1], casos_por_modelo[r[0]], r[2]))


if __name__ == "__main__":
    principal()
