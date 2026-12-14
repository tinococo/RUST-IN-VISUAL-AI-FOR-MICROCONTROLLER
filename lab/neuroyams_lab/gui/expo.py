"""Modo expo: una ventana simple que analiza una secuencia de videos y, al terminar cada uno,
dice en grande «HAY PERSONA» o «NO HAY PERSONA».

- Cada video de la carpeta elegida se reproduce a su ritmo real. Cada cuadro que alcanza a
  procesarse se clasifica en la ESP32-S3 (o en el PC, si se elige) con uno de los modelos del
  artículo, usando el mismo bucle continuo que el LAB (`continuo.BucleContinuo`).
- El veredicto de un video es «HAY PERSONA» si al menos `umbral` de los cuadros procesados
  salieron con persona.
- Por defecto compara C++ y Rust: cada cuadro se clasifica dos veces en la misma placa, primero
  con TFLM + ESP-NN (C++) y luego con el motor Rust optimizado, y se muestran lado a lado el
  veredicto de cada uno y cuánto tardó la red en el chip (CCOUNT, sin el USB).
- Solo hay dos botones a la vista: Empezar/Detener y Ajustes. Barra espaciadora: empezar o
  detener; F11: pantalla completa.
- No se guarda ninguna imagen.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
from PySide6.QtCore import QObject, QSettings, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QKeySequence, QPainter, QShortcut
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox,
                               QFileDialog, QFormLayout, QFrame, QHBoxLayout, QLabel, QLineEdit,
                               QListWidget, QListWidgetItem, QMainWindow, QProgressBar,
                               QPushButton, QSizePolicy, QSpinBox, QVBoxLayout, QWidget)

from .. import continuo
from ..comparacion import clasificar
from ..fuentes import FuenteVideo
from ..modelos import cargar_contrato
from ..preprocesado import preprocesar
from ..rutas import dir_modelos, raiz_neuroyams
from .utilidades import lanzar, pixmap

# WV-Anas-Benalla acertó 17 de 18 clips de la secuencia de Commons (herramientas/probar_videos_expo.py)
MODELOS = {"wv-anas-benalla": "WV-Anas-Benalla", "wv-benx13": "WV-Benx13", "colabnas-k2-c3": "ColabNAS-k2-c3"}
MOTORES = {"comparar": "C++ y Rust lado a lado (ESP32-S3)", "rust-optimizado": "Rust optimizado (ESP32-S3)", "tflm-esp-nn": "C++ TFLM + ESP-NN (ESP32-S3)",
           "rust-equivalente": "Rust equivalente (ESP32-S3)", "pc": "PC, sin placa"}


def _dec(x: float, n: int = 2) -> str:
    """Número con n decimales y coma decimal."""
    return f"{x:.{n}f}".replace(".", ",")


EXT_VIDEO = {".mp4", ".avi", ".mov", ".mkv", ".webm", ".ogv"}
VERDE, GRIS, AZUL, ROJO = "#1b8a3c", "#4a5560", "#1f5f9e", "#a32020"


@dataclass
class Ajustes:
    carpeta: str = ""
    puerto: str = "auto"
    modelo: str = "wv-anas-benalla"
    motor: str = "comparar"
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
        if s.value("version", 1) in (1, "1"):   # ajustes de antes de la comparación: pasa a comparar
            a.motor = "comparar"
        if a.motor not in MOTORES:
            a.motor = "comparar"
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
        s.setValue("version", 2)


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


def ms_en_chip(res, cpu_mhz) -> float | None:
    """Duración del Invoke() medida por la placa con CCOUNT (mediana), en ms; sin el USB."""
    ciclos = (res.extra or {}).get("ciclos_motor")
    if not ciclos or not cpu_mhz:
        return None
    return float(np.median(ciclos)) / (cpu_mhz * 1e3)


def imagen_de_entrada(x) -> np.ndarray | None:
    """El tensor que recibe la red, como imagen RGB uint8 para mostrarlo (int8 → +128)."""
    if x is None:
        return None
    a = np.asarray(x)
    a = a.reshape(a.shape[-3:]) if a.ndim >= 3 else a
    if a.dtype == np.int8:
        a = (a.astype(np.int16) + 128).astype(np.uint8)
    elif a.dtype != np.uint8:
        f = a.astype(np.float64)
        a = np.clip((f - f.min()) / max(f.max() - f.min(), 1e-9) * 255, 0, 255).astype(np.uint8)
    if a.ndim == 2:
        a = a[..., None]
    if a.shape[-1] == 1:
        a = np.repeat(a, 3, axis=-1)
    return np.ascontiguousarray(a[..., :3])


class MotorComparado:
    """Clasifica cada cuadro dos veces en la misma placa: con C++ (TFLM + ESP-NN) y con Rust.

    La placa ejecuta un motor a la vez, así que antes de cada inferencia se vuelve a enviar
    CONFIGURAR con el motor que toca. Devuelve el resultado de Rust con los dos en
    `extra["comparacion"]`.
    """
    nombre = "C++ y Rust"
    PAR = {"tflm-esp-nn": "C++", "rust-optimizado": "Rust"}

    def __init__(self, cliente):
        from ..motores import MotorDispositivo
        self.motores = {k: MotorDispositivo(cliente, k) for k in self.PAR}

    def cargar(self, contrato):
        for m in self.motores.values():
            m.cargar(contrato)

    def inferir(self, x, modo, repeticiones=1):
        res = {}
        for k, m in self.motores.items():
            m._configurado = None          # el otro motor dejó la placa configurada para sí
            res[k] = m.inferir(x, modo, repeticiones)
        r = res["rust-optimizado"]
        r.extra = dict(r.extra or {}, comparacion=res, entrada=x)
        return r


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
        self.seq = {k: [] for k in MotorComparado.PAR}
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
        sub = QLabel()
        self.sub = sub
        sub.setFont(QFont("Segoe UI", 14))
        sub.setStyleSheet("color:#a9b4bd;")
        v.addWidget(titulo)
        v.addWidget(sub)

        medio = QHBoxLayout()
        medio.setSpacing(12)
        self.videos_w = {}
        for k, nombre in (("tflm-esp-nn", "C++  ·  TFLM + ESP-NN"), ("rust-optimizado", "Rust  ·  optimizado")):
            col = QWidget()
            vc = QVBoxLayout(col)
            vc.setContentsMargins(0, 0, 0, 0)
            vc.setSpacing(4)
            cab = QLabel(nombre)
            cab.setFont(QFont("Segoe UI", 16, QFont.Bold))
            vid = QLabel()
            vid.setAlignment(Qt.AlignCenter)
            vid.setMinimumSize(400, 260)
            vid.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
            vid.setStyleSheet("background:#000; border-radius:8px;")
            vc.addWidget(cab)
            vc.addWidget(vid, 1)
            medio.addWidget(col, 3)
            self.videos_w[k] = (col, cab, vid)
        der = QVBoxLayout()
        h = QLabel("Resultados")
        h.setFont(QFont("Segoe UI", 16, QFont.Bold))
        der.addWidget(h)
        self.lista = QListWidget()
        self.lista.setMinimumWidth(250)
        self.lista.setFont(QFont("Segoe UI", 12))
        self.lista.setStyleSheet("background:#182027; border:none; border-radius:8px;")
        self.lista.setFocusPolicy(Qt.NoFocus)
        self.lista.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.lista.setWordWrap(True)
        der.addWidget(self.lista)
        medio.addLayout(der, 1)
        self.video = self.videos_w["rust-optimizado"][2]   # el único video cuando no se compara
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
        # Comparación: una tarjeta por lenguaje, con su veredicto y su tiempo en el chip
        self.tarjetas = QWidget()
        ht = QHBoxLayout(self.tarjetas)
        ht.setContentsMargins(0, 0, 0, 0)
        ht.setSpacing(16)
        self.t = {}
        for k, titulo_t in (("tflm-esp-nn", "C++  ·  TFLM + ESP-NN"), ("rust-optimizado", "Rust  ·  optimizado")):
            fr = QFrame()
            vt = QVBoxLayout(fr)
            vt.setContentsMargins(16, 10, 16, 12)
            vt.setSpacing(2)
            cab = QLabel(titulo_t)
            cab.setAlignment(Qt.AlignCenter)
            cab.setFont(QFont("Segoe UI", 18, QFont.Bold))
            ver = QLabel()
            ver.setAlignment(Qt.AlignCenter)
            ver.setFont(QFont("Segoe UI", 38, QFont.Black))
            tiempo = QLabel()
            tiempo.setAlignment(Qt.AlignCenter)
            tiempo.setFont(QFont("Segoe UI", 16))
            for w in (cab, ver, tiempo):
                w.setStyleSheet("background:transparent; color:white;")
                vt.addWidget(w)
            ht.addWidget(fr, 1)
            self.t[k] = (fr, ver, tiempo)
        self.tarjetas.setVisible(False)
        v.addWidget(self.tarjetas)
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

    @property
    def comparando(self) -> bool:
        return self.aj.motor == "comparar"

    def _cartel(self, texto, color, detalle=""):
        self.cartel.setText(texto)
        self.cartel.setStyleSheet(f"background:{color}; border-radius:12px; color:white;")
        self.detalle.setText(detalle)
        self.cartel.setVisible(True)
        self.tarjetas.setVisible(False)

    def _tarjeta(self, k, texto, color, tiempo=""):
        fr, ver, t = self.t[k]
        fr.setStyleSheet(f"QFrame{{background:{color}; border-radius:12px;}}")
        ver.setText(texto)
        t.setText(tiempo)

    def _mostrar_tarjetas(self, detalle=""):
        self.cartel.setVisible(False)
        self.tarjetas.setVisible(True)
        self.detalle.setText(detalle)

    def _pintar(self, vid: QLabel, imagen, entrada, prob: float | None, persona: bool, ms: float | None,
                n: int, donde: str = "en el chip"):
        """Cuadro del video con, abajo a la izquierda, lo que la red ve y decide en este cuadro."""
        pm = pixmap(imagen).scaled(vid.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        lado = max(70, min(150, pm.height() // 3))
        ancho_txt = max(150, int(lado * 1.35))
        m = 8
        x0, y0 = m, pm.height() - lado - 2 * m - 22
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 185))
        p.drawRoundedRect(x0 - 4, y0 - 4, lado + ancho_txt + 24, lado + 34, 8, 8)
        ent = imagen_de_entrada(entrada)
        if ent is not None:
            p.drawPixmap(x0 + 4, y0 + 22, pixmap(ent).scaled(lado, lado, Qt.IgnoreAspectRatio,
                                                             Qt.FastTransformation))
        f = QFont("Segoe UI", 9)
        p.setFont(f)
        p.setPen(QColor("#c9d2d9"))
        tam = "" if ent is None else f" ({ent.shape[1]}×{ent.shape[0]})"
        p.drawText(x0 + 4, y0 + 14, f"Lo que ve la red{tam}")
        tx = x0 + lado + 14
        f.setPointSize(13)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor("#4cd97b" if persona else "#e6ebef"))
        p.drawText(tx, y0 + 44, "PERSONA" if persona else "NADIE")
        if prob is not None:      # barra con la probabilidad de «persona»
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#33414c"))
            p.drawRect(tx, y0 + 54, ancho_txt, 12)
            p.setBrush(QColor("#4cd97b" if persona else "#8b98a3"))
            p.drawRect(tx, y0 + 54, int(ancho_txt * max(0.0, min(1.0, prob))), 12)
            f.setPointSize(10)
            f.setBold(False)
            p.setFont(f)
            p.setPen(QColor("#e6ebef"))
            p.drawText(tx, y0 + 84, f"persona: {100 * prob:.0f} %")
        f.setPointSize(10)
        f.setBold(False)
        p.setFont(f)
        p.setPen(QColor("#e6ebef"))
        if ms is not None:
            p.drawText(tx, y0 + 104, f"{ms:.1f} ms {donde}")
        p.setPen(QColor("#8b98a3"))
        p.drawText(tx, y0 + 124, f"cuadro {n + 1}")
        p.end()
        vid.setPixmap(pm)

    @staticmethod
    def _txt_ms(lista):
        return f"la red tarda {_dec(float(np.median(lista)))} ms por cuadro en el chip" if lista else ""

    @staticmethod
    def _comparacion_txt(c, r) -> str:
        """Velocidad real medida en el chip: las dos medianas, la diferencia en % y el cociente."""
        if not (c and r):
            return ""
        mc, mr = float(np.median(c)), float(np.median(r))
        cifras = f"C++ {_dec(mc)} ms · Rust {_dec(mr)} ms"
        if mc == mr:
            return f"{cifras} → tardaron lo mismo"
        rapido, lento, ml, mra = ("Rust", "C++", mc, mr) if mr < mc else ("C++", "Rust", mr, mc)
        return (f"{cifras} → {rapido} fue {_dec(100 * (ml - mra) / ml, 1)} % más rápido que {lento}"
                f" ({_dec(ml / mra)}×)")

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
        self.videos_w["tflm-esp-nn"][0].setVisible(self.comparando)
        self.videos_w["rust-optimizado"][1].setText(
            "Rust  ·  optimizado" if self.comparando else MOTORES[self.aj.motor])
        for _, _, vid in self.videos_w.values():
            vid.clear()
        self.sub.setText("La misma red neuronal, programada en C++ y en Rust, corre en un microcontrolador "
                         "ESP32-S3 y mira cada cuadro." if self.comparando else
                         "Una red neuronal dentro de un microcontrolador ESP32-S3 mira cada cuadro y decide.")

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
        self.seq = {k: [] for k in MotorComparado.PAR}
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
            m = MotorComparado(self.cliente) if aj.motor == "comparar" else MotorDispositivo(self.cliente, aj.motor)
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
        self.cmp = {k: {"pos": 0, "ms": []} for k in MotorComparado.PAR}
        self.coinciden = 0
        self.total = len(self.fuente) or 0
        if self.comparando:
            for k in MotorComparado.PAR:
                self._tarjeta(k, "Analizando…", AZUL)
            self._mostrar_tarjetas("")
        else:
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
        positivo = self.contrato.salida["indice_positivo"]
        persona = clasificar(res.salida, self.contrato, k=1)[0]["indice"] == positivo
        self.proc += 1
        self.pos += persona
        comp = (res.extra or {}).get("comparacion")
        entrada = (res.extra or {}).get("entrada")
        if entrada is None:
            try:
                entrada = preprocesar(imagen, self.contrato)[0]
            except Exception:  # noqa: BLE001 - solo es para mostrar
                entrada = None
        cpu = (self.cliente.identidad or {}).get("cpu_mhz") if self.cliente is not None else None

        def prob_persona(salida):
            return next(t["probabilidad"] for t in clasificar(salida, self.contrato, k=99)
                        if t["indice"] == positivo)
        if comp:
            votos = []
            for k, rk in comp.items():
                pk = clasificar(rk.salida, self.contrato, k=1)[0]["indice"] == positivo
                votos.append(pk)
                self.cmp[k]["pos"] += pk
                ms = ms_en_chip(rk, cpu)
                if ms is not None:
                    self.cmp[k]["ms"].append(ms)
                self._tarjeta(k, "Analizando…", AZUL, self._txt_ms(self.cmp[k]["ms"]))
                self._pintar(self.videos_w[k][2], imagen, entrada, prob_persona(rk.salida), pk, ms,
                             info["cuadro"])
            self.coinciden += len(set(votos)) == 1
        else:
            ms = ms_en_chip(res, cpu) if self.aj.motor != "pc" else info.get("host_inferencia_ms")
            self._pintar(self.video, imagen, entrada, prob_persona(res.salida), persona, ms, info["cuadro"],
                         "en el PC" if self.aj.motor == "pc" else "en el chip")
        if self.total:
            self.barra.setValue(min(100, round(100 * (info["cuadro"] + 1) / self.total)))
        if comp:
            self.detalle.setText(f"Cuadros analizados: {self.proc} · "
                                 + self._comparacion_txt(self.cmp["tflm-esp-nn"]["ms"],
                                                         self.cmp["rust-optimizado"]["ms"]))
        else:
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
        elif self.comparando:
            for k, d in self.cmp.items():
                vk = veredicto(d["pos"], self.proc, self.aj.umbral)
                self._tarjeta(k, "HAY PERSONA" if vk else "NO HAY PERSONA", VERDE if vk else GRIS,
                              self._txt_ms(d["ms"]))
                self.seq[k].extend(d["ms"])
            c, r = self.cmp["tflm-esp-nn"]["ms"], self.cmp["rust-optimizado"]["ms"]
            self._mostrar_tarjetas(f"C++ y Rust dieron la misma respuesta en {self.coinciden} de {self.proc} "
                                   f"cuadros · {self._comparacion_txt(c, r)}")
        else:
            self._cartel("HAY PERSONA" if v else "NO HAY PERSONA", VERDE if v else GRIS,
                         f"{self.pos} de {self.proc} cuadros con persona ({pct:.0f} %)")
        marca = ""
        esp = self.esperados.get(nombre)
        if v is not None and esp in ("persona", "sin_persona"):
            marca = "  ✓" if v == (esp == "persona") else "  ✗"
        tiempos = ""
        if self.comparando and v is not None:
            c, r = self.cmp["tflm-esp-nn"]["ms"], self.cmp["rust-optimizado"]["ms"]
            if c and r:
                tiempos = f" · C++ {np.median(c):.0f} ms · Rust {np.median(r):.0f} ms"
        it = QListWidgetItem(f"{self.i + 1}. {'HAY PERSONA' if v else 'NO HAY PERSONA' if v is False else 'SIN DATOS'}"
                             f"{tiempos if tiempos else f' ({pct:.0f} %)'}{marca}")
        it.setForeground(Qt.green if v else Qt.lightGray)
        self.lista.addItem(it)
        self.lista.scrollToBottom()
        self.barra.setValue(100)
        self.i += 1
        QTimer.singleShot(self.aj.segundos_veredicto * 1000, self._reproducir)

    def _fin_secuencia(self):
        n = self.lista.count()
        hay = sum(1 for k in range(n) if self.lista.item(k).text().split(". ", 1)[1].startswith("HAY"))
        extra = ""
        if self.comparando:
            extra = " · " + self._comparacion_txt(self.seq["tflm-esp-nn"], self.seq["rust-optimizado"])
        self._cartel("Secuencia terminada", AZUL, f"{n} videos: {hay} con persona y {n - hay} sin persona{extra}.")
        self.seq = {k: [] for k in MotorComparado.PAR}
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
