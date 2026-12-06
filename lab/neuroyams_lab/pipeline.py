"""Orquestación sin interfaz: muestra → estímulos → preprocesado → motor → ejecución."""
from __future__ import annotations

import numpy as np

from .estimulos import aplicar_cadena, descripcion_estimulos, generar_secuencia, nuevo_rng
from .experimentos import Ejecucion, construir_manifiesto, descripcion_fuente
from .preprocesado import preprocesar


def fotogramas(img: np.ndarray, cadena: list[dict], variaciones: dict | None, n: int,
               semilla: int) -> list[tuple[np.ndarray, list[dict]]]:
    """Con cadena vacía y sin variaciones, el fotograma es la imagen original."""
    if not cadena:
        return [(img, [])]
    if not variaciones and n <= 1:
        im, ef = aplicar_cadena(img, cadena, nuevo_rng(semilla))
        return [(im, ef)]
    return generar_secuencia(img, cadena, variaciones, n, semilla)


def ejecutar(motor, fuente, muestra, cadena, variaciones, n_fotogramas, semilla, contrato, modo,
             repeticiones=1, permitir_supuesto=False, identidad=None, versiones_extra=None
             ) -> Ejecucion:
    """Ejecuta todos los fotogramas y devuelve la `Ejecucion` (sin guardar)."""
    if muestra.imagen is None:
        raise ValueError("La muestra es un tensor sin imagen; use ejecutar_tensor")
    cuadros = fotogramas(muestra.imagen, cadena, variaciones, n_fotogramas, semilla)
    resultados, pasos = [], None
    for im, ef in cuadros:
        x, pasos = preprocesar(im, contrato, permitir_supuesto)
        resultados.append((motor.inferir(x, modo, repeticiones), ef))
    origen = resultados[0][0].origen
    man = construir_manifiesto(
        fuente=descripcion_fuente(fuente, muestra.meta),
        estimulos=descripcion_estimulos(cadena, variaciones, len(cuadros), semilla) if cadena else None,
        preprocesado=pasos, contrato=contrato, motor=motor, modo=modo, identidad=identidad,
        versiones_extra=versiones_extra)
    e = Ejecucion(origen, modo, man)
    for r, ef in resultados:
        e.agregar(r, modo, muestra.meta, ef, muestra.etiqueta)
    e.resultados = [r for r, _ in resultados]   # solo en memoria, para la interfaz
    e.fotogramas = [(im, ef) for im, ef in cuadros]
    e.pasos = pasos
    return e


def ejecutar_tensor(motor, fuente, muestra, contrato, modo, repeticiones=1, identidad=None,
                    versiones_extra=None) -> Ejecucion:
    """Ejecuta un tensor de entrada tal cual (sin estímulos ni preprocesado)."""
    x = muestra.tensor
    if contrato is not None:
        e_ = contrato.entrada
        if list(x.shape) != e_["forma"] or str(x.dtype) != e_["dtype"]:
            raise ValueError(f"El tensor {x.dtype}{list(x.shape)} no coincide con la entrada del "
                             f"modelo {e_['dtype']}{e_['forma']}")
    r = motor.inferir(x, modo, repeticiones)
    pasos = [{"paso": "tensor_directo", "dtype": str(x.dtype), "forma": list(x.shape)}]
    man = construir_manifiesto(
        fuente=descripcion_fuente(fuente, muestra.meta), estimulos=None, preprocesado=pasos,
        contrato=contrato, motor=motor, modo=modo, identidad=identidad,
        versiones_extra=versiones_extra)
    e = Ejecucion(r.origen, modo, man)
    e.agregar(r, modo, muestra.meta, None, muestra.etiqueta)
    e.resultados, e.fotogramas, e.pasos = [r], [], pasos
    return e
