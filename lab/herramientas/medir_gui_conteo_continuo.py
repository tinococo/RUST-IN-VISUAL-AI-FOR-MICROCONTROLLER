"""Mide la tasa real de la pestaña de conteo al recorrer cuadros consecutivos."""
from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from neuroyams_lab.gui.ventana import Ventana


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--puerto", required=True)
    parser.add_argument("--video", type=Path, required=True)
    parser.add_argument("--salida", type=Path, required=True)
    parser.add_argument("--motor", default="tflm-esp-nn")
    parser.add_argument("--modelo", required=True)
    parser.add_argument("--envio", choices=("reducido", "completo"), default="reducido")
    parser.add_argument("--cuadros", type=int, default=0,
                        help="Cantidad inicial de cuadros. El valor 0 recorre todo el video.")
    parser.add_argument("--timeout-s", type=int, default=1800)
    args = parser.parse_args()
    args.salida.mkdir(parents=True, exist_ok=False)

    app = QApplication.instance() or QApplication([])
    ventana = Ventana()
    panel = ventana.p_conteo
    ventana.tabs.setCurrentWidget(panel)
    ventana.show()
    panel.puerto.setText(args.puerto)
    panel.abrir_video(args.video)
    panel.envio.setCurrentIndex(panel.envio.findData(args.envio))

    total_video = len(panel.video)
    objetivo = total_video if args.cuadros == 0 else min(args.cuadros, total_video)
    if objetivo <= 0:
        raise ValueError("El video no tiene cuadros")
    panel.indice.setRange(0, objetivo - 1)
    panel.indice.setValue(0)

    registros = []
    identidad = None
    inicio = None
    codigo = 1
    completado = False

    def guardar(estado: str) -> None:
        transcurrido = 0.0 if inicio is None else time.monotonic() - inicio
        total_peticion_ms = [r["total_host_ms"] for r in registros]
        datos = {
            "estado": estado,
            "video": str(args.video.resolve()),
            "video_sha256": panel.video.sha256,
            "cuadros_video": total_video,
            "cuadros_objetivo": objetivo,
            "cuadros_procesados": len(registros),
            "modelo": args.modelo,
            "motor": args.motor,
            "modo_envio": args.envio,
            "puerto": args.puerto,
            "identidad": identidad,
            "tiempo_total_s": round(transcurrido, 3),
            "fps_continuo": None if transcurrido == 0 else round(len(registros) / transcurrido, 5),
            "mediana_total_host_ms": None if not total_peticion_ms else round(
                statistics.median(total_peticion_ms), 3
            ),
            "resultados": registros,
        }
        nombre = "continuo.json" if estado == "completado" else "progreso.json"
        temporal = args.salida / (nombre + ".tmp")
        temporal.write_text(json.dumps(datos, indent=1, allow_nan=False), encoding="utf-8")
        temporal.replace(args.salida / nombre)

    def fallo(mensaje: str) -> None:
        (args.salida / "error.txt").write_text(str(mensaje), encoding="utf-8")
        guardar("error")
        app.exit(2)

    def resultado_visible(resultado: dict) -> None:
        registros.append({
            "indice": resultado["indice"],
            "personas": resultado["personas"],
            "crc32_entrada_modelo": resultado["crc32_entrada_modelo"],
            "salidas_sha256": resultado["salidas_sha256"],
            "inferencia_us": resultado["inferencia_us"],
            "preprocesado_us": resultado["preprocesado_us"],
            "postproceso_us": resultado["postproceso_us"],
            "total_host_ms": resultado["total_host_ms"],
        })
        if len(registros) % 10 == 0:
            guardar("en_curso")
        if len(registros) == objetivo:
            def terminar() -> None:
                nonlocal completado, codigo
                completado = True
                codigo = 0
                if not ventana.grab().save(str(args.salida / "gui-final.png")):
                    fallo("No se pudo guardar la captura final")
                    return
                guardar("completado")
                app.quit()

            QTimer.singleShot(0, terminar)

    def conectar() -> None:
        nonlocal identidad, inicio
        if panel.detector:
            return
        if panel.monitor_ocupado():
            fallo("Desconecte la sesión del Monitor USB para liberar el puerto")
            return
        from neuroyams_lab.detector_usb import DetectorUSB
        from neuroyams_lab.gui.utilidades import lanzar
        det = DetectorUSB(args.puerto)

        def conectado(datos: dict) -> None:
            nonlocal identidad, inicio
            identidad = datos
            if args.modelo not in datos.get("modelos", []):
                fallo(f"Modelo ausente en IDENTIDAD: {args.modelo}")
                return
            panel.detector = det
            panel.motor.clear()
            panel.motor.addItems(datos["motores"])
            panel.modelo.clear()
            panel.modelo.addItems(datos["modelos"])
            panel.midiendo = False
            panel.directorio = None
            panel.conexion.setText("Desconectar")
            panel.estado.setText("ESP32-S3 · " + ", ".join(datos["modelos"]))
            panel._controles()
            if panel.motor.findText(args.motor) < 0:
                fallo(f"Motor ausente en IDENTIDAD: {args.motor}")
                return
            panel.motor.setCurrentText(args.motor)
            panel.modelo.setCurrentText(args.modelo)
            inicio = time.monotonic()
            panel.reproducir.click()

        panel.midiendo = True
        panel._controles()
        lanzar(det.conectar, conectado, fallo)

    def tiempo_agotado() -> None:
        if not completado:
            fallo(f"Timeout tras {args.timeout_s} s, procesados {len(registros)} de {objetivo} cuadros")

    panel.fallo.connect(fallo)
    panel.resultado_visible.connect(resultado_visible)
    QTimer.singleShot(args.timeout_s * 1000, tiempo_agotado)
    QTimer.singleShot(0, conectar)
    app.exec()
    ventana.close()
    return codigo


if __name__ == "__main__":
    raise SystemExit(main())
