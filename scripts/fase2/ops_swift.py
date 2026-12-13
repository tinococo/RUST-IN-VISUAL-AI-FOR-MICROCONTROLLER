"""Emisión AOT de los operadores INT8 de la cabeza Swift-YOLO."""
import math
from functools import lru_cache

import numpy as np
from generar_aot import quantize_multiplier


@lru_cache(maxsize=None)
def tabla_logistica(escala, cero):
    """Evalúa la función discreta de 256 entradas una vez durante la generación."""
    import flatbuffers
    import tensorflow as tf
    from tensorflow.lite.python import schema_py_generated as s

    modelo = s.ModelT()
    modelo.version = 3
    modelo.buffers = [s.BufferT()]
    codigo = s.OperatorCodeT()
    codigo.builtinCode = codigo.deprecatedBuiltinCode = s.BuiltinOperator.LOGISTIC
    codigo.version = 2
    modelo.operatorCodes = [codigo]
    grafo = s.SubGraphT()
    grafo.inputs, grafo.outputs = [0], [1]
    grafo.tensors = []
    for sc, zp in [(escala, cero), (1/256, -128)]:
        t = s.TensorT()
        t.shape, t.type = [256], s.TensorType.INT8
        t.quantization = s.QuantizationParametersT()
        t.quantization.scale, t.quantization.zeroPoint = [sc], [zp]
        grafo.tensors.append(t)
    op = s.OperatorT()
    op.inputs, op.outputs = [0], [1]
    grafo.operators = [op]
    modelo.subgraphs = [grafo]
    builder = flatbuffers.Builder(512)
    builder.Finish(modelo.Pack(builder), file_identifier=b"TFL3")
    ref = tf.lite.Interpreter(model_content=bytes(builder.Output()),
                              experimental_op_resolver_type=tf.lite.experimental.OpResolverType.BUILTIN_REF)
    ref.allocate_tensors()
    ref.set_tensor(0, np.arange(-128,128,dtype=np.int8))
    ref.invoke()
    return ref.get_tensor(1).tolist()


def emitir(g, n, op, ins, outs):
    x, y = ins[0], outs[0]
    r, w = g.r(x), g.w(y)
    forma = list(map(int,g.shape(x)))
    destino = list(map(int,g.shape(y)))
    def constante(idx):
        return np.asarray(g.data(idx)).flatten().tolist()
    def llamada(fn, args):
        return f"crate::swift::{fn}({', '.join(map(str,args))});"
    if n == "LOGISTIC":
        assert g.q(y) == (1/256, -128)
        return llamada("logistica",[r,w,"&"+str(tabla_logistica(*g.q(x)))])
    if n == "RESHAPE":
        return f"({w}).copy_from_slice({r});"
    if n == "TRANSPOSE":
        perm = constante(ins[1])
        pasos = [math.prod(forma[i+1:]) for i in perm]
        return llamada("transponer",[r,w,destino,pasos])
    if n == "PADV2":
        arriba, izquierda = constante(ins[1])[2:6:2]
        return llamada("pad",[r,w,forma[2],destino[2],forma[3],arriba,izquierda,int(np.asarray(g.data(ins[2])).view(np.int8).item())])
    if n == "MUL":
        assert op.builtinOptions.fusedActivationFunction == 0
        a, za = g.q(x)
        b, zb = g.q(ins[1])
        c, zc = g.q(y)
        m, shift = quantize_multiplier(float(a)*float(b)/float(c))
        return llamada("multiplicar",[r,g.r(ins[1]),w,[int(za),int(zb),int(zc)],m,shift])
    if n in ("SPLIT_V","CONCATENATION"):
        unir = n == "CONCATENATION"
        eje = int(op.builtinOptions.axis if unir else constante(ins[2])[0])
        paso = math.prod((destino if unir else forma)[eje:])
        inicio, lineas = 0, []
        for idx in ins if unir else outs:
            ancho = math.prod(map(int,g.shape(idx)[eje:]))
            args = [g.r(idx),w,ancho,paso,0,inicio] if unir else [r,g.w(idx),paso,ancho,inicio,0]
            lineas.append(llamada("copiar_columnas",args+[ancho]))
            inicio += ancho
        assert inicio == paso
        return lineas
    raise ValueError(f"Operador Swift desconocido: {n}")
