"""Punto de entrada de la aplicación de escritorio."""
from __future__ import annotations

import os
import sys


def main(argv: list[str] | None = None) -> int:
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication

    argv = list(sys.argv if argv is None else argv)
    expo = "--expo" in argv
    app = QApplication.instance() or QApplication([a for a in argv if a != "--expo"])
    if expo:
        from .expo import VentanaExpo
        v = VentanaExpo()
    else:
        from .ventana import Ventana
        v = Ventana()
    v.show()
    # Solo para pruebas: cierra sola tras N ms (p. ej. arranque offscreen).
    ms = os.environ.get("NEUROYAMS_LAB_AUTOCIERRE_MS")
    if ms:
        QTimer.singleShot(int(ms), v.close)
    return app.exec()
