"""Conteo físico y revisión de detecciones medidas en el video original."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path

import cv2
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (QComboBox, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                               QSpinBox, QVBoxLayout, QWidget)

from ..detector_usb import DetectorUSB
from ..experimentos import info_git
from ..fuentes import FuenteVideo
from ..rutas import dir_ejecuciones
from .utilidades import lanzar, pixmap


class PanelConteo(QWidget):
    resultado_visible = Signal(object)
    fallo = Signal(str)

    def __init__(self, monitor_ocupado):
        super().__init__()
        self.monitor_ocupado = monitor_ocupado
        self.video = self.detector = self.directorio = None
        self.midiendo = self.continuo = False
        self.resultados = {}
        self.puerto = QLineEdit("COM12")
        self.puerto.setMaximumWidth(100)
        self.conexion = QPushButton("Conectar detector")
        self.modelo = QComboBox()
        self.motor = QComboBox()
        self.envio = QComboBox()
        self.envio.addItem("Envío reducido en PC (rápido)", "reducido")
        self.envio.addItem("Envío del cuadro completo (valida preprocesado)", "completo")
        self.envio.setToolTip("Ambos modos dan la misma entrada del modelo en la placa; el completo "
                              "envía ~6 MB por cuadro 1080p y tarda ~7,5 s en el USB.")
        self.abrir = QPushButton("Abrir video")
        self.revisar = QPushButton("Abrir registro")
        self.nombre = QLabel()
        self.indice = QSpinBox()
        self.indice.setPrefix("Fotograma ")
        self.analizar = QPushButton("Medir cuadro")
        self.reproducir = QPushButton("Medir video")
        self.estado = QLabel("Seleccione el video y conecte el firmware detector.")
        self.imagen = QLabel()
        self.imagen.setMinimumSize(240, 140)
        self.imagen.setAlignment(Qt.AlignCenter)
        self.metricas = QLabel()
        self.metricas.setWordWrap(True)
        lay = QVBoxLayout(self)
        for widgets in ((self.puerto, self.conexion, self.modelo, self.motor, self.envio, self.abrir, self.revisar),
        for widgets in ((self.puerto, self.conexion, self.modelo, self.envio, self.abrir, self.revisar),
                        (self.nombre, self.indice, self.analizar, self.reproducir)):
            fila = QHBoxLayout()
            for w in widgets:
                fila.addWidget(w)
            lay.addLayout(fila)
        for w in (self.estado, self.imagen, self.metricas):
            lay.addWidget(w, 1 if w is self.imagen else 0)
        self.conexion.clicked.connect(self.conectar)
        self.motor.currentTextChanged.connect(self._modelo_cambiado)
        self.modelo.currentTextChanged.connect(self._modelo_cambiado)
        self.abrir.clicked.connect(self._elegir)
        self.revisar.clicked.connect(self._elegir_registro)
        self.indice.valueChanged.connect(self.mostrar)
        self.analizar.clicked.connect(self.medir)
        self.reproducir.clicked.connect(self._alternar)
        self._controles()

    def _controles(self):
        self.motor.setEnabled(bool(self.detector) and not self.midiendo)
        self.modelo.setEnabled(bool(self.detector) and not self.midiendo)
        self.envio.setEnabled(not self.midiendo)
        self.conexion.setEnabled(not self.midiendo)
        self.puerto.setEnabled(not self.midiendo and not self.detector)
        for widget in (self.abrir, self.revisar):
            widget.setEnabled(not self.midiendo)
        self.indice.setEnabled(bool(self.video) and not self.midiendo)
        listo = bool(self.video and self.detector)
        self.analizar.setEnabled(listo and not self.midiendo)
        self.reproducir.setEnabled(listo and (not self.midiendo or self.continuo))
        self.reproducir.setText("Pausar" if self.continuo else "Medir video")

    def conectar(self):
        if self.detector:
            self.detector.cerrar()
            self.detector = None
            self.conexion.setText("Conectar detector")
            self.estado.setText("Puerto liberado")
            self._controles()
            return
        if self.monitor_ocupado():
            self._error("Desconecte la sesión del Monitor USB para liberar el puerto.")
            return
        det = DetectorUSB(self.puerto.text().strip())
        self.midiendo = True
        self._controles()

        def listo(identidad):
            self.detector = det
            self.motor.clear()
            self.motor.addItems(identidad["motores"])
            self.modelo.clear()
            self.modelo.addItems(identidad["modelos"])
            self.midiendo = False
            self.directorio = None
            self.conexion.setText("Desconectar")
            self.estado.setText("ESP32-S3 · " + ", ".join(identidad["modelos"]))
            self._controles()
        lanzar(det.conectar, listo, self._error)

    def _modelo_cambiado(self):
        self.resultados = {}
        self.directorio = None
        self.mostrar()

    def _elegir(self):
        ruta, _ = QFileDialog.getOpenFileName(self, "Video de conteo", "", "Video (*.mp4 *.avi *.mov *.mkv)")
        if ruta:
            try:
                self.abrir_video(ruta)
            except Exception as exc:
                self._error(str(exc))

    def abrir_video(self, ruta):
        video = FuenteVideo(ruta)
        if self.video:
            self.video.cerrar()
        self.video = video
        self.resultados = {}
        self.directorio = None
        self.nombre.setText(video.ruta.name)
        self.indice.setRange(0, max(0, len(video)-1))
        self.indice.setValue(0)
        self.mostrar()
        self._controles()

    def _elegir_registro(self):
        ruta, _ = QFileDialog.getOpenFileName(self, "Revisar conteo físico", str(dir_ejecuciones()),
                                               "Registro de conteo (conteo.jsonl)")
        if ruta:
            try:
                self.abrir_registro(Path(ruta))
            except Exception as exc:
                self._error(str(exc))

    def abrir_registro(self, ruta):
        with ruta.open(encoding="utf-8") as f:
            cab = json.loads(next(f))
            self.abrir_video(cab["video"])
            if self.video.sha256 != cab["video_sha256"]:
                raise ValueError("El video difiere del registro")
            resultados = {}
            for linea in f:
                r = json.loads(linea)
                if r.get("origen") != "esp32s3":
                    raise ValueError("El registro contiene un cuadro sin procedencia física")
                resultados[r["indice"]] = r
        if not resultados:
            raise ValueError("El registro carece de mediciones")
        self.resultados = resultados
        self.indice.setValue(min(resultados))
        self.mostrar()
        self.estado.setText(f"Registro de placa · {len(resultados)} cuadros · {ruta.parent.name}")

    def mostrar(self):
        if not self.video:
            return
        i = self.indice.value()
        rgb = self.video.leer(i).imagen
        r = self.resultados.get(i)
        self._dibujar(rgb, r)

    def _dibujar(self, rgb, r):
        if r:
            if hashlib.sha256(rgb).hexdigest() != r["rgb_sha256"]:
                raise ValueError("El RGB decodificado difiere del cuadro medido")
            rgb = rgb.copy()
            for x0, y0, x1, y1, score in r["cajas"]:
                a, b = (round(x0), round(y0)), (round(x1), round(y1))
                cv2.rectangle(rgb, a, b, (50, 245, 110), 3)
                cv2.putText(rgb, f"{score:.2f}", (a[0], max(18, a[1]-3)), cv2.FONT_HERSHEY_SIMPLEX,
                            0.65, (50, 245, 110), 2)
            us = r["inferencia_us"]
            fps = f"{1e6/us:.2f}" if us else "—"
            placa_ms = (r["preprocesado_us"] + us + r["postproceso_us"]) / 1000
            motor = {"tflm-esp-nn": "C++ (TFLM + ESP-NN)", "rust-equivalente": "Rust equivalente",
                     "rust-optimizado": "Rust optimizado"}.get(r["motor"], r["motor"])
            motor = {"tflm-esp-nn": "C++ (TFLM + ESP-NN)", "rust-optimizado": "Rust optimizado"}.get(r["motor"], r["motor"])
            envio = {"reducido": "reducido en PC", "completo": "cuadro completo"}.get(r.get("modo_envio"), "cuadro completo")
            self.metricas.setText(f"Personas: {r['personas']}   ·   {motor} · {r['modelo']}   ·   "
                                  f"Inferencia: {us/1000:.2f} ms ({fps} FPS)   ·   "
                                  f"Preprocesado placa: {r['preprocesado_us']/1000:.2f} ms   ·   "
                                  f"Postproceso: {r['postproceso_us']/1000:.2f} ms   ·   "
                                  f"Placa: {placa_ms:.1f} ms   ·   "
                                  f"Total con USB ({envio}): {r['total_host_ms']:.1f} ms")
        else:
            self.metricas.setText("Fotograma pendiente de medición")
        self.imagen.setPixmap(pixmap(rgb).scaled(self.imagen.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def _alternar(self):
        self.continuo = not self.continuo
        self._controles()
        if self.continuo:
            self.medir()

    def medir(self):
        if self.midiendo or not self.detector or not self.video:
            return
        indice = self.indice.value()
        rgb = self.video.leer(indice).imagen
        self.midiendo = True
        self.estado.setText(f"Procesando fotograma {indice} en ESP32-S3…")
        self._controles()
        lanzar(self.detector.medir, lambda r: self._recibido(rgb, r), self._error, rgb, indice,
               self.modelo.currentText(), self.envio.currentData(), self.motor.currentText())
               self.modelo.currentText(), self.envio.currentData())

    def _recibido(self, rgb, r):
        try:
            if not self.directorio:
                d = dir_ejecuciones() / ("conteo-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
                d.mkdir(parents=True)
                cab = dict(video=str(self.video.ruta.resolve()), video_sha256=self.video.sha256,
                           identidad=self.detector.identidad, git=info_git(), puerto=self.puerto.text())
                (d / "conteo.jsonl").write_text(json.dumps(cab) + "\n", encoding="utf-8")
                self.directorio = d
            with (self.directorio / "conteo.jsonl").open("a", encoding="utf-8") as f:
                f.write(json.dumps(r, allow_nan=False) + "\n")
            self.resultados[r["indice"]] = r
            self._dibujar(rgb, r)
        except Exception as exc:
            self._error(str(exc))
            return
        self.estado.setText(f"ESP32-S3 · Registro en {self.directorio}")
        self.midiendo = False
        if self.continuo and self.indice.value() < self.indice.maximum():
            self.indice.stepUp()
            QTimer.singleShot(0, self.medir)
        else:
            self.continuo = False
        self._controles()
        self.resultado_visible.emit(r)

    def _error(self, msg):
        self.estado.setText(msg)
        self.continuo = self.midiendo = False
        self._controles()
        self.fallo.emit(msg)

    def cerrar(self):
        self.continuo = False
        if self.detector:
            self.detector.cerrar()
        if self.video:
            self.video.cerrar()
