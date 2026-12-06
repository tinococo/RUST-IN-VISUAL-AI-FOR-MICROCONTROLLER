"""Panel de inspección: capas, mapas de características, histograma y diferencia entre motores."""
from __future__ import annotations

import math

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QListWidget, QPlainTextEdit, QPushButton,
                               QScrollArea, QSpinBox, QSplitter, QVBoxLayout, QWidget)

from ..inspeccion import NO_DISPONIBLE, comparar_motores, inspeccionar
from .utilidades import EtiquetaOrigen, a_uint8, pixmap


def mosaico(a: np.ndarray, max_canales: int = 64, lado: int = 56) -> np.ndarray | None:
    """Rejilla de mapas por canal (cada uno normalizado min-max). None si no hay ejes espaciales."""
    if a.ndim != 4:
        return None
    m = a[0]
    h, w, c = m.shape
    c = min(c, max_canales)
    k = max(1, lado // max(h, w))
    cols = math.ceil(math.sqrt(c))
    filas = math.ceil(c / cols)
    th, tw = h * k, w * k
    lienzo = np.full((filas * (th + 2), cols * (tw + 2)), 40, np.uint8)
    for i in range(c):
        t = a_uint8(m[:, :, i])
        t = np.kron(t, np.ones((k, k), np.uint8))
        r, q = divmod(i, cols)
        lienzo[r * (th + 2) + 1:r * (th + 2) + 1 + th, q * (tw + 2) + 1:q * (tw + 2) + 1 + tw] = t
    return lienzo


class PanelInspeccion(QWidget):
    def __init__(self):
        super().__init__()
        self.grafo = self.res = self.contrato = self.capas = self.referencia = None
        self.etiqueta_origen = EtiquetaOrigen()
        self.aviso = QLabel("Ejecute en modo «inspeccion» para ver las capas.")
        self.aviso.setWordWrap(True)
        self.lista = QListWidget()
        self.lista.currentRowChanged.connect(self._capa)
        self.info = QPlainTextEdit()
        self.info.setReadOnly(True)
        self.info.setMaximumHeight(210)
        self.hist = pg.PlotWidget(title="Histograma de la salida de la capa")
        self.hist.setMaximumHeight(170)
        self.mapa = QLabel()
        self.mapa.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        sc = QScrollArea()
        sc.setWidget(self.mapa)
        sc.setWidgetResizable(False)
        self.canales = QSpinBox()
        self.canales.setRange(1, 512)
        self.canales.setValue(64)
        self.canales.valueChanged.connect(lambda _: self._capa(self.lista.currentRow()))
        self.b_ref = QPushButton("Fijar resultado actual como referencia A")
        self.b_ref.clicked.connect(self._fijar_ref)
        self.diff = QPlainTextEdit()
        self.diff.setReadOnly(True)
        self.diff.setMaximumHeight(110)
        self.diff.setPlainText("Diferencia entre motores: fije una referencia A y ejecute otro motor.")

        der = QWidget()
        d = QVBoxLayout(der)
        d.addWidget(self.info)
        d.addWidget(self.hist)
        h = QHBoxLayout()
        h.addWidget(QLabel("Mapas de características · canales a mostrar"))
        h.addWidget(self.canales)
        h.addStretch(1)
        d.addLayout(h)
        d.addWidget(sc, 1)
        d.addWidget(self.b_ref)
        d.addWidget(self.diff)
        izq = QWidget()
        i = QVBoxLayout(izq)
        i.addWidget(QLabel("Capas (operadores)"))
        i.addWidget(self.lista, 1)
        sp = QSplitter()
        sp.addWidget(izq)
        sp.addWidget(der)
        sp.setStretchFactor(1, 3)
        lay = QVBoxLayout(self)
        top = QHBoxLayout()
        top.addWidget(self.etiqueta_origen)
        top.addWidget(self.aviso, 1)
        lay.addLayout(top)
        lay.addWidget(sp, 1)

    def mostrar(self, grafo, res, contrato):
        """`grafo` y `res` del motor; se llama tras cada ejecución."""
        self.grafo, self.res, self.contrato = grafo, res, contrato
        self.etiqueta_origen.fijar(res.origen if res else None, res.sintetico if res else False)
        self.lista.clear()
        self.capas = inspeccionar(grafo, res.activaciones, contrato) if grafo and res else []
        if not grafo or not grafo.get("operadores"):
            self.aviso.setText(f"Capas: {NO_DISPONIBLE} (el motor no expone el grafo).")
        elif not res.activaciones:
            self.aviso.setText(f"Activaciones: {NO_DISPONIBLE} (use el modo inspección con TFLite host).")
        else:
            self.aviso.setText(f"{len(self.capas)} capas con activaciones de {res.origen}.")
        for c in self.capas:
            f = c.salidas[0]
            self.lista.addItem(f"{c.indice:02d}  {c.tipo}  →  {f['dtype']}{f['forma']}")
        if self.capas:
            self.lista.setCurrentRow(0)
        else:
            self.info.setPlainText(f"Capas y activaciones: {NO_DISPONIBLE}.")
            self.hist.clear()
            self.mapa.clear()
        self._comparar()

    def _capa(self, k: int):
        if k < 0 or not self.capas:
            return
        c = self.capas[k]
        L = [f"Operador {c.indice}: {c.tipo}"]
        if c.opciones:
            L.append("opciones: " + ", ".join(f"{a}={b}" for a, b in c.opciones.items()))
        for rol, ts in (("entrada", c.entradas), ("salida", c.salidas)):
            for t in ts:
                q = (f"escala={t['escalas'][0]:.6g}, zp={t['puntos_cero'][0] if t['puntos_cero'] else '—'}"
                     if len(t["escalas"]) == 1 else
                     (f"por canal (eje {t['dim_cuantizada']}): {len(t['escalas'])} escalas, "
                      f"rango [{min(t['escalas']):.4g}, {max(t['escalas']):.4g}]" if t["escalas"]
                      else "sin cuantización"))
                L.append(f"  {rol} t{t['indice']} {t['dtype']}{t['forma']}  {q}")
        if c.saturacion:
            s = c.saturacion
            L.append(f"valores en los extremos: qmin={s['qmin']}: {s['frac_qmin']*100:.2f} %"
                     f"{' (= 0 real, zp=qmin)' if s.get('cero_real_en_qmin') else ''}, "
                     f"qmax={s['qmax']}: {s['frac_qmax']*100:.2f} %"
                     f"{' (= 0 real, zp=qmax)' if s.get('cero_real_en_qmax') else ''}")
            L.append(f"saturación (cota superior, sin el extremo que es 0 real): "
                     f"{s['frac_saturada']*100:.2f} %")
        else:
            L.append(f"saturación: {c.motivo or NO_DISPONIBLE}")
        if c.estadisticas_canal:
            e = c.estadisticas_canal
            L.append(f"canales: {e['n_canales']} · media global {np.mean(e['media']):.3f} · "
                     f"mín {min(e['min']):.0f} · máx {max(e['max']):.0f}")
        if c.recuantizacion:
            L.append(f"recuantización: máx {c.recuantizacion['max']:.4g} ({c.recuantizacion['max_lsb']:.2f} LSB)")
        rf = c.campo_receptivo
        if rf:
            L.append(f"campo receptivo acumulado: {rf['tam'][0]:g}×{rf['tam'][1]:g} px, salto {rf['salto'][0]}×{rf['salto'][1]}")
        else:
            L.append(f"campo receptivo: no disponible ({c.motivo_campo_receptivo})")
        self.info.setPlainText("\n".join(L))
        self.hist.clear()
        self.mapa.clear()
        if c.histograma:
            cu, b = np.array(c.histograma["cuentas"]), np.array(c.histograma["bordes"])
            self.hist.addItem(pg.BarGraphItem(x=(b[:-1] + b[1:]) / 2, height=cu, width=(b[1] - b[0]) * 0.9,
                                              brush="#455a64"))
        else:
            self.hist.addItem(pg.TextItem(NO_DISPONIBLE))
        if self.res and self.res.activaciones:
            a = self.res.activaciones.get(self.grafo["operadores"][k]["salidas"][0])
            mo = mosaico(a, self.canales.value()) if a is not None else None
            if mo is not None:
                pm = pixmap(mo)
                self.mapa.setPixmap(pm)
                self.mapa.resize(pm.size())
            elif a is not None:
                self.mapa.setText(f"Tensor sin ejes espaciales {list(a.shape)}:\n"
                                  + np.array2string(a.ravel()[:32], threshold=40))
                self.mapa.adjustSize()
        else:
            self.mapa.setText(NO_DISPONIBLE)
            self.mapa.adjustSize()

    def _fijar_ref(self):
        self.referencia = self.res
        self.diff.setPlainText("Referencia A fijada. Ejecute con otro motor (o modo) para ver la diferencia.")

    def _comparar(self):
        if self.referencia is None or self.res is None or self.referencia is self.res:
            return
        c = comparar_motores(self.referencia, self.res, self.contrato)
        L = [f"A: {c['origen_a']}{' (sintético)' if c['sintetico_a'] else ''}   B: {c['origen_b']}"
             f"{' (sintético)' if c['sintetico_b'] else ''}"]
        s = c["salida"]
        L.append("salida: " + (f"máx |Δ| = {s['max_abs']} pasos de cuantización, "
                               f"{s['n_discrepancias']}/{s['n_elementos']} discrepancias"
                               if s["comparable"] else s["motivo"]))
        if c["activaciones"] is None:
            L.append(f"activaciones: {c['motivo_activaciones']}")
        else:
            peor = [(i, d) for i, d in c["activaciones"].items() if d["comparable"] and d["n_discrepancias"]]
            L.append(f"activaciones comparadas: {len(c['activaciones'])}; con discrepancias: {len(peor)}")
            for i, d in sorted(peor, key=lambda x: -x[1]["max_abs"])[:5]:
                L.append(f"  tensor {i}: máx |Δ| = {d['max_abs']}, {d['n_discrepancias']}/{d['n_elementos']}")
        self.diff.setPlainText("\n".join(L))
