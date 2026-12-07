import os

import numpy as np
import pytest

from neuroyams_lab.cliente import Cliente
from neuroyams_lab.inspeccion import NO_DISPONIBLE, comparar_motores, inspeccionar
from neuroyams_lab.modelos import cargar_registro
from neuroyams_lab.motores import MotorDispositivo, ResultadoMotor, crear_motor
from neuroyams_lab.rutas import tflite_disponible
from neuroyams_lab.transporte import TransporteSimulado


@pytest.fixture
def cliente():
    c = Cliente(TransporteSimulado(), reconectar=False)
    c.conectar()
    yield c
    c.cerrar()


def test_motor_dispositivo_simulador(cliente):
    m = crear_motor("dispositivo", cliente, "estadisticas")
    assert m.origen == "simulador"
    m.cargar(None)
    x = np.arange(48, dtype=np.uint8).reshape(1, 4, 4, 3)
    r = m.inferir(x, "observacion")
    assert r.origen == "simulador" and r.sintetico is True
    assert r.salida.shape == (3, 4) and r.activaciones is None and r.por_operador is None
    assert r.ciclos and r.tiempos_us and r.memoria["arena_bytes"] is None   # None, no inventado


def test_motor_identidad_devuelve_la_entrada(cliente):
    m = MotorDispositivo(cliente, "identidad")
    m.cargar(None)
    x = np.arange(12, dtype=np.int8).reshape(1, 2, 2, 3)
    assert np.array_equal(m.inferir(x, "benchmark", 3).salida, x)


def test_inspeccion_sin_activaciones_con_motivo(cliente):
    grafo = {"entradas": [0], "salidas": [2], "tensores": {
        0: {"indice": 0, "nombre": "e", "forma": [1, 8, 8, 1], "dtype": "int8", "escalas": [0.1], "puntos_cero": [0]},
        1: {"indice": 1, "nombre": "w", "forma": [4, 3, 3, 1], "dtype": "int8", "escalas": [0.1], "puntos_cero": [0]},
        2: {"indice": 2, "nombre": "s", "forma": [1, 4, 4, 4], "dtype": "int8", "escalas": [0.2], "puntos_cero": [0]}},
        "operadores": [{"op_name": "CONV_2D", "entradas": [0, 1], "salidas": [2],
                        "opciones": {"stride_h": 2, "stride_w": 2, "dilatacion_h": 1, "dilatacion_w": 1, "padding": "SAME"}}]}
    capas = inspeccionar(grafo, None)
    assert capas[0].motivo == NO_DISPONIBLE and capas[0].histograma is None
    assert capas[0].campo_receptivo["tam"] == [3, 3] and capas[0].campo_receptivo["salto"] == [2, 2]
    # con activaciones sintéticas de prueba: estadísticas y saturación calculadas
    a = np.full((1, 4, 4, 4), 127, np.int8)
    a[..., 0] = -128
    capa = inspeccionar(grafo, {2: a})[0]
    assert capa.saturacion["frac_saturada"] == 1.0 and capa.saturacion["frac_qmin"] == 0.25
    assert len(capa.estadisticas_canal["media"]) == 4 and sum(capa.histograma["cuentas"]) == a.size


def test_comparar_motores():
    a = ResultadoMotor(np.array([[1, 5]], np.int8), {1: np.array([1, 2], np.int8)}, origen="host")
    b = ResultadoMotor(np.array([[2, 5]], np.int8), None, origen="esp32s3")
    c = comparar_motores(a, b)
    assert c["salida"]["max_abs"] == 1 and c["salida"]["n_discrepancias"] == 1
    assert c["activaciones"] is None and c["motivo_activaciones"] == NO_DISPONIBLE


VALIDADOS_PR68 = {"mcunet-in0", "micronets-vww2-oficial", "person-detect-tflm"}
# Contratos de ColabNAS, Wake Vision y Nano-U (PR #79, firmware de medición); se prueban en test_contratos_wv_nanou.py.
NUEVOS_PR79 = {"colabnas-k2-c3", "colabnas-k4-c5", "colabnas-k8-c5", "wv-anas-benalla", "wv-apighetti",
               "wv-benx13", "wv-mohammad-hallaq", "wv-samy", "wv-ymac", "nanou-tinyagri",
               "nanou-botanicgarden"}


def test_registro_de_modelos():
    reg = {c.id: c for c in cargar_registro()}
    assert VALIDADOS_PR68 | NUEVOS_PR79 <= set(reg)
    for c in reg.values():
        assert c.entrada["escala"] and c.entrada["dtype"]
        if c.presente:
            assert c.hash_coincide is True
        if c.ruta_host and c.ruta_referencia_host.is_file():
            assert c.hash_host_coincide is True
        if c.id in VALIDADOS_PR68:
            # Validación numérica de 1chan (PR #68) y semántica pendiente: no se mezclan.
            assert c.validacion["numerica"]["estado"] == "validada"
            assert c.validacion["numerica"]["pr"] == 68
            assert c.validacion["semantica"]["estado"] == "pendiente"
            assert len(c.salida["etiquetas"]) == c.salida["forma"][-1]
            assert c.id_dispositivo == c.id
            bytes_ = int(np.prod(c.entrada["forma"]))
            assert c.entrada["bytes"] == bytes_
        elif c.id not in NUEVOS_PR79:
            assert c.validacion["estado"] == "pendiente" and c.validacion["por"] is None
    assert reg["micronets-vww2-oficial"].entrada["estado_preprocesado"] == "hipotesis"


MODELO = "mcunet-vww-10fps"
pytestmark_tflite = pytest.mark.skipif(
    not tflite_disponible() or not any(c.id == MODELO and c.presente for c in cargar_registro()),
    reason="falta .tflite-venv o el modelo de upstream")


@pytestmark_tflite
def test_motor_tflite_host():
    from neuroyams_lab.preprocesado import preprocesar
    c = next(c for c in cargar_registro() if c.id == MODELO)
    m = crear_motor("tflite_host")
    try:
        g = m.cargar(c)
        assert g["ejecutable"] and g["operadores"] and g["tensores"][g["entradas"][0]]["forma"] == c.entrada["forma"]
        img = np.random.Generator(np.random.PCG64(1)).integers(0, 256, (64, 64, 3), dtype=np.uint8)
        x, _ = preprocesar(img, c)
        obs = m.inferir(x, "observacion")
        assert obs.origen == "host" and obs.sintetico is False
        assert obs.salida.shape == tuple(c.salida["forma"]) and obs.salida.dtype == np.int8
        assert obs.activaciones is None
        bench = m.inferir(x, "benchmark", 3)
        assert len(bench.tiempos_us) == 3 and bench.activaciones is None and bench.ciclos is None
        ins = m.inferir(x, "inspeccion")
        producidos = {g["entradas"][0]} | {s for o in g["operadores"] for s in o["salidas"]}
        assert set(ins.activaciones) == producidos
        assert not ins.extra["no_leidos"]
        assert np.array_equal(ins.salida, obs.salida)        # misma salida con y sin preservar tensores
        assert np.array_equal(ins.activaciones[g["entradas"][0]], x[0:1].reshape(ins.activaciones[g["entradas"][0]].shape))
        capas = inspeccionar(g, ins.activaciones, c)
        assert len(capas) == len(g["operadores"]) and all(k.histograma for k in capas)
        assert any(k.campo_receptivo for k in capas)
        d = comparar_motores(obs, ins)
        assert d["salida"]["n_discrepancias"] == 0
    finally:
        m.cerrar()


def test_saturacion_no_cuenta_el_cero_real_tras_relu():
    from neuroyams_lab.inspeccion import _saturacion
    a = np.array([-128, -128, -128, 0, 50, 127], dtype=np.int8)
    s = _saturacion(a, "int8", [-128])
    assert s["cero_real_en_qmin"] and s["frac_qmin"] == 0.5
    assert s["frac_saturada"] == 1 / 6  # solo el 127
    s = _saturacion(a, "int8", [0])
    assert not s["cero_real_en_qmin"] and s["frac_saturada"] == 4 / 6


def test_reinicio_silencioso_se_detecta_por_sesion_y_se_reconfigura():
    """Un reinicio del ESP32-S3 por RTS no retira el puerto USB (observado el 2026-12-06):
    la primera trama con otra sesión debe provocar HOLA y la reconfiguración del motor."""
    import time

    from neuroyams_lab.protocolo import VERSION, Bandera, Tipo, Trama
    estados = []
    c = Cliente(TransporteSimulado(), reconectar=False, al_estado=estados.append)
    c.conectar()
    try:
        m = MotorDispositivo(c, "identidad")
        m.cargar(None)
        llamadas = []
        original = c.configurar
        c.configurar = lambda *a, **k: llamadas.append(a) or original(*a, **k)
        x = np.arange(12, dtype=np.int8).reshape(1, 2, 2, 3)
        m.inferir(x, "observacion")
        m.inferir(x, "observacion")
        assert len(llamadas) == 1  # sin reinicio no se reconfigura
        otra = c.sesion % 0xFFFE + 1
        c._entregar(Trama(Tipo.PONG, b"x", Bandera.RESPUESTA, otra, 1, 0, VERSION))
        limite = time.monotonic() + 5
        while c.conexiones < 2 and time.monotonic() < limite:
            time.sleep(0.02)
        assert c.reinicios_detectados == 1 and c.conexiones == 2
        assert any(e.startswith("dispositivo reiniciado") for e in estados)
        assert np.array_equal(m.inferir(x, "observacion").salida, x)
        assert len(llamadas) == 2  # reconfigurado tras el reinicio
    finally:
        c.cerrar()
