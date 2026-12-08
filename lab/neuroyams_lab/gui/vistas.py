"""Vistas de imagen y de salida neuronal."""
from __future__ import annotations

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QGroupBox, QHBoxLayout, QLabel, QPlainTextEdit, QScrollArea, QSizePolicy,
                               QVBoxLayout, QWidget)

from .. import presentacion as pr
from ..preprocesado import dequantizar
from .utilidades import EtiquetaOrigen, pixmap


class VistaImagen(QGroupBox):
    """Muestra una imagen ajustada al espacio disponible, a escala real (1:1) o ampliada."""

    def __init__(self, titulo: str, modo: str = "ajustar", lado_ampliado: int = 320):
        super().__init__(titulo)
        self.modo, self.lado, self.arr = modo, lado_ampliado, None
        self.etiqueta = QLabel("sin imagen")
        self.etiqueta.setAlignment(Qt.AlignCenter)
        self.etiqueta.setMinimumSize(96, 96)
        self.etiqueta.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.info = QLabel("")
        lay = QVBoxLayout(self)
        if modo == "real":
            sc = QScrollArea()
            sc.setWidget(self.etiqueta)
            sc.setAlignment(Qt.AlignCenter)
            self.etiqueta.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
            lay.addWidget(sc, 1)
        else:
            lay.addWidget(self.etiqueta, 1)
        lay.addWidget(self.info)

    def mostrar(self, a: np.ndarray | None, nota: str = ""):
        self.arr = a
        if a is None:
            self.etiqueta.clear()
            self.etiqueta.setText("sin imagen")
            self.info.setText("")
            return
        h, w = a.shape[:2]
        self.info.setText(f"{w}×{h} px {nota}")
        self._pintar()

    def _pintar(self):
        if self.arr is None:
            return
        pm = pixmap(self.arr)
        if self.modo == "real":
            self.etiqueta.setPixmap(pm)
            self.etiqueta.resize(pm.size())
        elif self.modo == "ampliada":
            k = max(1, self.lado // max(pm.width(), pm.height()))
            self.etiqueta.setPixmap(pm.scaled(pm.width() * k, pm.height() * k, Qt.KeepAspectRatio,
                                              Qt.FastTransformation))
        else:
            s = self.etiqueta.size()
            self.etiqueta.setPixmap(pm.scaled(max(s.width(), 96), max(s.height(), 96),
                                              Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self.modo == "ajustar":
            self._pintar()


class VistaSalida(QGroupBox):
    """Salida neuronal: top-k si es una clasificación; si no, el tensor. Con etiqueta de origen."""

    def __init__(self):
        super().__init__("Salida neuronal")
        self.etiqueta_origen = EtiquetaOrigen()
        self.texto = QPlainTextEdit()
        self.texto.setReadOnly(True)
        self.texto.setLineWrapMode(QPlainTextEdit.NoWrap)
        lay = QVBoxLayout(self)
        lay.addWidget(self.etiqueta_origen, 0, Qt.AlignLeft)
        lay.addWidget(self.texto, 1)

    def mostrar(self, res, contrato=None, k: int = 5):
        if res is None:
            self.etiqueta_origen.fijar(None)
            self.texto.setPlainText("")
            return
        self.etiqueta_origen.fijar(res.origen, res.sintetico)
        L = []
        s = res.salida
        if s is None:
            L.append("El motor no devolvió salida.")
        else:
            L.append(f"tensor {s.dtype} {list(s.shape)}")
            sal = contrato.salida if contrato else {}
            if contrato and sal.get("tipo") == "clasificacion" and s.ndim == 2 and s.shape[0] == 1 \
                    and list(s.shape) == sal["forma"]:
                v = s[0]
                real = dequantizar(v, sal["escala"], sal["punto_cero"]) if sal.get("escala") else v
                etq = sal.get("etiquetas") or [f"clase {i}" for i in range(len(v))]
                if not sal.get("etiquetas"):
                    L.append("(etiquetas no definidas en el contrato)")
                for i in np.argsort(-real)[:k]:
                    L.append(f"  {etq[i]:>12}: q={int(v[i]):4d}  real={real[i]:.5f}")
            elif contrato and sal.get("tipo") == "binaria_umbral" and pr.decision_binaria(s, contrato):
                d = pr.decision_binaria(s, contrato)
                L.append(f"  {d['etiqueta']}: q={d['q']}  p=q/255={d['probabilidad']:.4f}  umbral {d['umbral']}")
                L.append("  (regla del test.py de Wake Vision: sin descuantizar)")
            elif contrato and sal.get("tipo") == "segmentacion" and pr.resumen_segmentacion(s, contrato):
                L += pr.lineas_segmentacion(pr.resumen_segmentacion(s, contrato))
            else:
                L.append(np.array2string(s, threshold=200, edgeitems=4))
        if res.tiempos_us:
            L.append(f"tiempo: mediana {np.median(res.tiempos_us):.1f} µs de {len(res.tiempos_us)} medidas")
            if res.origen == "host":
                L.append("  (tiempo del host; no extrapolable al ESP32-S3)")
            if res.sintetico:
                L.append("  (modelo de coste sintético del simulador: no es una medición)")
        L.append("ciclos: " + ("no disponible en este motor" if not res.ciclos else
                               f"mediana {np.median(res.ciclos):.0f}"
                               + (" (sintéticos)" if res.sintetico else "")))
        L.append("memoria: " + ("no disponible en este motor" if not res.memoria else str(res.memoria)))
        self.texto.setPlainText("\n".join(L))
