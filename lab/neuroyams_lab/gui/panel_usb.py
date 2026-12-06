"""Monitor USB: puertos, conexión, identidad, tramas, estadísticas y medición del enlace."""
from __future__ import annotations

import json
import logging
from collections import deque
from datetime import datetime

from PySide6.QtCore import QTimer, Qt, Signal
from PySide6.QtWidgets import (QComboBox, QHBoxLayout, QLabel, QMessageBox, QPlainTextEdit, QPushButton,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from ..cliente import Cliente
from ..protocolo import TX
from ..rutas import dir_ejecuciones
from ..transporte import TransporteSerie, TransporteSimulado, detectar_puertos
from .utilidades import EtiquetaOrigen, lanzar

log = logging.getLogger("neuroyams.usb")
SIMULADOR = "SIMULADOR"
MAX_FILAS = 400


class PanelUSB(QWidget):
    consola = Signal(str)
    conexion_cambiada = Signal()
    enlace_medido = Signal(object, str)        # (filas, origen)
    ocupado = Signal(bool)
    _trama = Signal(int, str, int, int, bool)
    _estado = Signal(str)

    def __init__(self):
        super().__init__()
        self.cliente: Cliente | None = None
        self._tramas = deque(maxlen=MAX_FILAS)
        aviso = QLabel("⚠ Conectar abre el puerto COM pero NO flashea nada. Flashear el ESP32-S3 "
                       "requiere autorización explícita del equipo y no se hace desde esta aplicación. "
                       "El simulador no es hardware: todo lo que produce es SIMULADO.")
        aviso.setWordWrap(True)
        aviso.setStyleSheet("background:#fff3cd;color:#664d03;padding:6px;border:1px solid #ffecb5;")
        self.puertos = QComboBox()
        b_act = QPushButton("Actualizar puertos")
        b_act.clicked.connect(self.actualizar_puertos)
        self.b_con = QPushButton("Conectar")
        self.b_con.clicked.connect(self.conectar)
        self.b_des = QPushButton("Desconectar")
        self.b_des.clicked.connect(self.desconectar)
        self.b_des.setEnabled(False)
        self.etiqueta = EtiquetaOrigen()
        self.estado = QLabel("desconectado")
        self.identidad = QTableWidget(0, 2)
        self.identidad.setHorizontalHeaderLabels(["Campo", "Valor"])
        self.identidad.horizontalHeader().setStretchLastSection(True)
        self.identidad.setMaximumHeight(190)
        self.tabla = QTableWidget(0, 6)
        self.tabla.setHorizontalHeaderLabels(["Hora", "Sentido", "Tipo", "Secuencia", "Bytes carga", "SIMULADA"])
        self.tabla.horizontalHeader().setStretchLastSection(True)
        self.estadisticas = QLabel("decodificador: —")
        self.estadisticas.setWordWrap(True)
        b_tel = QPushButton("Telemetría")
        b_tel.clicked.connect(self.pedir_telemetria)
        self.b_enl = QPushButton("Medir enlace")
        self.b_enl.setToolTip("SUMIDERO y ECO con varios tamaños. Medición del enlace; con el simulador es SIMULADA.")
        self.b_enl.clicked.connect(self.medir_enlace)
        self.salida = QPlainTextEdit()
        self.salida.setReadOnly(True)
        self.salida.setMaximumHeight(130)

        f1 = QHBoxLayout()
        for w in (self.puertos, b_act, self.b_con, self.b_des):
            f1.addWidget(w)
        f2 = QHBoxLayout()
        for w in (self.etiqueta, self.estado):
            f2.addWidget(w)
        f2.addStretch(1)
        f2.addWidget(b_tel)
        f2.addWidget(self.b_enl)
        lay = QVBoxLayout(self)
        for x in (aviso,):
            lay.addWidget(x)
        lay.addLayout(f1)
        lay.addLayout(f2)
        lay.addWidget(QLabel("Identidad del dispositivo"))
        lay.addWidget(self.identidad)
        lay.addWidget(self.estadisticas)
        lay.addWidget(QLabel("Tramas (últimas)"))
        lay.addWidget(self.tabla, 1)
        lay.addWidget(self.salida)
        self._trama.connect(self._anadir_trama)
        self._estado.connect(self._cambio_estado)
        self.timer = QTimer(self)
        self.timer.setInterval(500)
        self.timer.timeout.connect(self._refrescar)
        self.timer.start()
        self.actualizar_puertos()

    # ---- puertos ----
    def actualizar_puertos(self):
        self.puertos.clear()
        self.puertos.addItem("Simulador (SIMULADO, sin hardware)", SIMULADOR)
        try:
            for p in detectar_puertos():
                marca = " ← ESP32-S3 (VID 303A / PID 1001)" if p.es_esp32s3 else ""
                self.puertos.addItem(f"{p.dispositivo} · {p.descripcion}{marca}", p.dispositivo)
        except Exception as e:  # noqa: BLE001
            log.warning("No se pudieron listar los puertos: %s", e)

    @property
    def conectado(self) -> bool:
        return self.cliente is not None and self.cliente.identidad is not None

    @property
    def es_simulador(self) -> bool:
        return self.conectado and bool(self.cliente.identidad.get("simulado"))

    # ---- conexión ----
    def conectar(self):
        destino = self.puertos.currentData()
        if destino is None:
            return
        if destino != SIMULADOR:
            r = QMessageBox.question(
                self, "Conectar al puerto",
                f"Se abrirá {destino}. Esto no flashea ni reinicia deliberadamente la placa "
                "(DTR/RTS se fijan a False antes de abrir). ¿Continuar?")
            if r != QMessageBox.Yes:
                return
        self._conectar_a(destino)

    def conectar_simulador(self) -> None:
        """Conecta el simulador de forma síncrona (es rápido y no abre ningún puerto)."""
        if self.es_simulador:
            return
        self.ocupado.emit(True)
        self._cerrar_cliente()
        self._crear(SIMULADOR)
        self._conectado()

    def _crear(self, destino: str):
        tr = TransporteSimulado() if destino == SIMULADOR else TransporteSerie(destino)
        ses = dir_ejecuciones() / "_sesiones" / f"{datetime.now():%Y%m%d-%H%M%S}-{tr.origen}"
        c = Cliente(tr, dir_sesion=ses, reconectar=destino != SIMULADOR,
                    al_consola=lambda s: self.consola.emit(s),
                    al_trama=lambda d, t: self._trama.emit(d, t.nombre_tipo(), t.secuencia,
                                                           len(t.carga), t.simulada),
                    al_estado=lambda s: self._estado.emit(s))
        try:
            c.conectar()
        except Exception:
            c.cerrar()
            raise
        self.cliente = c
        return c

    def _conectar_a(self, destino: str):
        self.b_con.setEnabled(False)
        self.ocupado.emit(True)

        def tarea():
            self._cerrar_cliente()
            return self._crear(destino)
        lanzar(tarea, lambda _: self._conectado(), self._fallo)

    def _conectado(self):
        self.ocupado.emit(False)
        self._mostrar_identidad()
        self.conexion_cambiada.emit()
        self.b_con.setEnabled(False)
        self.b_des.setEnabled(True)
        log.info("Conectado: %s", self.cliente.tr.nombre)

    def _fallo(self, msg):
        self.ocupado.emit(False)
        self.b_con.setEnabled(True)
        self.estado.setText(f"error: {msg}")
        log.error("USB: %s", msg)

    def desconectar(self):
        self.b_des.setEnabled(False)
        lanzar(self._cerrar_cliente, lambda _: self._desconectado(), self._fallo)

    def _cerrar_cliente(self):
        c, self.cliente = self.cliente, None
        if c is not None:
            c.cerrar()

    def _desconectado(self):
        self.b_con.setEnabled(True)
        self.etiqueta.fijar(None)
        self.identidad.setRowCount(0)
        self.estado.setText("desconectado")
        self.conexion_cambiada.emit()

    def cerrar(self):
        try:
            self._cerrar_cliente()
        except Exception:  # noqa: BLE001
            pass

    # ---- presentación ----
    def _mostrar_identidad(self):
        i = self.cliente.identidad
        filas = [(k, json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else str(v))
                 for k, v in i.items()]
        self.identidad.setRowCount(len(filas))
        for r, (k, v) in enumerate(filas):
            self.identidad.setItem(r, 0, QTableWidgetItem(k))
            self.identidad.setItem(r, 1, QTableWidgetItem(v))
        self.etiqueta.fijar("simulador" if i.get("simulado") else i.get("origen"))

    def _cambio_estado(self, e: str):
        self.estado.setText(e)

    def _anadir_trama(self, sentido, tipo, seq, n, simulada):
        self._tramas.append((datetime.now().strftime("%H:%M:%S.%f")[:-3],
                             "TX" if sentido == TX else "RX", tipo, seq, n, "sí" if simulada else "no"))

    def _refrescar(self):
        t = self.tabla
        if self.isVisible() and self._tramas:
            filas = list(self._tramas)
            t.setUpdatesEnabled(False)
            t.setRowCount(len(filas))
            for r, fila in enumerate(filas):
                for c, v in enumerate(fila):
                    it = t.item(r, c)
                    if it is None:
                        t.setItem(r, c, QTableWidgetItem(str(v)))
                    else:
                        it.setText(str(v))
            t.scrollToBottom()
            t.setUpdatesEnabled(True)
        if self.cliente is not None:
            s = self.cliente.dec.stats
            self.estadisticas.setText(
                f"decodificador: {s.tramas} tramas · {s.errores_crc} errores CRC · "
                f"{s.cabeceras_invalidas} cabeceras inválidas · {s.timeouts} timeouts · "
                f"{s.perdidas} perdidas · {s.bytes_consola} bytes de consola")

    # ---- operaciones ----
    def pedir_telemetria(self):
        if not self.conectado:
            return
        c = self.cliente
        lanzar(c.telemetria, lambda t: self.salida.setPlainText(
            "telemetría" + (" (SIMULADA, sintética)" if t.get("simulado") else "") + "\n"
            + json.dumps(t, indent=1, ensure_ascii=False)), lambda m: self.salida.setPlainText(f"Error: {m}"))

    def medir_enlace(self):
        if not self.conectado:
            return
        c = self.cliente
        self.b_enl.setEnabled(False)
        self.ocupado.emit(True)
        origen = "simulador" if self.es_simulador else c.identidad["origen"]

        def listo(filas):
            self.b_enl.setEnabled(True)
            self.ocupado.emit(False)
            txt = ["Medición del enlace" + (" — SIMULADA (no es una medición del hardware)"
                                           if origen == "simulador" else " (host ↔ dispositivo)")]
            for f in filas:
                eco = (f" · RTT eco mediana {f['eco_rtt_s_mediana']*1e3:.2f} ms"
                       if f.get("eco_rtt_s_mediana") is not None else "")
                txt.append(f"  {f.get('modo', ''):<15} {f['bytes_carga']:>6} B: "
                           f"{f['sumidero_bytes_s']/1e3:9.1f} kB/s H→D · "
                           f"tramas perdidas {f.get('tramas_perdidas_disp')}{eco}")
            self.salida.setPlainText("\n".join(txt))
            self.enlace_medido.emit(filas, origen)

        def fallo(m):
            self.b_enl.setEnabled(True)
            self.ocupado.emit(False)
            self.salida.setPlainText(f"Error al medir: {m}")
        lanzar(c.medir_enlace, listo, fallo)
