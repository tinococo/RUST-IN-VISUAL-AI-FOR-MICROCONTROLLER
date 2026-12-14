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
    assert (a.modelo, a.motor, a.umbral) == ("wv-anas-benalla", "comparar", 0.5)


def test_motor_comparado_reconfigura_y_junta_los_dos():
    from neuroyams_lab.motores import ResultadoMotor

    class Falso:
        def __init__(self, k):
            self.k, self._configurado, self.llamadas = k, ("algo",), 0

        def inferir(self, x, modo, rep=1):
            assert self._configurado is None      # se fuerza CONFIGURAR al alternar
            self.llamadas += 1
            return ResultadoMotor(salida=None, extra={"motor_dispositivo": self.k, "ciclos_motor": [240_000]})

    m = expo.MotorComparado.__new__(expo.MotorComparado)
    m.motores = {k: Falso(k) for k in expo.MotorComparado.PAR}
    r = m.inferir(None, "observacion")
    assert r.extra["motor_dispositivo"] == "rust-optimizado"
    assert set(r.extra["comparacion"]) == {"tflm-esp-nn", "rust-optimizado"}
    assert all(f.llamadas == 1 for f in m.motores.values())
    assert expo.ms_en_chip(r, 240) == 1.0


def test_texto_de_la_comparacion():
    f = expo.VentanaExpo._comparacion_txt
    assert f([60.0], [40.0]) == "C++ 60,00 ms · Rust 40,00 ms → Rust fue 33,3 % más rápido que C++ (1,50×)"
    assert f([40.0], [60.0]) == "C++ 40,00 ms · Rust 60,00 ms → C++ fue 33,3 % más rápido que Rust (1,50×)"
    # Diferencias pequeñas se muestran con su valor real, sin redondear a «casi lo mismo» ni a 1,1
    assert f([20.22], [19.17]) == "C++ 20,22 ms · Rust 19,17 ms → Rust fue 5,2 % más rápido que C++ (1,05×)"
    assert f([50.0], [50.0]) == "C++ 50,00 ms · Rust 50,00 ms → tardaron lo mismo"
    assert expo.VentanaExpo._txt_ms([19.17, 19.18, 19.16]) == "la red tarda 19,17 ms por cuadro en el chip"
    assert f([], [1.0]) == ""
