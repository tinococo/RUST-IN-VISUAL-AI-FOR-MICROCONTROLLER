"""Humo de la interfaz con QT_QPA_PLATFORM=offscreen (sin dispositivo, sin puertos COM)."""
import os
import time

import cv2
import numpy as np
import pytest

os.environ["QT_QPA_PLATFORM"] = "offscreen"
pytest.importorskip("PySide6")

from PySide6.QtCore import QCoreApplication, QThreadPool  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def esperar(cond, app, s=20):
    t0 = time.time()
    while time.time() - t0 < s:
        app.processEvents()
        QThreadPool.globalInstance().waitForDone(20)
        if cond():
            return True
    return False


def test_ventana_carga_imagen_e_infiere_con_simulador(app, tmp_path, monkeypatch):
    monkeypatch.setenv("NEUROYAMS_LAB_EJECUCIONES", str(tmp_path / "ejec"))
    from neuroyams_lab.experimentos import Almacen
    from neuroyams_lab.gui.ventana import Ventana

    img = np.random.Generator(np.random.PCG64(0)).integers(0, 256, (40, 60, 3), dtype=np.uint8)
    ruta = tmp_path / "foto.png"
    ok, buf = cv2.imencode(".png", cv2.cvtColor(img, cv2.COLOR_RGB2BGR))
    ruta.write_bytes(buf.tobytes())

    v = Ventana(Almacen(tmp_path / "ejec"))
    v.show()
    assert v.p_usb.cliente is None                      # arranca sin dispositivo
    v.p_fuente.abrir(ruta)
    assert esperar(lambda: v.muestra is not None, app)
    assert np.array_equal(v.muestra.imagen, img)
    assert v.v_orig.arr is not None and v.v_real.arr is not None

    v.c_motor.setCurrentIndex(v.c_motor.findData("simulador"))
    v.c_motor_disp.setCurrentText("estadisticas")
    v.c_modo.setCurrentText("benchmark")
    v._ejecutar(False)
    assert esperar(lambda: v.ultima is not None, app)
    assert v.ultima.origen == "simulador" and v.ultima.modo == "benchmark"
    assert v.v_sal.etiqueta_origen.text().startswith("SIMULADO")
    assert "#ef6c00" in v.v_sal.etiqueta_origen.styleSheet()
    assert (tmp_path / "ejec" / "simulador" / "benchmark").is_dir()
    assert v.p_hist.tabla.rowCount() == 1
    # la inspección sin activaciones informa «no disponible»
    v.p_insp.mostrar(None, v.ultima.resultados[-1], None)
    assert "no disponible" in v.p_insp.aviso.text()
    v.close()
    QCoreApplication.processEvents()


def test_arranque_autocierre(app, monkeypatch, tmp_path):
    monkeypatch.setenv("NEUROYAMS_LAB_EJECUCIONES", str(tmp_path / "ejec"))
    monkeypatch.setenv("NEUROYAMS_LAB_AUTOCIERRE_MS", "300")
    from neuroyams_lab.gui import app as modulo
    assert modulo.main([]) == 0


def _modelo_disponible():
    from neuroyams_lab.modelos import cargar_registro
    from neuroyams_lab.rutas import tflite_disponible
    return tflite_disponible() and any(c.id == "mcunet-vww-10fps" and c.presente for c in cargar_registro())


@pytest.mark.skipif(not _modelo_disponible(), reason="falta .tflite-venv o el modelo de upstream")
def test_inspeccion_host_y_secuencia_con_arrastrar_y_soltar(app, tmp_path, monkeypatch):
    from PySide6.QtCore import QMimeData, QPointF, Qt, QUrl
    from PySide6.QtGui import QDropEvent

    from neuroyams_lab.experimentos import Almacen
    from neuroyams_lab.gui.ventana import Ventana

    img = np.random.Generator(np.random.PCG64(2)).integers(0, 256, (80, 80, 3), dtype=np.uint8)
    ruta = tmp_path / "f.png"
    ok, buf = cv2.imencode(".png", cv2.cvtColor(img, cv2.COLOR_RGB2BGR))
    ruta.write_bytes(buf.tobytes())
    v = Ventana(Almacen(tmp_path / "ejec"))
    try:
        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile(str(ruta))])
        v.dropEvent(QDropEvent(QPointF(5, 5), Qt.CopyAction, mime, Qt.LeftButton, Qt.NoModifier))
        assert esperar(lambda: v.muestra is not None, app)
        v.c_modelo.setCurrentIndex(v.c_modelo.findData("mcunet-vww-10fps"))
        v.c_modo.setCurrentText("inspeccion")
        v._ejecutar(False)
        assert esperar(lambda: v.ultima is not None, app, 90), "no terminó la inferencia con TFLite host"
        assert v.ultima.origen == "host" and "#1565c0" in v.v_sal.etiqueta_origen.styleSheet()
        assert v.p_insp.lista.count() > 50 and v.p_insp.mapa.pixmap() is not None
        # secuencia reproducible con ruido: dos ejecuciones con la misma semilla dan igual resultado
        v.p_est.trans["ruido"].setChecked(True)
        v.p_est.n_fot.setValue(3)
        v.c_modo.setCurrentText("observacion")
        salidas = []
        for _ in range(2):
            v.ultima = None
            v._ejecutar(True)
            assert esperar(lambda: v.ultima is not None, app, 60)
            salidas.append([r.salida.copy() for r in v.ultima.resultados])
        assert all(np.array_equal(a, b) for a, b in zip(*salidas))
        assert v.p_hist.tabla.rowCount() == 3
    finally:
        v.close()


def test_ventana_modelo_del_dispositivo_clasifica_y_compara(app, tmp_path, monkeypatch):
    """Dispositivo falso con motor neuronal: filtra modelos, muestra clasificación y compara con el host."""
    monkeypatch.setenv("NEUROYAMS_LAB_EJECUCIONES", str(tmp_path / "ejec"))
    import json

    from neuroyams_lab.experimentos import Almacen
    from neuroyams_lab.gui.ventana import Ventana
    from neuroyams_lab.motores import ResultadoMotor
    from test_presentacion import ClienteFalso

    v = Ventana(Almacen(tmp_path / "ejec"))
    try:
        contrato = next(c for c in v.registro if c.id == "mcunet-in0")
        n_todos = v.c_modelo.count()
        cli = ClienteFalso(contrato)
        v.p_usb.cliente = cli
        v.c_motor.setCurrentIndex(v.c_motor.findData("esp32s3"))
        v._cambio_conexion()
        v.c_motor_disp.setCurrentText("identidad")
        assert v.c_modelo.count() == n_todos                       # diagnóstico: sin cambios
        v.c_motor_disp.setCurrentText("tflm-esp-nn")
        assert v.c_modelo.count() == 1 and v.c_modelo.currentData() == "mcunet-in0"
        assert "SHA-256 coincide" in v.c_modelo.currentText()
        assert "coincide con el dispositivo" in v.nota_modelo.text()

        img = np.random.Generator(np.random.PCG64(1)).integers(0, 256, (64, 64, 3), dtype=np.uint8)
        ruta = tmp_path / "f.png"
        ok, buf = cv2.imencode(".png", cv2.cvtColor(img, cv2.COLOR_RGB2BGR))
        ruta.write_bytes(buf.tobytes())
        v.p_fuente.abrir(ruta)
        assert esperar(lambda: v.muestra is not None, app)

        class HostFalso:
            contrato = grafo = None
            cerrado = False

            def cargar(self, c):
                self.contrato, self.grafo = c, {}

            def inferir(self, x, modo):
                return ResultadoMotor(salida=np.zeros((1, 1000), np.int8), origen="host")

            def cerrar(self):
                HostFalso.cerrado = True
        v.motor_host = HostFalso()
        v.chk_host.setChecked(True)
        v.c_modo.setCurrentText("inspeccion")
        v._ejecutar(False)
        assert esperar(lambda: v.ultima is not None, app)
        assert v.ultima.origen == "esp32s3"
        assert v.p_res.t_clase.rowCount() == 5 and v.p_res.t_op.rowCount() == 2
        assert "(CCOUNT)" in v.p_res.metricas.toPlainText()
        assert "Idéntica" in v.p_res.comparacion.toPlainText()
        man = json.loads((v.ultima.ruta / "manifiesto.json").read_text("utf-8"))
        assert man["analisis_presentado"][0]["clasificacion"] and man["analisis_presentado"][0]["comparacion_host"]

        # SHA distinto: error claro sin caer
        cli.identidad["modelos"][0]["sha256"] = "0" * 64
        v.ultima = None
        v._ejecutar(False)
        assert esperar(lambda: not v._trabajando, app)
        assert v.ultima is None and "SHA-256" in v.statusBar().currentMessage()
    finally:
        v.p_usb.cliente = None
        v.close()
    assert HostFalso.cerrado


def test_ventana_modo_continuo_con_video_sintetico_y_simulador(app, tmp_path, monkeypatch):
    """Webcam/Video: el control Continuo inicia, procesa con el simulador, termina y registra CSV."""
    monkeypatch.setenv("NEUROYAMS_LAB_EJECUCIONES", str(tmp_path / "ejec"))
    from neuroyams_lab.experimentos import Almacen
    from neuroyams_lab.gui.ventana import Ventana
    from test_continuo import video_sintetico

    v = Ventana(Almacen(tmp_path / "ejec"))
    try:
        assert not v.b_cont.isEnabled()                         # sin fuente no hay modo continuo
        v.p_fuente.abrir(video_sintetico(tmp_path / "v.avi", n=40, fps=40.0))
        assert esperar(lambda: v.muestra is not None, app)
        assert v.b_cont.isEnabled()
        v.c_motor.setCurrentIndex(v.c_motor.findData("simulador"))
        v.c_motor_disp.setCurrentText("estadisticas")
        v.chk_csv.setChecked(True)
        v._alternar_continuo()
        assert esperar(lambda: v._bucle is not None, app)
        assert v.b_cont.text() == "Continuo: detener" and not v.p_usb.isEnabled()
        assert esperar(lambda: v._bucle is None, app, 30), "el video no terminó"
        assert v.b_cont.text() == "Continuo: iniciar" and v.p_usb.isEnabled() and not v._trabajando
        assert "Fin: fin del video" in v.txt_cont.toPlainText()
        assert v.v_cont.arr is not None
        csvs = list((tmp_path / "ejec").rglob("cuadros.csv"))
        assert len(csvs) == 1 and csvs[0].parent.parent.name == "continuo"
        assert not list((tmp_path / "ejec").rglob("*.png")) and not list((tmp_path / "ejec").rglob("*.jpg"))
    finally:
        v.close()
        QCoreApplication.processEvents()
