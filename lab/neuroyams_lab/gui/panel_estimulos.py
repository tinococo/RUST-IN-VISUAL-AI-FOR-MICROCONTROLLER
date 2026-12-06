"""Panel de estímulos reproducibles: cadena de transformaciones, semilla y secuencias."""
from __future__ import annotations

import logging
import random

import numpy as np
from PySide6.QtCore import QTimer, Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QGridLayout, QGroupBox,
                               QHBoxLayout, QLabel, QPushButton, QScrollArea, QSlider, QSpinBox,
                               QVBoxLayout, QWidget)

from ..estimulos import INTERPOLACIONES, ORDEN_ESTANDAR
from ..pipeline import fotogramas
from .utilidades import lanzar

log = logging.getLogger("neuroyams.estimulos")

# (nombre, tipo, mínimo, máximo, valor por defecto) o (nombre, "combo", opciones, defecto)
ESPEC = {
    "resolucion": [("ancho", "int", 1, 4096, 96), ("alto", "int", 1, 4096, 96),
                   ("interpolacion", "combo", list(INTERPOLACIONES), "bilineal")],
    "brillo": [("delta", "float", -255, 255, 0.0)],
    "contraste": [("factor", "float", 0, 5, 1.0)],
    "ruido": [("tipo", "combo", ["gaussiano", "sal_pimienta"], "gaussiano"),
              ("sigma", "float", 0, 128, 10.0), ("proporcion", "float", 0, 1, 0.05)],
    "rotacion": [("grados", "float", -180, 180, 0.0)],
    "desplazamiento": [("dx", "int", -1024, 1024, 0), ("dy", "int", -1024, 1024, 0)],
    "oclusion": [("x", "int", 0, 4096, 0), ("y", "int", 0, 4096, 0), ("ancho", "int", 0, 4096, 16),
                 ("alto", "int", 0, 4096, 16), ("valor", "int", 0, 255, 0)],
    "desenfoque": [("sigma", "float", 0, 30, 1.0)],
    "canales": [("orden", "combo", ["RGB", "RBG", "GRB", "GBR", "BRG", "BGR"], "RGB")],
}
TITULOS = {"resolucion": "Resolución", "brillo": "Brillo", "contraste": "Contraste", "ruido": "Ruido",
           "rotacion": "Rotación", "desplazamiento": "Desplazamiento", "oclusion": "Oclusión",
           "desenfoque": "Desenfoque", "canales": "Canales"}


class _Transformacion(QGroupBox):
    def __init__(self, nombre: str):
        super().__init__(TITULOS[nombre])
        self.nombre = nombre
        self.setCheckable(True)
        self.setChecked(False)
        self.ctrl: dict[str, QWidget] = {}
        self.var: dict[str, tuple[QCheckBox, QWidget]] = {}
        g = QGridLayout(self)
        fila = 0
        for e in ESPEC[nombre]:
            g.addWidget(QLabel(e[0]), fila, 0)
            if e[1] == "combo":
                w = QComboBox()
                w.addItems(e[2])
                w.setCurrentText(e[3])
                g.addWidget(w, fila, 1)
            else:
                w = QSpinBox() if e[1] == "int" else QDoubleSpinBox()
                w.setRange(e[2], e[3])
                w.setValue(e[4])
                if e[1] == "float":
                    w.setDecimals(3)
                    w.setSingleStep(0.1)
                g.addWidget(w, fila, 1)
                c = QCheckBox("variar hasta")
                fin = QSpinBox() if e[1] == "int" else QDoubleSpinBox()
                fin.setRange(e[2], e[3])
                fin.setValue(e[4])
                if e[1] == "float":
                    fin.setDecimals(3)
                    fin.setSingleStep(0.1)
                g.addWidget(c, fila, 2)
                g.addWidget(fin, fila, 3)
                self.var[e[0]] = (c, fin)
            self.ctrl[e[0]] = w
            fila += 1
        if nombre == "canales":
            self.chk_anular = {k: QCheckBox(f"anular {k}") for k in "RGB"}
            self.chk_gris = QCheckBox("gris")
            h = QHBoxLayout()
            for c in self.chk_anular.values():
                h.addWidget(c)
            h.addWidget(self.chk_gris)
            g.addLayout(h, fila, 0, 1, 4)

    def params(self) -> dict:
        p = {}
        for k, w in self.ctrl.items():
            p[k] = w.currentText() if isinstance(w, QComboBox) else w.value()
        if self.nombre == "ruido":  # solo el parámetro del tipo elegido
            p.pop("proporcion" if p["tipo"] == "gaussiano" else "sigma")
        if self.nombre == "canales":
            p["anular"] = [k for k, c in self.chk_anular.items() if c.isChecked()]
            p["gris"] = self.chk_gris.isChecked()
        return p

    def variaciones(self) -> dict:
        out = {}
        for k, (c, fin) in self.var.items():
            if c.isChecked() and k in self.params():
                out[f"{self.nombre}.{k}"] = (self.ctrl[k].value(), fin.value())
        return out


class PanelEstimulos(QWidget):
    fotograma = Signal(object, object)      # (imagen, parámetros efectivos) a mostrar
    secuencia_cambiada = Signal(int)

    def __init__(self):
        super().__init__()
        self.original: np.ndarray | None = None
        self.secuencia: list = []
        self.cuadro = 0
        self.trans = {n: _Transformacion(n) for n in ORDEN_ESTANDAR}
        cont = QWidget()
        lc = QVBoxLayout(cont)
        for t in self.trans.values():
            lc.addWidget(t)
        lc.addStretch(1)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setWidget(cont)

        self.semilla = QSpinBox()
        self.semilla.setRange(0, 2**31 - 1)
        self.semilla.setValue(12345)
        b_al = QPushButton("Aleatoria")
        b_al.clicked.connect(lambda: self.semilla.setValue(random.randrange(2**31)))
        self.n_fot = QSpinBox()
        self.n_fot.setRange(1, 5000)
        self.n_fot.setValue(10)
        b_prev = QPushButton("Previsualizar")
        b_prev.setToolTip("Aplica la cadena a la imagen original con la semilla (fotograma único).")
        b_prev.clicked.connect(self.previsualizar)
        self.b_gen = QPushButton("Generar secuencia")
        self.b_gen.clicked.connect(self.generar)
        self.b_play = QPushButton("▶ Reproducir")
        self.b_play.setCheckable(True)
        self.b_play.toggled.connect(self._reproducir)
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setEnabled(False)
        self.slider.valueChanged.connect(self.ir_a)
        self.estado = QLabel("Sin secuencia.")
        self.estado.setWordWrap(True)
        self.timer = QTimer(self)
        self.timer.setInterval(120)
        self.timer.timeout.connect(self._avanzar)

        top = QGridLayout()
        top.addWidget(QLabel("Semilla"), 0, 0)
        top.addWidget(self.semilla, 0, 1)
        top.addWidget(b_al, 0, 2)
        top.addWidget(QLabel("Fotogramas"), 1, 0)
        top.addWidget(self.n_fot, 1, 1)
        top.addWidget(b_prev, 1, 2)
        top.addWidget(self.b_gen, 2, 0, 1, 2)
        top.addWidget(self.b_play, 2, 2)
        lay = QVBoxLayout(self)
        lay.addLayout(top)
        lay.addWidget(self.slider)
        lay.addWidget(self.estado)
        lay.addWidget(sc, 1)

    # ---- descripción de la cadena ----
    def cadena(self) -> list[dict]:
        return [{"nombre": n, "params": t.params()} for n, t in self.trans.items() if t.isChecked()]

    def variaciones(self) -> dict:
        v = {}
        for t in self.trans.values():
            if t.isChecked():
                v.update(t.variaciones())
        return v

    def parametros(self) -> dict:
        return {"cadena": self.cadena(), "variaciones": self.variaciones(),
                "n_fotogramas": self.n_fot.value(), "semilla": self.semilla.value()}

    def set_original(self, img: np.ndarray | None):
        self.original = img
        self.secuencia, self.cuadro = [], 0
        self.slider.setEnabled(False)
        self.estado.setText("Sin secuencia.")
        self.timer.stop()
        self.b_play.setChecked(False)

    # ---- acciones ----
    def previsualizar(self):
        if self.original is None:
            return
        p = self.parametros()
        try:
            im, ef = fotogramas(self.original, p["cadena"], None, 1, p["semilla"])[0]
        except Exception as e:  # noqa: BLE001
            self.estado.setText(f"Error: {e}")
            return
        self.secuencia = []
        self.slider.setEnabled(False)
        self.estado.setText(f"Fotograma único · semilla {p['semilla']}")
        self.fotograma.emit(im, ef)

    def generar(self):
        if self.original is None:
            self.estado.setText("Cargue primero una imagen.")
            return
        p = self.parametros()
        if not p["cadena"]:
            self.estado.setText("Active al menos una transformación.")
            return
        self.b_gen.setEnabled(False)
        self.estado.setText("Generando…")
        orig = self.original
        lanzar(lambda: fotogramas(orig, p["cadena"], p["variaciones"], p["n_fotogramas"], p["semilla"]),
               lambda s: self._generada(s, p), self._fallo)

    def _generada(self, seq, p):
        self.b_gen.setEnabled(True)
        self.secuencia = seq
        self.slider.blockSignals(True)
        self.slider.setRange(0, len(seq) - 1)
        self.slider.setValue(0)
        self.slider.blockSignals(False)
        self.slider.setEnabled(len(seq) > 1)
        self.estado.setText(f"Secuencia de {len(seq)} fotogramas · semilla {p['semilla']} (reproducible)")
        log.info("Secuencia generada: %d fotogramas, semilla %d", len(seq), p["semilla"])
        self.secuencia_cambiada.emit(len(seq))
        self.ir_a(0)

    def _fallo(self, msg):
        self.b_gen.setEnabled(True)
        self.estado.setText(f"Error: {msg}")

    def ir_a(self, i: int):
        if not self.secuencia:
            return
        self.cuadro = max(0, min(i, len(self.secuencia) - 1))
        if self.slider.value() != self.cuadro:
            self.slider.blockSignals(True)
            self.slider.setValue(self.cuadro)
            self.slider.blockSignals(False)
        self.fotograma.emit(*self.secuencia[self.cuadro])

    def _reproducir(self, on: bool):
        self.b_play.setText("⏸ Pausa" if on else "▶ Reproducir")
        if on and len(self.secuencia) > 1:
            self.timer.start()
        else:
            self.timer.stop()

    def _avanzar(self):
        if self.secuencia:
            self.ir_a((self.cuadro + 1) % len(self.secuencia))
