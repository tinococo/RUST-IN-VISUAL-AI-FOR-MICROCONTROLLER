"""Historial de ejecuciones guardadas: apertura y exportación."""
from __future__ import annotations

import json
import logging

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices
from PySide6.QtWidgets import (QFileDialog, QHBoxLayout, QPlainTextEdit, QPushButton, QSplitter,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from .utilidades import COLOR_ORIGEN, ESTILO_ORIGEN

log = logging.getLogger("neuroyams.historial")
COLS = ["Fecha", "Origen", "Modo", "Modelo", "Motor", "Filas", "Sintético", "ID"]


class PanelHistorial(QWidget):
    def __init__(self, almacen):
        super().__init__()
        self.almacen = almacen
        self.registros: list[dict] = []
        self.tabla = QTableWidget(0, len(COLS))
        self.tabla.setHorizontalHeaderLabels(COLS)
        self.tabla.setSelectionBehavior(QTableWidget.SelectRows)
        self.tabla.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tabla.horizontalHeader().setStretchLastSection(True)
        self.tabla.itemSelectionChanged.connect(self._ver)
        self.detalle = QPlainTextEdit()
        self.detalle.setReadOnly(True)
        b_act = QPushButton("Actualizar")
        b_act.clicked.connect(self.actualizar)
        b_ab = QPushButton("Abrir carpeta")
        b_ab.clicked.connect(self.abrir)
        b_ex = QPushButton("Exportar…")
        b_ex.clicked.connect(self.exportar)
        fila = QHBoxLayout()
        for b in (b_act, b_ab, b_ex):
            fila.addWidget(b)
        fila.addStretch(1)
        sp = QSplitter(Qt.Vertical)
        sp.addWidget(self.tabla)
        sp.addWidget(self.detalle)
        lay = QVBoxLayout(self)
        lay.addLayout(fila)
        lay.addWidget(sp, 1)
        self.actualizar()

    def actualizar(self):
        self.registros = self.almacen.historial()
        self.tabla.setRowCount(len(self.registros))
        for r, h in enumerate(self.registros):
            vals = [h["fecha"], ESTILO_ORIGEN.get(h["origen"], ("", h["origen"]))[1], h["modo"],
                    h["modelo"] or "—", h["motor"] or "—", h["n_filas"],
                    "sí" if h["sintetico"] else "no", h["id"]]
            for c, v in enumerate(vals):
                it = QTableWidgetItem(str(v))
                if c == 1:
                    it.setBackground(QColor(COLOR_ORIGEN.get(h["origen"], "#616161")))
                    it.setForeground(QColor("white"))
                self.tabla.setItem(r, c, it)

    def _actual(self):
        f = self.tabla.currentRow()
        return self.registros[f] if 0 <= f < len(self.registros) else None

    def _ver(self):
        h = self._actual()
        if h:
            self.detalle.setPlainText(json.dumps(h["manifiesto"], indent=2, ensure_ascii=False))

    def abrir(self):
        h = self._actual()
        if h:
            QDesktopServices.openUrl(QUrl.fromLocalFile(h["ruta"]))

    def exportar(self):
        h = self._actual()
        if not h:
            return
        d = QFileDialog.getExistingDirectory(self, "Carpeta de destino de la exportación")
        if d:
            try:
                dest = self.almacen.exportar(h["id"], d)
                log.info("Ejecución %s exportada a %s", h["id"], dest)
            except OSError as e:
                log.error("No se pudo exportar: %s", e)
