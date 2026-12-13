"""Modo expo: una ventana simple que analiza una secuencia de videos y, al terminar cada uno,
dice en grande «HAY PERSONA» o «NO HAY PERSONA».

- Cada video de la carpeta elegida se reproduce a su ritmo real. Cada cuadro que alcanza a
  procesarse se clasifica en la ESP32-S3 (o en el PC, si se elige) con uno de los modelos del
  artículo, usando el mismo bucle continuo que el LAB (`continuo.BucleContinuo`).
- El veredicto de un video es «HAY PERSONA» si al menos `umbral` de los cuadros procesados
  salieron con persona.
- Solo hay dos botones a la vista: Empezar/Detener y Ajustes. Barra espaciadora: empezar o
  detener; F11: pantalla completa.
- No se guarda ninguna imagen.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

from PySide6.QtCore import QObject, QSettings, Qt, QTimer, Signal
from PySide6.QtGui import QFont, QKeySequence, QShortcut
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox,
                               QFileDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
                               QListWidget, QListWidgetItem, QMainWindow, QProgressBar,
                               QPushButton, QSizePolicy, QSpinBox, QVBoxLayout, QWidget)

from .. import continuo
from ..comparacion import clasificar
from ..fuentes import FuenteVideo
from ..modelos import cargar_contrato
from ..rutas import dir_modelos, raiz_neuroyams
from .utilidades import lanzar, pixmap

# WV-Anas-Benalla acertó 17 de 18 clips de la secuencia de Commons (herramientas/probar_videos_expo.py)
MODELOS = {"wv-anas-benalla": "WV-Anas-Benalla", "wv-benx13": "WV-Benx13", "colabnas-k2-c3": "ColabNAS-k2-c3"}
MOTORES = {"rust-optimizado": "Rust optimizado (ESP32-S3)", "tflm-esp-nn": "C++ TFLM + ESP-NN (ESP32-S3)",
           "rust-equivalente": "Rust equivalente (ESP32-S3)", "pc": "PC, sin placa"}
EXT_VIDEO = {".mp4", ".avi", ".mov", ".mkv", ".webm", ".ogv"}
VERDE, GRIS, AZUL, ROJO = "#1b8a3c", "#4a5560", "#1f5f9e", "#a32020"


@dataclass
class Ajustes:
    carpeta: str = ""
    puerto: str = "auto"
    modelo: str = "wv-anas-benalla"
    motor: str = "rust-optimizado"
    umbral: float = 0.5
    segundos_veredicto: int = 4
    repetir: bool = True
    mostrar_aciertos: bool = False

    @classmethod
    def cargar(cls) -> "Ajustes":
        s = QSettings("NEUROYAMS", "Expo")
        a = cls()
        for k, v in asdict(a).items():
            x = s.value(k, v)
            setattr(a, k, type(v)(x in (True, "true", "1")) if isinstance(v, bool) else type(v)(x))
        if not a.carpeta:
            try:
                a.carpeta = str(raiz_neuroyams() / "datasets" / "expo-videos")
            except FileNotFoundError:
                pass
        return a

    def guardar(self):
        s = QSettings("NEUROYAMS", "Expo")
        for k, v in asdict(self).items():
            s.setValue(k, v)


def videos_de(carpeta: str) -> list[Path]:
    p = Path(carpeta)
    return sorted(x for x in p.iterdir() if x.suffix.lower() in EXT_VIDEO) if p.is_dir() else []


def esperados_de(carpeta: str) -> dict[str, str]:
    """`manifiesto.json` de preparar_videos_expo.py: lo que muestra cada clip según revisión manual."""
    m = Path(carpeta) / "manifiesto.json"
    try:
        return {d["clip"]: d["esperado"] for d in json.loads(m.read_text(encoding="utf-8"))}
    except (OSError, ValueError, KeyError):
        return {}


def veredicto(positivos: int, procesados: int, umbral: float) -> bool | None:
    return None if procesados == 0 else positivos / procesados >= umbral


class _Puente(QObject):
    cuadro = Signal(object, object, object)
    fin = Signal(str)


class DialogoAjustes(QDialog):
    def __init__(self, a: Ajustes, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Ajustes")
        f = QFormLayout(self)
        self.carpeta = QLineEdit(a.carpeta)
        b = QPushButton("Elegir…")
        b.clicked.connect(self._elegir)
        fila = QHBoxLayout()
        fila.addWidget(self.carpeta)
        fila.addWidget(b)
        f.addRow("Carpeta de videos", fila)
        self.puerto = QComboBox()
        self.puerto.addItem("Detectar la placa automáticamente", "auto")
        try:
            from ..transporte import detectar_puertos
            for p in detectar_puertos():
                self.puerto.addItem(f"{p.dispositivo} — {p.descripcion}", p.dispositivo)
        except Exception:  # noqa: BLE001 - sin pyserial o sin puertos: queda «auto»
            pass
        self.puerto.setCurrentIndex(max(0, self.puerto.findData(a.puerto)))
        f.addRow("Puerto de la placa", self.puerto)
        self.modelo = QComboBox()
        for k, v in MODELOS.items():
            self.modelo.addItem(v, k)
        self.modelo.setCurrentIndex(max(0, self.modelo.findData(a.modelo)))
        f.addRow("Modelo", self.modelo)
        self.motor = QComboBox()
        for k, v in MOTORES.items():
            self.motor.addItem(v, k)
        self.motor.setCurrentIndex(max(0, self.motor.findData(a.motor)))
        f.addRow("Dónde se ejecuta", self.motor)
        self.umbral = QDoubleSpinBox()
        self.umbral.setRange(0.05, 0.95)
        self.umbral.setSingleStep(0.05)
        self.umbral.setValue(a.umbral)
        f.addRow("Fracción de cuadros con persona para decir «HAY»", self.umbral)
        self.segundos = QSpinBox()
        self.segundos.setRange(1, 30)
        self.segundos.setValue(a.segundos_veredicto)
        f.addRow("Segundos que se muestra el resultado", self.segundos)
        self.repetir = QCheckBox("Volver a empezar al terminar la secuencia")
        self.repetir.setChecked(a.repetir)
        f.addRow(self.repetir)
        self.aciertos = QCheckBox("Marcar aciertos (✓/✗) si la carpeta trae manifiesto.json")
        self.aciertos.setChecked(a.mostrar_aciertos)
        f.addRow(self.aciertos)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        f.addRow(bb)

    def _elegir(self):
        d = QFileDialog.getExistingDirectory(self, "Carpeta de videos", self.carpeta.text())
        if d:
            self.carpeta.setText(d)

    def ajustes(self) -> Ajustes:
        return Ajustes(self.carpeta.text(), self.puerto.currentData(), self.modelo.currentData(),
                       self.motor.currentData(), round(self.umbral.value(), 2), self.segundos.value(),
                       self.repetir.isChecked(), self.aciertos.isChecked())


class VentanaExpo(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("NEUROYAMS — ¿Hay una persona?")
        self.resize(1280, 800)
        self.aj = Ajustes.cargar()
        self.cliente = None
        self.motor = None
        self.contrato = None
        self.clave_motor = None          # (motor, modelo, puerto) cargados
        self.bucle = None
        self.fuente = None
        self.videos: list[Path] = []
        self.i = 0
        self.pos = self.proc = 0
        self.activo = False
        self.puente = _Puente()
        self.puente.cuadro.connect(self._al_cuadro)
        self.puente.fin.connect(self._al_fin)
        self._construir()
        QShortcut(QKeySequence(Qt.Key_Space), self, self._alternar)
        QShortcut(QKeySequence(Qt.Key_F11), self, self._pantalla_completa)
        QShortcut(QKeySequence(Qt.Key_Escape), self, self.showNormal)
        self._estado_reposo()

    # ------------------------------------------------------------------ interfaz
    def _construir(self):
        central = QWidget()
        central.setStyleSheet("background:#101418; color:#eef2f5;")
        self.setCentralWidget(central)
        v = QVBoxLayout(central)
        v.setContentsMargins(24, 16, 24, 16)
        v.setSpacing(12)

        titulo = QLabel("¿Hay una persona en el video?")
        titulo.setFont(QFont("Segoe UI", 30, QFont.Bold))
        sub = QLabel("Una red neuronal dentro de un microcontrolador ESP32-S3 mira cada cuadro y decide.")
        sub.setFont(QFont("Segoe UI", 14))
        sub.setStyleSheet("color:#a9b4bd;")
        v.addWidget(titulo)
        v.addWidget(sub)

        medio = QHBoxLayout()
        self.video = QLabel()
        self.video.setAlignment(Qt.AlignCenter)
        self.video.setMinimumSize(640, 360)
        self.video.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.video.setStyleSheet("background:#000; border-radius:8px;")
        medio.addWidget(self.video, 4)
        der = QVBoxLayout()
        h = QLabel("Resultados")
        h.setFont(QFont("Segoe UI", 16, QFont.Bold))
        der.addWidget(h)
        self.lista = QListWidget()
        self.lista.setFont(QFont("Segoe UI", 13))
        self.lista.setStyleSheet("background:#182027; border:none; border-radius:8px;")
        self.lista.setFocusPolicy(Qt.NoFocus)
        self.lista.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.lista.setWordWrap(True)
        der.addWidget(self.lista)
        medio.addLayout(der, 1)
        v.addLayout(medio, 1)

        self.progreso = QLabel()
        self.progreso.setFont(QFont("Segoe UI", 14))
        v.addWidget(self.progreso)
        self.barra = QProgressBar()
        self.barra.setRange(0, 100)
        self.barra.setTextVisible(False)
        self.barra.setFixedHeight(10)
        self.barra.setStyleSheet("QProgressBar{background:#26313a;border:none;border-radius:5px;}"
                                 "QProgressBar::chunk{background:#3fa7d6;border-radius:5px;}")
        v.addWidget(self.barra)

        self.cartel = QLabel()
        self.cartel.setAlignment(Qt.AlignCenter)
        self.cartel.setFont(QFont("Segoe UI", 54, QFont.Black))
        self.cartel.setMinimumHeight(130)
        v.addWidget(self.cartel)
        self.detalle = QLabel()
        self.detalle.setAlignment(Qt.AlignCenter)
        self.detalle.setFont(QFont("Segoe UI", 15))
        self.detalle.setStyleSheet("color:#c9d2d9;")
        v.addWidget(self.detalle)

        abajo = QHBoxLayout()
        self.b_inicio = QPushButton()
        self.b_inicio.setFont(QFont("Segoe UI", 18, QFont.Bold))
        self.b_inicio.setMinimumSize(260, 60)
        self.b_inicio.clicked.connect(self._alternar)
        b_aj = QPushButton("Ajustes")
        b_aj.setFont(QFont("Segoe UI", 12))
        b_aj.setMinimumHeight(44)
        b_aj.setStyleSheet("background:#26313a; border-radius:6px; padding:0 18px;")
        b_aj.clicked.connect(self._ajustes)
        self.b_aj = b_aj
        self.estado = QLabel()
        self.estado.setFont(QFont("Segoe UI", 11))
        self.estado.setStyleSheet("color:#8b98a3;")
        self.estado.setWordWrap(True)
        abajo.addWidget(self.b_inicio)
        abajo.addWidget(b_aj)
        abajo.addSpacing(16)
        abajo.addWidget(self.estado, 1)
        v.addLayout(abajo)

    def _boton(self, texto, color):
        self.b_inicio.setText(texto)
        self.b_inicio.setStyleSheet(f"background:{color}; border-radius:8px; color:white;")

    def _cartel(self, texto, color, detalle=""):
        self.cartel.setText(texto)
        self.cartel.setStyleSheet(f"background:{color}; border-radius:12px; color:white;")
        self.detalle.setText(detalle)

    def _describir(self):
        return f"Modelo {MODELOS[self.aj.modelo]} · {MOTORES[self.aj.motor]}"

    def _estado_reposo(self):
        self.activo = False
        self._boton("▶  Empezar", VERDE)
        self.b_aj.setEnabled(True)
        n = len(videos_de(self.aj.carpeta))
        self.progreso.setText(f"{n} videos listos en la secuencia" if n else
                              "No hay videos: elija una carpeta en Ajustes")
        self.barra.setValue(0)
        self._cartel("Pulse EMPEZAR", GRIS, "Al terminar cada video aparecerá aquí si hay o no una persona.")
        self.estado.setText(self._describir())

    # ------------------------------------------------------------------ acciones
    def _ajustes(self):
        d = DialogoAjustes(self.aj, self)
        if d.exec():
            self.aj = d.ajustes()
            self.aj.guardar()
            self._estado_reposo()

    def _pantalla_completa(self):
        self.showNormal() if self.isFullScreen() else self.showFullScreen()

    def _alternar(self):
        self.detener() if self.activo or self.bucle else self.empezar()

    def empezar(self):
        self.videos = videos_de(self.aj.carpeta)
        if not self.videos:
            self._cartel("SIN VIDEOS", ROJO, "Elija en Ajustes una carpeta con videos.")
            return
        self.esperados = esperados_de(self.aj.carpeta) if self.aj.mostrar_aciertos else {}
        self.activo = True
        self.i = 0
        self.lista.clear()
        self._boton("■  Detener", ROJO)
        self.b_aj.setEnabled(False)
        self._cartel("Preparando…", GRIS, "Conectando con la placa y cargando el modelo.")
        aj = self.aj

        def preparar():
            return self._preparar_motor(aj)
        lanzar(preparar, lambda _: self._reproducir(), self._error)

    def _preparar_motor(self, aj: Ajustes):
        """En un hilo: abre la placa si hace falta y carga el modelo. Devuelve el motor."""
        clave = (aj.motor, aj.modelo, aj.puerto)
        if self.motor is not None and self.clave_motor == clave:
            return self.motor
        contrato = cargar_contrato(dir_modelos() / f"{aj.modelo}.json")
        if aj.motor == "pc":
            from ..motores import MotorTFLiteHost
            if self.motor is not None and hasattr(self.motor, "proceso"):
                self.motor.cerrar()
            m = MotorTFLiteHost()
        else:
            from ..cliente import Cliente
            from ..motores import MotorDispositivo
            from ..transporte import TransporteSerie, detectar_puertos
            if self.cliente is None or getattr(self, "_puerto", None) != aj.puerto:
                if self.cliente is not None:
                    self.cliente.cerrar()
                    self.cliente = None
                puerto = aj.puerto
                if puerto == "auto":
                    ps = [p for p in detectar_puertos() if p.es_esp32s3]
                    if not ps:
                        raise RuntimeError("No se encontró ninguna ESP32-S3 conectada por USB")
                    puerto = ps[0].dispositivo
                c = Cliente(TransporteSerie(puerto), reconectar=True)
                try:
                    c.conectar()
                except Exception:
                    c.cerrar()
                    raise
                self.cliente, self._puerto, self._puerto_real = c, aj.puerto, puerto
            m = MotorDispositivo(self.cliente, aj.motor)
        m.cargar(contrato)
        self.motor, self.contrato, self.clave_motor = m, contrato, clave
        return m

    def _reproducir(self):
        if not self.activo:
            return
        if self.i >= len(self.videos):
            self._fin_secuencia()
            return
        ruta = self.videos[self.i]
        try:
            self.fuente = FuenteVideo(ruta)
        except Exception as e:  # noqa: BLE001
            self._error(f"No se pudo abrir {ruta.name}: {e}")
            return
        self.pos = self.proc = 0
        self.total = len(self.fuente) or 0
        self._cartel("Analizando…", AZUL, "")
        self.progreso.setText(f"Video {self.i + 1} de {len(self.videos)}")
        identidad = None if self.aj.motor == "pc" else dict(self.cliente.identidad)
        self.bucle = continuo.BucleContinuo(self.fuente, self.motor, self.contrato, "observacion", identidad,
                                            al_cuadro=self.puente.cuadro.emit, al_fin=self.puente.fin.emit)
        self.bucle.iniciar()
        puerto = "" if self.aj.motor == "pc" else f" · puerto {getattr(self, '_puerto_real', '?')}"
        self.estado.setText(self._describir() + puerto)

    def _al_cuadro(self, info, imagen, res):
        if self.bucle is None:
            return
        top = clasificar(res.salida, self.contrato, k=2)
        persona = top[0]["indice"] == self.contrato.salida["indice_positivo"]
        self.proc += 1
        self.pos += persona
        if self.total:
            self.barra.setValue(min(100, round(100 * (info["cuadro"] + 1) / self.total)))
        self.video.setPixmap(pixmap(imagen).scaled(self.video.size(), Qt.KeepAspectRatio,
                                                   Qt.SmoothTransformation))
        self.detalle.setText(f"Cuadros analizados: {self.proc} · con persona: {self.pos}")
        fps = info.get("fps_media_movil")
        if fps:
            base = self.estado.text().split(" · ≈")[0]
            self.estado.setText(f"{base} · ≈{fps:.0f} cuadros por segundo")

    def _al_fin(self, motivo: str):
        b, self.bucle = self.bucle, None
        if b is not None:
            b.detener(5.0)
            err = b.estadisticas()["error"]
        else:
            err = None
        if self.fuente is not None:
            self.fuente.cerrar()
            self.fuente = None
        if not self.activo:
            return
        if err:
            self._error(err)
            return
        v = veredicto(self.pos, self.proc, self.aj.umbral)
        nombre = self.videos[self.i].name
        pct = 100 * self.pos / self.proc if self.proc else 0
        if v is None:
            self._cartel("SIN DATOS", ROJO, "No se analizó ningún cuadro de este video.")
        else:
            self._cartel("HAY PERSONA" if v else "NO HAY PERSONA", VERDE if v else GRIS,
                         f"{self.pos} de {self.proc} cuadros con persona ({pct:.0f} %)")
        marca = ""
        esp = self.esperados.get(nombre)
        if v is not None and esp in ("persona", "sin_persona"):
            marca = "  ✓" if v == (esp == "persona") else "  ✗"
        it = QListWidgetItem(f"{self.i + 1}. {'HAY PERSONA' if v else 'NO HAY PERSONA' if v is False else 'SIN DATOS'}"
                             f" ({pct:.0f} %){marca}")
        it.setForeground(Qt.green if v else Qt.lightGray)
        self.lista.addItem(it)
        self.lista.scrollToBottom()
        self.barra.setValue(100)
        self.i += 1
        QTimer.singleShot(self.aj.segundos_veredicto * 1000, self._reproducir)

    def _fin_secuencia(self):
        n = self.lista.count()
        hay = sum(1 for k in range(n) if self.lista.item(k).text().split(". ", 1)[1].startswith("HAY"))
        self._cartel("Secuencia terminada", AZUL, f"{n} videos: {hay} con persona y {n - hay} sin persona.")
        self.progreso.setText("")
        if self.aj.repetir:
            self.i = 0
            QTimer.singleShot(max(4, self.aj.segundos_veredicto) * 1000,
                              lambda: (self.lista.clear(), self._reproducir()) if self.activo else None)
        else:
            self.activo = False
            self._boton("▶  Empezar", VERDE)
            self.b_aj.setEnabled(True)

    def _error(self, msg: str):
        self.activo = False
        if self.bucle is not None:
            self.bucle.detener(5.0)
            self.bucle = None
        if self.fuente is not None:
            self.fuente.cerrar()
            self.fuente = None
        self._boton("▶  Empezar", VERDE)
        self.b_aj.setEnabled(True)
        self._cartel("ERROR", ROJO, str(msg)[:300])

    def detener(self):
        self.activo = False
        b, self.bucle = self.bucle, None
        if b is not None:
            b.detener(5.0)
        if self.fuente is not None:
            self.fuente.cerrar()
            self.fuente = None
        self._estado_reposo()

    def closeEvent(self, ev):
        self.detener()
        from PySide6.QtCore import QThreadPool
        QThreadPool.globalInstance().waitForDone(3000)
        if self.motor is not None and hasattr(self.motor, "proceso"):
            self.motor.cerrar()
        if self.cliente is not None:
            self.cliente.cerrar()
        super().closeEvent(ev)
