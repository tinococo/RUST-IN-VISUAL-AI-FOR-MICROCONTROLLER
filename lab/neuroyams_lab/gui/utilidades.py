"""Utilidades de la interfaz: etiqueta de origen, conversión de imágenes y trabajos en segundo plano."""
from __future__ import annotations

import logging
import traceback

import numpy as np
from PySide6.QtCore import QObject, QRunnable, Qt, QThreadPool, Signal
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import QLabel

log = logging.getLogger("neuroyams.gui")

# Colores fijos por origen (arquitectura §1.1).
ESTILO_ORIGEN = {
    "host": ("#1565c0", "HOST · TFLite"),
    "simulador": ("#ef6c00", "SIMULADO"),
    "esp32s3": ("#2e7d32", "ESP32-S3"),
}
COLOR_ORIGEN = {k: v[0] for k, v in ESTILO_ORIGEN.items()}


class EtiquetaOrigen(QLabel):
    """Etiqueta visible con el origen del resultado: host azul, SIMULADO naranja, ESP32-S3 verde."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.fijar(None)

    def fijar(self, origen: str | None, sintetico: bool = False):
        if origen is None:
            self.setText("sin resultado")
            self.setStyleSheet("background:#9e9e9e;color:white;padding:2px 8px;border-radius:3px;")
            return
        color, texto = ESTILO_ORIGEN.get(origen, ("#616161", origen))
        if sintetico and origen == "simulador":
            texto += " · datos sintéticos"
        self.setText(texto)
        self.setStyleSheet(f"background:{color};color:white;font-weight:bold;"
                           "padding:2px 8px;border-radius:3px;")


def a_qimage(a: np.ndarray) -> QImage:
    """HxW, HxWx1 o HxWx3 uint8 a QImage (copia: no depende del buffer de numpy)."""
    a = np.ascontiguousarray(a)
    if a.ndim == 3 and a.shape[2] == 1:
        a = a[:, :, 0]
    h, w = a.shape[:2]
    if a.ndim == 2:
        img = QImage(a.data, w, h, w, QImage.Format_Grayscale8)
    else:
        img = QImage(a.data, w, h, 3 * w, QImage.Format_RGB888)
    return img.copy()


def pixmap(a: np.ndarray) -> QPixmap:
    return QPixmap.fromImage(a_qimage(a))


def a_uint8(a: np.ndarray) -> np.ndarray:
    """Normaliza min-max a 0..255 (solo para visualizar mapas de características)."""
    f = a.astype(np.float64)
    lo, hi = f.min(), f.max()
    return np.zeros(a.shape, np.uint8) if hi <= lo else ((f - lo) / (hi - lo) * 255).astype(np.uint8)


class _Senales(QObject):
    ok = Signal(object)
    error = Signal(str)


class _Trabajo(QRunnable):
    def __init__(self, fn, args, kwargs, senales):
        super().__init__()
        self.fn, self.args, self.kwargs, self.s = fn, args, kwargs, senales

    def run(self):
        try:
            r = self.fn(*self.args, **self.kwargs)
        except Exception as e:  # noqa: BLE001
            log.error("Fallo en segundo plano: %s\n%s", e, traceback.format_exc())
            self.s.error.emit(f"{type(e).__name__}: {e}")
        else:
            self.s.ok.emit(r)


_vivos: set = set()


def lanzar(fn, al_ok=None, al_error=None, *args, **kwargs):
    """Ejecuta `fn` en el pool de hilos; los callbacks se invocan en el hilo de la interfaz."""
    s = _Senales()                 # se crea en el hilo de la interfaz: los slots se encolan ahí
    _vivos.add(s)

    def fin(*_):
        _vivos.discard(s)
    if al_ok:
        s.ok.connect(al_ok)
    if al_error:
        s.error.connect(al_error)
    s.ok.connect(fin)
    s.error.connect(fin)
    QThreadPool.globalInstance().start(_Trabajo(fn, args, kwargs, s))
    return s


class _EmisorLog(QObject):
    mensaje = Signal(str)


class ManejadorLog(logging.Handler):
    """Reenvía los logs de la aplicación a la consola de la interfaz."""

    def __init__(self):
        super().__init__()
        self.emisor = _EmisorLog()
        self.mensaje = self.emisor.mensaje
        self.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s", "%H:%M:%S"))

    def emit(self, record):
        try:
            self.mensaje.emit(self.format(record))
        except RuntimeError:  # objeto Qt ya destruido al cerrar
            pass
