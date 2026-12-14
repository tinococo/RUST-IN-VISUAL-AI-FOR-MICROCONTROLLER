"""Ventana principal de NEUROYAMS LAB. Solo consume las API de los demás módulos."""
from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
import time

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDockWidget, QFormLayout, QGridLayout, QGroupBox,
                               QHBoxLayout, QLabel, QMainWindow, QPlainTextEdit, QProgressBar, QPushButton,
                               QScrollArea, QSpinBox, QTabWidget, QVBoxLayout, QWidget)

from .. import pipeline
from .. import continuo
from ..experimentos import Almacen
from ..modelos import cargar_registro
from .. import presentacion
from ..motores import MODOS, MotorDispositivo, MotorTFLiteHost
from ..preprocesado import preprocesar, tensor_a_imagen
from .panel_carrera import PanelCarrera
from .panel_conteo import PanelConteo
from .panel_consola import PanelConsola
from .panel_estimulos import PanelEstimulos
from .panel_evolucion import PanelEvolucion
from .panel_fuente import PanelFuente
from .panel_historial import PanelHistorial
from .panel_inspeccion import PanelInspeccion
from .panel_metricas import PanelMetricas
from .panel_proceso import PanelProceso
from .panel_resultado import PanelResultado
from .panel_usb import PanelUSB
from .utilidades import EtiquetaOrigen, ManejadorLog, lanzar
from .vistas import VistaImagen, VistaSalida

log = logging.getLogger("neuroyams.ventana")
MOTORES = [("host", "TFLite host (proceso aparte)"), ("simulador", "Simulador (SIMULADO)"),
           ("esp32s3", "ESP32-S3 por COM")]


class _PuenteContinuo(QObject):
    """Lleva al hilo de la interfaz lo que produce el bucle continuo (señales encoladas)."""
    cuadro = Signal(object, object, object)   # (info, imagen, ResultadoMotor)
    fin = Signal(str)


class Ventana(QMainWindow):
    def __init__(self, almacen: Almacen | None = None):
        super().__init__()
        self.setWindowTitle("NEUROYAMS LAB")
        self.resize(1450, 900)
        self.setAcceptDrops(True)
        self.almacen = almacen or Almacen()
        self.registro = cargar_registro()
        self.motor_host: MotorTFLiteHost | None = None
        self.muestra = self.fuente = None
        self.cuadro = None          # (imagen estimulada, parámetros efectivos)
        self.ultima = None          # última Ejecucion
        self._ocupaciones = 0
        self._trabajando = False
        self._bucle = None          # BucleContinuo activo, si lo hay
        self._contrato_continuo = None
        self._identidad_continuo = None
        self._t_gui = 0.0
        self.puente = _PuenteContinuo()
        self.puente.cuadro.connect(self._cuadro_continuo)
        self.puente.fin.connect(self._fin_continuo)

        # ---- paneles ----
        self.p_fuente = PanelFuente()
        self.p_est = PanelEstimulos()
        self.p_usb = PanelUSB()
        self.p_insp = PanelInspeccion()
        self.p_res = PanelResultado()
        self.p_met = PanelMetricas(self.almacen)
        self.p_hist = PanelHistorial(self.almacen)
        self.consola = PanelConsola()
        self.p_carrera = PanelCarrera(self._contexto_carrera)
        self.p_conteo = PanelConteo(lambda: self.p_usb.conectado)
        self.p_proceso = PanelProceso(self._contexto_carrera)
        self.p_evolucion = PanelEvolucion()
        self._montar_control()
        self._montar_vistas()

        # Vistas simples primero; todo lo anterior (Original, Con estímulos, Preprocesada…) está en «Avanzado».
        avanzado = QTabWidget()
        avanzado.addTab(self.w_vistas, "Vistas")
        avanzado.addTab(self.p_insp, "Inspección")
        avanzado.addTab(self.p_met, "Métricas")
        avanzado.addTab(self.p_hist, "Historial")
        self.tabs_avanzado = avanzado
        tabs = QTabWidget()
        tabs.addTab(self.p_carrera, "Comparación C++ vs Rust")
        tabs.addTab(self.p_proceso, "Proceso del modelo")
        tabs.addTab(self.p_evolucion, "Evolución de Rust")
        tabs.addTab(self.p_conteo, "Conteo de personas")
        tabs.addTab(self.p_usb, "Monitor USB")
        tabs.addTab(avanzado, "Avanzado")
        tabs.setCurrentWidget(self.p_carrera)
        self.tabs = tabs
        self.setCentralWidget(tabs)

        izq = QTabWidget()
        izq.addTab(self.w_control, "Fuente y ejecución")
        izq.addTab(self.p_est, "Estímulos")
        d = QDockWidget("Controles", self)
        d.setWidget(izq)
        d.setFeatures(QDockWidget.DockWidgetMovable)
        self.addDockWidget(Qt.LeftDockWidgetArea, d)
        db = QDockWidget("Consola de registros", self)
        db.setWidget(self.consola)
        self.addDockWidget(Qt.BottomDockWidgetArea, db)
        self.resizeDocks([d, db], [470, 170], Qt.Horizontal)
        self.resizeDocks([db], [170], Qt.Vertical)

        self.progreso = QProgressBar()
        self.progreso.setRange(0, 0)
        self.progreso.setMaximumWidth(140)
        self.progreso.hide()
        self.statusBar().addPermanentWidget(self.progreso)
        self.statusBar().showMessage("Listo. Arranca sin dispositivo.")

        # ---- conexiones ----
        self.manejador = ManejadorLog()
        self.manejador.mensaje.connect(self.consola.log_app)
        pl = logging.getLogger("neuroyams")
        pl.setLevel(logging.INFO)
        pl.addHandler(self.manejador)
        self.p_fuente.muestra_lista.connect(self._muestra)
        self.p_fuente.ocupado.connect(self._ocupado)
        self.p_fuente.error.connect(lambda m: self.statusBar().showMessage(f"Fuente: {m}", 8000))
        self.p_est.fotograma.connect(self._mostrar_cuadro)
        self.p_usb.consola.connect(self.consola.log_dispositivo)
        self.p_usb.ocupado.connect(self._ocupado)
        self.p_usb.conexion_cambiada.connect(self._cambio_conexion)
        self.p_usb.enlace_medido.connect(self.p_met.registrar_enlace)
        for panel in (self.p_carrera, self.p_proceso):
            panel.ocupado.connect(self._ocupado_vista)
            panel.mensaje.connect(self._msg)
        self.c_motor.currentIndexChanged.connect(self._cambio_motor)
        self.c_modelo.currentIndexChanged.connect(lambda _: self._refrescar_preprocesado())
        self.chk_supuesto.toggled.connect(lambda _: self._refrescar_preprocesado())
        self.c_modo.currentTextChanged.connect(self._cambio_modo)
        self.c_motor_disp.currentTextChanged.connect(lambda _: self._poblar_modelos())
        self._cambio_motor()
        self._cambio_modo(self.c_modo.currentText())
        log.info("NEUROYAMS LAB iniciado; %d modelos en el registro", len(self.registro))

    # ---- construcción ----
    def _montar_control(self):
        self.c_modelo = QComboBox()   # se rellena en `_poblar_modelos` (al final de __init__)
        self.c_motor = QComboBox()
        for k, n in MOTORES:
            self.c_motor.addItem(n, k)
        self.c_motor_disp = QComboBox()
        self.c_motor_disp.addItems(["identidad", "estadisticas"])
        self.c_modo = QComboBox()
        self.c_modo.addItems(MODOS)
        self.rep = QSpinBox()
        self.rep.setRange(1, 10000)
        self.rep.setValue(20)
        self.chk_supuesto = QCheckBox("Permitir normalización supuesta (x/255) si el modelo no la define")
        self.chk_host = QCheckBox("Comparar con el host (mismo tensor en TFLite del host)")
        self.chk_guardar = QCheckBox("Guardar cada ejecución en el almacén")
        self.chk_guardar.setChecked(True)
        self.eti_motor = EtiquetaOrigen()
        self.b_run = QPushButton("Ejecutar (imagen o fotograma único)")
        self.b_run.clicked.connect(lambda: self._ejecutar(False))
        self.b_seq = QPushButton("Ejecutar secuencia de estímulos")
        self.b_seq.clicked.connect(lambda: self._ejecutar(True))
        self.nota_modelo = QLabel("")
        self.nota_modelo.setWordWrap(True)
        g = QGroupBox("Modelo, motor y modo")
        f = QFormLayout(g)
        f.addRow("Modelo", self.c_modelo)
        f.addRow("Motor", self.c_motor)
        f.addRow("", self.eti_motor)
        f.addRow("Motor del dispositivo", self.c_motor_disp)
        f.addRow("Modo", self.c_modo)
        f.addRow("Repeticiones (benchmark)", self.rep)
        f.addRow(self.chk_supuesto)
        f.addRow(self.chk_host)
        f.addRow(self.chk_guardar)
        f.addRow(self.nota_modelo)
        self.b_cont = QPushButton("Continuo: iniciar")
        self.b_cont.setEnabled(False)
        self.b_cont.setToolTip("Solo para las fuentes Webcam y Video. Una inferencia en vuelo; los cuadros "
                               "que llegan mientras se procesa se descartan y se cuentan.")
        self.b_cont.clicked.connect(self._alternar_continuo)
        self.chk_csv = QCheckBox("Registrar métricas por cuadro en CSV (nunca guarda imágenes)")
        self.chk_csv.setChecked(True)
        self.txt_cont = QPlainTextEdit()
        self.txt_cont.setReadOnly(True)
        self.txt_cont.setMaximumHeight(150)
        self.txt_cont.setPlainText("Modo continuo detenido.")
        gc = QGroupBox("Modo continuo (webcam y video)")
        lc = QVBoxLayout(gc)
        lc.addWidget(self.b_cont)
        lc.addWidget(self.chk_csv)
        lc.addWidget(self.txt_cont)
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.addWidget(self.p_fuente)
        lay.addWidget(g)
        lay.addWidget(self.b_run)
        lay.addWidget(self.b_seq)
        lay.addWidget(gc)
        lay.addStretch(1)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setWidget(w)
        self.w_control = sc

    def _montar_vistas(self):
        self.v_orig = VistaImagen("Original", "ajustar")
        self.v_est = VistaImagen("Con estímulos", "ajustar")
        self.v_real = VistaImagen("Preprocesada (escala real 1:1)", "real")
        self.v_amp = VistaImagen("Preprocesada (ampliada)", "ampliada")
        self.v_sal = VistaSalida()
        self.v_cont = VistaImagen("Continuo (resultado superpuesto)", "ajustar")
        w = QWidget()
        g = QGridLayout(w)
        for i, v in enumerate((self.v_orig, self.v_est, self.v_real, self.v_amp, self.v_cont)):
            g.addWidget(v, 0, i)
        g.addWidget(self.v_sal, 1, 0, 1, 2)
        g.addWidget(self.p_res, 1, 2, 1, 3)
        g.setRowStretch(0, 3)
        g.setRowStretch(1, 2)
        self.w_vistas = w

    # ---- utilidades de estado ----
    def contrato(self):
        i = self.c_modelo.currentData()
        return next((c for c in self.registro if c.id == i), None)

    def _ocupado(self, on: bool):
        self._ocupaciones = max(0, self._ocupaciones + (1 if on else -1))
        ocupado = self._ocupaciones > 0
        self.progreso.setVisible(ocupado)
        self.p_fuente.setEnabled(not ocupado)
        self.b_run.setEnabled(not ocupado)
        self.b_seq.setEnabled(not ocupado)

    def _contexto_carrera(self) -> dict:
        """Lo que necesitan las pestañas de comparación y de proceso; se pide al usarlas."""
        return {"cliente": self.p_usb.cliente if self.p_usb.conectado else None, "fuente": self.fuente,
                "muestra": self.muestra, "supuesto": hasattr(self, "chk_supuesto") and self.chk_supuesto.isChecked(),
                "almacen_raiz": self.almacen.raiz, "registro": self.registro, "libre": not self._trabajando}

    def _ocupado_vista(self, on: bool):
        """Una pestaña de comparación o de proceso usa la placa: ninguna otra tarea ni cliente USB a la vez."""
        self._trabajando = on
        self._ocupado(on)
        self.p_usb.setEnabled(not on)

    def _msg(self, texto: str, error: bool = False):
        self.statusBar().showMessage(texto, 10000)
        (log.error if error else log.info)(texto)

    def _cambio_modo(self, modo: str):
        self.rep.setEnabled(modo == "benchmark")

    def _cambio_motor(self):
        k = self.c_motor.currentData()
        self.eti_motor.fijar(k)
        self.c_motor_disp.setEnabled(k != "host")
        self.chk_host.setEnabled(k != "host")
        self._poblar_modelos()

    def _identidad_activa(self) -> dict | None:
        """Identidad del dispositivo conectado si el motor elegido es un dispositivo; si no, None."""
        if self.c_motor.currentData() == "host" or self.p_usb.cliente is None:
            return None
        return self.p_usb.cliente.identidad

    def _poblar_modelos(self):
        """Rellena `c_modelo`: con un motor neuronal, solo los contratos que el dispositivo tiene."""
        actual = self.c_modelo.currentData()
        ident = self._identidad_activa()
        motor = self.c_motor_disp.currentText()
        self.c_modelo.blockSignals(True)
        self.c_modelo.clear()
        if presentacion.motor_es_neuronal(ident, motor):
            opciones = presentacion.opciones_modelos(self.registro, ident, motor)
            for o in opciones:
                self.c_modelo.addItem(f"{o.contrato.nombre} · {o.texto_sha}", o.contrato.id)
            if not opciones:
                self.c_modelo.addItem("(el dispositivo no tiene modelos de este motor)", None)
        else:
            self.c_modelo.addItem("(sin modelo: tensor uint8 tal cual)", None)
            for c in self.registro:
                marca = "" if c.presente else " [archivo ausente]"
                self.c_modelo.addItem(f"{c.nombre} · validación {c.validacion.get('estado')}{marca}", c.id)
        i = self.c_modelo.findData(actual)
        self.c_modelo.setCurrentIndex(max(i, 0))
        self.c_modelo.blockSignals(False)
        if hasattr(self, "nota_modelo"):
            self._refrescar_preprocesado()

    def _cambio_conexion(self):
        i = self.p_usb.cliente.identidad if self.p_usb.cliente else None
        if i:
            nombres = [m["nombre"] for m in i.get("motores", [])]
            if nombres:
                self.c_motor_disp.blockSignals(True)
                self.c_motor_disp.clear()
                self.c_motor_disp.addItems(nombres)
                self.c_motor_disp.blockSignals(False)
        self._poblar_modelos()
        self.p_carrera.actualizar_dispositivo()
        self.p_proceso.actualizar_dispositivo()
        self.statusBar().showMessage("Dispositivo conectado" if i else "Dispositivo desconectado", 5000)

    # ---- muestra y vistas ----
    def _muestra(self, m, fuente):
        self.muestra, self.fuente = m, fuente
        self.p_carrera.fijar_fuente(fuente)
        if self._bucle is None:
            self.b_cont.setEnabled(getattr(fuente, "tipo", None) in ("webcam", "video"))
        self.v_orig.mostrar(m.imagen, f"· {Path(m.meta.get('ruta') or '').name}")
        if m.imagen is None:
            self.cuadro = None
            self.v_est.mostrar(None)
            self.v_real.mostrar(None)
            self.v_amp.mostrar(None)
            self.p_est.set_original(None)
            self._msg(f"Tensor {m.meta.get('forma')} {m.meta.get('dtype')} sin vista de imagen")
            return
        self.p_est.set_original(m.imagen)
        self._mostrar_cuadro(m.imagen, [])

    def _mostrar_cuadro(self, img, params):
        self.cuadro = (img, params)
        self.v_est.mostrar(img, "· con estímulos" if params else "· sin estímulos")
        self._refrescar_preprocesado()

    def _refrescar_preprocesado(self):
        c = self.contrato()
        self.nota_modelo.setText("" if c is None else
                                 f"{c.nota or ''} Hash del archivo: "
                                 + {True: "coincide", False: "NO coincide", None: "archivo ausente"}[c.hash_coincide]
                                 + self._nota_sha_dispositivo(c))
        if self.cuadro is None:
            return
        try:
            t, _ = preprocesar(self.cuadro[0], c, self.chk_supuesto.isChecked())
        except ValueError as e:
            self.v_real.mostrar(None)
            self.v_amp.mostrar(None)
            self.v_real.info.setText(str(e))
            return
        v = tensor_a_imagen(t, c)
        nota = f"· tensor {t.dtype} {list(t.shape)}"
        self.v_real.mostrar(v, nota)
        self.v_amp.mostrar(v, nota)

    def _nota_sha_dispositivo(self, c) -> str:
        ident, motor = self._identidad_activa(), self.c_motor_disp.currentText()
        if not presentacion.motor_es_neuronal(ident, motor):
            return ""
        o = next((o for o in presentacion.opciones_modelos([c], ident, motor)), None)
        return " · " + (o.texto_sha if o else "el dispositivo no tiene este modelo")

    def _host_referencia(self) -> MotorTFLiteHost:
        """Una sola instancia del host, compartida con el motor «host»; se cierra con la ventana."""
        if self.motor_host is None:
            self.motor_host = MotorTFLiteHost()
        return self.motor_host

    # ---- motores ----
    def _motor(self):
        """Devuelve (motor, identidad) o lanza ValueError con un mensaje para el usuario."""
        k = self.c_motor.currentData()
        if k == "host":
            if self.contrato() is None:
                raise ValueError("TFLite host necesita un modelo del registro")
            return self._host_referencia(), None
        if k == "simulador":
            if not self.p_usb.es_simulador:
                self.p_usb.conectar_simulador()
        elif not self.p_usb.conectado or self.p_usb.es_simulador:
            raise ValueError("Para ESP32-S3 conecte primero un puerto COM en «Monitor USB»")
        return MotorDispositivo(self.p_usb.cliente, self.c_motor_disp.currentText() or "identidad"), \
            dict(self.p_usb.cliente.identidad)

    def _ejecutar(self, secuencia: bool):
        if self._trabajando:
            return
        if self.muestra is None:
            self._msg("Cargue primero una fuente", True)
            return
        if secuencia and not self.p_est.cadena():
            self._msg("Active al menos una transformación en «Estímulos»", True)
            return
        try:
            motor, identidad = self._motor()
        except ValueError as e:
            self._msg(str(e), True)
            return
        contrato, modo, rep = self.contrato(), self.c_modo.currentText(), self.rep.value()
        est, supuesto = self.p_est.parametros(), self.chk_supuesto.isChecked()
        muestra, fuente = self.muestra, self.fuente
        guardar, almacen = self.chk_guardar.isChecked(), self.almacen
        usb = self.p_usb.cliente if identidad else None
        host = self._host_referencia() if (self.chk_host.isChecked() and identidad and contrato) else None

        host_error = None

        def presentacion_x(im):
            return preprocesar(im, contrato, supuesto)[0]

        def tarea():
            nonlocal host_error
            if getattr(motor, "contrato", None) is not contrato or getattr(motor, "grafo", 1) is None:
                motor.cargar(contrato)
            if muestra.imagen is None:
                e = pipeline.ejecutar_tensor(motor, fuente, muestra, contrato, modo, rep, identidad)
            elif secuencia:
                e = pipeline.ejecutar(motor, fuente, muestra, est["cadena"], est["variaciones"],
                                      est["n_fotogramas"], est["semilla"], contrato, modo, rep,
                                      supuesto, identidad)
            else:
                e = pipeline.ejecutar(motor, fuente, muestra, est["cadena"], None, 1, est["semilla"],
                                      contrato, modo, rep, supuesto, identidad)
            if host is not None and (host.contrato is not contrato or host.grafo is None):
                try:
                    host.cargar(contrato)
                except Exception as exc:  # noqa: BLE001 - se informa en la comparación
                    host_error = f"{type(exc).__name__}: {exc}"
            tensores = ([presentacion_x(im) for im, _ in e.fotogramas] if e.fotogramas
                        else [muestra.tensor])
            e.analisis = []
            for res, x in zip(e.resultados, tensores):
                if host is not None and host_error:
                    a = presentacion.analisis_resultado(res, x, contrato, identidad, modo)
                    a["comparacion_host"] = {"error": host_error}
                else:
                    a = presentacion.analisis_resultado(res, x, contrato, identidad, modo, host)
                e.analisis.append(a)
            e.manifiesto["analisis_presentado"] = e.analisis   # R6: va al registro del almacén
            if usb is not None:
                e.dir_comunicacion = usb.dir_sesion
                usb.vaciar_registros()
            ruta = almacen.guardar(e) if guardar else None
            return e, ruta, getattr(motor, "grafo", None)
        self._trabajando = True
        self._ocupado(True)
        self._msg(f"Ejecutando ({modo})…")
        lanzar(tarea, lambda r: self._terminada(r, contrato), self._fallo)

    def _fallo(self, msg: str):
        self._trabajando = False
        self._ocupado(False)
        self._msg(f"Error: {msg}", True)

    def _terminada(self, r, contrato):
        e, ruta, grafo = r
        self._trabajando = False
        self._ocupado(False)
        self.ultima = e
        res = e.resultados[-1]
        self.v_sal.mostrar(res, contrato)
        self.p_res.mostrar(e.analisis[-1] if getattr(e, "analisis", None) else None)
        self._superposicion_segmentacion(res, contrato,
                                         e.fotogramas[-1][0] if e.fotogramas else (self.muestra.imagen if self.muestra else None))
        if e.fotogramas:
            self.v_est.mostrar(e.fotogramas[-1][0], f"· fotograma {len(e.fotogramas)}/{len(e.fotogramas)}")
        self.p_insp.mostrar(grafo, res, contrato)
        t = [f["tiempo_us_mediana"] for f in e.filas if f["tiempo_us_mediana"] is not None]
        if t:
            self.p_met.registrar_latencia(e.origen, e.modo, any(f["sintetico"] for f in e.filas),
                                          float(np.median(t)))
        self.p_hist.actualizar()
        self._msg(f"Ejecución {e.id} ({e.origen}, {e.modo}, {len(e.filas)} fotogramas)"
                  + (f" guardada en {ruta}" if ruta else " sin guardar"))
        if e.modo == "inspeccion":
            self.tabs.setCurrentWidget(self.tabs_avanzado)
            self.tabs_avanzado.setCurrentWidget(self.p_insp)

    def _superposicion_segmentacion(self, res, contrato, imagen):
        """Máscara 60×80 sobre la imagen original reescalada, solo para contratos `segmentacion`."""
        m = presentacion.mascara_segmentacion(res.salida, contrato)
        if m is None or imagen is None:
            self.p_res.mostrar_superposicion(None)
        else:
            self.p_res.mostrar_superposicion(presentacion.superponer_mascara(imagen, m))

    # ---- modo continuo ----
    def _alternar_continuo(self):
        if self._bucle is not None:
            self.b_cont.setEnabled(False)
            self.b_cont.setText("Continuo: deteniendo…")
            self._bucle.detener(0.0)       # solo pide parar; `_fin_continuo` limpia al terminar
            return
        if self._trabajando or self.fuente is None or getattr(self.fuente, "tipo", None) not in ("webcam", "video"):
            self._msg("El modo continuo necesita una fuente Webcam o Video ya abierta y sin otra tarea", True)
            return
        try:
            motor, identidad = self._motor()
        except ValueError as e:
            self._msg(str(e), True)
            return
        contrato, modo = self.contrato(), self.c_modo.currentText()
        if modo == "benchmark":
            modo = "observacion"           # en continuo hay una sola repetición por cuadro
        supuesto, fuente = self.chk_supuesto.isChecked(), self.fuente
        self._trabajando = True
        self._ocupado(True)
        self.p_usb.setEnabled(False)       # un solo cliente USB activo: no hay peticiones concurrentes
        self.b_cont.setEnabled(False)
        self._msg("Preparando el modo continuo…")

        def preparar():
            if getattr(motor, "contrato", None) is not contrato or getattr(motor, "grafo", 1) is None:
                motor.cargar(contrato)
            return motor

        def listo(m):
            origen = "host" if identidad is None else ("simulador" if identidad.get("simulado") else "esp32s3")
            d = continuo.dir_continuo(self.almacen.raiz, origen) if self.chk_csv.isChecked() else None
            self._contrato_continuo, self._identidad_continuo = contrato, identidad
            self._bucle = continuo.BucleContinuo(
                fuente, m, contrato, modo, identidad, supuesto,
                al_cuadro=self.puente.cuadro.emit, al_fin=self.puente.fin.emit, dir_salida=d)
            self._bucle.iniciar()
            self.b_cont.setText("Continuo: detener")
            self.b_cont.setEnabled(True)
            self._msg(f"Modo continuo en marcha ({origen}, {modo})" + (f"; CSV en {d}" if d else ""))

        def fallo(msg):
            self._reponer_tras_continuo()
            self._msg(f"No se pudo iniciar el modo continuo: {msg}", True)
        lanzar(preparar, listo, fallo)

    def _cuadro_continuo(self, info, imagen, res):
        ahora = time.monotonic()
        if ahora - self._t_gui < 0.05:     # la interfaz no necesita más de ~20 refrescos por segundo
            return
        self._t_gui = ahora
        contrato = self._contrato_continuo
        self.v_cont.mostrar(continuo.superponer_resultado(imagen, info, contrato, res), f"· cuadro {info['cuadro']}")
        self.txt_cont.setPlainText("\n".join(continuo.lineas_metricas_continuo(info)))
        self.v_sal.mostrar(res, contrato)
        a = presentacion.analisis_resultado(res, None, contrato, self._identidad_continuo, info["modo"])
        self.p_res.mostrar(a)
        m = presentacion.mascara_segmentacion(res.salida, contrato)
        self.p_res.mostrar_superposicion(None if m is None else presentacion.superponer_mascara(imagen, m))

    def _fin_continuo(self, motivo: str):
        b = self._bucle
        if b is not None:
            b.detener(10.0)
            est = b.estadisticas()
            self.txt_cont.appendPlainText(
                f"\nFin: {motivo}. Leídos {est['leidos']} · procesados {est['procesados']} · "
                f"descartados {est['descartados']}" + (f". Error: {est['error']}" if est["error"] else "")
                + (f"\nCSV: {b.ruta_csv}" if b.ruta_csv else ""))
            self._msg(f"Modo continuo detenido: {motivo}", bool(est["error"]))
        self._reponer_tras_continuo()

    def _reponer_tras_continuo(self):
        self._bucle = None
        self._trabajando = False
        self._ocupado(False)
        self.p_usb.setEnabled(True)
        self.b_cont.setText("Continuo: iniciar")
        self.b_cont.setEnabled(getattr(self.fuente, "tipo", None) in ("webcam", "video"))

    # ---- arrastrar y soltar ----
    def dragEnterEvent(self, ev):
        if ev.mimeData().hasUrls():
            ev.acceptProposedAction()

    def dropEvent(self, ev):
        rutas = [u.toLocalFile() for u in ev.mimeData().urls() if u.isLocalFile()]
        if rutas:
            self._msg(f"Soltado: {rutas[0]}")
            self.p_fuente.abrir(rutas[0])
            ev.acceptProposedAction()

    def closeEvent(self, ev):
        self.p_conteo.cerrar()
        if self._bucle is not None:
            self._bucle.detener(10.0)
        self.p_carrera.cerrar()
        from PySide6.QtCore import QThreadPool
        QThreadPool.globalInstance().waitForDone(3000)
        self.p_fuente.cerrar()
        self.p_usb.cerrar()
        if self.motor_host is not None:
            self.motor_host.cerrar()
        logging.getLogger("neuroyams").removeHandler(self.manejador)
        super().closeEvent(ev)
