"""Pestaña «Comparación C++ vs Rust»: dos paneles con el mismo video, cada uno al ritmo medido por la placa.

Primero se mide (cada fotograma se envía a los dos motores, uno tras otro, y se compara byte a
byte); después se reproduce la carrera: el panel de cada motor avanza de fotograma al ritmo
que midió la placa para ese motor (ciclos del `Invoke()` / MHz). El USB no cuenta para el
ritmo: su tiempo se muestra aparte.
"""
from __future__ import annotations

import threading
import time
from types import SimpleNamespace

import cv2
from PySide6.QtCore import QTimer, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (QCheckBox, QComboBox, QGridLayout, QGroupBox, QHBoxLayout, QLabel, QProgressBar,
                               QPushButton, QSpinBox, QVBoxLayout, QWidget)

from .. import carrera as ca
from .. import continuo
from .vistas import VistaImagen

COLOR = {ca.MOTOR_CPP: "#1f77b4", ca.MOTOR_RUST: "#e8710a"}
LADO_MINIATURA = 320
# (texto, factor de velocidad); None = automática (la reproducción dura unos 10 s como máximo)
VELOCIDADES = [("Automática (≈10 s si la carrera es más corta)", None), ("Tiempo real de la placa (×1)", 1.0),
               ("Cámara lenta ×0,1", 0.1), ("Cámara lenta ×0,01", 0.01)]
OBJETIVO_AUTO_S = 10.0


def poblar_modelos(combo: QComboBox, registro, identidad: dict | None):
    """Rellena `combo` con los contratos que el dispositivo tiene con los dos motores."""
    actual = combo.currentData()
    combo.blockSignals(True)
    combo.clear()
    for c in ca.contratos_de_carrera(registro, identidad):
        combo.addItem(c.nombre, c.id)
    i = combo.findData(actual)
    combo.setCurrentIndex(max(i, 0))
    combo.blockSignals(False)


def estado_dispositivo(ctx: dict, combo: QComboBox) -> str:
    """Frase para el usuario sobre lo que falta para la carrera (vacía si todo está listo)."""
    cl = ctx.get("cliente")
    if cl is None or cl.identidad is None:
        return "Conecte la placa en la pestaña «Monitor USB» para comparar C++ y Rust."
    if combo.count() == 0:
        motivos = {ca.aviso_motores(cl.identidad, c) for c in ctx["registro"]}
        motivos.discard(None)
        return ("El dispositivo no ofrece los dos motores (tflm-esp-nn y rust-optimizado) para ningún modelo. "
                + (next(iter(sorted(motivos))) if motivos else ""))
    return ""


def miniatura(imagen):
    h, w = imagen.shape[:2]
    k = LADO_MINIATURA / max(h, w)
    if k >= 1:
        return imagen
    return cv2.resize(imagen, (max(1, round(w * k)), max(1, round(h * k))), interpolation=cv2.INTER_AREA)


class _Pista(QGroupBox):
    """Un motor: tiempo y FPS grandes, el fotograma con el resultado y una línea de estado."""

    def __init__(self, motor: str):
        super().__init__(ca.NOMBRE[motor])
        self.motor = motor
        self.setStyleSheet(f"QGroupBox {{ font-weight: bold; color: {COLOR[motor]}; }}")
        self.tiempo = QLabel("— ms")
        f = QFont()
        f.setPointSize(30)
        f.setBold(True)
        self.tiempo.setFont(f)
        self.tiempo.setStyleSheet(f"color: {COLOR[motor]};")
        self.fps = QLabel("— FPS")
        g = QFont()
        g.setPointSize(16)
        self.fps.setFont(g)
        self.detalle = QLabel("")
        self.vista = VistaImagen("", "ajustar")
        self.estado = QLabel("")
        self.estado.setWordWrap(True)
        lay = QVBoxLayout(self)
        fila = QHBoxLayout()
        fila.addWidget(self.tiempo)
        fila.addWidget(self.fps)
        fila.addStretch(1)
        lay.addLayout(fila)
        lay.addWidget(self.detalle)
        lay.addWidget(self.vista, 1)
        lay.addWidget(self.estado)

    def fijar(self, ms, fps, detalle: str):
        self.tiempo.setText("no disponible" if ms is None else f"{ms:.3f} ms".replace(".", ","))
        self.fps.setText("— FPS" if not fps else f"{fps:.1f} FPS".replace(".", ","))
        self.detalle.setText(detalle)


class PanelCarrera(QWidget):
    ocupado = Signal(bool)
    mensaje = Signal(str, bool)
    _cuadro = Signal(object, object)       # (CuadroCarrera, miniatura) desde el hilo de medición
    _fin = Signal(object, object)          # (cuadros, error o None)

    def __init__(self, contexto):
        super().__init__()
        self.ctx = contexto             # callable -> dict (cliente, fuente, supuesto, almacen_raiz, registro, libre)
        self._hilo: threading.Thread | None = None
        self._parar = threading.Event()
        self._carrera = None
        self.cuadros: list = []
        self.minis: list = []
        self.resumen: dict | None = None
        self.ruta_guardado = None
        self._finales: dict = {}
        self._mostrado = {m: -1 for m in ca.MOTORES}
        self._t0 = 0.0
        self._factor = 1.0
        self._llegada: dict = {}
        self._primero: dict = {}
        self.timer = QTimer(self)
        self.timer.setInterval(33)
        self.timer.timeout.connect(self._tic)
        self._cuadro.connect(self._cuadro_medido)
        self._fin.connect(self._fin_medicion)

        self.c_modelo = QComboBox()
        self.n_cuadros = QSpinBox()
        self.n_cuadros.setRange(1, 5000)
        self.n_cuadros.setValue(ca.MAX_CUADROS_DEFECTO)
        self.n_cuadros.setToolTip("Video o webcam: cuadros que se miden como máximo. Imagen: veces que se repite.")
        self.n_cada = QSpinBox()
        self.n_cada.setRange(1, 1000)
        self.n_cada.setToolTip("En un video, usa 1 de cada N cuadros.")
        self.c_vel = QComboBox()
        for t, f in VELOCIDADES:
            self.c_vel.addItem(t, f)
        self.chk_guardar = QCheckBox("Guardar la carrera (CSV por cuadro)")
        self.chk_guardar.setChecked(True)
        self.b_iniciar = QPushButton("Iniciar carrera")
        self.b_iniciar.clicked.connect(self.iniciar)
        self.b_parar = QPushButton("Detener")
        self.b_parar.setEnabled(False)
        self.b_parar.clicked.connect(self.detener)
        self.b_repetir = QPushButton("Repetir reproducción")
        self.b_repetir.setEnabled(False)
        self.b_repetir.clicked.connect(self.reproducir)
        self.fuente_info = QLabel("")
        self.aviso = QLabel("")
        self.aviso.setWordWrap(True)
        self.aviso.setStyleSheet("color: #b00020;")
        self.progreso = QProgressBar()
        self.progreso.setTextVisible(True)
        self.progreso.hide()

        barra = QHBoxLayout()
        for etiqueta, w in (("Modelo", self.c_modelo), ("Cuadros", self.n_cuadros), ("1 de cada", self.n_cada),
                            ("Velocidad", self.c_vel)):
            barra.addWidget(QLabel(etiqueta))
            barra.addWidget(w)
        barra.addStretch(1)
        barra2 = QHBoxLayout()
        for w in (self.chk_guardar, self.b_iniciar, self.b_parar, self.b_repetir):
            barra2.addWidget(w)
        barra2.addStretch(1)

        self.pistas = {m: _Pista(m) for m in ca.MOTORES}
        pistas = QHBoxLayout()
        for m in ca.MOTORES:
            pistas.addWidget(self.pistas[m], 1)
        self.razon = QLabel("")
        f = QFont()
        f.setPointSize(18)
        f.setBold(True)
        self.razon.setFont(f)
        self.identicas = QLabel("")
        self.identicas.setFont(f)
        self.usb = QLabel("")
        self.usb.setWordWrap(True)
        self.nota = QLabel(ca.NOTA_RITMO + " La placa ejecuta un motor a la vez: cada cuadro se mide primero "
                           "con uno y después con el otro (el orden se alterna), con el mismo tensor de entrada.")
        self.nota.setWordWrap(True)
        self.nota.setStyleSheet("color: #444;")
        res = QGridLayout()
        res.addWidget(self.razon, 0, 0)
        res.addWidget(self.identicas, 0, 1)
        lay = QVBoxLayout(self)
        lay.addWidget(self.fuente_info)
        lay.addLayout(barra)
        lay.addLayout(barra2)
        lay.addWidget(self.aviso)
        lay.addWidget(self.progreso)
        lay.addLayout(pistas, 1)
        lay.addLayout(res)
        lay.addWidget(self.usb)
        lay.addWidget(self.nota)
        self.actualizar_dispositivo()
        self.fijar_fuente(None)

    # ---------------------------------------------------------------- estado
    def actualizar_dispositivo(self):
        ctx = self.ctx()
        cl = ctx.get("cliente")
        poblar_modelos(self.c_modelo, ctx["registro"], cl.identidad if cl else None)
        self.aviso.setText(estado_dispositivo(ctx, self.c_modelo))

    def fijar_fuente(self, fuente):
        self.fuente_info.setText(
            "Fuente: " + (getattr(fuente, "descripcion", None) or
                          "ninguna. Abra una imagen, un video o la webcam en «Fuente y ejecución» (panel de la izquierda)."))

    def contrato(self):
        i = self.c_modelo.currentData()
        return next((c for c in self.ctx()["registro"] if c.id == i), None)

    # ---------------------------------------------------------------- medición
    def iniciar(self):
        ctx = self.ctx()
        self.actualizar_dispositivo()
        if self._hilo is not None and self._hilo.is_alive():
            return
        if not ctx.get("libre", True):
            self.mensaje.emit("Hay otra tarea en curso", True)
            return
        if self.aviso.text():
            self.mensaje.emit(self.aviso.text(), True)
            return
        fuente, contrato = ctx.get("fuente"), self.contrato()
        if fuente is None or getattr(fuente, "tipo", None) in (None, "tensor", "ov2640"):
            self.mensaje.emit("Abra primero una imagen, un video o la webcam (la carrera necesita imágenes)", True)
            return
        self.timer.stop()
        try:
            self._carrera = car = ca.Carrera(ctx["cliente"], contrato, ctx.get("supuesto", False))
            car.verificar()
        except ValueError as e:
            self.mensaje.emit(str(e), True)
            return
        self.cuadros, self.minis, self.resumen, self.ruta_guardado = [], [], None, None
        self._parar.clear()
        total = self.n_cuadros.value()
        self.progreso.setRange(0, total)
        self.progreso.setValue(0)
        self.progreso.setFormat("midiendo cuadro %v de %m")
        self.progreso.show()
        self.razon.setText("Midiendo…")
        self.identicas.setText("")
        self.usb.setText("")
        self.b_iniciar.setEnabled(False)
        self.b_repetir.setEnabled(False)
        self.b_parar.setEnabled(True)
        self.ocupado.emit(True)
        cada, rep = self.n_cada.value(), total
        self._hilo = threading.Thread(target=self._medir, args=(car, fuente, total, cada, rep),
                                      name="carrera-medicion", daemon=True)
        self._hilo.start()

    def _medir(self, car, fuente, total, cada, rep):
        try:
            cuadros = ca.correr_carrera(
                car, ca.imagenes_de_fuente(fuente, total, cada, rep),
                al_cuadro=lambda c, im: self._cuadro.emit(c, miniatura(im)), parar=self._parar)
            self._fin.emit(cuadros, None)
        except Exception as e:  # noqa: BLE001 - se muestra al usuario; el hilo no puede quedar mudo
            self._fin.emit([], f"{type(e).__name__}: {e}")

    def detener(self):
        self._parar.set()
        self.timer.stop()

    def _cuadro_medido(self, c, mini):
        self.cuadros.append(c)
        self.minis.append(mini)
        self.progreso.setValue(len(self.cuadros))
        for m in ca.MOTORES:
            self._pintar(m, len(self.cuadros) - 1)
            self.pistas[m].fijar(c.ms[m], 1000.0 / c.ms[m] if c.ms[m] else None, "último cuadro medido")

    def _fin_medicion(self, cuadros, error):
        self.progreso.hide()
        self.b_iniciar.setEnabled(True)
        self.b_parar.setEnabled(False)
        self.ocupado.emit(False)
        if error:
            self.razon.setText("")
            self.mensaje.emit(f"Carrera interrumpida: {error}", True)
            self.aviso.setText(error)
            return
        self.cuadros = cuadros
        if not cuadros:
            self.razon.setText("Sin cuadros medidos")
            return
        r = self.resumen = ca.resumen_carrera(cuadros)
        sint = "  (SIMULADO: valores sintéticos, no son mediciones)" if r["sintetico"] else ""
        for m in ca.MOTORES:
            self.pistas[m].fijar(r["mediana_ms"][m], r["fps"][m], f"mediana de {r['cuadros']} cuadros en placa{sint}")
        self.razon.setText(r["texto_razon"])
        self.identicas.setText(r["texto_identicas"])
        u = r["usb_mediana_ms"]
        fmt = lambda v: "no disponible" if v is None else f"{v:.2f} ms"  # noqa: E731
        self.usb.setText(f"{ca.NOTA_USB} Mediana por cuadro: C++ {fmt(u[ca.MOTOR_CPP])} · Rust {fmt(u[ca.MOTOR_RUST])}.")
        if self.chk_guardar.isChecked():
            try:
                d = ca.dir_carrera(self.ctx()["almacen_raiz"], self._carrera.origen)
                self.ruta_guardado = ca.guardar_carrera(d, cuadros, self._carrera,
                                                        {"fuente": {"tipo": self.ctx()["fuente"].tipo}})
                self.mensaje.emit(f"Carrera guardada en {self.ruta_guardado}", False)
            except OSError as e:
                self.mensaje.emit(f"No se pudo guardar la carrera: {e}", True)
        self.b_repetir.setEnabled(True)
        self.reproducir()

    # ---------------------------------------------------------------- reproducción
    def _factor_velocidad(self) -> float:
        f = self.c_vel.currentData()
        if f is not None:
            return f
        largo_s = max(a for a in self.resumen["acumulado_ms"].values() if a is not None) / 1000.0 \
            if any(a is not None for a in self.resumen["acumulado_ms"].values()) else 1.0
        return min(1.0, OBJETIVO_AUTO_S / largo_s) if largo_s > 0 else 1.0

    def reproducir(self):
        if not self.cuadros or self.resumen is None:
            return
        try:
            self._finales = {m: ca.finales_de_cuadro(self.cuadros, m) for m in ca.MOTORES}
        except ValueError as e:
            self.mensaje.emit(f"No se puede reproducir al ritmo de la placa: {e}", True)
            return
        self._factor = self._factor_velocidad()
        self._llegada = {}
        # El puesto lo dan los tiempos medidos, no el orden en que el temporizador lo nota.
        mejor = min(f[-1] for f in self._finales.values())
        self._primero = {m: self._finales[m][-1] <= mejor for m in ca.MOTORES}
        self._mostrado = {m: -1 for m in ca.MOTORES}
        self._t0 = time.monotonic()
        self.fijar_velocidad_texto()
        self.timer.start()
        self._tic()

    def fijar_velocidad_texto(self):
        f = self._factor
        if f >= 1:
            vel = "tiempo real de la placa (×1)."
        else:
            vel = (f"×{f:.3g} (cámara lenta: el tiempo real de la placa es {1 / f:.3g} veces más corto)."
                   ).replace("0.", "0,")
        self.nota.setText(ca.NOTA_RITMO + " Reproducción a " + vel)

    def _tic(self):
        t_ms = (time.monotonic() - self._t0) * 1000.0 * self._factor
        for m in ca.MOTORES:
            fin = self._finales[m]
            i = ca.cuadro_en(t_ms, fin)
            if t_ms >= fin[-1] and m not in self._llegada:
                self._llegada[m] = len(self._llegada)
            if i != self._mostrado[m]:
                self._pintar(m, i)
                self._mostrado[m] = i
            c = self.cuadros[i]
            t_m = min(t_ms, fin[-1])
            txt = f"cuadro {i + 1}/{len(self.cuadros)} · {t_m / 1000:.3f} s de placa transcurridos".replace(".", ",")
            if m in self._llegada:
                txt = (f"{'Llegó primero' if self._primero[m] else 'Llegó después'}: terminó en "
                       f"{fin[-1] / 1000:.3f} s de placa · {len(self.cuadros)} cuadros").replace(".", ",")
            self.pistas[m].estado.setText(txt)
            self.pistas[m].vista.info.setText(f"{c.texto_resultado(m)} · cuadro {i + 1}")
        if len(self._llegada) == len(ca.MOTORES):
            self.timer.stop()

    def _pintar(self, motor: str, i: int):
        c, im = self.cuadros[i], self.minis[i]
        info = {"resultado": c.texto_resultado(motor), "origen": c.origen}
        res = SimpleNamespace(salida=c.salida[motor])
        self.pistas[motor].vista.mostrar(
            continuo.superponer_resultado(im, info, self._carrera.contrato, res), f"· cuadro {i + 1}")

    def cerrar(self):
        self._parar.set()
        self.timer.stop()
        if self._hilo is not None:
            self._hilo.join(10.0)
