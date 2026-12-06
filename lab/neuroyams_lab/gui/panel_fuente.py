"""Explorador de fuentes: imagen, carpeta, dataset, video, webcam y tensor."""
from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QFileDialog, QGroupBox, QHBoxLayout, QLabel, QPushButton, QSpinBox,
                               QVBoxLayout, QWidget)

from ..fuentes import FuenteOV2640, FuenteWebcam, abrir_fuente
from .utilidades import lanzar

log = logging.getLogger("neuroyams.fuente")
FILTRO_IMG = "Imágenes (*.jpg *.jpeg *.png *.bmp)"
FILTRO_VIDEO = "Video (*.mp4 *.avi *.mov *.mkv *.webm)"
FILTRO_TENSOR = "Tensores (*.npy *.npz)"
FILTRO_CSV = "Dataset CSV ruta,etiqueta (*.csv)"


class PanelFuente(QGroupBox):
    muestra_lista = Signal(object, object)    # (Muestra, Fuente)
    error = Signal(str)
    ocupado = Signal(bool)

    def __init__(self):
        super().__init__("Fuente")
        self.fuente = None
        self.muestra = None
        lay = QVBoxLayout(self)
        fila = QHBoxLayout()
        for texto, fn in (("Imagen…", self._elegir_imagen), ("Carpeta…", self._elegir_carpeta),
                          ("Dataset…", self._elegir_dataset), ("Video…", self._elegir_video),
                          ("Tensor…", self._elegir_tensor)):
            b = QPushButton(texto)
            b.clicked.connect(fn)
            fila.addWidget(b)
        lay.addLayout(fila)
        fila = QHBoxLayout()
        self.indice_cam = QSpinBox()
        self.indice_cam.setRange(0, 9)
        bw = QPushButton("Webcam (índice)")
        bw.clicked.connect(self._webcam)
        bo = QPushButton("OV2640 (no adquirida)")
        bo.setEnabled(not hasattr(FuenteOV2640, "disponible") or FuenteOV2640.disponible)
        bo.setToolTip("La cámara OV2640 no está adquirida; la fuente existe solo como marcador.")
        fila.addWidget(bw)
        fila.addWidget(self.indice_cam)
        fila.addWidget(bo)
        lay.addLayout(fila)
        fila = QHBoxLayout()
        self.b_ant, self.b_sig = QPushButton("◀"), QPushButton("▶")
        self.spin = QSpinBox()
        self.spin.setRange(0, 0)
        self.b_cap = QPushButton("Capturar")
        self.b_ant.clicked.connect(lambda: self._ir(self.spin.value() - 1))
        self.b_sig.clicked.connect(lambda: self._ir(self.spin.value() + 1))
        self.spin.editingFinished.connect(lambda: self._ir(self.spin.value()))
        self.b_cap.clicked.connect(lambda: self._ir(None))
        for w in (self.b_ant, self.spin, self.b_sig, self.b_cap):
            fila.addWidget(w)
        lay.addLayout(fila)
        self.info = QLabel("Arrastre archivos o carpetas sobre la ventana.")
        self.info.setWordWrap(True)
        lay.addWidget(self.info)
        self._actualizar_controles()

    # ---- elección ----
    def _elegir_imagen(self):
        r, _ = QFileDialog.getOpenFileName(self, "Imagen", "", FILTRO_IMG)
        r and self.abrir(r)

    def _elegir_carpeta(self):
        r = QFileDialog.getExistingDirectory(self, "Carpeta de imágenes o dataset por clases")
        r and self.abrir(r)

    def _elegir_dataset(self):
        r, _ = QFileDialog.getOpenFileName(self, "Dataset CSV", "", FILTRO_CSV)
        r and self.abrir(r)

    def _elegir_video(self):
        r, _ = QFileDialog.getOpenFileName(self, "Video", "", FILTRO_VIDEO)
        r and self.abrir(r)

    def _elegir_tensor(self):
        r, _ = QFileDialog.getOpenFileName(self, "Tensor", "", FILTRO_TENSOR)
        r and self.abrir(r)

    def _webcam(self):
        self._abrir_con(lambda: FuenteWebcam(self.indice_cam.value()), f"webcam {self.indice_cam.value()}")

    def abrir(self, ruta):
        """Abre una ruta (también desde arrastrar y soltar) sin bloquear la interfaz."""
        self._abrir_con(lambda: abrir_fuente(Path(ruta)), str(ruta))

    def _abrir_con(self, fabrica, nombre: str):
        self.ocupado.emit(True)
        self.info.setText(f"Abriendo {nombre}…")

        def tarea():
            f = fabrica()
            return f, f.leer(0 if f.tipo != "webcam" else None)
        lanzar(tarea, self._abierta, self._fallo)

    def _abierta(self, par):
        f, m = par
        self._cerrar_anterior(f)
        self.fuente, self.muestra = f, m
        n = len(f)
        self.spin.setRange(0, max((n or 1) - 1, 0))
        self.spin.setValue(m.meta.get("indice") or 0)
        self._actualizar_controles()
        self.info.setText(f"{f.descripcion}")
        log.info("Fuente abierta: %s", f.descripcion)
        self.ocupado.emit(False)
        self.muestra_lista.emit(m, f)

    def _fallo(self, msg: str):
        self.ocupado.emit(False)
        self.info.setText(f"Error: {msg}")
        log.error("Fuente: %s", msg)
        self.error.emit(msg)

    def _cerrar_anterior(self, nueva):
        if self.fuente is not None and self.fuente is not nueva and hasattr(self.fuente, "cerrar"):
            self.fuente.cerrar()

    def _ir(self, i):
        f = self.fuente
        if f is None:
            return
        n = len(f)
        if i is not None and n:
            i = max(0, min(i, n - 1))
        self.ocupado.emit(True)

        def tarea():
            return f, f.leer(i)
        lanzar(tarea, self._leida, self._fallo)

    def _leida(self, par):
        f, m = par
        self.muestra = m
        if m.meta.get("indice") is not None and len(f):
            self.spin.setValue(m.meta["indice"])
        self.ocupado.emit(False)
        self.muestra_lista.emit(m, f)

    def _actualizar_controles(self):
        f = self.fuente
        navegable = f is not None and (len(f) or 0) > 1
        for w in (self.b_ant, self.b_sig, self.spin):
            w.setEnabled(navegable)
        self.b_cap.setEnabled(f is not None and f.tipo in ("webcam", "video"))

    def cerrar(self):
        if self.fuente is not None and hasattr(self.fuente, "cerrar"):
            self.fuente.cerrar()
