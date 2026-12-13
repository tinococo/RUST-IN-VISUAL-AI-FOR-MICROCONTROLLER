"""Modo expo: regla del veredicto, carpeta de videos y arranque de la ventana (offscreen, sin placa)."""
import json
import os

import pytest

os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PySide6.QtWidgets import QApplication  # noqa: E402

from neuroyams_lab.gui import expo  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def ventana(app, monkeypatch, tmp_path):
    monkeypatch.setattr(expo.Ajustes, "cargar", classmethod(lambda cls: cls(carpeta=str(tmp_path))))
    monkeypatch.setattr(expo.Ajustes, "guardar", lambda self: None)
    v = expo.VentanaExpo()
    yield v
    v.close()


def test_veredicto():
    assert expo.veredicto(5, 10, 0.5) is True
    assert expo.veredicto(4, 10, 0.5) is False
    assert expo.veredicto(0, 0, 0.5) is None


def test_videos_y_esperados(tmp_path):
    for n in ("02.mp4", "01.webm", "notas.txt"):
        (tmp_path / n).write_bytes(b"")
    (tmp_path / "manifiesto.json").write_text(json.dumps([{"clip": "01.webm", "esperado": "persona"}]))
    assert [p.name for p in expo.videos_de(str(tmp_path))] == ["01.webm", "02.mp4"]
    assert expo.esperados_de(str(tmp_path)) == {"01.webm": "persona"}
    assert expo.videos_de(str(tmp_path / "no-existe")) == []


def test_ventana_sin_videos_avisa(ventana):
    assert "Empezar" in ventana.b_inicio.text()
    assert "No hay videos" in ventana.progreso.text()
    ventana.empezar()
    assert ventana.cartel.text() == "SIN VIDEOS"
    assert not ventana.activo


def test_modelo_por_defecto_es_el_mejor_en_la_secuencia():
    a = expo.Ajustes()
    assert (a.modelo, a.motor, a.umbral) == ("wv-anas-benalla", "rust-optimizado", 0.5)
