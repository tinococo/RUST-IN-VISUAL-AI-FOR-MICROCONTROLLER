"""Pestaña «Proceso del modelo»: imagen original → lo que ve el modelo → tiempo de cada capa → resultado."""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QComboBox, QGroupBox, QHBoxLayout, QLabel, QPushButton, QScrollArea, QSpinBox,
                               QVBoxLayout, QWidget)

from .. import carrera as ca
from .grafico_capas import GraficoCapas
from .panel_carrera import COLOR, estado_dispositivo, poblar_modelos
from .utilidades import lanzar
from .vistas import VistaImagen


class PanelProceso(QWidget):
    ocupado = Signal(bool)
    mensaje = Signal(str, bool)

    def __init__(self, contexto):
        super().__init__()
        self.ctx = contexto
        self.proceso: dict | None = None
        self.c_modelo = QComboBox()
        self.n_cuadro = QSpinBox()
        self.n_cuadro.setRange(0, 1_000_000)
        self.n_cuadro.setToolTip("Solo para video: cuadro que se analiza (0 = el primero).")
        self.b_analizar = QPushButton("Analizar el proceso")
        self.b_analizar.clicked.connect(self.analizar)
        self.aviso = QLabel("")
        self.aviso.setWordWrap(True)
        self.aviso.setStyleSheet("color: #b00020;")
        intro = QLabel("El modelo recibe la imagen, la reduce a lo que puede ver, la procesa paso a paso (capa por "
                       "capa) y da un resultado. Aquí se ve cada etapa y cuánto tarda cada paso en C++ y en Rust "
                       "(modo inspección de la placa).")
        intro.setWordWrap(True)

        self.v_orig = VistaImagen("1. Imagen original", "ajustar")
        self.v_modelo = VistaImagen("2. Lo que ve el modelo (ampliada, sin suavizado)", "ampliada")
        self.res = {m: QLabel("—") for m in ca.MOTORES}
        self.res_igual = QLabel("")
        g4 = QGroupBox("4. Resultado final")
        l4 = QVBoxLayout(g4)
        for m in ca.MOTORES:
            self.res[m].setStyleSheet(f"font-size: 16pt; font-weight: bold; color: {COLOR[m]};")
            self.res[m].setWordWrap(True)
            t = QLabel(ca.NOMBRE[m])
            t.setStyleSheet(f"color: {COLOR[m]};")
            l4.addWidget(t)
            l4.addWidget(self.res[m])
        l4.addWidget(self.res_igual)
        l4.addStretch(1)

        self.grafico = GraficoCapas()
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setWidget(self.grafico)
        self.resumen_capas = QLabel("")
        self.resumen_capas.setWordWrap(True)
        g3 = QGroupBox("3. Tiempo de cada capa (ms en placa = ciclos / MHz)")
        l3 = QVBoxLayout(g3)
        l3.addWidget(sc, 1)
        l3.addWidget(self.resumen_capas)

        barra = QHBoxLayout()
        for etiqueta, w in (("Modelo", self.c_modelo), ("Cuadro", self.n_cuadro)):
            barra.addWidget(QLabel(etiqueta))
            barra.addWidget(w)
        barra.addWidget(self.b_analizar)
        barra.addStretch(1)
        fila = QHBoxLayout()
        fila.addWidget(self.v_orig, 1)
        fila.addWidget(QLabel("→"))
        fila.addWidget(self.v_modelo, 1)
        fila.addWidget(QLabel("→"))
        fila.addWidget(g3, 3)
        fila.addWidget(QLabel("→"))
        fila.addWidget(g4, 1)
        lay = QVBoxLayout(self)
        lay.addWidget(intro)
        lay.addLayout(barra)
        lay.addWidget(self.aviso)
        lay.addLayout(fila, 1)
        self.actualizar_dispositivo()

    def actualizar_dispositivo(self):
        ctx = self.ctx()
        cl = ctx.get("cliente")
        poblar_modelos(self.c_modelo, ctx["registro"], cl.identidad if cl else None)
        self.aviso.setText(estado_dispositivo(ctx, self.c_modelo))

    def contrato(self):
        i = self.c_modelo.currentData()
        return next((c for c in self.ctx()["registro"] if c.id == i), None)

    def analizar(self):
        ctx = self.ctx()
        self.actualizar_dispositivo()
        if not ctx.get("libre", True):
            self.mensaje.emit("Hay otra tarea en curso", True)
            return
        if self.aviso.text():
            self.mensaje.emit(self.aviso.text(), True)
            return
        fuente, muestra = ctx.get("fuente"), ctx.get("muestra")
        if fuente is None or muestra is None:
            self.mensaje.emit("Abra primero una imagen, un video o la webcam", True)
            return
        contrato, cuadro = self.contrato(), self.n_cuadro.value()
        try:
            car = ca.Carrera(ctx["cliente"], contrato, ctx.get("supuesto", False))
            car.verificar()
        except ValueError as e:
            self.mensaje.emit(str(e), True)
            return

        def tarea():
            tipo = getattr(fuente, "tipo", None)
            m = fuente.leer(cuadro) if tipo == "video" else (fuente.leer(None) if tipo == "webcam" else muestra)
            if m.imagen is None:
                raise ValueError("La fuente es un tensor sin imagen: no hay nada que mostrar del proceso")
            return m.imagen, ca.inspeccionar(car, m.imagen)

        self.b_analizar.setEnabled(False)
        self.ocupado.emit(True)

        def listo(r):
            self.b_analizar.setEnabled(True)
            self.ocupado.emit(False)
            self.mostrar(*r)

        def fallo(msg):
            self.b_analizar.setEnabled(True)
            self.ocupado.emit(False)
            self.aviso.setText(msg)
            self.mensaje.emit(f"No se pudo analizar el proceso: {msg}", True)
        lanzar(tarea, listo, fallo)

    def mostrar(self, imagen, p: dict):
        """Pinta las cuatro etapas con el resultado de `carrera.inspeccionar`."""
        self.proceso = p
        self.aviso.setText("")
        self.v_orig.mostrar(imagen)
        e = p["entrada_modelo"]
        self.v_modelo.mostrar(e, f"· entrada del modelo {e.shape[1]}×{e.shape[0]}")
        self.grafico.fijar(p["filas"])
        for m in ca.MOTORES:
            self.res[m].setText(ca.texto_resultado(p["resumen"][m]))
        self.res_igual.setText("Las dos salidas son idénticas" if p["identicas"] else "Las salidas son DISTINTAS")
        sint = "SIMULADO: valores sintéticos, no son mediciones. " if p["sintetico"] else ""
        suma = {m: sum(f["ms"] for f in p["filas"][m] if f["ms"] is not None) for m in ca.MOTORES}
        iv = p["invoke_ms"]
        fmt = lambda v: "no disponible" if v is None else f"{v:.3f} ms"  # noqa: E731
        nota = "" if p["alineadas"] else (" Los pasos de los dos motores no coinciden (p. ej. Rust fusiona "
                                          "operadores): cada columna muestra los pasos de su motor.")
        self.resumen_capas.setText(
            f"{sint}Suma de los pasos: C++ {fmt(suma[ca.MOTOR_CPP])} · Rust {fmt(suma[ca.MOTOR_RUST])}. "
            f"Invoke() en modo inspección: C++ {fmt(iv[ca.MOTOR_CPP])} · Rust {fmt(iv[ca.MOTOR_RUST])}. "
            "El perfilador por paso añade coste: estos tiempos no son comparables con los de la pestaña de carrera."
            + nota)
