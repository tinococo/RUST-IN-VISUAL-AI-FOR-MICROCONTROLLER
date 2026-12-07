"""Genera un TFLite INT8 con pesos SINTÉTICOS a partir de un constructor de Keras.

Uso previsto: estudiar grafo, arena y latencia de arquitecturas sin artefacto TFLite disponible (por
ejemplo EtinyNet, cuyo repositorio no tiene licencia, o las configuraciones TY de 1chan). Nunca sirve
para medir exactitud: los pesos son aleatorios y las escalas de cuantización no son reales.

Ejemplo:
  python generar_tflite_sintetico.py --constructor modelos_keras/etinynet.py:construir \
      --args '{"multiplicador": 1.0, "resolucion": 224}' --nombre etinynet-1.0-r224-sintetico \
      --calibracion wakevision:200 --semilla 0 --verificar-determinismo

--constructor acepta `modulo:funcion`, donde `modulo` es una ruta a un .py (absoluta o relativa al
directorio actual o a este script) o un módulo importable. La función devuelve un tf.keras.Model.

Pesos sintéticos:
- tf.keras.utils.set_random_seed(semilla) y los inicializadores por defecto de Keras.
- Cada BatchNormalization recibe valores aleatorios (generador numpy con la misma semilla): gamma
  U(0,5; 1,5), beta N(0; 0,1), media móvil N(0; 0,1) y varianza móvil U(0,5; 1,5). Así el BN no es una
  identidad que el conversor pueda eliminar al plegarlo o simplificarlo.

Conversión: from_keras_model, optimizations=[DEFAULT], representative_dataset, TFLITE_BUILTINS_INT8,
entrada y salida int8, cuantización por canal (valor por defecto; no se desactiva).

Calibración:
- uniforme:N      N tensores U[0,1) con la semilla (reproducible sin el dataset).
- wakevision:N    las N primeras filas, en orden, de test-00000-of-00032.parquet de Wake Vision:
                  decode_image(channels=3), resize bilinear a la entrada del modelo, escala a [0,1].
                  Solo se registran el archivo, su SHA-256 y los índices de fila; no se escribe ni se
                  imprime ninguna imagen (contienen personas).

Salidas en --destino (fuera del repositorio): <nombre>.tflite, <nombre>.procedencia.json y
<nombre>.operadores.csv.
"""
import argparse
import csv
import datetime
import hashlib
import importlib
import importlib.util
import json
import platform
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import tensorflow as tf

AQUI = Path(__file__).resolve().parent
DESTINO_DEFECTO = Path("D:/investigacion/NEUROYAMS-LAB/modelos-generados/sinteticos/")
PARQUET_WV = Path("D:/investigacion/NEUROYAMS-LAB/datasets/wake-vision/test/test-00000-of-00032.parquet")
USO = ("sintético: grafo, arena y latencia; no exactitud; "
       "rutas accx/mult8 de ESP-NN condicionadas a escalas no reales")


def sha256_archivo(ruta):
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def cargar_constructor(spec):
    """Resuelve `modulo:funcion`, con `modulo` como ruta a .py o como módulo importable."""
    modulo, sep, funcion = spec.rpartition(":")
    if not sep or not modulo or not funcion:
        raise SystemExit(f"--constructor espera modulo:funcion, recibido: {spec!r}")
    if modulo.endswith(".py"):
        ruta = Path(modulo)
        candidatos = [ruta] if ruta.is_absolute() else [Path.cwd() / ruta, AQUI / ruta]
        ruta = next((c for c in candidatos if c.is_file()), None)
        if ruta is None:
            raise SystemExit(f"no existe el módulo {modulo!r}")
        # Se añade el directorio padre del paquete para que funcionen importaciones relativas simples.
        sys.path.insert(0, str(ruta.resolve().parent))
        sp = importlib.util.spec_from_file_location(ruta.stem, ruta)
        mod = importlib.util.module_from_spec(sp)
        sp.loader.exec_module(mod)
    else:
        mod = importlib.import_module(modulo)
    return getattr(mod, funcion)


def asignar_bn_sintetico(modelo, semilla):
    """gamma U(0,5; 1,5), beta N(0; 0,1), media N(0; 0,1), varianza U(0,5; 1,5), en orden de capas."""
    rng = np.random.default_rng(semilla)
    n = 0
    for capa in modelo.layers:
        if isinstance(capa, tf.keras.layers.BatchNormalization):
            c = capa.moving_mean.shape[0]
            capa.set_weights([rng.uniform(0.5, 1.5, c).astype(np.float32),
                              rng.normal(0.0, 0.1, c).astype(np.float32),
                              rng.normal(0.0, 0.1, c).astype(np.float32),
                              rng.uniform(0.5, 1.5, c).astype(np.float32)])
            n += 1
    return n


def construir_modelo(constructor, kwargs, semilla):
    tf.keras.utils.set_random_seed(semilla)
    modelo = constructor(**kwargs)
    n_bn = asignar_bn_sintetico(modelo, semilla)
    return modelo, n_bn


def leer_sha_parquet(ruta):
    sumas = ruta.parent / "SHA256SUMS"
    for linea in sumas.read_text(encoding="utf-8").splitlines():
        partes = linea.split()
        if len(partes) >= 2 and partes[-1].lstrip("*") == ruta.name:
            return partes[0]
    raise SystemExit(f"{ruta.name} no figura en {sumas}")


def preparar_calibracion(especificacion, forma_entrada, semilla):
    """Devuelve (lista de tensores float32 [1,H,W,C], descripción para la procedencia)."""
    tipo, _, n = especificacion.partition(":")
    if tipo not in ("uniforme", "wakevision") or not n.isdigit() or int(n) < 1:
        raise SystemExit("--calibracion espera uniforme:N o wakevision:N")
    n = int(n)
    h, w, c = forma_entrada
    if tipo == "uniforme":
        rng = np.random.default_rng(semilla)
        datos = [rng.random((1, h, w, c), dtype=np.float32) for _ in range(n)]
        return datos, dict(tipo=tipo, N=n, semilla=semilla, distribucion="U[0,1)")
    import pyarrow.parquet as pq
    if c != 3:
        raise SystemExit("la calibración wakevision exige una entrada de 3 canales")
    pf = pq.ParquetFile(PARQUET_WV)
    datos, indices = [], []
    for lote in pf.iter_batches(batch_size=64, columns=["image"]):
        for b in lote.column("image").field("bytes").to_pylist():
            img = tf.io.decode_image(b, channels=3, expand_animations=False)
            img = tf.image.resize(img[None], (h, w), method="bilinear")   # sin antialias
            datos.append(np.asarray(img, dtype=np.float32) / 255.0)
            indices.append(len(indices))
            if len(datos) == n:
                break
        if len(datos) == n:
            break
    if len(datos) < n:
        raise SystemExit(f"el parquet solo tiene {len(datos)} filas")
    return datos, dict(tipo=tipo, N=n, archivo=PARQUET_WV.name, sha256_parquet=leer_sha_parquet(PARQUET_WV),
                       indices_fila=indices, preprocesado="decode_image(channels=3) -> resize bilinear sin "
                       "antialias a la entrada del modelo -> /255")


def convertir(modelo, datos):
    conv = tf.lite.TFLiteConverter.from_keras_model(modelo)
    conv.optimizations = [tf.lite.Optimize.DEFAULT]
    conv.representative_dataset = lambda: ([d] for d in datos)
    conv.target_spec.supported_ops = [tf.lite.OpsSet.TFLITE_BUILTINS_INT8]
    conv.inference_input_type = tf.int8
    conv.inference_output_type = tf.int8
    banderas = dict(
        optimizations=[str(o) for o in conv.optimizations],
        supported_ops=[str(o) for o in conv.target_spec.supported_ops],
        inference_input_type=str(conv.inference_input_type), inference_output_type=str(conv.inference_output_type),
        experimental_new_quantizer=conv.experimental_new_quantizer,
        _experimental_disable_per_channel=getattr(conv, "_experimental_disable_per_channel", None),
        experimental_new_converter=conv.experimental_new_converter,
        allow_custom_ops=conv.allow_custom_ops,
        _experimental_disable_batchmatmul_unfold=getattr(conv, "_experimental_disable_batchmatmul_unfold", None),
        _experimental_full_integer_quantization_bias_type=str(
            getattr(conv, "_experimental_full_integer_quantization_bias_type", None)),
    )
    return conv.convert(), banderas


def operadores(ruta_tflite):
    from tensorflow.lite.python import schema_py_generated as esquema
    from tensorflow.lite.tools import flatbuffer_utils
    m = flatbuffer_utils.read_model(str(ruta_tflite))
    nombres = {v: k for k, v in vars(esquema.BuiltinOperator).items()
               if not k.startswith("_") and isinstance(v, int)}
    cuenta = Counter()
    for sg in m.subgraphs:
        for op in sg.operators:
            cod = m.operatorCodes[op.opcodeIndex]
            cuenta[nombres.get(max(cod.builtinCode, cod.deprecatedBuiltinCode), "DESCONOCIDO")] += 1
    return cuenta


def principal():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--constructor", required=True, help="modulo:funcion (ruta .py o módulo importable)")
    p.add_argument("--args", default="{}", help="JSON con los kwargs del constructor")
    p.add_argument("--nombre", required=True)
    p.add_argument("--semilla", type=int, default=0)
    p.add_argument("--calibracion", required=True, help="uniforme:N o wakevision:N")
    p.add_argument("--destino", type=Path, default=DESTINO_DEFECTO)
    p.add_argument("--verificar-determinismo", action="store_true",
                   help="convierte dos veces con la misma semilla y compara los SHA-256")
    a = p.parse_args()
    kwargs = json.loads(a.args)
    constructor = cargar_constructor(a.constructor)
    a.destino.mkdir(parents=True, exist_ok=True)

    modelo, n_bn = construir_modelo(constructor, kwargs, a.semilla)
    forma = tuple(modelo.input_shape[1:])
    datos, calibracion = preparar_calibracion(a.calibracion, forma, a.semilla)
    entrenables = int(sum(int(np.prod(w.shape)) for w in modelo.trainable_weights))
    total = int(modelo.count_params())
    binario, banderas = convertir(modelo, datos)
    ruta = a.destino / f"{a.nombre}.tflite"
    ruta.write_bytes(binario)
    huella = sha256_archivo(ruta)

    determinismo = None
    if a.verificar_determinismo:
        modelo2, _ = construir_modelo(constructor, kwargs, a.semilla)
        binario2, _ = convertir(modelo2, datos)
        h2 = hashlib.sha256(binario2).hexdigest()
        determinismo = dict(sha256_conversion_1=huella, sha256_conversion_2=h2, iguales=huella == h2,
                            bytes_1=len(binario), bytes_2=len(binario2))
        print(f"determinismo: {'SHA-256 iguales' if huella == h2 else 'SHA-256 DISTINTOS'} ({huella} / {h2})")

    cuenta = operadores(ruta)
    with open(a.destino / f"{a.nombre}.operadores.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["operador", "apariciones"])
        for op, n in sorted(cuenta.items(), key=lambda x: (-x[1], x[0])):
            w.writerow([op, n])
    import keras
    procedencia = dict(
        uso=USO, fecha=datetime.date.today().isoformat(), nombre=a.nombre,
        versiones=dict(python=sys.version.split()[0], tensorflow=tf.__version__, keras=keras.__version__,
                       conversor="tf.lite.TFLiteConverter (TensorFlow " + tf.__version__ + ")",
                       numpy=np.__version__, plataforma=platform.platform()),
        banderas_conversor=banderas, semilla=a.semilla, constructor=a.constructor, args=kwargs,
        bn_sinteticos=dict(capas=n_bn, gamma="U(0,5; 1,5)", beta="N(0; 0,1)", media="N(0; 0,1)",
                           varianza="U(0,5; 1,5)", generador="numpy.random.default_rng(semilla)"),
        calibracion=calibracion, sha256_tflite=huella, bytes_tflite=len(binario),
        parametros_keras=dict(entrenables=entrenables, total=total), entrada=list(forma),
        operadores={k: v for k, v in sorted(cuenta.items())}, determinismo=determinismo)
    (a.destino / f"{a.nombre}.procedencia.json").write_text(
        json.dumps(procedencia, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{a.nombre}: {len(binario)} B, SHA-256 {huella}, operadores {dict(cuenta)}")


if __name__ == "__main__":
    principal()
