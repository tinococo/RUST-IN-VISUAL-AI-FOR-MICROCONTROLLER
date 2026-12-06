"""Transportes de bytes: puerto serie real (pyserial) y dispositivo simulado en proceso."""
from __future__ import annotations

import random
import threading
from dataclasses import dataclass

from .simulador import DispositivoSimulado

# USB-Serial-JTAG nativo del ESP32-S3 (Espressif).
VID_ESPRESSIF = 0x303A
PID_USB_SERIAL_JTAG = 0x1001


@dataclass
class PuertoDetectado:
    dispositivo: str
    descripcion: str
    vid: int | None
    pid: int | None
    serie: str | None
    es_esp32s3: bool


def detectar_puertos() -> list[PuertoDetectado]:
    from serial.tools import list_ports
    out = []
    for p in list_ports.comports():
        out.append(PuertoDetectado(p.device, p.description or "", p.vid, p.pid,
                                   p.serial_number,
                                   p.vid == VID_ESPRESSIF and p.pid == PID_USB_SERIAL_JTAG))
    return sorted(out, key=lambda p: (not p.es_esp32s3, p.dispositivo))


def reiniciar_chip_rts(ser, pulso_s: float = 0.2):
    """Reinicia el ESP32-S3 por la línea RTS del USB-Serial-JTAG, con DTR en bajo (arranca la
    aplicación, no el bootloader).

    En Windows, usbser.sys solo envía `SET_CONTROL_LINE_STATE` cuando cambia DTR: tras cada
    cambio de RTS se reasigna DTR, como hace esptool (`esptool/reset.py`, `_setRTS`). Hasta el
    2026-12-06 el reinicio funcionaba sin esto solo porque `TransporteSerie.leer()` llamaba a
    `SetCommState` cada 50 ms, y esa llamada también enviaba el estado de las líneas.
    """
    import time
    ser.dtr = False
    ser.rts = True
    ser.dtr = False  # fuerza SET_CONTROL_LINE_STATE con RTS=1, DTR=0: EN a nivel bajo
    time.sleep(pulso_s)
    ser.rts = False
    ser.dtr = False


class Desconectado(IOError):
    pass


class EscrituraBloqueada(TimeoutError):
    """El puerto está abierto pero el dispositivo no lee: no se reconecta."""


class Transporte:
    """Interfaz mínima: escribir, leer (con timeout) y cerrar."""
    origen = "desconocido"
    nombre = ""

    def abrir(self): ...
    def escribir(self, datos: bytes): raise NotImplementedError
    def leer(self, timeout: float) -> bytes: raise NotImplementedError
    def cerrar(self): ...


class TransporteSerie(Transporte):
    """Puerto serie (USB-Serial-JTAG del ESP32-S3).

    En Windows, pyserial 3.5 llama a `SetCommState` cada vez que se asigna `timeout` con el
    puerto abierto, y usbser.sys lo traduce en transferencias de control USB
    (`SET_LINE_CODING`, `SET_CONTROL_LINE_STATE`...). Hasta el 2026-12-06, `leer()` asignaba
    el timeout en cada llamada, unas 20 veces por segundo y en paralelo con las escrituras.
    Ahora solo se reconfigura si el timeout cambia. `reconfigurar_en_lectura = True`
    reproduce el comportamiento anterior para `experimento_usb`.
    """
    origen = "esp32s3"
    reconfigurar_en_lectura = False

    def __init__(self, puerto: str, baudios: int = 115200):
        self.nombre, self.baudios, self.ser = puerto, baudios, None
        self.reconfiguraciones = 0  # asignaciones de timeout hechas por leer()

    def abrir(self):
        import serial
        s = serial.Serial()
        s.port, s.baudrate, s.timeout, s.write_timeout = self.nombre, self.baudios, 0.05, 2.0
        # Evita reiniciar la placa o dejarla en modo bootloader al abrir.
        s.dtr = False
        s.rts = False
        s.open()
        self.ser = s

    def escribir(self, datos: bytes):
        import serial
        try:
            self.ser.write(datos)
        except serial.SerialTimeoutException as e:
            # Observado el 2026-12-06 en COM12 con vision_bench.rs: si el firmware no vacía
            # la FIFO de recepción del USB-Serial-JTAG, la escritura se bloquea. No es una
            # desconexión: el puerto sigue abierto, pero nadie consume los datos.
            raise EscrituraBloqueada(
                f"escritura bloqueada en {self.nombre}: el dispositivo no consume datos "
                "(¿el firmware cargado no implementa el protocolo NEUROYAMS LAB?)") from e
        except (serial.SerialException, OSError, AttributeError) as e:
            raise Desconectado(str(e)) from e

    def leer(self, timeout: float) -> bytes:
        import serial
        try:
            if self.reconfigurar_en_lectura or self.ser.timeout != timeout:
                self.ser.timeout = timeout
                self.reconfiguraciones += 1
            primero = self.ser.read(1)
            if not primero:
                return b""
            return primero + self.ser.read(self.ser.in_waiting)
        except (serial.SerialException, OSError, AttributeError, TypeError) as e:
            raise Desconectado(str(e)) from e

    def cerrar(self):
        if self.ser is not None:
            try:
                self.ser.close()
            finally:
                self.ser = None


@dataclass
class Fallos:
    """Fallos inyectables en el simulador, con semilla registrada."""
    semilla: int = 0
    prob_bit_invertido: float = 0.0   # por bloque escrito hacia el host
    prob_ruido_texto: float = 0.0     # texto de consola intercalado
    desconectar_tras_bytes: int | None = None


class TransporteSimulado(Transporte):
    """Conecta el cliente con `DispositivoSimulado` sin hardware."""
    origen = "simulador"
    nombre = "SIMULADOR"

    def __init__(self, dispositivo: DispositivoSimulado | None = None, fallos: Fallos | None = None,
                 emitir_arranque: bool = True):
        self.disp = dispositivo or DispositivoSimulado()
        self.fallos = fallos or Fallos()
        self.rng = random.Random(self.fallos.semilla)
        self.pendiente = bytearray(self.disp.arranque if emitir_arranque else b"")
        self.cv = threading.Condition()
        self.abierto = False
        self.bytes_escritos = 0

    def abrir(self):
        self.abierto = True

    def escribir(self, datos: bytes):
        if not self.abierto:
            raise Desconectado("simulador cerrado")
        self.bytes_escritos += len(datos)
        lim = self.fallos.desconectar_tras_bytes
        if lim is not None and self.bytes_escritos > lim:
            self.abierto = False
            raise Desconectado("desconexión simulada")
        resp = bytearray(self.disp.recibir(datos))
        if resp and self.rng.random() < self.fallos.prob_bit_invertido:
            i = self.rng.randrange(len(resp))
            resp[i] ^= 1 << self.rng.randrange(8)
        if self.rng.random() < self.fallos.prob_ruido_texto:
            resp = bytearray(b"[ruido simulado] I (123) wifi: N\r\n") + resp
        with self.cv:
            self.pendiente += resp
            self.cv.notify_all()

    def leer(self, timeout: float) -> bytes:
        if not self.abierto:
            raise Desconectado("simulador cerrado")
        with self.cv:
            if not self.pendiente:
                self.cv.wait(timeout)
            datos = bytes(self.pendiente)
            self.pendiente.clear()
            return datos

    def cerrar(self):
        self.abierto = False
        with self.cv:
            self.cv.notify_all()
