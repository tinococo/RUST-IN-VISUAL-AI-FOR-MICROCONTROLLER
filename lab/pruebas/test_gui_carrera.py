"""Pestañas «Comparación C++ vs Rust» y «Proceso del modelo» con un dispositivo simulado (offscreen, sin COM).

Los ciclos son sintéticos: se comprueba la interfaz y su lógica, no ninguna medición.
"""
import os
import time

import pytest

os.environ["QT_QPA_PLATFORM"] = "offscreen"
pytest.importorskip("PySide6")

from PySide6.QtCore import QCoreApplication, QThreadPool  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from dispositivo_carrera import DispositivoCarrera  # noqa: E402
from neuroyams_lab import carrera as ca  # noqa: E402
from neuroyams_lab.cliente import Cliente  # noqa: E402
from neuroyams_lab.modelos import cargar_registro  # noqa: E402
from neuroyams_lab.transporte import TransporteSimulado  # noqa: E402
from test_continuo import video_sintetico  # noqa: E402

ID = "wv-benx13"


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(scope="module")
def contrato():
    c = next((c for c in cargar_registro() if c.id == ID), None)
    if c is None or not c.sha256:
        pytest.skip(f"el registro no tiene {ID}")
    return c


def esperar(cond, app, s=20):
    t0 = time.time()
    while time.time() - t0 < s:
        app.processEvents()
        QThreadPool.globalInstance().waitForDone(20)
        if cond():
            return True
    return False


@pytest.fixture
def ventana(app, tmp_path, monkeypatch):
    monkeypatch.setenv("NEUROYAMS_LAB_EJECUCIONES", str(tmp_path / "ejec"))
    from neuroyams_lab.experimentos import Almacen
    from neuroyams_lab.gui.ventana import Ventana
    v = Ventana(Almacen(tmp_path / "ejec"))
    v.show()
    yield v
    v.close()
    QCoreApplication.processEvents()


def conectar(v, contrato, **kw):
    cl = Cliente(TransporteSimulado(DispositivoCarrera([contrato], **kw)), reconectar=False)
    cl.conectar()
    v.p_usb.cliente = cl
    v._cambio_conexion()
    return cl


def abrir_video(v, app, tmp_path, n=8):
    v.p_fuente.abrir(video_sintetico(tmp_path / "v.avi", n=n, fps=25, alto=40, ancho=64))
    assert esperar(lambda: v.fuente is not None, app)
    v.chk_supuesto.setChecked(True)


def test_estructura_de_pestanas_y_avanzado(ventana):
    v = ventana
    assert v.tabs.tabText(0) == "Comparación C++ vs Rust" and v.tabs.tabText(1) == "Proceso del modelo"
    assert v.tabs.currentWidget() is v.p_carrera           # la vista simple es la de arranque
    av = v.tabs.widget(v.tabs.indexOf(v.tabs_avanzado))
    assert v.tabs.tabText(v.tabs.indexOf(av)) == "Avanzado"
    # nada se perdió: Original, Con estímulos, Preprocesada… siguen en «Avanzado»
    assert [av.tabText(i) for i in range(av.count())] == ["Vistas", "Inspección", "Métricas", "Historial"]
    assert v.v_orig.parent() is not None and v.tabs_avanzado.indexOf(v.w_vistas) == 0


def test_sin_dispositivo_o_sin_rust_el_aviso_es_claro(ventana, contrato, app, tmp_path):
    v = ventana
    assert "Monitor USB" in v.p_carrera.aviso.text() and "Monitor USB" in v.p_proceso.aviso.text()
    recibidos = []
    v.p_carrera.mensaje.connect(lambda t, e: recibidos.append((t, e)))
    v.p_carrera.iniciar()
    assert recibidos and recibidos[-1][1] is True
    conectar(v, contrato, motores=("tflm-esp-nn",))
    assert v.p_carrera.c_modelo.count() == 0
    assert "tflm-esp-nn y rust-optimizado" in v.p_carrera.aviso.text() and "rust-optimizado" in v.p_carrera.aviso.text()
    v.p_usb.cliente.cerrar()


def test_carrera_completa_con_reproduccion_csv_y_bloqueo(ventana, contrato, app, tmp_path):
    v = ventana
    conectar(v, contrato)
    assert v.p_carrera.aviso.text() == "" and v.p_carrera.c_modelo.currentData() == ID
    abrir_video(v, app, tmp_path)
    p = v.p_carrera
    p.c_vel.setCurrentIndex(1)                              # tiempo real de la placa: 8 cuadros ≈ 8 ms
    ocupaciones = []
    p.ocupado.connect(ocupaciones.append)
    p.iniciar()
    assert not p.b_iniciar.isEnabled() and v._trabajando and not v.p_usb.isEnabled()   # un solo uso de la placa
    assert esperar(lambda: p.resumen is not None, app)
    assert ocupaciones == [True, False] and not v._trabajando and v.p_usb.isEnabled()
    assert len(p.cuadros) == 8 and len(p.minis) == 8
    assert p.pistas[ca.MOTOR_CPP].tiempo.text() == "1,000 ms" and p.pistas[ca.MOTOR_RUST].tiempo.text() == "0,750 ms"
    assert p.pistas[ca.MOTOR_CPP].fps.text() == "1000,0 FPS"
    assert p.razon.text() == "Rust ×1,33 más rápido que C++" and p.identicas.text() == "salidas idénticas: 8/8"
    assert "Tiempo total con USB" in p.usb.text() and "no es inferencia" in p.usb.text()
    assert "SIMULADO" in p.pistas[ca.MOTOR_CPP].detalle.text()
    assert v.p_carrera.pistas[ca.MOTOR_CPP].vista.arr is not None
    # la reproducción al ritmo de la placa termina y dice quién llegó primero
    assert esperar(lambda: not p.timer.isActive(), app)
    assert p.pistas[ca.MOTOR_RUST].estado.text().startswith("Llegó primero")
    assert p.pistas[ca.MOTOR_CPP].estado.text().startswith("Llegó después")
    assert "ritmo" in p.nota.text().lower() and "medido en la placa" in p.nota.text()
    # CSV por cuadro en el almacén de ejecuciones
    assert p.ruta_guardado is not None and p.ruta_guardado.parent.parent == v.almacen.raiz / "simulador" / "carrera"
    assert len(p.ruta_guardado.read_text(encoding="utf-8").splitlines()) == 9
    p.reproducir()
    assert p.timer.isActive() or p._llegada                 # «Repetir reproducción» funciona


def test_velocidad_automatica_y_camara_lenta(ventana, contrato, app, tmp_path):
    v = ventana
    conectar(v, contrato, ciclos={"tflm-esp-nn": 24_000_000, "rust-optimizado": 12_000_000})   # 100 ms y 50 ms
    abrir_video(v, app, tmp_path, n=4)
    p = v.p_carrera
    p.chk_guardar.setChecked(False)
    p.iniciar()
    assert esperar(lambda: p.resumen is not None, app)
    p.timer.stop()
    assert p.ruta_guardado is None
    assert p.c_vel.currentData() is None and p._factor == 1.0          # 0,4 s de carrera: ya cabe en ×1
    p.c_vel.setCurrentIndex(3)
    p.reproducir()
    p.timer.stop()
    assert p._factor == 0.01 and "×0,01" in p.nota.text() and "cámara lenta" in p.nota.text()


def test_proceso_del_modelo(ventana, contrato, app, tmp_path):
    v = ventana
    conectar(v, contrato)
    abrir_video(v, app, tmp_path, n=5)
    v.p_proceso.n_cuadro.setValue(2)
    v.p_proceso.analizar()
    assert esperar(lambda: v.p_proceso.proceso is not None, app)
    pp = v.p_proceso
    assert pp.v_orig.arr is not None and pp.v_modelo.arr.shape == (48, 48, 3)
    assert "entrada del modelo 48×48" in pp.v_modelo.info.text()
    assert len(pp.grafico.filas[ca.MOTOR_CPP]) == 3 and len(pp.grafico.filas[ca.MOTOR_RUST]) == 2
    assert pp.res_igual.text() == "Las dos salidas son idénticas"
    assert "no coinciden" in pp.resumen_capas.text() and "SIMULADO" in pp.resumen_capas.text()
    assert "no son comparables" in pp.resumen_capas.text()
    assert not pp.grafico.grab().isNull()                   # el gráfico se dibuja sin errores
    assert v.p_usb.isEnabled() and not v._trabajando


def test_proceso_sin_fuente_avisa(ventana, contrato):
    v = ventana
    conectar(v, contrato)
    recibidos = []
    v.p_proceso.mensaje.connect(lambda t, e: recibidos.append(t))
    v.p_proceso.analizar()
    assert recibidos and "Abra primero" in recibidos[-1]
