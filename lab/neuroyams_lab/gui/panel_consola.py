"""Consola de registros: logs de la aplicación y consola de texto del dispositivo."""
from __future__ import annotations

from PySide6.QtWidgets import QPlainTextEdit, QTabWidget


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

    def log_app(self, linea: str):
        self.app.appendPlainText(linea)

    def log_dispositivo(self, texto: str):
        c = self.disp.textCursor()
        c.movePosition(c.MoveOperation.End)
        c.insertText(texto)
        self.disp.setTextCursor(c)
        self.disp.ensureCursorVisible()
