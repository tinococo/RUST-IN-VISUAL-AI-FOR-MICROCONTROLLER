"""Gráficas de métricas (pyqtgraph), separadas por origen y modo; nunca se combinan."""
from __future__ import annotations

import csv
import logging

import numpy as np
import pyqtgraph as pg
from PySide6.QtWidgets import (QGridLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout,
                               QWidget)

from .utilidades import COLOR_ORIGEN, ESTILO_ORIGEN

log = logging.getLogger("neuroyams.metricas")


def _titulo_origen(origen: str, sintetico: bool = False) -> str:
    t = ESTILO_ORIGEN.get(origen, ("", origen))[1]
    return t + (" (sintético)" if sintetico else "")


class PanelMetricas(QWidget):
    def __init__(self, almacen):
        super().__init__()
        self.almacen = almacen
        self.latencias: dict[tuple, dict] = {}     # (origen, modo) -> {"y": [], "sint": bool}
        self.enlaces: dict[str, dict] = {}         # origen -> {"x": [], "y": []}
        self.graficas: dict[tuple, pg.PlotWidget] = {}
        self.cuadricula = QGridLayout()
        cont = QWidget()
        cont.setLayout(self.cuadricula)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setWidget(cont)
        b = QPushButton("Cargar historial del almacén")
        b.clicked.connect(self.cargar_historial)
        nota = QLabel("Cada gráfica corresponde a un único origen y modo. Los tiempos del host no se "
                      "extrapolan al ESP32-S3; los del simulador son sintéticos.")
        nota.setWordWrap(True)
        top = QHBoxLayout()
        top.addWidget(nota, 1)
        top.addWidget(b)
        lay = QVBoxLayout(self)
        lay.addLayout(top)
        lay.addWidget(sc, 1)

    def _grafica(self, clave: tuple, titulo: str, origen: str, etq_x: str, etq_y: str, log_x=False):
        if clave not in self.graficas:
            w = pg.PlotWidget(title=titulo)
            w.setMinimumHeight(220)
            w.setLabel("bottom", etq_x)
            w.setLabel("left", etq_y)
            w.showGrid(x=True, y=True, alpha=0.3)
            if log_x:
                w.setLogMode(x=True, y=False)
            n = len(self.graficas)
            self.cuadricula.addWidget(w, n // 2, n % 2)
            self.graficas[clave] = w
        return self.graficas[clave]

    def registrar_latencia(self, origen: str, modo: str, sintetico: bool, valor_us: float):
        d = self.latencias.setdefault((origen, modo), {"y": [], "sint": sintetico})
        d["y"].append(valor_us)
        self._pintar_latencia(origen, modo)

    def _pintar_latencia(self, origen, modo):
        d = self.latencias[(origen, modo)]
        w = self._grafica(("lat", origen, modo),
                          f"Latencia por ejecución · {_titulo_origen(origen, d['sint'])} · {modo}",
                          origen, "ejecución", "mediana (µs)")
        w.clear()
        y = np.array(d["y"])
        w.plot(np.arange(len(y)), y, pen=pg.mkPen(COLOR_ORIGEN.get(origen, "#555"), width=2),
               symbol="o", symbolSize=6, symbolBrush=COLOR_ORIGEN.get(origen, "#555"))

    def registrar_enlace(self, filas: list[dict], origen: str):
        # Solo parada y espera: es el modo que usa la transferencia de tensores.
        filas = [f for f in filas if f.get("modo", "parada_y_espera") == "parada_y_espera"]
        d = self.enlaces.setdefault(origen, {"x": [], "y": []})
        d["x"] = [f["bytes_carga"] for f in filas]
        d["y"] = [f["sumidero_bytes_s"] / 1e3 for f in filas]
        w = self._grafica(("enlace", origen),
                          f"Caudal del enlace H→D · {_titulo_origen(origen, origen == 'simulador')}",
                          origen, "bytes de carga (log10)", "kB/s", log_x=True)
        w.clear()
        w.plot(d["x"], d["y"], pen=pg.mkPen(COLOR_ORIGEN.get(origen, "#555"), width=2), symbol="s",
               symbolBrush=COLOR_ORIGEN.get(origen, "#555"))

    def cargar_historial(self):
        """Reconstruye las gráficas de latencia desde el almacén (en orden cronológico)."""
        self.latencias.clear()
        for w in self.graficas.values():
            w.clear()
        for h in reversed(self.almacen.historial()):
            try:
                filas = self.almacen.filas(h["id"])
            except (OSError, KeyError):
                continue
            med = [float(f["tiempo_us_mediana"]) for f in filas if f.get("tiempo_us_mediana")]
            if med:
                self.registrar_latencia(h["origen"], h["modo"], bool(h["sintetico"]), float(np.median(med)))
