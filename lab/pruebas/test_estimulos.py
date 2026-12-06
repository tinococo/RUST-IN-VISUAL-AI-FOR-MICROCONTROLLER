import numpy as np
import pytest

from neuroyams_lab.estimulos import (aplicar_cadena, generar_secuencia, nuevo_rng, parametros_en,
                                     descripcion_estimulos)


@pytest.fixture
def img():
    return np.random.Generator(np.random.PCG64(7)).integers(0, 256, (24, 32, 3), dtype=np.uint8)


CADENA = [{"nombre": "brillo", "params": {"delta": 10}},
          {"nombre": "ruido", "params": {"tipo": "gaussiano", "sigma": 12.0}},
          {"nombre": "desplazamiento", "params": {"dx": 0, "dy": 0}}]


def test_misma_semilla_identico_bit_a_bit(img):
    var = {"desplazamiento.dx": (0, 20)}
    a = generar_secuencia(img, CADENA, var, 6, 123)
    b = generar_secuencia(img, CADENA, var, 6, 123)
    assert all(np.array_equal(x[0], y[0]) and x[1] == y[1] for x, y in zip(a, b))


def test_semilla_distinta_cambia_el_ruido(img):
    a, _ = aplicar_cadena(img, CADENA, nuevo_rng(1))
    b, _ = aplicar_cadena(img, CADENA, nuevo_rng(2))
    assert not np.array_equal(a, b)
    # sin ruido, la semilla no influye
    sin = [CADENA[0]]
    assert np.array_equal(aplicar_cadena(img, sin, nuevo_rng(1))[0], aplicar_cadena(img, sin, nuevo_rng(2))[0])


def test_parametros_efectivos_registrados_e_interpolados(img):
    sec = generar_secuencia(img, CADENA, {"desplazamiento.dx": (0, 20)}, 5, 0)
    dx = [f[1][2]["params"]["dx"] for f in sec]
    assert dx == [0, 5, 10, 15, 20]
    assert all(isinstance(v, int) for v in dx)
    assert sec[0][1][0] == {"nombre": "brillo", "params": {"delta": 10}}


def test_variacion_inexistente_es_error():
    with pytest.raises(ValueError):
        parametros_en(CADENA, {"rotacion.grados": (0, 5)}, 0.5)


def test_transformaciones_basicas(img):
    rng = nuevo_rng(0)
    r, _ = aplicar_cadena(img, [{"nombre": "resolucion", "params": {"ancho": 8, "alto": 6, "interpolacion": "area"}}], rng)
    assert r.shape == (6, 8, 3)
    b, _ = aplicar_cadena(np.full((4, 4, 3), 250, np.uint8), [{"nombre": "brillo", "params": {"delta": 20}}], rng)
    assert (b == 255).all()                                  # saturación sin desbordar
    o, _ = aplicar_cadena(img, [{"nombre": "oclusion", "params": {"x": 2, "y": 3, "ancho": 4, "alto": 5, "valor": 9}}], rng)
    assert (o[3:8, 2:6] == 9).all() and np.array_equal(o[0], img[0])
    c, _ = aplicar_cadena(img, [{"nombre": "canales", "params": {"orden": "BGR"}}], rng)
    assert np.array_equal(c[..., 0], img[..., 2])
    a, _ = aplicar_cadena(img, [{"nombre": "canales", "params": {"anular": ["G"]}}], rng)
    assert (a[..., 1] == 0).all() and np.array_equal(a[..., 0], img[..., 0])
    g, _ = aplicar_cadena(img, [{"nombre": "canales", "params": {"gris": True}}], rng)
    assert np.array_equal(g[..., 0], g[..., 2])
    sp, _ = aplicar_cadena(img, [{"nombre": "ruido", "params": {"tipo": "sal_pimienta", "proporcion": 0.5}}], nuevo_rng(3))
    assert ((sp == 0) | (sp == 255)).any()
    d, _ = aplicar_cadena(img, [{"nombre": "desplazamiento", "params": {"dx": 3, "dy": 0}}], rng)
    assert np.array_equal(d[:, 3:], img[:, :-3]) and (d[:, :3] == 0).all()


def test_descripcion_serializable():
    import json
    d = descripcion_estimulos(CADENA, {"desplazamiento.dx": (0, 20)}, 5, 99)
    assert json.loads(json.dumps(d))["semilla"] == 99
