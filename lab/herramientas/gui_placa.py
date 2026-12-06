r"""Ejecución de la GUI real (offscreen) contra el ESP32-S3 en COM12 y capturas de pantalla.

Uso, desde lab/:  ..\..\.lab-venv\Scripts\python.exe herramientas/gui_placa.py <directorio de salida>
Ejecuta tres casos (person-detect en observación, vww2 en inspección y mcunet-in0 en benchmark
con 10 repeticiones), cada uno comparado con el host. Requiere la placa en COM12, reservada.
El renderizado offscreen deforma algunas letras de las capturas; los textos quedan en gui_placa.json.
"""
import json, os, sys, time
SAL = sys.argv[1]
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["QT_QPA_FONTDIR"] = "C:/Windows/Fonts"
os.environ["NEUROYAMS_LAB_EJECUCIONES"] = SAL + "/ejecuciones"
sys.path.insert(0, ".")
from PySide6.QtCore import QThreadPool
from PySide6.QtWidgets import QApplication, QTabWidget
from pathlib import Path
from neuroyams_lab.cliente import Cliente
from neuroyams_lab.experimentos import Almacen
from neuroyams_lab.gui.ventana import Ventana
from neuroyams_lab.rutas import raiz_neuroyams
from neuroyams_lab.transporte import TransporteSerie

app = QApplication([])
def esperar(cond, s=120):
    t0 = time.time()
    while time.time() - t0 < s:
        app.processEvents(); QThreadPool.globalInstance().waitForDone(20)
        if cond(): return True
    return False

v = Ventana(Almacen(Path(SAL) / "ejecuciones")); v.resize(1680, 1050); v.show()
cli = Cliente(TransporteSerie("COM12"), reconectar=True); cli.conectar()
v.p_usb.cliente = cli
v.c_motor.setCurrentIndex(v.c_motor.findData("esp32s3")); v._cambio_conexion()
v.c_motor_disp.setCurrentText("tflm-esp-nn")
print("modelos ofrecidos:", [v.c_modelo.itemText(i) for i in range(v.c_modelo.count())])
casos = [("person-detect-tflm", "upstream/mcunet/assets/sample_images/person_det.jpg", "observacion", 1),
         ("micronets-vww2-oficial", "upstream/mcunet/assets/sample_images/person_det.jpg", "inspeccion", 1),
         ("mcunet-in0", "upstream/mcunet/assets/sample_images/person_det.jpg", "benchmark", 10)]
res = []
try:
    for modelo, img, modo, rep in casos:
        v.c_modelo.setCurrentIndex(v.c_modelo.findData(modelo))
        v.p_fuente.abrir(raiz_neuroyams() / img); assert esperar(lambda: v.muestra is not None)
        v.chk_host.setChecked(True); v.c_modo.setCurrentText(modo); v.rep.setValue(rep)
        v.ultima = None; v._ejecutar(False)
        ok = esperar(lambda: v.ultima is not None or not v._trabajando)
        esperar(lambda: not v._trabajando)
        msg = v.statusBar().currentMessage()
        for tw in v.findChildren(QTabWidget):
            if tw.indexOf(v.w_vistas) >= 0:
                tw.setCurrentWidget(v.w_vistas)
            if tw.indexOf(v.p_res) < 0 and v.p_res.isAncestorOf(tw) and modo == "inspeccion":
                tw.setCurrentIndex(min(2, tw.count() - 1))
        app.processEvents()
        png = f"{SAL}/gui_{modelo}_{modo}.png"; v.grab().save(png)
        fila = {"modelo": modelo, "modo": modo, "ok": v.ultima is not None, "estado": msg, "captura": png,
                "origen": getattr(v.ultima, "origen", None),
                "clasificacion": [v.p_res.t_clase.item(r, 0).text() for r in range(min(3, v.p_res.t_clase.rowCount()))],
                "metricas": v.p_res.metricas.toPlainText()[:600], "comparacion": v.p_res.comparacion.toPlainText()[:400]}
        print(json.dumps(fila, ensure_ascii=False)); res.append(fila)
finally:
    v.p_usb.cliente = None; v.close(); cli.cerrar()
Path(SAL, "gui_placa.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
