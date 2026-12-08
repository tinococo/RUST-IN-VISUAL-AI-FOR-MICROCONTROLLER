"""Panel de resultado del dispositivo: clasificación, métricas, tabla por operador y comparación."""
from __future__ import annotations

from PySide6.QtWidgets import (QLabel, QPlainTextEdit, QTableWidget, QTableWidgetItem, QTabWidget,
                               QVBoxLayout, QWidget)

from .. import presentacion as pr
from .vistas import VistaImagen

COLS_CLASE = ["Etiqueta", "Probabilidad", "Origen de la probabilidad", "q"]
COLS_OP = ["Índice", "Operador", "Ciclos", "% de la suma"]


def _tabla(cols):
    t = QTableWidget(0, len(cols))
    t.setHorizontalHeaderLabels(cols)
    t.setEditTriggers(QTableWidget.NoEditTriggers)
    t.horizontalHeader().setStretchLastSection(True)
    return t


class PanelResultado(QWidget):
    def __init__(self):
        super().__init__()
        self.aviso = QLabel("")
        self.aviso.setWordWrap(True)
        self.aviso.setStyleSheet("background:#fff3cd;color:#664d03;padding:3px;")
        self.aviso.hide()
        self.t_clase = _tabla(COLS_CLASE)
        self.t_op = _tabla(COLS_OP)
        self.nota_op = QLabel(pr.NOTA_PERFILADOR)
        self.nota_op.setWordWrap(True)
        self.metricas = QPlainTextEdit()
        self.metricas.setReadOnly(True)
        self.comparacion = QPlainTextEdit()
        self.comparacion.setReadOnly(True)
        self.seg_texto = QPlainTextEdit()
        self.seg_texto.setReadOnly(True)
        self.seg_texto.setMaximumHeight(90)
        self.v_mascara = VistaImagen("Máscara sobre la imagen original (reescalada)", "ajustar")
        w_seg = QWidget()
        lay_seg = QVBoxLayout(w_seg)
        lay_seg.addWidget(self.seg_texto)
        lay_seg.addWidget(self.v_mascara, 1)
        w_op = QWidget()
        lay_op = QVBoxLayout(w_op)
        lay_op.addWidget(self.t_op, 1)
        lay_op.addWidget(self.nota_op)
        self.tabs = QTabWidget()
        self.tabs.addTab(self.t_clase, "Clasificación")
        self.tabs.addTab(w_seg, "Segmentación")
        self.tabs.addTab(self.metricas, "Métricas del dispositivo")
        self.tabs.addTab(w_op, "Por operador")
        self.tabs.addTab(self.comparacion, "Comparación con el host")
        lay = QVBoxLayout(self)
        lay.addWidget(self.aviso)
        lay.addWidget(self.tabs, 1)
        self.limpiar()

    def limpiar(self):
        self.aviso.hide()
        self.t_clase.setRowCount(0)
        self.t_op.setRowCount(0)
        self.seg_texto.setPlainText("Sin segmentación.")
        self.v_mascara.mostrar(None)
        self.metricas.setPlainText("Sin resultado.")
        self.comparacion.setPlainText("Sin resultado.")

    def mostrar_superposicion(self, imagen):
        """Máscara de segmentación sobre la imagen original reescalada (RGB uint8), o None."""
        self.v_mascara.mostrar(imagen, "· máscara en rojo" if imagen is not None else "")

    def mostrar(self, a: dict | None):
        """`a` es el dict de `presentacion.analisis_resultado` (o None)."""
        if a is None:
            self.limpiar()
            return
        if a["aviso_preprocesado"]:
            self.aviso.setText(a["aviso_preprocesado"].capitalize())
            self.aviso.show()
        else:
            self.aviso.hide()
        cl = a["clasificacion"]
        b = a.get("binaria")
        if b:    # tipo binaria_umbral: una sola salida y decisión con umbral
            filas = [(b["etiqueta"], f"{b['probabilidad']:.4f}",
                      f"q/255 sobre el valor crudo; decisión con umbral {b['umbral']}", b["q"])]
        else:
            filas = [(f["etiqueta"], f"{f['probabilidad']:.4f}", f["probabilidad_origen"], f["q"]) for f in cl]
        self.t_clase.setRowCount(len(filas))
        for r, fila in enumerate(filas):
            for c, v in enumerate(fila):
                self.t_clase.setItem(r, c, QTableWidgetItem(str(v)))
        seg = a.get("segmentacion")
        self.seg_texto.setPlainText("\n".join(pr.lineas_segmentacion(seg)))
        if seg is None:
            self.v_mascara.mostrar(None)
        if seg and self.tabs.currentIndex() == 0:
            self.tabs.setCurrentIndex(1)          # pestaña «Segmentación»
        elif (b or cl) and self.tabs.currentIndex() == 1:
            self.tabs.setCurrentIndex(0)
        m = a["metricas_dispositivo"]
        self.metricas.setPlainText("\n".join(pr.lineas_metricas(m)) if m else
                                   "Las métricas del dispositivo no aplican: la ejecución no fue en un dispositivo.")
        ops = a["por_operador"]
        self.t_op.setRowCount(len(ops))
        for r, o in enumerate(ops):
            pct = pr.NO_DISPONIBLE if o["porcentaje"] is None else f"{o['porcentaje']:.1f} %"
            for c, v in enumerate((o["indice"], o["operador"], o["ciclos"], pct)):
                self.t_op.setItem(r, c, QTableWidgetItem(pr.NO_DISPONIBLE if v is None else str(v)))
        self.nota_op.setText(pr.NOTA_PERFILADOR if ops else
                             "Tabla por operador disponible solo en modo «inspeccion» con motor neuronal. "
                             + pr.NOTA_PERFILADOR)
        self.comparacion.setPlainText("\n".join(pr.lineas_comparacion(a["comparacion_host"])))
