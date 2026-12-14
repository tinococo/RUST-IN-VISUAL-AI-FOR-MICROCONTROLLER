"""Barras con el tiempo de cada capa (paso del modelo) de C++ y de Rust, lado a lado."""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPalette
from PySide6.QtWidgets import QWidget

from .. import carrera as ca

COLORES = {ca.MOTOR_CPP: QColor("#1f77b4"), ca.MOTOR_RUST: QColor("#e8710a")}
ALTO_FILA, ALTO_TITULO, ANCHO_ETIQUETA, ANCHO_VALOR = 22, 30, 170, 80


class GraficoCapas(QWidget):
    """Dos columnas (C++ a la izquierda, Rust a la derecha) con la misma escala de ms.

    Los pasos de los dos motores pueden no coincidir (Rust puede fusionar operadores): cada
    columna dibuja los pasos que informó su motor, sin emparejarlos a la fuerza.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.filas: dict[str, list[dict]] = {m: [] for m in ca.MOTORES}
        self.max_ms = 0.0
        self.setMinimumWidth(560)
        self.setMinimumHeight(ALTO_TITULO + ALTO_FILA)

    def fijar(self, filas: dict[str, list[dict]] | None):
        self.filas = {m: list((filas or {}).get(m) or []) for m in ca.MOTORES}
        vals = [f["ms"] for fs in self.filas.values() for f in fs if f.get("ms") is not None]
        self.max_ms = max(vals) if vals else 0.0
        n = max([len(f) for f in self.filas.values()] + [1])
        self.setMinimumHeight(ALTO_TITULO + ALTO_FILA * n + 6)
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        ancho_col = (self.width() - 30) / 2
        fuente = QFont(self.font())
        for k, m in enumerate(ca.MOTORES):
            x0 = 10 + k * (ancho_col + 10)
            fuente.setBold(True)
            p.setFont(fuente)
            p.setPen(COLORES[m])
            p.drawText(QRectF(x0, 0, ancho_col, ALTO_TITULO), Qt.AlignVCenter | Qt.AlignLeft,
                       f"{ca.NOMBRE[m]} · {len(self.filas[m])} pasos")
            fuente.setBold(False)
            p.setFont(fuente)
            largo = max(10.0, ancho_col - ANCHO_ETIQUETA - ANCHO_VALOR)
            if not self.filas[m]:
                p.setPen(self.palette().color(QPalette.PlaceholderText))
                p.drawText(QRectF(x0, ALTO_TITULO, ancho_col, ALTO_FILA), Qt.AlignVCenter,
                           "sin datos por capa (el motor no los informó)")
            for i, f in enumerate(self.filas[m]):
                y = ALTO_TITULO + i * ALTO_FILA
                p.setPen(self.palette().color(QPalette.WindowText))
                etiqueta = p.fontMetrics().elidedText(f"{f['indice']}. {f['operador']}", Qt.ElideRight,
                                                      ANCHO_ETIQUETA - 6)
                p.drawText(QRectF(x0, y, ANCHO_ETIQUETA - 6, ALTO_FILA), Qt.AlignVCenter, etiqueta)
                ms = f.get("ms")
                if ms is None or self.max_ms <= 0:
                    p.setPen(self.palette().color(QPalette.PlaceholderText))
                    p.drawText(QRectF(x0 + ANCHO_ETIQUETA, y, largo, ALTO_FILA), Qt.AlignVCenter, "no disponible")
                    continue
                b = max(1.0, largo * ms / self.max_ms)
                p.fillRect(QRectF(x0 + ANCHO_ETIQUETA, y + 3, b, ALTO_FILA - 6), COLORES[m])
                p.setPen(self.palette().color(QPalette.WindowText))
                p.drawText(QRectF(x0 + ANCHO_ETIQUETA + b + 4, y, ANCHO_VALOR, ALTO_FILA), Qt.AlignVCenter,
                           f"{ms:.3f} ms")
        p.end()
