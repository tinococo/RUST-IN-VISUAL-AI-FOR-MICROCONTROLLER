"""Pestaña «Evolución de Rust»: cómo ha cambiado el motor Rust optimizado frente a C++, versión a versión.

Solo muestra medidas ya hechas en la placa y guardadas en el repositorio ([`neuroyams_lab.evolucion`]); no usa el
dispositivo. Para medir en vivo con el firmware instalado están las pestañas «Comparación» y «Proceso del modelo».
"""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPalette
from PySide6.QtWidgets import QGroupBox, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget

from .. import evolucion as ev

COLOR_CPP = QColor("#1f77b4")
COLORES_RUST = [QColor("#f5c08a"), QColor("#ef9a4a"), QColor("#e8710a"), QColor("#a94f00")]
COLORES_ETAPA = [QColor("#8c8c8c"), QColor("#4c9a2a"), QColor("#9467bd"), QColor("#e8710a")]
ANCHO_ETIQUETA, ALTO_BARRA, SEP_MODELO = 150, 18, 16


def _num(x: float, d: int = 1) -> str:
    return f"{x:.{d}f}".replace(".", ",")


class GraficoVersiones(QWidget):
    """Por modelo, una barra de C++ y una por versión de Rust, en ms (misma escala para todo el modelo)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.datos: ev.Evolucion | None = None
        self.setMinimumWidth(620)

    def fijar(self, datos: ev.Evolucion):
        self.datos = datos
        n = len(datos.versiones) + 1
        self.setMinimumHeight(len(ev.MODELOS) * (24 + n * ALTO_BARRA + SEP_MODELO))
        self.update()

    def paintEvent(self, _):
        d = self.datos
        if not d:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        f = QFont(self.font())
        largo = max(50.0, self.width() - ANCHO_ETIQUETA - 230)
        y = 0.0
        for modelo in ev.MODELOS:
            filas = []
            if modelo in d.cpp:
                filas.append(("C++ (TFLM + ESP-NN)", d.cpp[modelo], COLOR_CPP))
            for i, v in enumerate(d.versiones):
                m = d.rust.get(modelo, {}).get(v)
                if m:
                    filas.append((f"Rust {v}", m, COLORES_RUST[min(i, len(COLORES_RUST) - 1)]))
            if not filas:
                continue
            f.setBold(True)
            p.setFont(f)
            p.setPen(self.palette().color(QPalette.WindowText))
            veces = d.veces(modelo)
            nota = ""
            if veces:
                nota = (f" — Rust {d.versiones[-1]}: {_num(veces, 2)} veces el tiempo de C++" if veces > 1.02 else
                        f" — Rust {d.versiones[-1]} es {_num(1 / veces, 2)} veces más rápido" if veces < 0.98 else
                        " — prácticamente empatados")
            p.drawText(QRectF(0, y, self.width(), 22), Qt.AlignVCenter, ev.NOMBRE_MODELO[modelo] + nota)
            f.setBold(False)
            p.setFont(f)
            y += 24
            tope = max(m.ms for _, m, _ in filas)
            for texto, m, color in filas:
                p.setPen(self.palette().color(QPalette.WindowText))
                p.drawText(QRectF(8, y, ANCHO_ETIQUETA - 12, ALTO_BARRA), Qt.AlignVCenter, texto)
                b = max(1.0, largo * m.ms / tope)
                p.fillRect(QRectF(ANCHO_ETIQUETA, y + 2, b, ALTO_BARRA - 4), color)
                p.drawText(QRectF(ANCHO_ETIQUETA + b + 6, y, 220, ALTO_BARRA), Qt.AlignVCenter,
                           f"{_num(m.ms)} ms · {_num(m.ciclos / 1e6, 2)} M ciclos")
                y += ALTO_BARRA
            y += SEP_MODELO
        p.end()


class GraficoEtapas(QWidget):
    """Barras apiladas: ciclos por salida de cada etapa de la DEPTHWISE de Rust, por capa."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.datos: ev.Evolucion | None = None
        self.setMinimumWidth(620)

    def fijar(self, datos: ev.Evolucion):
        self.datos = datos
        self.setMinimumHeight(30 + 30 * max(1, len(datos.perfil)))
        self.update()

    def paintEvent(self, _):
        d = self.datos
        if not d or not d.perfil:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        x0, ancho_capa = 8.0, 190.0
        largo = max(50.0, self.width() - ancho_capa - 120)
        tope = max(sum(e.values()) for e in d.perfil.values())
        # leyenda
        x = x0
        for (_, texto), color in zip(ev.ETAPAS, COLORES_ETAPA):
            p.fillRect(QRectF(x, 6, 12, 12), color)
            p.setPen(self.palette().color(QPalette.WindowText))
            w = p.fontMetrics().horizontalAdvance(texto) + 26
            p.drawText(QRectF(x + 16, 0, w, 24), Qt.AlignVCenter, texto)
            x += w
        y = 30.0
        for capa, etapas in d.perfil.items():
            p.setPen(self.palette().color(QPalette.WindowText))
            p.drawText(QRectF(x0, y, ancho_capa - 8, 24), Qt.AlignVCenter, capa.replace("anas-", ""))
            x = x0 + ancho_capa
            for (clave, texto), color in zip(ev.ETAPAS, COLORES_ETAPA):
                b = largo * etapas[clave] / tope
                p.fillRect(QRectF(x, y + 3, b, 18), color)
                if b > 28:
                    p.setPen(QColor("white"))
                    p.drawText(QRectF(x, y, b, 24), Qt.AlignCenter, _num(etapas[clave]))
                x += b
            p.setPen(self.palette().color(QPalette.WindowText))
            p.drawText(QRectF(x + 6, y, 120, 24), Qt.AlignVCenter, f"{_num(d.perfil_total[capa])} ciclos/salida")
            y += 30
        p.end()


class PanelEvolucion(QWidget):
    def __init__(self, cargar=ev.cargar):
        super().__init__()
        self._cargar = cargar
        self.titulo = QLabel()
        self.titulo.setWordWrap(True)
        self.titulo.setTextFormat(Qt.RichText)
        self.versiones = GraficoVersiones()
        self.etapas = GraficoEtapas()
        self.lectura = QLabel()
        self.lectura.setWordWrap(True)
        self.lectura.setTextFormat(Qt.RichText)
        recargar = QPushButton("Volver a leer los resultados")
        recargar.clicked.connect(self.actualizar)

        g1 = QGroupBox("Tiempo de una inferencia en la placa (Invoke, mediana de 500 imágenes de Wake Vision)")
        QVBoxLayout(g1).addWidget(self.versiones)
        g2 = QGroupBox("Dónde gasta el tiempo la DEPTHWISE de Rust (WV-Anas-Benalla, ciclos por salida)")
        QVBoxLayout(g2).addWidget(self.etapas)
        cuerpo = QWidget()
        lay = QVBoxLayout(cuerpo)
        for w in (self.titulo, g1, g2, self.lectura, recargar):
            lay.addWidget(w)
        lay.addStretch(1)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setWidget(cuerpo)
        QVBoxLayout(self).addWidget(sc)
        self.actualizar()

    def actualizar(self):
        d = self._cargar()
        self.datos = d
        self.versiones.fijar(d)
        self.etapas.fijar(d)
        cambios = "".join(f"<li><b>{e}</b>: {t}</li>" for e, _, t in ev.VERSIONES if e in d.versiones)
        self.titulo.setText(
            "<p>Cada versión de los kernels Rust se midió en la ESP32-S3 con el arnés de la Fase III, junto a C++ "
            "(TFLM + ESP-NN). <b>En todas, las salidas de Rust son idénticas bit a bit a las de C++</b>: solo "
            "cambia el tiempo.</p><ul>" + cambios + "</ul>")
        partes = []
        for modelo in ev.MODELOS:
            v = d.veces(modelo)
            if v:
                partes.append(f"{ev.NOMBRE_MODELO[modelo]}: " + (
                    f"Rust tarda {_num(v, 2)} veces lo que C++" if v > 1.02 else
                    f"Rust es {_num(1 / v, 2)} veces más rápido" if v < 0.98 else "empate"))
        texto = "<p><b>Estado actual:</b> " + "; ".join(partes) + ".</p>" if partes else ""
        if d.perfil:
            texto += ("<p>En la DEPTHWISE de Rust, la recuantización sigue siendo la etapa más cara, y en las capas "
                      "con paso 2 lo es también la copia de filas. Son los dos próximos objetivos.</p>")
            if d.perfil_igual is not None:
                texto += ("<p>Antes de medir, la placa comprobó que la salida de cada capa es la de referencia: "
                          + ("<b>sí</b>." if d.perfil_igual else "<b>NO</b>.") + "</p>")
        if d.faltan:
            texto += "<p style='color:#a00'>Faltan resultados: " + ", ".join(d.faltan) + "</p>"
        self.lectura.setText(texto)
