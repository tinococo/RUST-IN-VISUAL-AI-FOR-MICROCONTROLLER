"""Contraste de los TFLite de Wake Vision con su definición Keras oficial.

Uso (en .tflite-venv, TensorFlow 2.15):
    D:/investigacion/NEUROYAMS-LAB/.tflite-venv/Scripts/python.exe -I scripts/vision/contraste_wake_vision.py

Para cada modelo del manifiesto de Wake Vision:
1. Extrae la definición Keras del script oficial de `upstream/Wake_Vision` SIN ejecutar el
   entrenamiento: con `ast` toma solo las sentencias de nivel superior hasta la primera
   asignación `model = <llamada>` (incluida), verifica que solo contienen imports permitidos,
   asignaciones, definiciones de funciones y llamadas de construcción de capas, y ejecuta solo
   ese prefijo. Cualquier otra llamada (E/S de archivos, red, fit, load_model, os.*...) aborta
   el script con código 2. Si el script oficial carga el modelo desde un archivo externo
   (caso `challenge_apighetti.py`, que lee `aaaabh_quality.h5`, ausente del repositorio), el
   modelo se informa como «no contrastable», sin inventar su arquitectura.
2. MobileNetV2 se construye con `keras.applications.MobileNetV2` como en `train.py`, con los
   valores de `experiment_config.py` (leídos con `ast`, sin importar el módulo).
3. Compara con el TFLite local (el conversor pliega BatchNorm y fusiona ReLU/ReLU6):
   (a) forma de entrada; (b) secuencia de capas con cómputo (tipo, kernel, stride, padding,
   canales y forma de salida); (c) activaciones; (d) MAC; (e) parámetros (kernel + un sesgo por
   canal donde hay sesgo o BatchNorm); (f) conexiones residuales (ADD).
4. Compara el SHA-256 del TFLite local con el de `upstream/Wake_Vision/model_zoo`.

Las discrepancias se informan literalmente; nunca se fuerzan ni se corrigen. Salida
determinista (sin marcas de tiempo): results/fases/fase1/fase1-3chan/contraste-wake-vision/.
"""
import ast
import csv
import hashlib
import importlib.metadata
import importlib.util
import json
import os
import sys
from pathlib import Path

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
os.environ.setdefault("TF_ENABLE_ONEDNN_OPTS", "0")

import numpy as np                                     # noqa: E402
import tensorflow as tf                                # noqa: E402
from tensorflow.lite.tools import flatbuffer_utils     # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))   # python -I no añade el directorio del script
from analizar_tflite import codigo_op, opciones, mac   # noqa: E402

COMMIT_ESPERADO = "bab1ce4a8ef20a7ef90858279b1a2a0796125946"
DIR_WQ = "experiments/comprehensive_model_architecture_experiments/wake_vision_quality"
# nombre del manifiesto -> script oficial relativo a upstream/Wake_Vision (nombres reales de archivo)
DEFINICIONES = {
    "colabnas-k2-c3": f"{DIR_WQ}/k_2_c_3.py",
    "colabnas-k4-c5": f"{DIR_WQ}/k_4_c_5.py",
    "colabnas-k8-c5": f"{DIR_WQ}/k_8_c_5.py",
    "wv-anas-benalla": f"{DIR_WQ}/challenge_anas-benalla.py",
    "wv-apighetti": f"{DIR_WQ}/challenge_apighetti.py",
    "wv-benx13": f"{DIR_WQ}/challenge_benx13.py",
    "wv-cezar": f"{DIR_WQ}/challenge_cezar.py",
    "wv-mohammad-hallaq": f"{DIR_WQ}/challenge_mohammad_hallaq.py",
    "wv-samy": f"{DIR_WQ}/challenge_samy.py",
    "wv-ymac": f"{DIR_WQ}/challenge_ymac.py",
    "mobilenetv2-wv": "train.py",
}
MODELOS = list(DEFINICIONES)

# ---------------------------------------------------------------- verificación estática
IMPORTS_OK = {"tensorflow", "keras", "tensorflow_model_optimization", "numpy", "os"}
SENTENCIAS_OK = (ast.Import, ast.ImportFrom, ast.Assign, ast.AnnAssign, ast.AugAssign, ast.Expr,
                 ast.FunctionDef, ast.If, ast.For, ast.Return, ast.Pass)
BUILTINS_OK = {"range", "len", "int", "float", "tuple", "list", "min", "max", "abs", "sum", "round",
               "zip", "enumerate", "isinstance", "str", "bool"}
HOJAS_PROHIBIDAS = {"load_model", "load_weights", "save", "save_weights", "fit", "evaluate", "predict",
                    "open", "system", "popen", "read", "write", "listdir", "makedirs", "remove",
                    "unlink", "rmtree", "mkdir", "image_dataset_from_directory", "get_file", "convert",
                    "TFLiteConverter", "from_keras_model", "from_saved_model", "load", "loadtxt",
                    "genfromtxt", "fromfile", "tofile", "urlopen", "urlretrieve", "run", "call",
                    "exec", "eval", "compile_from_string", "import_module"}
RAICES_LIBRERIA = {"keras", "tf", "np", "numpy", "tfmot"}


class NoContrastable(Exception):
    """La definición oficial no contiene un modelo autocontenido que construir."""


class ExtraccionAbortada(Exception):
    """El prefijo de definición contiene algo que no es construcción de capas."""


def cadena_atributos(nodo):
    """Devuelve (raíz, [atributos...]) de una cadena a.b.c; raíz None si no empieza en un Name."""
    partes = []
    while isinstance(nodo, ast.Attribute):
        partes.append(nodo.attr)
        nodo = nodo.value
    if isinstance(nodo, ast.Name):
        return nodo.id, list(reversed(partes))
    return None, list(reversed(partes))


def nombres_enlazados(sentencias):
    """Nombres que los imports `from keras/tensorflow... import ...` ponen a disposición."""
    nombres = set()
    for s in sentencias:
        for n in ast.walk(s):
            if isinstance(n, ast.ImportFrom) and n.module and n.module.split(".")[0] in {"keras", "tensorflow"}:
                if any(a.name == "*" for a in n.names):
                    mod = importlib.import_module(n.module)
                    nombres |= {x for x in dir(mod) if not x.startswith("_")}
                else:
                    nombres |= {(a.asname or a.name) for a in n.names}
    return nombres


def verificar(sentencias, ruta):
    """Aborta si el prefijo contiene algo distinto de construcción de capas."""
    locales = {n.name for s in sentencias for n in ast.walk(s) if isinstance(n, ast.FunctionDef)}
    de_librerias = nombres_enlazados(sentencias)
    for s in sentencias:
        if not isinstance(s, SENTENCIAS_OK):
            raise ExtraccionAbortada(f"{ruta}:{s.lineno}: sentencia {type(s).__name__} no permitida en la definición")
        for n in ast.walk(s):
            if isinstance(n, (ast.With, ast.Try, ast.ClassDef, ast.Global, ast.Nonlocal, ast.Delete,
                              ast.Await, ast.While, ast.AsyncFunctionDef)):
                raise ExtraccionAbortada(f"{ruta}:{n.lineno}: nodo {type(n).__name__} no permitido")
            if isinstance(n, (ast.Import, ast.ImportFrom)):
                mods = [n.module or ""] if isinstance(n, ast.ImportFrom) else [a.name for a in n.names]
                for m in mods:
                    if m.split(".")[0] not in IMPORTS_OK:
                        raise ExtraccionAbortada(f"{ruta}:{n.lineno}: import no permitido: {m}")
            if isinstance(n, ast.Call):
                f = n.func
                if isinstance(f, ast.Name):
                    if f.id not in locales | de_librerias | BUILTINS_OK:
                        raise ExtraccionAbortada(f"{ruta}:{n.lineno}: llamada no permitida: {f.id}(...)")
                elif isinstance(f, ast.Attribute):
                    raiz, cadena = cadena_atributos(f)
                    if raiz == "os":
                        raise ExtraccionAbortada(f"{ruta}:{n.lineno}: llamada a os.* no permitida")
                    if cadena and cadena[-1] in HOJAS_PROHIBIDAS:
                        raise ExtraccionAbortada(f"{ruta}:{n.lineno}: llamada prohibida: {raiz}.{'.'.join(cadena)}")
                    if raiz == "tf" and cadena and cadena[0] not in {"keras", "zeros_like", "zeros", "ones",
                                                                      "constant", "concat", "shape"}:
                        raise ExtraccionAbortada(f"{ruta}:{n.lineno}: tf.{'.'.join(cadena)} no permitido")
                # f es una Call (p. ej. Dense(...)(x)) o un Subscript: se valida al recorrer sus hijos


def extraer_prefijo(ruta):
    """Sentencias de nivel superior hasta `model = <llamada>` incluida. Lanza NoContrastable si no hay."""
    arbol = ast.parse(Path(ruta).read_text(encoding="utf-8"), filename=str(ruta))
    prefijo = []
    for s in arbol.body:
        prefijo.append(s)
        if (isinstance(s, ast.Assign) and len(s.targets) == 1 and isinstance(s.targets[0], ast.Name)
                and s.targets[0].id == "model" and isinstance(s.value, ast.Call)):
            return prefijo
        # Antes de la asignación de `model`, un bloque que carga el modelo de un archivo externo.
        for n in ast.walk(s):
            if isinstance(n, ast.Call) and cadena_atributos(n.func)[1][-1:] == ["load_model"]:
                raise NoContrastable(
                    f"el script oficial carga el modelo desde un archivo externo (load_model, línea {n.lineno}) "
                    "que no está en el repositorio; no hay definición autocontenida")
    raise NoContrastable("no hay asignación `model = <llamada>` de nivel superior en el script oficial")


def construir_desde_script(ruta, sustituciones):
    """Ejecuta solo el prefijo verificado; devuelve el modelo Keras."""
    prefijo = extraer_prefijo(ruta)
    verificar(prefijo, ruta)
    nuevo = []
    hay_tfmot = importlib.util.find_spec("tensorflow_model_optimization") is not None
    for s in prefijo:
        if not hay_tfmot and isinstance(s, ast.ImportFrom) and s.module and s.module.startswith(
                "tensorflow_model_optimization"):
            nombres = [(a.asname or a.name) for a in s.names]
            if nombres != ["keras"]:
                raise ExtraccionAbortada(f"{ruta}:{s.lineno}: import de tfmot no sustituible: {nombres}")
            s = ast.fix_missing_locations(ast.parse("from tensorflow import keras").body[0])
            sustituciones.add("`from tensorflow_model_optimization.python.core.keras.compat import keras` "
                              "-> `from tensorflow import keras` (tf.keras de TF 2.15, el mismo módulo "
                              "que expone la compat de tfmot)")
        elif not hay_tfmot and isinstance(s, ast.Import) and any(
                a.name == "tensorflow_model_optimization" for a in s.names):
            sustituciones.add("`import tensorflow_model_optimization as tfmot` omitido (tfmot no instalado)")
            continue
        nuevo.append(s)
    if not hay_tfmot:
        # Garantía de que la sustitución no altera la arquitectura: tfmot no se usa en el prefijo.
        usos = [n.lineno for s in nuevo for n in ast.walk(s) if isinstance(n, ast.Name) and n.id == "tfmot"]
        if usos:
            raise ExtraccionAbortada(f"{ruta}: el prefijo usa tfmot (líneas {usos}); no se puede sustituir")
    ns = {"__name__": "definicion_oficial"}
    exec(compile(ast.Module(body=nuevo, type_ignores=[]), str(ruta), "exec"), ns)  # noqa: S102 (prefijo verificado)
    if not hay_tfmot:
        assert ns["keras"].layers.Conv2D is tf.keras.layers.Conv2D, "keras sustituido no coincide con tf.keras"
    return ns["model"]


# ---------------------------------------------------------------- MobileNetV2 (train.py + config)
def config_mobilenetv2(upstream):
    """Lee con ast la llamada a MobileNetV2 de train.py y los valores de experiment_config.py."""
    train = ast.parse((upstream / "train.py").read_text(encoding="utf-8"))
    llamada = next(n for n in ast.walk(train) if isinstance(n, ast.Call)
                   and cadena_atributos(n.func) == ("keras", ["applications", "MobileNetV2"]))
    kw = {k.arg: ast.unparse(k.value) for k in llamada.keywords}
    cfg = ast.parse((upstream / "experiment_config.py").read_text(encoding="utf-8"))
    valores = {}
    for n in ast.walk(cfg):
        if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Attribute):
            nombre = n.targets[0].attr
            if nombre in {"INPUT_SHAPE", "MODEL_SIZE", "NUM_CLASSES"}:
                valores[nombre] = ast.literal_eval(n.value)
    esperado = {"input_shape": "cfg.INPUT_SHAPE", "alpha": "cfg.MODEL_SIZE", "weights": "None",
                "classes": "cfg.NUM_CLASSES"}
    if kw != esperado:
        raise ExtraccionAbortada(f"train.py: argumentos de MobileNetV2 inesperados: {kw}")
    return dict(input_shape=tuple(valores["INPUT_SHAPE"]), alpha=valores["MODEL_SIZE"],
                classes=valores["NUM_CLASSES"], llamada=f"keras.applications.MobileNetV2({', '.join(f'{k}={v}' for k, v in kw.items())})")


# ---------------------------------------------------------------- lectura del TFLite
TIPOS_CALCULO = {"CONV_2D", "DEPTHWISE_CONV_2D", "FULLY_CONNECTED", "MAX_POOL_2D", "AVERAGE_POOL_2D",
                 "MEAN", "ADD", "PAD"}
ALIAS_OPS = {"QUANTIZE", "DEQUANTIZE", "RESHAPE", "SOFTMAX"}


def fmt_dims(d):
    return "x".join(str(int(x)) for x in d)


def leer_tflite(ruta):
    """Lista de capas con cómputo del TFLite, con las mismas columnas que el lado Keras."""
    modelo = flatbuffer_utils.read_model(str(ruta))
    assert len(modelo.subgraphs) == 1
    sg = modelo.subgraphs[0]
    formas = {i: [int(d) for d in (t.shape if t.shape is not None else [])] for i, t in enumerate(sg.tensors)}
    constante = {i: bool(modelo.buffers[t.buffer].data is not None and len(modelo.buffers[t.buffer].data))
                 for i, t in enumerate(sg.tensors)}
    productor = {int(i): -1 for i in sg.inputs}        # tensor -> índice de capa con cómputo (-1: entrada)
    capas, softmax_de = [], {}
    for op in sg.operators:
        nop = codigo_op(modelo, op)
        ent = [int(x) for x in op.inputs if x >= 0]
        sal = [int(x) for x in op.outputs]
        if nop in ALIAS_OPS:
            if nop == "SOFTMAX":
                softmax_de[productor[ent[0]]] = True
            for y in sal:
                productor[y] = productor[ent[0]]
            continue
        if nop not in TIPOS_CALCULO:
            raise ExtraccionAbortada(f"operador TFLite no contemplado en el contraste: {nop}")
        o = opciones(op)
        y = formas[sal[0]]
        fila = dict(tipo=nop, kernel="", stride="", padding="", activacion=o.get("activacion", "NONE"),
                    MAC=mac(nop, ent, sal, formas), params=0, salida="")
        if nop in {"CONV_2D", "DEPTHWISE_CONV_2D"}:
            fila.update(kernel=fmt_dims(formas[ent[1]][1:3]), stride=f"{o['stride_h']}x{o['stride_w']}",
                        padding=str(o["padding"]).lower(), salida=fmt_dims(y[1:]), cout=y[-1])
        elif nop == "FULLY_CONNECTED":
            fila.update(salida=str(int(np.prod(y[1:]))), cout=int(y[-1]))
        elif nop in {"MAX_POOL_2D", "AVERAGE_POOL_2D"}:
            fila.update(kernel=f"{o['filtro_h']}x{o['filtro_w']}", stride=f"{o['stride_h']}x{o['stride_w']}",
                        padding=str(o["padding"]).lower(), salida=fmt_dims(y[1:]), cout=y[-1])
        elif nop == "MEAN":
            fila.update(kernel="global", salida=str(int(np.prod(y[1:]))), cout=int(y[-1]))
        elif nop == "ADD":
            fila.update(salida=fmt_dims(y[1:]), cout=y[-1])
        elif nop == "PAD":
            p = np.frombuffer(np.asarray(modelo.buffers[sg.tensors[ent[1]].buffer].data, np.uint8).tobytes(),
                              dtype=np.int64 if sg.tensors[ent[1]].type == 4 else np.int32).reshape(-1, 2)
            fila.update(kernel="", padding="[" + ";".join(f"{a},{b}" for a, b in p) + "]",
                        salida=fmt_dims(y[1:]), cout=y[-1])
        if nop in {"CONV_2D", "DEPTHWISE_CONV_2D", "FULLY_CONNECTED"}:
            fila["params"] = sum(int(np.prod(formas[x] or [1])) for x in ent[1:] if constante[x])
        fila["productores"] = sorted({productor[x] for x in ent if not constante[x]}) if nop == "ADD" else []
        idx = len(capas)
        capas.append(fila)
        for t in sal:
            productor[t] = idx
    for i in softmax_de:                                # SOFTMAX separado = activación de la capa previa
        if i >= 0:
            capas[i]["activacion"] = "SOFTMAX"
    entrada = formas[int(sg.inputs[0])]
    return capas, entrada, formas[int(sg.outputs[0])]


# ---------------------------------------------------------------- lectura del modelo Keras
def activacion_siguiente(capa, consumidores):
    """Activación efectiva tras la capa, atravesando BatchNorm (que el conversor pliega) y ReLU."""
    L = tf.keras.layers
    act = getattr(capa, "activation", None)
    nombre = getattr(act, "__name__", "linear") if act is not None else "linear"
    if nombre != "linear":
        return {"relu": "RELU", "relu6": "RELU6", "softmax": "SOFTMAX"}.get(nombre, nombre.upper()), False
    actual, hay_bn = capa, False
    while True:
        sig = consumidores.get(actual.name, [])
        if len(sig) != 1:
            return "NONE", hay_bn
        s = sig[0]
        if isinstance(s, L.BatchNormalization):
            hay_bn, actual = True, s
        elif isinstance(s, L.ReLU):
            mv = s.max_value
            return ("RELU6" if mv == 6 else "RELU" if mv is None else f"RELU(max={mv})"), hay_bn
        elif isinstance(s, L.Activation):
            n = s.get_config()["activation"]
            return {"relu": "RELU", "relu6": "RELU6", "softmax": "SOFTMAX", "linear": "NONE"}.get(n, n.upper()), hay_bn
        else:
            return "NONE", hay_bn


def tiene_bn(capa, consumidores):
    L = tf.keras.layers
    sig = consumidores.get(capa.name, [])
    return len(sig) == 1 and isinstance(sig[0], L.BatchNormalization)


def leer_keras(modelo):
    """Lista de capas con cómputo de Keras con BatchNorm plegado, en el orden de model.layers."""
    L = tf.keras.layers
    consumidores = {}
    for capa in modelo.layers:
        for nodo in capa.inbound_nodes:
            for previa in nodo.inbound_layers if isinstance(nodo.inbound_layers, list) else [nodo.inbound_layers]:
                consumidores.setdefault(previa.name, []).append(capa)
    capas, indice = [], {}                               # indice: nombre de capa -> última entrada de cómputo

    def dims(capa):
        s = capa.output_shape
        return tuple(int(d) for d in s[1:])

    for capa in modelo.layers:
        act, bn_pliegue = activacion_siguiente(capa, consumidores)
        bn = tiene_bn(capa, consumidores) or bn_pliegue
        y = dims(capa)
        base = dict(capa=capa.name, activacion="NONE", MAC=0, params=0, productores=[])
        if isinstance(capa, L.SeparableConv2D):
            cin = int(capa.input_shape[-1])
            kh, kw = capa.kernel_size
            dw = dict(base, tipo="DEPTHWISE_CONV_2D", kernel=f"{kh}x{kw}", stride="x".join(map(str, capa.strides)),
                      padding=capa.padding, salida=fmt_dims(y[:2] + (cin * capa.depth_multiplier,)),
                      cout=cin * capa.depth_multiplier, params=kh * kw * cin * capa.depth_multiplier,
                      MAC=y[0] * y[1] * cin * capa.depth_multiplier * kh * kw,
                      nota="SeparableConv2D se expande en DEPTHWISE + CONV 1x1; DW sin sesgo en Keras")
            pw = dict(base, tipo="CONV_2D", kernel="1x1", stride="1x1", padding="valid", salida=fmt_dims(y),
                      cout=y[-1], activacion=act,
                      params=cin * capa.depth_multiplier * y[-1] + (y[-1] if (capa.use_bias or bn) else 0),
                      MAC=y[0] * y[1] * y[-1] * cin * capa.depth_multiplier,
                      nota="SeparableConv2D: parte puntual")
            capas += [dw, pw]
            indice[capa.name] = len(capas) - 1
        elif isinstance(capa, (L.Conv2D, L.DepthwiseConv2D)):
            dwc = isinstance(capa, L.DepthwiseConv2D)
            kh, kw = capa.kernel_size
            cin = int(capa.input_shape[-1])
            cout = y[-1]
            k = kh * kw * cin * capa.depth_multiplier if dwc else kh * kw * cin * cout // getattr(capa, "groups", 1)
            if getattr(capa, "groups", 1) != 1:
                raise ExtraccionAbortada(f"{capa.name}: Conv2D con grupos no contemplada")
            capas.append(dict(base, tipo="DEPTHWISE_CONV_2D" if dwc else "CONV_2D", kernel=f"{kh}x{kw}",
                              stride="x".join(map(str, capa.strides)), padding=capa.padding, salida=fmt_dims(y),
                              cout=cout, activacion=act, params=k + (cout if (capa.use_bias or bn) else 0),
                              MAC=y[0] * y[1] * (cout * kh * kw if dwc else cout * kh * kw * cin)))
            indice[capa.name] = len(capas) - 1
        elif isinstance(capa, L.Dense):
            cin = int(capa.input_shape[-1])
            cout = y[-1]
            capas.append(dict(base, tipo="FULLY_CONNECTED", kernel="", stride="", padding="", salida=str(cout),
                              cout=cout, activacion=act, params=cin * cout + (cout if (capa.use_bias or bn) else 0),
                              MAC=cin * cout))
            indice[capa.name] = len(capas) - 1
        elif isinstance(capa, (L.MaxPooling2D, L.AveragePooling2D)):
            capas.append(dict(base, tipo="MAX_POOL_2D" if isinstance(capa, L.MaxPooling2D) else "AVERAGE_POOL_2D",
                              kernel="x".join(map(str, capa.pool_size)), stride="x".join(map(str, capa.strides)),
                              padding=capa.padding, salida=fmt_dims(y), cout=y[-1]))
            indice[capa.name] = len(capas) - 1
        elif isinstance(capa, L.GlobalAveragePooling2D):
            capas.append(dict(base, tipo="MEAN", kernel="global", stride="", padding="", salida=str(int(np.prod(y))),
                              cout=y[-1]))
            indice[capa.name] = len(capas) - 1
        elif isinstance(capa, L.Add):
            capas.append(dict(base, tipo="ADD", kernel="", stride="", padding="", salida=fmt_dims(y), cout=y[-1],
                              activacion=act))
            indice[capa.name] = len(capas) - 1
        elif isinstance(capa, L.ZeroPadding2D):
            (t, b), (l, r) = capa.padding
            capas.append(dict(base, tipo="PAD", kernel="", stride="",
                              padding=f"[0,0;{t},{b};{l},{r};0,0]", salida=fmt_dims(y), cout=y[-1]))
            indice[capa.name] = len(capas) - 1
        elif isinstance(capa, (L.InputLayer, L.BatchNormalization, L.ReLU, L.Activation, L.Dropout)):
            pass
        else:
            raise ExtraccionAbortada(f"capa Keras no contemplada en el contraste: {type(capa).__name__} ({capa.name})")

    previa_de = {}
    for capa in modelo.layers:
        for nodo in capa.inbound_nodes:
            previa_de[capa.name] = nodo.inbound_layers if isinstance(nodo.inbound_layers, list) else [nodo.inbound_layers]

    def resolver(capa):
        while capa.name not in indice:
            if isinstance(capa, L.InputLayer):
                return -1
            capa = previa_de[capa.name][0]
        return indice[capa.name]

    for capa in modelo.layers:
        if isinstance(capa, L.Add):
            capas[indice[capa.name]]["productores"] = sorted({resolver(p) for p in previa_de[capa.name]})
    # el SeparableConv2D producido por el DW interno nunca alimenta un ADD directamente
    return capas, tuple(int(d) for d in modelo.input_shape[1:])


# ---------------------------------------------------------------- comparación
CAMPOS_B = ["kernel", "stride", "padding", "cout", "salida"]


def firma(c):
    return (c["tipo"], c["kernel"], c["stride"], c["padding"], str(c["cout"]), c["salida"])


def emparejar(kc, tc):
    """Pares (i_keras, i_tflite). En orden si los tipos coinciden; si no, por firma y luego por tipo."""
    if [c["tipo"] for c in kc] == [c["tipo"] for c in tc]:
        return [(i, i) for i in range(len(kc))], "en orden"
    libres = list(range(len(tc)))
    pares = []
    for i, c in enumerate(kc):
        j = next((j for j in libres if firma(tc[j]) == firma(c)), None)
        if j is None:
            j = next((j for j in libres if tc[j]["tipo"] == c["tipo"]), None)
        if j is not None:
            libres.remove(j)
        pares.append((i, j))
    return pares, "por firma (la secuencia de tipos no coincide)"


def comparar(kc, tc, entrada_k, entrada_t):
    pares, modo = emparejar(kc, tc)
    emparejadas = {j for _, j in pares if j is not None}
    filas, dif_b, dif_c = [], [], []
    for n, (i, j) in enumerate(pares, start=1):
        k, t = kc[i], (tc[j] if j is not None else None)
        fila = dict(n=n, emparejamiento=modo, capa_keras=k["capa"], paso_tflite=("" if j is None else j))
        diffs = []
        if t is None:
            diffs.append("sin capa equivalente en el TFLite")
        else:
            if k["tipo"] != t["tipo"]:
                diffs.append(f"tipo {k['tipo']} vs {t['tipo']}")
            for c in CAMPOS_B:
                if str(k[c]) != str(t[c]):
                    diffs.append(f"{c} {k[c]} vs {t[c]}")
        act_dif = None if t is None else (None if k["activacion"] == t["activacion"]
                                          else f"activación {k['activacion']} vs {t['activacion']}")
        for nombre, v in [("tipo", "tipo"), ("kernel", "kernel"), ("stride", "stride"), ("padding", "padding"),
                          ("cout", "cout"), ("salida", "salida"), ("activacion", "activacion"),
                          ("MAC", "MAC"), ("params", "params")]:
            fila[f"{nombre}_keras"] = k[v]
            fila[f"{nombre}_tflite"] = "" if t is None else t[v]
        if t is not None:
            if k["MAC"] != t["MAC"]:
                diffs.append(f"MAC {k['MAC']} vs {t['MAC']}")
            if k["params"] != t["params"]:
                diffs.append(f"parámetros {k['params']} vs {t['params']}")
        estructura = [d for d in diffs if not d.startswith(("MAC", "parámetros"))]
        if estructura:
            dif_b.append(f"capa {n} ({k['tipo']} {k['capa']}): " + ", ".join(estructura))
        if act_dif:
            dif_c.append(f"capa {n} ({k['tipo']} {k['capa']}): {act_dif}")
        fila["resultado"] = "igual" if not diffs and not act_dif else "difiere: " + "; ".join(diffs + ([act_dif] if act_dif else []))
        fila["nota"] = k.get("nota", "")
        filas.append(fila)
    for j, t in enumerate(tc):
        if j not in emparejadas:
            dif_b.append(f"capa TFLite {j} ({t['tipo']}) sin equivalente en Keras")
            filas.append(dict(n=len(filas) + 1, emparejamiento=modo, capa_keras="", paso_tflite=j,
                              **{f"{c}_keras": "" for c in ["tipo", "kernel", "stride", "padding", "cout", "salida",
                                                           "activacion", "MAC", "params"]},
                              **{f"{c}_tflite": t[c] for c in ["tipo", "kernel", "stride", "padding", "cout", "salida",
                                                              "activacion", "MAC", "params"]},
                              resultado="difiere: capa solo en TFLite", nota=""))
    if len(kc) != len(tc):
        dif_b.insert(0, f"número de capas con cómputo {len(kc)} (Keras) vs {len(tc)} (TFLite)")

    res = {}
    res["a"] = ("igual" if tuple(entrada_k) == tuple(entrada_t[1:])
                else f"difiere: entrada {fmt_dims(entrada_k)} (Keras) vs {fmt_dims(entrada_t[1:])} (TFLite)")
    res["b"] = "igual" if not dif_b else "difiere: " + " | ".join(dif_b)
    res["c"] = "igual" if not dif_c else "difiere: " + " | ".join(dif_c)
    mk, mt = sum(c["MAC"] for c in kc), sum(c["MAC"] for c in tc)
    res["d"] = "igual" if mk == mt else f"difiere: {mk} (Keras) vs {mt} (TFLite)"
    pk, pt = sum(c["params"] for c in kc), sum(c["params"] for c in tc)
    res["e"] = "igual" if pk == pt else f"difiere: {pk} (Keras con BN plegado) vs {pt} (TFLite)"
    # (f) conexiones residuales: ADD y, para cada uno, los productores de sus dos entradas
    a_k = [i for i, c in enumerate(kc) if c["tipo"] == "ADD"]
    a_t = [j for j, c in enumerate(tc) if c["tipo"] == "ADD"]
    mapa = {i: j for i, j in pares if j is not None}
    mapa[-1] = -1
    difs_f = []
    if len(a_k) != len(a_t):
        difs_f.append(f"número de ADD {len(a_k)} (Keras) vs {len(a_t)} (TFLite)")
    for i in a_k:
        j = mapa.get(i)
        if j is None or tc[j]["tipo"] != "ADD":
            difs_f.append(f"ADD de Keras {kc[i]['capa']} sin ADD equivalente")
            continue
        pk_ = sorted(mapa.get(p, f"?{p}") for p in kc[i]["productores"])
        if [str(x) for x in pk_] != [str(x) for x in tc[j]["productores"]]:
            difs_f.append(f"ADD {kc[i]['capa']}: productores (índices TFLite) {pk_} vs {tc[j]['productores']}")
    res["f"] = "igual" if not difs_f else "difiere: " + " | ".join(difs_f)
    res.update(mac_k=mk, mac_t=mt, par_k=pk, par_t=pt, add_k=len(a_k), add_t=len(a_t),
               capas_k=len(kc), capas_t=len(tc))
    return filas, res


# ---------------------------------------------------------------- utilidades
def sha256(ruta):
    return hashlib.sha256(Path(ruta).read_bytes()).hexdigest()


def commit_de(repo):
    """Commit de HEAD leyendo .git sin ejecutar git."""
    git = repo / ".git"
    head = (git / "HEAD").read_text().strip()
    if not head.startswith("ref:"):
        return head
    ref = head.split(" ", 1)[1]
    if (git / ref).exists():
        return (git / ref).read_text().strip()
    for linea in (git / "packed-refs").read_text().splitlines():
        if linea.endswith(" " + ref):
            return linea.split(" ")[0]
    return "desconocido"


def escribir_csv(ruta, columnas, filas):
    with open(ruta, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=columnas, lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(filas)


COLS_CAPAS = ["n", "emparejamiento", "capa_keras", "paso_tflite"] + [
    f"{c}_{lado}" for c in ["tipo", "kernel", "stride", "padding", "cout", "salida", "activacion", "MAC", "params"]
    for lado in ("keras", "tflite")] + ["resultado", "nota"]
COLS_CONTRASTE = [
    "modelo", "definicion_oficial", "estado", "configuracion", "origen_configuracion",
    "entrada_keras", "entrada_tflite", "a_entrada",
    "capas_keras", "capas_tflite", "b_capas", "c_activaciones",
    "MAC_keras", "MAC_tflite", "d_MAC", "parametros_keras", "parametros_tflite", "e_parametros",
    "ADD_keras", "ADD_tflite", "f_conexiones_residuales", "resultado",
    "sha256_manifiesto", "sha256_local", "sha256_model_zoo", "sha256_coincide", "ruta_local", "ruta_model_zoo", "notas"]


def principal():
    repo = Path(__file__).resolve().parents[2]
    lab = repo.parent
    upstream = lab / "upstream" / "Wake_Vision"
    salida = repo / "results" / "fase1-3chan" / "contraste-wake-vision"
    salida.mkdir(parents=True, exist_ok=True)
    commit = commit_de(upstream)
    if commit != COMMIT_ESPERADO:
        raise SystemExit(f"upstream/Wake_Vision está en {commit}, se esperaba {COMMIT_ESPERADO}")
    with open(repo / "results" / "inventario-modelos" / "manifiesto.csv", newline="", encoding="utf-8") as f:
        manifiesto = {fila["nombre"]: fila for fila in csv.DictReader(f)}

    sustituciones, filas_contraste, detalle = set(), [], {}
    for nombre in MODELOS:
        m = manifiesto[nombre]
        ruta_tflite = lab / m["ruta"]
        zoo = upstream / "model_zoo" / Path(m["ruta"]).name
        sha_local, sha_zoo = sha256(ruta_tflite), sha256(zoo)
        script = upstream / DEFINICIONES[nombre]
        fila = dict(modelo=nombre, definicion_oficial=f"{DEFINICIONES[nombre]}", configuracion="", origen_configuracion="",
                    sha256_manifiesto=m["sha256"], sha256_local=sha_local, sha256_model_zoo=sha_zoo,
                    sha256_coincide="sí" if sha_local == sha_zoo == m["sha256"] else "NO",
                    ruta_local=m["ruta"], ruta_model_zoo=zoo.relative_to(lab).as_posix(), notas="")
        tf.keras.backend.clear_session()
        tc, entrada_t, _ = leer_tflite(ruta_tflite)
        try:
            if nombre == "mobilenetv2-wv":
                cfg = config_mobilenetv2(upstream)
                candidatos = [("declarada", cfg["input_shape"], cfg["alpha"])]
                candidatos += [("inferida", tuple(entrada_t[1:]), a) for a in (0.25, 0.35, 0.5, 0.75, 1.0)
                               if (tuple(entrada_t[1:]), a) != (cfg["input_shape"], cfg["alpha"])]
                elegido = None
                for origen, forma, alpha in candidatos:
                    tf.keras.backend.clear_session()
                    mk = tf.keras.applications.MobileNetV2(input_shape=forma, alpha=alpha, weights=None,
                                                           classes=cfg["classes"])
                    kc, entrada_k = leer_keras(mk)
                    filas, res = comparar(kc, tc, entrada_k, entrada_t)
                    if elegido is None:
                        elegido = (origen, forma, alpha, filas, res, kc, entrada_k)   # el declarado se informa si ninguno reproduce
                    if res["b"] == "igual" and res["e"] == "igual" and res["a"] == "igual":
                        elegido = (origen, forma, alpha, filas, res, kc, entrada_k)
                        break
                origen, forma, alpha, filas, res, kc, entrada_k = elegido
                reproduce = res["b"] == "igual" and res["e"] == "igual" and res["a"] == "igual"
                fila["configuracion"] = f"input_shape={fmt_dims(forma)}, alpha={alpha}, classes={cfg['classes']}, weights=None"
                fila["origen_configuracion"] = (
                    f"{origen}" + (" (valores por defecto de experiment_config.py aplicados en train.py; "
                                   "reproduce forma y parámetros del TFLite)" if reproduce and origen == "declarada"
                                   else " (ningún candidato reproduce el TFLite; se informa el declarado)" if not reproduce and origen == "declarada"
                                   else " (no coincide con la configuración declarada; reproduce forma y parámetros)" if reproduce
                                   else ""))
                fila["notas"] = f"train.py llama a {cfg['llamada']}; NO se demuestra con ello que el TFLite del model_zoo se entrenara con esa configuración"
            else:
                kmodel = construir_desde_script(script, sustituciones)
                kc, entrada_k = leer_keras(kmodel)
                filas, res = comparar(kc, tc, entrada_k, entrada_t)
                fila["origen_configuracion"] = "declarada (script oficial)"
        except NoContrastable as e:
            filas = [dict(n=j + 1, emparejamiento="solo TFLite", capa_keras="", paso_tflite=j,
                          **{f"{c}_keras": "" for c in ["tipo", "kernel", "stride", "padding", "cout", "salida",
                                                       "activacion", "MAC", "params"]},
                          **{f"{c}_tflite": t[c] for c in ["tipo", "kernel", "stride", "padding", "cout", "salida",
                                                          "activacion", "MAC", "params"]},
                          resultado="no contrastable", nota="") for j, t in enumerate(tc)]
            fila.update(estado="no contrastable", resultado=f"no contrastable: {e}",
                        entrada_tflite=fmt_dims(entrada_t[1:]), capas_tflite=len(tc),
                        MAC_tflite=sum(c["MAC"] for c in tc), parametros_tflite=sum(c["params"] for c in tc),
                        ADD_tflite=sum(c["tipo"] == "ADD" for c in tc),
                        notas="la arquitectura del TFLite solo se describe a nivel de grafo (capas-" + nombre + ".csv)")
            escribir_csv(salida / f"capas-{nombre}.csv", COLS_CAPAS, filas)
            filas_contraste.append(fila)
            continue
        iguales = all(res[c] == "igual" for c in "abcdef")
        fila.update(estado="comparado", entrada_keras=fmt_dims(entrada_k), entrada_tflite=fmt_dims(entrada_t[1:]),
                    a_entrada=res["a"], capas_keras=res["capas_k"], capas_tflite=res["capas_t"], b_capas=res["b"],
                    c_activaciones=res["c"], MAC_keras=res["mac_k"], MAC_tflite=res["mac_t"], d_MAC=res["d"],
                    parametros_keras=res["par_k"], parametros_tflite=res["par_t"], e_parametros=res["e"],
                    ADD_keras=res["add_k"], ADD_tflite=res["add_t"], f_conexiones_residuales=res["f"],
                    resultado="igual en todo" if iguales else "difiere: " + "; ".join(
                        f"({c}) {res[c][len('difiere: '):]}" for c in "abcdef" if res[c] != "igual"))
        escribir_csv(salida / f"capas-{nombre}.csv", COLS_CAPAS, filas)
        filas_contraste.append(fila)

    escribir_csv(salida / "contraste.csv", COLS_CONTRASTE, filas_contraste)
    procedencia = dict(
        wake_vision=dict(repositorio="upstream/Wake_Vision", commit=commit, solo_lectura=True),
        tensorflow=tf.__version__, keras=importlib.metadata.version("keras"), numpy=np.__version__,
        python=sys.version.split()[0],
        tensorflow_model_optimization="no instalado" if importlib.util.find_spec("tensorflow_model_optimization") is None else "instalado",
        sustituciones=sorted(sustituciones),
        metodo=("ast: solo el prefijo hasta `model = <llamada>`, verificado (imports, asignaciones, definiciones de "
                "funciones, llamadas de capas) antes de ejecutarlo; no se ejecuta entrenamiento ni E/S de upstream"),
        scripts_oficiales={n: DEFINICIONES[n] for n in MODELOS},
        sha256_scripts_oficiales={n: sha256(upstream / DEFINICIONES[n]) for n in MODELOS},
        sha256_tflite={fila["modelo"]: dict(local=fila["sha256_local"], model_zoo=fila["sha256_model_zoo"],
                                            manifiesto=fila["sha256_manifiesto"]) for fila in filas_contraste},
        script_contraste="scripts/vision/contraste_wake_vision.py")
    (salida / "procedencia.json").write_text(json.dumps(procedencia, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
                                             encoding="utf-8")
    for fila in filas_contraste:
        print(f"{fila['modelo']}: {fila['resultado'][:300]}")


if __name__ == "__main__":
    try:
        principal()
    except ExtraccionAbortada as e:
        print(f"ABORTADO: {e}", file=sys.stderr)
        sys.exit(2)
