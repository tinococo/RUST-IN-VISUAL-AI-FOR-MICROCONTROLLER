"""Tipos de salida `binaria_umbral` y `segmentacion`, y la clasificación de 2 clases."""
import os

import numpy as np
import pytest

from neuroyams_lab import presentacion as pr
from neuroyams_lab.modelos import cargar_registro
from neuroyams_lab.motores import ResultadoMotor


@pytest.fixture(scope="module")
def reg():
    return {c.id: c for c in cargar_registro()}


def test_binaria_umbral_decide_con_p_sobre_255(reg):
    c = reg["wv-apighetti"]
    d127 = pr.decision_binaria(np.array([[127]], np.uint8), c)
    d128 = pr.decision_binaria(np.array([[128]], np.uint8), c)
    assert d127["indice"] == 0 and d127["etiqueta"] == "no_person"
    assert abs(d127["probabilidad"] - 127 / 255) < 1e-12
    assert d128["indice"] == 1 and d128["etiqueta"] == "person" and d128["umbral"] == 0.5
    assert pr.filas_clasificacion(np.array([[200]], np.uint8), c) == []      # no es `clasificacion`
    assert pr.decision_binaria(np.array([[1, 2]], np.uint8), c) is None
    assert pr.decision_binaria(np.array([[1]], np.uint8), reg["colabnas-k2-c3"]) is None


def test_clasificacion_de_dos_clases_con_etiquetas(reg):
    c = reg["colabnas-k2-c3"]          # termina en SOFTMAX: escala 1/256
    f = pr.filas_clasificacion(np.array([[30, 226]], np.uint8), c)
    assert [x["etiqueta"] for x in f] == ["person", "no_person"]
    assert f[0]["probabilidad_origen"] == "modelo (softmax)" and abs(f[0]["probabilidad"] - 226 / 256) < 1e-9
    c2 = reg["wv-ymac"]                # logits: softmax en el host
    f2 = pr.filas_clasificacion(np.array([[150, 140]], np.uint8), c2)
    assert f2[0]["etiqueta"] == "no_person" and f2[0]["probabilidad_origen"] == "softmax en el host"
    assert abs(sum(x["probabilidad"] for x in f2) - 1.0) < 1e-9


def _salida_seg(c, n_fg):
    z = c.salida["punto_cero"]
    a = np.full((1, 60, 80, 1), z, np.int8)       # q == punto_cero: NO es primer plano (estricto)
    a.reshape(-1)[:n_fg] = z + 1
    return a


@pytest.mark.parametrize("id_", ["nanou-tinyagri", "nanou-botanicgarden"])
def test_segmentacion_mascara_y_porcentaje(reg, id_):
    c = reg[id_]
    s = _salida_seg(c, 1200)                       # 1200 de 4800 = 25 %
    m = pr.mascara_segmentacion(s, c)
    assert m.shape == (60, 80) and int(m.sum()) == 1200
    r = pr.resumen_segmentacion(s, c)
    assert r["porcentaje_primer_plano"] == 25.0 and r["pixeles"] == 4800
    assert pr.mascara_segmentacion(np.zeros((1, 4, 4, 1), np.int8), c) is None   # forma distinta
    assert pr.mascara_segmentacion(s, reg["wv-ymac"]) is None


def test_superposicion_sobre_la_imagen_original_reescalada(reg):
    c = reg["nanou-tinyagri"]
    m = pr.mascara_segmentacion(_salida_seg(c, 4800), c)          # todo primer plano
    img = np.zeros((120, 160, 3), np.uint8)
    out = pr.superponer_mascara(img, m, alfa=0.5)
    assert out.shape == (240, 320, 3) and out.dtype == np.uint8   # factor 4 sobre 60x80
    assert tuple(out[0, 0]) == (128, 0, 0)                        # 0,5 * rojo sobre negro
    vacia = pr.superponer_mascara(img, np.zeros((60, 80), bool))
    assert not vacia.any()


def test_analisis_resultado_incluye_los_tipos_nuevos(reg):
    c = reg["nanou-tinyagri"]
    res = ResultadoMotor(_salida_seg(c, 480), origen="host")
    a = pr.analisis_resultado(res, None, c, None, "observacion")
    assert a["segmentacion"]["porcentaje_primer_plano"] == 10.0 and a["binaria"] is None
    assert a["clasificacion"] == []
    c2 = reg["wv-apighetti"]
    a2 = pr.analisis_resultado(ResultadoMotor(np.array([[200]], np.uint8), origen="host"), None, c2, None, "observacion")
    assert a2["binaria"]["etiqueta"] == "person" and a2["segmentacion"] is None
    import json
    json.dumps(a), json.dumps(a2)                                 # va al manifiesto: debe ser serializable


def test_resumen_para_el_modo_continuo(reg):
    assert pr.resumen_salida(_salida_seg(reg["nanou-tinyagri"], 2400), reg["nanou-tinyagri"])["texto"] == "primer plano 50.0 %"
    assert pr.resumen_salida(np.array([[255]], np.uint8), reg["wv-apighetti"])["etiqueta"] == "person"
    assert pr.resumen_salida(np.array([[30, 226]], np.uint8), reg["colabnas-k2-c3"])["etiqueta"] == "person"
    assert "sin modelo" in pr.resumen_salida(np.zeros(3), None)["texto"]


def test_panel_resultado_muestra_binaria_y_segmentacion(reg):
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])  # noqa: F841
    from neuroyams_lab.gui.panel_resultado import PanelResultado
    p = PanelResultado()
    c = reg["wv-apighetti"]
    p.mostrar(pr.analisis_resultado(ResultadoMotor(np.array([[200]], np.uint8), origen="host"), None, c, None, "observacion"))
    assert p.t_clase.rowCount() == 1 and p.t_clase.item(0, 0).text() == "person"
    cn = reg["nanou-tinyagri"]
    s = _salida_seg(cn, 480)
    p.mostrar(pr.analisis_resultado(ResultadoMotor(s, origen="host"), None, cn, None, "observacion"))
    assert "10.00 %" in p.seg_texto.toPlainText()
    p.mostrar_superposicion(pr.superponer_mascara(np.zeros((60, 80, 3), np.uint8), pr.mascara_segmentacion(s, cn)))
    assert p.v_mascara.arr is not None
    p.mostrar(None)
    assert p.v_mascara.arr is None
