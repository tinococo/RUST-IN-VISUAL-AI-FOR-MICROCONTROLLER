import json

import numpy as np
import pytest

from neuroyams_lab.experimentos import Almacen, Ejecucion, construir_manifiesto
from neuroyams_lab.motores import ResultadoMotor


def res(origen="host", t=(10.0, 12.0), acts=None):
    return ResultadoMotor(np.array([[1, 2]], np.int8), acts, list(t), origen=origen,
                          sintetico=origen == "simulador")


class MotorFalso:
    nombre, origen, capacidades = "falso", "host", {"salida"}


def test_guardar_estructura_y_manifiesto(tmp_path):
    man = construir_manifiesto(fuente={"tipo": "imagen", "sha256": "ab"}, estimulos={"semilla": 5},
                               preprocesado=[{"paso": "x"}], contrato=None, motor=MotorFalso(),
                               modo="benchmark", identidad=None)
    e = Ejecucion("host", "benchmark", man)
    e.agregar(res(), "benchmark", {"ruta": "a.png", "sha256": "ab"}, [{"nombre": "brillo", "params": {"delta": 1}}])
    d = Almacen(tmp_path).guardar(e)
    assert d.parent == tmp_path / "host" / "benchmark" and d.name.endswith("-" + e.id)
    m = json.loads((d / "manifiesto.json").read_text("utf-8"))
    for campo in ("git", "versiones", "fuente", "estimulos", "preprocesado", "modelo", "motor", "modo",
                  "dispositivo", "origen", "id", "fecha"):
        assert campo in m
    assert "commit" in m["git"] and "sucio" in m["git"]
    assert m["versiones"]["numpy"] and m["estimulos"]["semilla"] == 5
    assert (d / "resultados.csv").is_file() and (d / "salidas.npz").is_file()
    assert not (d / "activaciones.npz").exists()      # solo en inspección


def test_inspeccion_guarda_activaciones(tmp_path):
    e = Ejecucion("host", "inspeccion")
    e.agregar(res(acts={3: np.zeros((1, 2), np.int8)}), "inspeccion")
    d = Almacen(tmp_path).guardar(e)
    assert (d / "activaciones.npz").is_file()
    assert "f0_t3" in np.load(d / "activaciones.npz").files


def test_separacion_por_origen_y_modo(tmp_path):
    alm = Almacen(tmp_path)
    for origen, modo in (("host", "observacion"), ("simulador", "benchmark"), ("host", "benchmark")):
        e = Ejecucion(origen, modo)
        e.agregar(res(origen), modo)
        alm.guardar(e)
    h = alm.historial()
    assert {(r["origen"], r["modo"]) for r in h} == {("host", "observacion"), ("simulador", "benchmark"),
                                                     ("host", "benchmark")}
    assert next(r for r in h if r["origen"] == "simulador")["sintetico"] is True
    assert (tmp_path / "simulador" / "benchmark").is_dir()


def test_mezclar_lanza_valueerror(tmp_path):
    e = Ejecucion("host", "benchmark")
    with pytest.raises(ValueError):
        e.agregar(res("simulador"), "benchmark")
    with pytest.raises(ValueError):
        e.agregar(res("host"), "observacion")
    # fila contaminada a mano: el guardado también lo rechaza
    e.agregar(res("host"), "benchmark")
    e.filas[0]["modo"] = "inspeccion"
    with pytest.raises(ValueError):
        Almacen(tmp_path).guardar(e)
    assert not list(tmp_path.glob("*/*/*"))


def test_exportar(tmp_path):
    alm = Almacen(tmp_path / "alm")
    e = Ejecucion("host", "observacion")
    e.agregar(res(), "observacion")
    alm.guardar(e)
    dest = alm.exportar(e.id, tmp_path / "salida")
    assert (dest / "resultados.csv").is_file() and (dest / "manifiesto.json").is_file()
    assert alm.filas(e.id)[0]["origen"] == "host"
