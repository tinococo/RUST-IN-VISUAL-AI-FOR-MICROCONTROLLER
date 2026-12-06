"""Punto de entrada de la aplicación de escritorio."""
from __future__ import annotations

import os
import sys


def main(argv: list[str] | None = None) -> int:
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication

    from .ventana import Ventana

    app = QApplication.instance() or QApplication(argv if argv is not None else sys.argv)
    v = Ventana()
    v.show()
    # Solo para pruebas: cierra sola tras N ms (p. ej. arranque offscreen).
    ms = os.environ.get("NEUROYAMS_LAB_AUTOCIERRE_MS")
    if ms:
        QTimer.singleShot(int(ms), v.close)
    return app.exec()
