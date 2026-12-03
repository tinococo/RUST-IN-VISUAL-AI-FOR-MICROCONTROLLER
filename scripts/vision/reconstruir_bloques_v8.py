"""Contrasta las formas, parámetros y MACs de cada bloque del YAML local."""

import argparse
import csv
import sys
from pathlib import Path

import numpy as np
import torch


def comprobar_decodificacion(cabeza, salida, mapas):
    """Reconstruye en NumPy las cajas y las clases a partir de los logits reales."""
    cajas = []
    clases = []
    for indice, mapa in enumerate(mapas):
        lote, canales, alto, ancho = mapa.shape
        if lote != 1 or canales != 36:
            raise ValueError(f"Forma de Detect inesperada: {mapa.shape}")
        logits = mapa.detach().numpy().astype(np.float64).reshape(36, -1)
        distribucion = logits[:16].reshape(4, 4, -1)
        exponenciales = np.exp(distribucion - distribucion.max(axis=1, keepdims=True))
        probabilidad = exponenciales / exponenciales.sum(axis=1, keepdims=True)
        distancia = (probabilidad * np.arange(4)[None, :, None]).sum(axis=1)
        fila, columna = np.indices((alto, ancho))
        anclas = np.stack((columna.ravel(), fila.ravel())) + 0.5
        esquina_min = anclas - distancia[:2]
        esquina_max = anclas + distancia[2:]
        centro = (esquina_min + esquina_max) / 2
        cajas.append(np.vstack((centro, esquina_max - esquina_min)) * float(cabeza.stride[indice]))
        clases.append(1 / (1 + np.exp(-logits[16:])))
    reconstruida = np.vstack((np.concatenate(cajas, axis=1), np.concatenate(clases, axis=1)))
    observada = salida.detach().numpy()[0]
    np.testing.assert_allclose(reconstruida, observada, atol=1e-4, rtol=1e-3)
    return np.max(np.abs(reconstruida - observada))


def principal():
    opciones = argparse.ArgumentParser(description=__doc__)
    opciones.add_argument("upstream", type=Path)
    opciones.add_argument("csv", type=Path)
    argumentos = opciones.parse_args()
    raiz = argumentos.upstream.resolve()
    sys.path.insert(0, str(raiz))
    from ultralytics import YOLO

    yaml = raiz / "ultralytics/cfg/models/tinyissimo/tinyissimo-v8.yaml"
    torch.manual_seed(42)
    red = YOLO(str(yaml)).model.cpu().eval()
    filas = []
    observadores = []

    def registrar_conv(fila):
        def observar(capa, entradas, salida):
            area = capa.kernel_size[0] * capa.kernel_size[1]
            fila["mac_conv"] += salida.numel() * (capa.in_channels // capa.groups) * area
            fila["conv"] += 1
        return observar

    def registrar_salida(fila):
        def observar(capa, entradas, salida):
            tensor = salida[0] if isinstance(salida, tuple) else salida
            fila["salida"] = "x".join(map(str, tensor.shape))
        return observar

    for bloque in red.model:
        parametros = list(bloque.parameters())
        fila = dict(bloque=bloque.i, origen=bloque.f, modulo=type(bloque).__name__,
                    parametros=sum(p.numel() for p in parametros),
                    entrenables=sum(p.numel() for p in parametros if p.requires_grad),
                    conv=0, mac_conv=0, salida="")
        filas.append(fila)
        observadores.append(bloque.register_forward_hook(registrar_salida(fila)))
        for capa in bloque.modules():
            if isinstance(capa, torch.nn.Conv2d):
                observadores.append(capa.register_forward_hook(registrar_conv(fila)))

    try:
        with torch.inference_mode():
            salida, mapas = red(torch.zeros(1, 3, 128, 128))
            error = comprobar_decodificacion(red.model[-1], salida, mapas)
    finally:
        for observador in observadores:
            observador.remove()

    totales = tuple(sum(fila[k] for fila in filas)
                    for k in ("parametros", "entrenables", "conv", "mac_conv"))
    if totales != (839392, 839388, 64, 44901120) or filas[-1]["salida"] != "1x24x336":
        raise ValueError(f"Discrepancia con el registro de referencia: {totales}, {filas[-1]}")
    argumentos.csv.parent.mkdir(parents=True, exist_ok=True)
    with argumentos.csv.open("w", newline="", encoding="utf-8") as archivo:
        tabla = csv.DictWriter(archivo, fieldnames=filas[0])
        tabla.writeheader()
        tabla.writerows(filas)
    print(f"Parámetros, entrenables, convoluciones y MACs nominales: {totales}")
    print(f"Error absoluto máximo en la decodificación independiente: {error:.12g}")


if __name__ == "__main__":
    principal()
