"""Pestaña «Evolución de Rust»: lectura de los resultados de la placa y humo de la interfaz."""
import os

import pytest

from neuroyams_lab import evolucion as ev

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def test_lee_las_versiones_y_el_perfil_del_repositorio():
    d = ev.cargar()
    assert d.faltan == []
    assert d.versiones == [v[0] for v in ev.VERSIONES]
    for m in ev.MODELOS:
        assert m in d.cpp and set(d.rust[m]) == set(d.versiones)
    # Cifras medidas (README de cada carpeta).
    assert d.rust["wv-anas-benalla"]["v2"].ciclos == pytest.approx(7.09e6, rel=0.01)
    assert d.rust["wv-anas-benalla"]["v4"].ciclos == pytest.approx(6.55e6, rel=0.01)
    assert d.rust["wv-anas-benalla"]["v5"].ciclos == pytest.approx(4.278e6, rel=0.001)
    assert d.cpp["wv-anas-benalla"].ms == pytest.approx(4.416e6 / 240e3, rel=0.001)
    # v5: Rust más rápido que C++ en los tres modelos.
    assert d.veces("wv-anas-benalla") == pytest.approx(0.97, abs=0.01)
    assert all(d.veces(m) < 1 for m in ev.MODELOS)
    assert d.veces("wv-anas-benalla", "v4") == pytest.approx(1.48, abs=0.01)
    assert d.perfil_igual is True
    assert len(d.perfil) == 3
    for capa, etapas in d.perfil.items():
        # Las etapas suman el total con un 5 % de margen.
        assert sum(etapas.values()) == pytest.approx(d.perfil_total[capa], rel=0.05)


def test_sin_resultados_avisa_en_vez_de_fallar(tmp_path):
    d = ev.cargar(tmp_path)
    assert d.versiones == [] and d.perfil == {} and len(d.faltan) == len(ev.VERSIONES) + 1
    assert d.veces("wv-anas-benalla") is None


def test_panel_se_dibuja(tmp_path):
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from neuroyams_lab.gui.panel_evolucion import PanelEvolucion
    p = PanelEvolucion()
    p.resize(1100, 900)
    img = p.grab()
    assert not img.isNull()
    assert "WV-Anas-Benalla: Rust es 1,03 veces más rápido" in p.lectura.text()
    vacio = PanelEvolucion(lambda: ev.cargar(tmp_path))
    assert "Faltan resultados" in vacio.lectura.text()
    vacio.grab()
    app.processEvents()
