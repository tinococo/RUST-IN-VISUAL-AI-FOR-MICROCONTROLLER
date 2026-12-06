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


def _contrato(**entrada):
    class C:  # contrato mínimo
        id = "prueba"
    C.entrada = entrada
    return C


def test_p_menos_128_es_exacto_en_los_256_valores():
    p = np.arange(256, dtype=np.uint8).reshape(16, 16, 1).repeat(3, axis=2)
    c = _contrato(forma=[1, 16, 16, 3], dtype="int8", escala=2 / 255, punto_cero=-1, color="RGB",
                  conversion="p-128")
    t, pasos = preprocesar(p, c)
    assert t.dtype == np.int8
    assert np.array_equal(t[0, :, :, 0].astype(int).ravel(), np.arange(256) - 128)
    assert pasos[-1]["formula"] == "q = p - 128"


def test_lado_corto_y_recorte_central_como_torchvision():
    # 60x80 (alto x ancho): lado corto 60 -> 54, largo int(54*80/60) = 72; recorte 48x48 centrado.
    img = np.zeros((60, 80, 3), np.uint8)
    c = _contrato(forma=[1, 48, 48, 3], dtype="int8", escala=2 / 255, punto_cero=-1, color="RGB",
                  ajuste="lado_corto_y_recorte_central", lado_corto=54, redimension="bilineal_pil",
                  conversion="p-128")
    t, pasos = preprocesar(img, c)
    assert t.shape == (1, 48, 48, 3)
    red = next(p for p in pasos if p["paso"] == "redimension")
    rec = next(p for p in pasos if p["paso"] == "recorte")
    assert red["a"] == [72, 54] and rec["origen"] == [12, 3]


def test_trunc_cuantizacion_trunca_hacia_cero():
    p = np.full((2, 2, 3), 200, np.uint8)
    c = _contrato(forma=[1, 2, 2, 1], dtype="int8", escala=0.007549178320914507, punto_cero=-72,
                  color="GRIS", gris="bt601_truncado", normalizacion="x/255",
                  conversion="trunc_cuantizacion")
    t, _ = preprocesar(p, c)
    esperado = int(np.trunc((200 / 255) / 0.007549178320914507 - 72))
    assert int(t[0, 0, 0, 0]) == esperado
