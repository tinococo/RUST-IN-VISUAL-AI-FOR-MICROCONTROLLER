import numpy as np
import pytest

from neuroyams_lab.modelos import ContratoModelo
from neuroyams_lab.preprocesado import cuantizar, preprocesar


def contrato(forma=(1, 4, 4, 3), dtype="int8", escala=0.5, zp=0, norm="x", color="RGB"):
    e = {"forma": list(forma), "dtype": dtype, "escala": escala, "punto_cero": zp, "color": color,
         "normalizacion": norm, "redimension": "bilineal"}
    return ContratoModelo("t", "t", "t", None, "x", "0", e, {}, {"estado": "pendiente"})


def test_redondeo_al_par_y_bordes():
    # escala 1, zp 0: 0.5 -> 0, 1.5 -> 2, 2.5 -> 2 (al par más cercano)
    q = cuantizar(np.array([0.5, 1.5, 2.5, -0.5]), 1.0, 0, "int8")
    assert q.tolist() == [0, 2, 2, 0]
    # saturación en los bordes de int8 y uint8
    assert cuantizar(np.array([-1000.0, 1000.0]), 1.0, 0, "int8").tolist() == [-128, 127]
    assert cuantizar(np.array([-5.0, 300.0]), 1.0, 0, "uint8").tolist() == [0, 255]
    # con punto cero: round(x/s) + zp, saturando después
    assert cuantizar(np.array([0.0, 255.0]), 1 / 255, -128, "int8").tolist() == [-128, 127]


def test_cuantizacion_x255_con_zp_menos_128():
    c = contrato(escala=1 / 255, zp=-128, norm="x/255")
    img = np.zeros((4, 4, 3), np.uint8)
    img[0, 0] = 255
    t, pasos = preprocesar(img, c)
    assert t.shape == (1, 4, 4, 3) and t.dtype == np.int8
    assert t[0, 0, 0, 0] == 127 and t[0, 1, 1, 0] == -128
    assert [p["paso"] for p in pasos] == ["color", "normalizacion", "cuantizacion"]


def test_centrado_127_5():
    c = contrato(escala=2 / 255, zp=-1, norm="(x-127.5)/127.5")
    img = np.array([[[0, 255, 128]]], np.uint8).repeat(4, 0).repeat(4, 1)
    t, _ = preprocesar(img, c)
    # real = -1, 1, 0.0039: q = round(real/s) + zp = -127.5->-128 (par) -1 ; saturando
    esperado = cuantizar(np.array([-1.0, 1.0, 0.5 / 127.5]), 2 / 255, -1, "int8")
    assert t[0, 0, 0].tolist() == esperado.tolist()


def test_redimension_y_gris():
    c = contrato(forma=(1, 2, 2, 1), escala=1.0, zp=0, norm="x", dtype="uint8", color="GRIS")
    img = np.full((8, 8, 3), 100, np.uint8)
    t, pasos = preprocesar(img, c)
    assert t.shape == (1, 2, 2, 1) and t.dtype == np.uint8 and (t == 100).all()
    assert {"color", "redimension"} <= {p["paso"] for p in pasos}


def test_sin_normalizacion_no_se_inventa():
    c = contrato(norm=None)
    with pytest.raises(ValueError, match="normalización"):
        preprocesar(np.zeros((4, 4, 3), np.uint8), c)
    t, pasos = preprocesar(np.zeros((4, 4, 3), np.uint8), c, permitir_supuesto=True)
    assert [p for p in pasos if p["paso"] == "normalizacion"][0]["supuesto"] is True


def test_sin_contrato_solo_lote():
    t, pasos = preprocesar(np.zeros((4, 4, 3), np.uint8), None)
    assert t.shape == (1, 4, 4, 3) and t.dtype == np.uint8
