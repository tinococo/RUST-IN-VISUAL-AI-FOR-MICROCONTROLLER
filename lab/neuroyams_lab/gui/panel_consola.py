"""Consola de registros: logs de la aplicación y consola de texto del dispositivo."""
from __future__ import annotations

from PySide6.QtWidgets import QAbstractItemView, QPlainTextEdit, QTableWidget, QTableWidgetItem, QTabWidget

from ..registros_ny import LectorNY, RegistroNY

_MAX_FILAS_NY = 5000


class PanelConsola(QTabWidget):
    def __init__(self):
        super().__init__()
        self.app = QPlainTextEdit()
        self.disp = QPlainTextEdit()
        for w, n in ((self.app, "Aplicación"), (self.disp, "Dispositivo")):
            w.setReadOnly(True)
            w.setMaximumBlockCount(5000)
            w.setLineWrapMode(QPlainTextEdit.NoWrap)
            self.addTab(w, n)
        # Registros NY,1 del firmware TFLM, analizados a partir del texto de la consola del dispositivo.
        self.lector_ny = LectorNY()
        self.tabla_ny = QTableWidget(0, 5)
        self.tabla_ny.setHorizontalHeaderLabels(["Línea", "Tipo", "Modelo", "Ciclo", "Campos"])
        self.tabla_ny.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tabla_ny.horizontalHeader().setStretchLastSection(True)
        self.addTab(self.tabla_ny, "Registros NY,1")

    def log_app(self, linea: str):
        self.app.appendPlainText(linea)

    def log_dispositivo(self, texto: str):
        c = self.disp.textCursor()
        c.movePosition(c.MoveOperation.End)
        c.insertText(texto)
        self.disp.setTextCursor(c)
        self.disp.ensureCursorVisible()
        self._alimentar_ny(texto)

    def _alimentar_ny(self, texto: str):
        for r in self.lector_ny.alimentar(texto):
            if isinstance(r, RegistroNY):
                self._añadir_fila_ny(r)

    def _añadir_fila_ny(self, r: RegistroNY):
        resto = {k: v for k, v in r.campos.items() if k not in ("modelo", "ciclo")}
        resumen = ", ".join(f"{k}={v}" for k, v in resto.items())
        if len(resumen) > 160:
            resumen = resumen[:157] + "..."
        if r.anomalias:
            resumen += "  [" + "; ".join(r.anomalias) + "]"
        t = self.tabla_ny
        if t.rowCount() >= _MAX_FILAS_NY:
            t.removeRow(0)
        i = t.rowCount()
        t.insertRow(i)
        for j, v in enumerate((r.linea, r.tipo, r.campos.get("modelo", ""),
                               r.campos.get("ciclo", ""), resumen)):
            t.setItem(i, j, QTableWidgetItem(str(v)))
