"""Ingeniería inversa determinista de modelos TFLite para microcontroladores.

Uso (en .tflite-venv, TensorFlow 2.15):
    python -I scripts/vision/analizar_tflite.py --salida <dir> nombre=ruta.tflite [nombre=ruta.tflite ...]

Para cada modelo reconstruye, a partir del flatbuffer:
- operadores en orden de ejecución, con stride, padding, dilatación, activación
  fusionada y cuantización (operadores.csv);
- tensores con productor, último consumidor y clase (tensores.csv, en el mismo
  formato que results/modelos/ingenieria-tinyissimo-v8/tensores.csv, apto para
  scripts/vision/simular_arena.py);
- memoria lógica por paso y pico de activaciones (memoria.csv);
- MAC nominales, parámetros y bytes de pesos (resumen.json).
Además ejecuta el intérprete de TFLite con una entrada pseudoaleatoria fija
(semilla 0) con kernels de referencia y guarda entrada y salida para validar
otros runtimes.

Convenciones del pico lógico (las mismas del análisis ONNX de V8): ejecución
serial en el orden del subgrafo, la salida de un paso se reserva antes de
liberar sus entradas, la vida de un tensor incluye a su último consumidor, no
hay alias entre tensores (por ejemplo, RESHAPE no se fusiona) y las salidas del
modelo viven hasta el final. Las cifras son teóricas: no incluyen scratch de
kernels, metadatos del runtime ni alineación, salvo en las dos arenas, que
alinean a 16 B. No miden RAM física de ningún MCU.

Dos arenas distintas (corrección del 2026-12-05, documentada en
docs/model-analysis/arena-tflm-esp-nn.md, §6):
- arena_greedy_alineada_B: greedy **genérico** de primer hueco, por tamaño sin
  alinear descendente y con desempate por productor. No es el planificador de TFLM.
- arena_tflm_B: head de la arena del GreedyMemoryPlanner de TFLM, sin scratch, con
  sus vidas, su alineación y su desempate exactos (planificador_tflm.py).

Auditoría del 2026-12-04 (etapa 2; versión original en el commit a19021f del PR
#48, revertido en el PR #50). La política «PAD fusionado» del PR #48 eliminaba
cualquier PAD. Ahora cada PAD se clasifica con su tensor `paddings` y sus
consumidores reales:
- «te»: relleno solo espacial, simétrico, igual a floor(k/2) del kernel cuadrado
  de su único consumidor CONV_2D/DEPTHWISE_CONV_2D, que es el operador siguiente
  (supuestos de TinyEngine, TfliteConvertor.py:159-169 y conv2d.py:86-93);
- «espacial»: relleno solo espacial (simétrico o no) y todos los consumidores son
  CONV_2D/DEPTHWISE_CONV_2D (requiere kernels con padding explícito asimétrico);
- el resto (p. ej., relleno de canales antes de un ADD en MicroNets) no se fusiona.
«convencion_tinyengine» aplica «te» + DW in situ y, como TinyEngine (SKIP_OPs),
no ejecuta QUANTIZE/DEQUANTIZE/RESHAPE en la arena: sirve para contrastar con su
planificador real (scripts/vision/planificar_tinyengine.py).
La DW in situ exige además depth_multiplier = 1. «pad_todos_y_dw» reproduce la
política original del PR #48 para comparar.
"""
import argparse
import csv
import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import tensorflow as tf
from tensorflow.lite.python import schema_py_generated as esquema
from tensorflow.lite.tools import flatbuffer_utils

sys.path.insert(0, str(Path(__file__).resolve().parent))      # python -I no añade el directorio del script
from planificador_tflm import arena_tflm, vidas_tflm             # noqa: E402

NOMBRES_OP = {v: k for k, v in vars(esquema.BuiltinOperator).items() if not k.startswith("_")}
NOMBRES_TIPO = {v: k for k, v in vars(esquema.TensorType).items() if not k.startswith("_")}
NOMBRES_ACT = {v: k for k, v in vars(esquema.ActivationFunctionType).items() if not k.startswith("_")}
BYTES_TIPO = {"FLOAT32": 4, "INT32": 4, "UINT8": 1, "INT8": 1, "INT16": 2, "INT64": 8,
              "BOOL": 1, "FLOAT16": 2, "UINT32": 4, "UINT16": 2, "INT4": 0.5}
ALINEACION = 16
# Operadores cuyas constantes son pesos y sesgos; el resto (ejes, formas, tablas) son auxiliares.
CON_PESOS = {"CONV_2D", "DEPTHWISE_CONV_2D", "FULLY_CONNECTED", "TRANSPOSE_CONV"}


def sha256(ruta):
    return hashlib.sha256(Path(ruta).read_bytes()).hexdigest()


def codigo_op(modelo, op):
    codigo = modelo.operatorCodes[op.opcodeIndex]
    # Los códigos < 127 pueden venir en el campo heredado deprecatedBuiltinCode.
    return NOMBRES_OP.get(max(codigo.builtinCode, codigo.deprecatedBuiltinCode), f"CODIGO_{codigo.builtinCode}")


def opciones(op):
    """Atributos arquitectónicos de las opciones del operador, si existen."""
    o = op.builtinOptions
    if o is None:
        return {}
    res = {}
    for campo, clave in [("strideH", "stride_h"), ("strideW", "stride_w"), ("dilationHFactor", "dilatacion_h"),
                         ("dilationWFactor", "dilatacion_w"), ("filterHeight", "filtro_h"), ("filterWidth", "filtro_w"),
                         ("depthMultiplier", "multiplicador")]:
        if hasattr(o, campo):
            res[clave] = getattr(o, campo)
    if hasattr(o, "padding"):
        res["padding"] = {0: "SAME", 1: "VALID"}.get(o.padding, o.padding)
    if hasattr(o, "fusedActivationFunction"):
        res["activacion"] = NOMBRES_ACT.get(o.fusedActivationFunction, o.fusedActivationFunction)
    return res


def mac(nombre_op, entradas, salidas, formas):
    """MAC nominales a partir de las formas (NHWC); 0 para operadores sin productos."""
    sal = formas[salidas[0]] if salidas else []
    if nombre_op == "CONV_2D":
        cout, kh, kw, cin_g = formas[entradas[1]]
        return int(np.prod(sal[:-1])) * cout * kh * kw * cin_g
    if nombre_op == "DEPTHWISE_CONV_2D":
        _, kh, kw, cout = formas[entradas[1]]
        return int(np.prod(sal[:-1])) * cout * kh * kw
    if nombre_op == "FULLY_CONNECTED":
        cout, cin = formas[entradas[1]][-2:]
        return int(np.prod(sal)) // cout * cout * cin
    if nombre_op == "TRANSPOSE_CONV":
        cout, kh, kw, cin = formas[entradas[1]]
        return int(np.prod(formas[entradas[2]][:-1])) * cin * kh * kw * cout
    return 0


def analizar(nombre, ruta, destino):
    modelo = flatbuffer_utils.read_model(str(ruta))
    assert len(modelo.subgraphs) == 1, "solo se admite un subgrafo"
    sg = modelo.subgraphs[0]
    formas = {i: [int(d) for d in (t.shape if t.shape is not None else [])] for i, t in enumerate(sg.tensors)}
    tipos = {i: NOMBRES_TIPO.get(t.type, str(t.type)) for i, t in enumerate(sg.tensors)}
    nombres = {i: (t.name.decode() if isinstance(t.name, bytes) else t.name) for i, t in enumerate(sg.tensors)}
    tam = {i: int(np.ceil(np.prod(formas[i] or [1]) * BYTES_TIPO.get(tipos[i], 4))) for i in formas}
    constante = {i: bool(modelo.buffers[t.buffer].data is not None and len(modelo.buffers[t.buffer].data))
                 for i, t in enumerate(sg.tensors)}
    entradas_modelo, salidas_modelo = list(sg.inputs), list(sg.outputs)

    productor, consumidores = {}, defaultdict(list)
    for i in entradas_modelo:
        productor[i] = 0
    filas_op, io_pasos = [], []
    info_pad, multiplicador, nucleo = {}, {}, {}
    for paso, op in enumerate(sg.operators, start=1):
        nop = codigo_op(modelo, op)
        ent = [int(x) for x in op.inputs if x >= 0]
        sal = [int(x) for x in op.outputs]
        for x in ent:
            consumidores[x].append(paso)
        for x in sal:
            productor[x] = paso
        pesos = [x for x in ent if constante[x]]
        act = [x for x in ent if not constante[x]]
        io_pasos.append((nop, act, sal))
        if nop in ("PAD", "PADV2"):
            t_pad = sg.tensors[op.inputs[1]]
            datos = modelo.buffers[t_pad.buffer].data
            dt = np.int64 if t_pad.type == 4 else np.int32  # TensorType 4 = INT64
            info_pad[paso] = np.frombuffer(np.asarray(datos, np.uint8).tobytes(), dtype=dt).reshape(-1, 2)
        if nop == "DEPTHWISE_CONV_2D":
            multiplicador[paso] = opciones(op).get("multiplicador", 1)
            nucleo[paso] = formas[op.inputs[1]][1:3]
        elif nop == "CONV_2D":
            nucleo[paso] = formas[op.inputs[1]][1:3]
        q = sg.tensors[sal[0]].quantization if sal else None
        filas_op.append(dict(
            paso=paso, operador=nop,
            entradas=";".join(f"{formas[x]}" for x in act), salida=";".join(f"{formas[x]}" for x in sal),
            tipo_salida=tipos[sal[0]] if sal else "",
            MAC=mac(nop, ent, sal, formas),
            kernel=("x".join(map(str, formas[ent[1]][1:3])) if nop in {"CONV_2D", "DEPTHWISE_CONV_2D", "TRANSPOSE_CONV"} else ""),
            parametros=(sum(int(np.prod(formas[x] or [1])) for x in pesos) if nop in CON_PESOS else 0),
            constantes_auxiliares=(0 if nop in CON_PESOS else sum(int(np.prod(formas[x] or [1])) for x in pesos)),
            bytes_pesos=sum(tam[x] for x in pesos),
            escalas_por_canal=max([len(sg.tensors[x].quantization.scale) for x in pesos
                                   if sg.tensors[x].quantization is not None and sg.tensors[x].quantization.scale is not None] or [0]),
            escala_salida=(float(q.scale[0]) if q is not None and q.scale is not None and len(q.scale) else ""),
            punto_cero_salida=(int(q.zeroPoint[0]) if q is not None and q.zeroPoint is not None and len(q.zeroPoint) else ""),
            **{k: v for k, v in opciones(op).items()},
            nombre_salida=nombres[sal[0]] if sal else ""))
    n_pasos = len(sg.operators)

    activaciones = [i for i in formas if not constante[i] and (i in productor)]
    filas_t = []
    for i in activaciones:
        ultimo = n_pasos + 1 if i in salidas_modelo else max(consumidores[i] or [productor[i]])
        clase = "entrada" if i in entradas_modelo else ("salida" if i in salidas_modelo else "activacion")
        filas_t.append(dict(tensor=nombres[i] or f"t{i}", forma=json.dumps(formas[i]), tipo=tipos[i], bytes=tam[i],
                            clase=clase, productor=productor[i], ultimo_uso=ultimo,
                            consumidores=json.dumps(consumidores[i])))
    for i in formas:
        if constante[i]:
            filas_t.append(dict(tensor=nombres[i] or f"t{i}", forma=json.dumps(formas[i]), tipo=tipos[i], bytes=tam[i],
                                clase="inicializador", productor="", ultimo_uso="",
                                consumidores=json.dumps(consumidores[i])))

    memoria, pico, paso_pico = [], 0, 0
    vivos_act = [f for f in filas_t if f["clase"] != "inicializador"]
    for paso in range(0, n_pasos + 1):
        vivos = [f for f in vivos_act if f["productor"] <= paso <= f["ultimo_uso"]]
        total = sum(f["bytes"] for f in vivos)
        memoria.append(dict(paso=paso, operador=filas_op[paso - 1]["operador"] if paso else "entrada",
                            bytes_simultaneos=total, vivos=json.dumps([f["tensor"] for f in vivos])))
        if total > pico:
            pico, paso_pico = total, paso

    arena = arena_greedy(vivos_act)
    arena_tflm_b = arena_tflm(vidas_tflm(modelo)[0])
    # Clasificación de cada PAD según sus condiciones reales de fusión.
    pads_te, pads_esp, pads_todos = set(), set(), set(info_pad)
    for paso_p, pp_ in info_pad.items():
        y = io_pasos[paso_p - 1][2][0]
        cons = consumidores[y]
        espacial = not pp_[0].any() and not pp_[3].any()
        a_conv = bool(cons) and all(io_pasos[c - 1][0] in ("CONV_2D", "DEPTHWISE_CONV_2D") for c in cons)
        if espacial and a_conv:
            pads_esp.add(paso_p)
            kh, kw = nucleo[cons[0]]
            if cons == [paso_p + 1] and kh == kw and (pp_[1] == kh // 2).all() and (pp_[2] == kh // 2).all():
                pads_te.add(paso_p)
    politicas = dict(pads_total=len(pads_todos), pads_espaciales_fusionables=len(pads_esp),
                     pads_compatibles_tinyengine=len(pads_te))
    for clave, pads, dw in [("dw_in_situ", set(), True), ("pad_te", pads_te, False), ("pad_espacial", pads_esp, False),
                            ("pad_te_y_dw", pads_te, True), ("pad_espacial_y_dw", pads_esp, True),
                            ("pad_todos_y_dw", pads_todos, True), ("convencion_tinyengine", pads_te, True)]:
        pk, pp, ndw = pico_politica(io_pasos, productor, consumidores, tam, formas, salidas_modelo,
                                    entradas_modelo, n_pasos, pads, dw, multiplicador,
                                    omitir_conversiones=clave == "convencion_tinyengine")
        politicas[f"pico_{clave}_B"] = pk
        politicas[f"paso_pico_{clave}"] = pp
        if dw:
            politicas[f"depthwise_in_situ_{clave}"] = ndw
    entrada_ref, salida_ref, plan = referencia(ruta, destino)
    # El intérprete debe ejecutar exactamente los operadores del flatbuffer y en el mismo orden.
    assert plan == [f["operador"] for f in filas_op], "el plan del intérprete difiere del flatbuffer"
    hist = Counter(f["operador"] for f in filas_op)
    mayor = max(filas_op, key=lambda f: f["MAC"])
    resumen = dict(
        modelo=nombre, archivo=str(ruta).replace("\\", "/"), sha256=sha256(ruta), bytes_archivo=Path(ruta).stat().st_size,
        version_esquema=int(modelo.version), tensorflow=tf.__version__,
        entrada=dict(forma=formas[entradas_modelo[0]], tipo=tipos[entradas_modelo[0]]),
        salida=dict(forma=formas[salidas_modelo[0]], tipo=tipos[salidas_modelo[0]]),
        operadores=n_pasos, histograma=dict(hist.most_common()),
        MAC_total=sum(f["MAC"] for f in filas_op), parametros=sum(f["parametros"] for f in filas_op),
        bytes_constantes=sum(tam[i] for i in formas if constante[i]),
        tensores_activacion=len(vivos_act), pico_logico_B=pico, paso_pico=paso_pico,
        operador_pico=memoria[paso_pico]["operador"], vivos_en_pico=json.loads(memoria[paso_pico]["vivos"]),
        arena_greedy_alineada_B=arena, arena_tflm_B=arena_tflm_b, **politicas, sin_reutilizacion_B=sum(f["bytes"] for f in vivos_act),
        operador_mas_MAC=dict(paso=mayor["paso"], operador=mayor["operador"], MAC=mayor["MAC"], salida=mayor["salida"]),
        sha256_entrada_ref=entrada_ref, sha256_salida_ref=salida_ref)
    escribir(destino / "operadores.csv", filas_op)
    escribir(destino / "tensores.csv", filas_t)
    escribir(destino / "memoria.csv", memoria)
    (destino / "resumen.json").write_text(json.dumps(resumen, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return resumen


def pico_politica(io_pasos, productor, consumidores, tam, formas, salidas, entradas, n_pasos,
                  pads_fusionables, dw_in_situ, multiplicador, omitir_conversiones=False):
    """Pico lógico bajo dos políticas de runtime descritas para motores generadores de código.

    Supuestos explícitos (simulación, no verificados en ningún runtime):
    - pads_fusionables: pasos PAD que no materializan su salida; su consumidor lee
      la entrada con padding implícito (el tensor con relleno no ocupa memoria);
    - dw_in_situ: un DEPTHWISE_CONV_2D escribe sobre el buffer de su entrada si
      es el último consumidor de ese buffer y no es la entrada del modelo; el
      buffer ocupa max(entrada, salida) y durante el paso se suma un temporal de
      un canal de salida (H_out·W_out elementos).
    """
    alias, miembros, sin_bytes = {}, {}, set()

    def raiz(t):
        while t in alias:
            t = alias[t]
        return t

    def unir(hijo, padre):
        r = raiz(padre)
        alias[hijo] = r
        miembros.setdefault(r, {r}).add(hijo)

    def ultimo(r):
        return max((n_pasos + 1) if m in salidas else max(consumidores[m] or [productor[m]])
                   for m in miembros.get(r, {r}))

    temporal, n_dw = defaultdict(int), 0
    for paso, (nop, act, sal) in enumerate(io_pasos, start=1):
        if not act or not sal:
            continue
        x, y = act[0], sal[0]
        if omitir_conversiones and nop in {"QUANTIZE", "DEQUANTIZE", "RESHAPE"}:
            # Convención de TinyEngine (constant.py:29, SKIP_OPs): la conversión no se
            # ejecuta en la arena; el tensor float de entrada o salida no ocupa memoria.
            unir(y, x)
            for t in (x, y):
                if tam[t] == 4 * int(np.prod(formas[t] or [1])):
                    sin_bytes.add(t)
        elif paso in pads_fusionables and x not in salidas:
            unir(y, x)
            sin_bytes.add(y)
        elif (dw_in_situ and nop == "DEPTHWISE_CONV_2D" and multiplicador.get(paso, 1) == 1
              and raiz(x) not in entradas and ultimo(raiz(x)) == paso):
            unir(y, x)
            n_dw += 1
            h, w = formas[y][1:3]
            temporal[paso] += h * w * (tam[y] // max(1, int(np.prod(formas[y]))))
    grupos = defaultdict(list)
    for t in productor:
        grupos[raiz(t)].append(t)
    intervalos = []
    for r, ms in grupos.items():
        tam_grupo = max([tam[m] for m in ms if m not in sin_bytes] or [0])
        intervalos.append((min(productor[m] for m in ms), ultimo(r), tam_grupo))
    pico, paso_pico = 0, 0
    for paso in range(n_pasos + 1):
        total = sum(b for i, f, b in intervalos if i <= paso <= f) + temporal[paso]
        if total > pico:
            pico, paso_pico = total, paso
    return pico, paso_pico, n_dw


def arena_greedy(tensores):
    """Greedy genérico: primer hueco por tamaño sin alinear descendente y desempate por productor.

    No reproduce el GreedyMemoryPlanner de TFLM, que ordena por tamaño alineado y desempata por orden de
    inserción invertido. Por eso puede dar menos que TFLM: en mcunet-in3, 397 920 B frente a 416 832 B.
    La arena de TFLM está en arena_tflm_B (planificador_tflm.py).
    """
    colocados = []
    for t in sorted(tensores, key=lambda f: (-f["bytes"], f["productor"])):
        tam = -(-t["bytes"] // ALINEACION) * ALINEACION
        conflictos = sorted((c["off"], c["fin"]) for c in colocados
                            if max(c["productor"], t["productor"]) <= min(c["ultimo_uso"], t["ultimo_uso"]))
        off = 0
        for ini, fin in conflictos:
            if off + tam <= ini:
                break
            off = max(off, fin)
        colocados.append(dict(t, off=off, fin=off + tam))
    return max((c["fin"] for c in colocados), default=0)


def referencia(ruta, destino):
    """Ejecuta el intérprete TFLite (un hilo) con una entrada fija y guarda entrada y salida.

    Se usan los kernels de referencia (BUILTIN_REF): el resolutor por defecto
    añade un nodo DELEGATE de XNNPACK que sustituye operadores y cambia el plan.
    """
    interprete = tf.lite.Interpreter(model_path=str(ruta), num_threads=1,
                                     experimental_op_resolver_type=tf.lite.experimental.OpResolverType.BUILTIN_REF)
    interprete.allocate_tensors()
    det = interprete.get_input_details()[0]
    info = np.iinfo(det["dtype"]) if np.issubdtype(det["dtype"], np.integer) else None
    rng = np.random.default_rng(0)
    if info is not None:
        x = rng.integers(info.min, info.max, size=det["shape"], endpoint=True, dtype=det["dtype"])
    else:
        x = rng.random(det["shape"], dtype=np.float32)
    plan = [o["op_name"] for o in interprete._get_ops_details()]
    interprete.set_tensor(det["index"], x)
    interprete.invoke()
    y = interprete.get_tensor(interprete.get_output_details()[0]["index"])
    fixtures = destino / "fixtures"
    fixtures.mkdir(exist_ok=True)
    (fixtures / "entrada.bin").write_bytes(x.tobytes())
    (fixtures / "salida_tflite.bin").write_bytes(y.tobytes())
    (fixtures / "formato.json").write_text(json.dumps(dict(
        entrada=dict(forma=list(map(int, x.shape)), dtype=str(x.dtype)),
        salida=dict(forma=list(map(int, y.shape)), dtype=str(y.dtype), valores=y.flatten().tolist()[:64]))) + "\n",
        encoding="utf-8")
    return hashlib.sha256(x.tobytes()).hexdigest(), hashlib.sha256(y.tobytes()).hexdigest(), plan


def escribir(ruta, filas):
    campos = list(dict.fromkeys(k for f in filas for k in f))
    with open(ruta, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        w.writerows(filas)


def principal():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--salida", type=Path, required=True)
    p.add_argument("modelos", nargs="+", help="nombre=ruta.tflite")
    args = p.parse_args()
    filas = []
    for item in args.modelos:
        nombre, ruta = item.split("=", 1)
        destino = args.salida / nombre
        destino.mkdir(parents=True, exist_ok=True)
        r = analizar(nombre, Path(ruta), destino)
        filas.append({k: r[k] for k in ("modelo", "entrada", "salida", "operadores", "parametros", "bytes_constantes",
                                        "MAC_total", "pico_logico_B", "operador_pico", "paso_pico",
                                        "arena_greedy_alineada_B", "arena_tflm_B", "pads_total", "pads_espaciales_fusionables",
                                        "pads_compatibles_tinyengine", "pico_dw_in_situ_B", "pico_pad_te_B",
                                        "pico_pad_espacial_B", "pico_pad_te_y_dw_B", "pico_pad_espacial_y_dw_B",
                                        "pico_pad_todos_y_dw_B", "pico_convencion_tinyengine_B", "sin_reutilizacion_B",
                                        "sha256")})
        print(nombre, r["MAC_total"], r["pico_logico_B"], r["pico_pad_te_y_dw_B"], r["pico_pad_espacial_y_dw_B"],
              r["pico_pad_todos_y_dw_B"])
    for f in filas:
        f["entrada"] = f"{f['entrada']['forma']} {f['entrada']['tipo']}"
        f["salida"] = f"{f['salida']['forma']} {f['salida']['tipo']}"
    escribir(args.salida / "comparacion.csv", filas)


if __name__ == "__main__":
    principal()
