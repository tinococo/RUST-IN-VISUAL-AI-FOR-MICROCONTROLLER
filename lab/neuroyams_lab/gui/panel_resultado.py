"""Panel de resultado del dispositivo: clasificación, métricas, tabla por operador y comparación."""
from __future__ import annotations

from PySide6.QtWidgets import (QLabel, QPlainTextEdit, QTableWidget, QTableWidgetItem, QTabWidget,
                               QVBoxLayout, QWidget)

from .. import presentacion as pr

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
        w_op = QWidget()
        lay_op = QVBoxLayout(w_op)
        lay_op.addWidget(self.t_op, 1)
        lay_op.addWidget(self.nota_op)
        self.tabs = QTabWidget()
        self.tabs.addTab(self.t_clase, "Clasificación")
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
        self.metricas.setPlainText("Sin resultado.")
        self.comparacion.setPlainText("Sin resultado.")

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
        self.t_clase.setRowCount(len(cl))
        for r, f in enumerate(cl):
            for c, v in enumerate((f["etiqueta"], f"{f['probabilidad']:.4f}", f["probabilidad_origen"],
                                   f["q"])):
                self.t_clase.setItem(r, c, QTableWidgetItem(str(v)))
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
