"""Abre la GUI real, mide los índices indicados y registra el texto visible y capturas."""
import argparse
import json
import sys
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from neuroyams_lab.gui.ventana import Ventana


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--puerto", required=True)
    p.add_argument("--video", type=Path, required=True)
    p.add_argument("--salida", type=Path, required=True)
    p.add_argument("--indices", type=int, nargs="+", default=[0, 310, 610])
    p.add_argument("--motor", default="tflm-esp-nn")
    p.add_argument("--modelo", default="swift-yolo-person-192")
    p.add_argument("--envio", choices=["reducido", "completo"], default="reducido")
    p.add_argument("--timeout-s", type=int, default=300)
    a = p.parse_args()
    a.salida.mkdir(parents=True, exist_ok=False)
    app = QApplication.instance() or QApplication([])
    ventana = Ventana()
    panel = ventana.p_conteo
    ventana.tabs.setCurrentWidget(panel)
    ventana.show()
    panel.puerto.setText(a.puerto)
    panel.abrir_video(a.video)
    panel.envio.setCurrentIndex(panel.envio.findData(a.envio))
    if any(i < 0 or i > panel.indice.maximum() for i in a.indices):
        raise ValueError("Índice fuera del video")
    quedan = iter(a.indices)
    registros = []
    codigo = 1

    def fallo(texto):
        (a.salida / "error.txt").write_text(str(texto), encoding="utf-8")
        app.quit()

    def siguiente():
        nonlocal codigo
        i = next(quedan, None)
        if i is None:
            (a.salida / "verificacion-gui.json").write_text(json.dumps(registros, indent=2), encoding="utf-8")
            codigo = 0
            app.quit()
            return
        panel.indice.setValue(i)
        panel.medir()

    def visible(r):
        texto = panel.metricas.text()
        if f"Personas: {r['personas']}" not in texto or panel.imagen.pixmap().isNull():
            fallo("El cuadro o su conteo no se representó en el panel")
            return
        ruta = a.salida / f"gui-{r['indice']}.png"
        if not ventana.grab().save(str(ruta)):
            fallo("No se pudo guardar la captura")
            return
        registros.append(dict(resultado=r, texto_visible=texto, captura=ruta.name, registro=str(panel.directorio)))
        QTimer.singleShot(0, siguiente)

    def esperar():
        if panel.detector:
            if panel.modelo.findText(a.modelo) < 0:
                fallo(f"Modelo ausente en IDENTIDAD: {a.modelo}")
                return
            if panel.motor.findText(a.motor) < 0:
                fallo(f"Motor ausente en IDENTIDAD: {a.motor}")
                return
            panel.motor.setCurrentText(a.motor)
            panel.modelo.setCurrentText(a.modelo)
            siguiente()
        elif panel.midiendo:
            QTimer.singleShot(100, esperar)

    panel.fallo.connect(fallo)
    panel.resultado_visible.connect(visible)
    panel.conectar()
    QTimer.singleShot(a.timeout_s * 1000, lambda: fallo(f"Timeout tras {a.timeout_s} s"))
    QTimer.singleShot(100, esperar)
    app.exec()
    ventana.close()
    return codigo


if __name__ == "__main__":
    raise SystemExit(main())
