"""EtinyNet en Keras, fiel a upstream/etinynet-aztc/etinynet.py (MXNet Gluon; commit en COMMIT).

Solo sirve para estudiar grafo, arena y latencia con pesos sintéticos (ver generar_tflite_sintetico.py);
no se usan los pesos del repositorio original, que no tiene licencia.

Decisiones de fidelidad al código original:
- _add_conv: Conv2D sin sesgo -> ReLU (si `active`) -> BatchNorm. El BN va DESPUÉS de la ReLU, como en
  Gluon, así que el conversor de TFLite no puede plegarlo en la convolución. No se "corrige" el orden.
- Relleno: Gluon rellena simétricamente con pad=1. Con stride 1 y kernel 3, padding='same' es idéntico.
  Con stride 2, 'same' de TensorFlow rellena de forma asimétrica (0 arriba/izquierda, 1 abajo/derecha),
  así que se usa ZeroPadding2D(1) + padding='valid' para reproducir la alineación simétrica de MXNet.
- BatchNorm de Gluon: momentum 0,9 y epsilon 1e-5 (no los valores por defecto de Keras).
- MaxPool2D((2,2)): en Gluon el stride por defecto es el tamaño del pool, y no hay relleno.
"""
import numpy as np
import tensorflow as tf
from tensorflow.keras import layers


def _bn(nombre):
    return layers.BatchNormalization(momentum=0.9, epsilon=1e-5, name=nombre)


def _add_conv(x, nombre, canales, kernel=1, stride=1, groups=1, active=True):
    """Conv2D sin sesgo -> [ReLU] -> BN, equivalente a _add_conv del original (pad=1 si kernel=3)."""
    if kernel == 3:
        if stride == 1:
            pad = "same"
        else:
            x = layers.ZeroPadding2D(1, name=nombre + "_pad")(x)
            pad = "valid"
    else:
        pad = "valid"
    if groups == 1:
        x = layers.Conv2D(canales, kernel, strides=stride, padding=pad, use_bias=False, name=nombre)(x)
    else:   # groups == canales de entrada == canales de salida: convolución depthwise
        x = layers.DepthwiseConv2D(kernel, strides=stride, padding=pad, use_bias=False, name=nombre)(x)
    if active:
        x = layers.ReLU(name=nombre + "_relu")(x)
    return _bn(nombre + "_bn")(x)


def _bottleneck(x, nombre, canales, stride, shortcut):
    c0, c1 = int(canales[0]), int(canales[1])
    use_shortcut1 = stride == 1 and c0 == c1 and bool(shortcut)
    use_shortcut2 = bool(shortcut)
    # out1: DW 3x3 (sin activación) + BN, y después 1x1 c0->c1 + ReLU + BN
    out = _add_conv(x, nombre + "_dw1", c0, kernel=3, stride=stride, groups=c0, active=False)
    out = _add_conv(out, nombre + "_pw", c1, kernel=1, active=True)
    if use_shortcut1:
        out = layers.Add(name=nombre + "_add1")([out, x])
    y = out
    # out2: DW 3x3 stride 1 + ReLU + BN
    out = _add_conv(out, nombre + "_dw2", c1, kernel=3, stride=1, groups=c1, active=True)
    if use_shortcut2:
        out = layers.Add(name=nombre + "_add2")([out, y])
    return out


def construir(multiplicador=1.0, resolucion=224, clases=1000):
    m = multiplicador
    entrada = layers.Input((resolucion, resolucion, 3), name="entrada")
    x = _add_conv(entrada, "stem", int(32 * m), kernel=3, stride=2, active=True)
    x = layers.MaxPooling2D((2, 2), name="stem_maxpool")(x)
    grupos = [
        ([[32, 32], [32, 32], [32, 32], [32, 32], [32, 128], [128, 128], [128, 128], [128, 128]],
         [1, 1, 1, 1, 2, 1, 1, 1], [0] * 8),
        ([[128, 192], [192, 192], [192, 192]], [2, 1, 1], [1, 1, 1]),
        ([[192, 256], [256, 256], [256, 512]], [2, 1, 1], [1, 1, 1]),
    ]
    for g, (cgs, strides, shortcuts) in enumerate(grupos, 1):
        for i, (cg, s, sc) in enumerate(zip(cgs, strides, shortcuts)):
            x = _bottleneck(x, f"f{g}_b{i}", np.int32(np.array(cg) * m), s, sc)
    x = layers.GlobalAveragePooling2D(keepdims=True, name="avg")(x)
    x = layers.Conv2D(clases, 1, use_bias=True, name="pred")(x)
    x = layers.Flatten(name="flatten")(x)
    return tf.keras.Model(entrada, x, name=f"etinynet_{m}_r{resolucion}")
