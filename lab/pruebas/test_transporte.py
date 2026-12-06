"""TransporteSerie no debe reconfigurar el puerto en cada lectura (ver experimento_usb)."""
from neuroyams_lab.transporte import TransporteSerie


class SerieFalsa:
    """Imita la propiedad `timeout` de pyserial: cada asignación reconfigura el puerto."""

    def __init__(self):
        self._timeout = 0.05
        self.asignaciones = 0
        self.in_waiting = 0

    @property
    def timeout(self):
        return self._timeout

    @timeout.setter
    def timeout(self, v):
        self._timeout = v
        self.asignaciones += 1  # en Windows: SetCommState → transferencias de control USB

    def read(self, n):
        return b""


def _transporte():
    tr = TransporteSerie("COMX")
    tr.ser = SerieFalsa()
    return tr


def test_leer_con_el_mismo_timeout_no_reconfigura_el_puerto():
    tr = _transporte()
    for _ in range(100):
        tr.leer(0.05)
    assert tr.ser.asignaciones == 0
    assert tr.reconfiguraciones == 0


def test_leer_reconfigura_solo_cuando_cambia_el_timeout():
    tr = _transporte()
    tr.leer(0.2)
    tr.leer(0.2)
    tr.leer(0.05)
    assert tr.ser.asignaciones == 2


def test_modo_experimental_reproduce_el_comportamiento_anterior():
    tr = _transporte()
    tr.reconfigurar_en_lectura = True
    for _ in range(10):
        tr.leer(0.05)
    assert tr.ser.asignaciones == 10
    assert tr.reconfiguraciones == 10


def test_clasificador_reconoce_los_paquetes_de_control_usb():
    from neuroyams_lab.experimento_usb import clasificar_prefijo, crc16_usb
    # Ejemplo del diario de la etapa 1: «4e59 0111 0000 c7d3 1800» llegó como esto
    assert crc16_usb(bytes.fromhex("2120000000000700")) == 0xD25F
    assert clasificar_prefijo(bytes.fromhex("21200000000007005fd2042e")) == (
        "SETUP SET_LINE_CODING (bmRequestType=0x21)", 10)
    assert clasificar_prefijo(bytes.fromhex("a121000000000700477286ea"))[0].startswith(
        "SETUP GET_LINE_CODING")
    assert clasificar_prefijo(bytes.fromhex("21220000000000007e222bd4"))[0].startswith(
        "SETUP SET_CONTROL_LINE_STATE")
    assert clasificar_prefijo(bytes.fromhex("80250000000008 63c4 d641".replace(" ", ""))) == (
        "DATOS line coding 9600 baudios", 9)
    assert clasificar_prefijo(bytes.fromhex("0000817de9b41d5af5c6a389"))[1] == 2
    # Una cabecera NEUROYAMS intacta no es un paquete de control
    assert clasificar_prefijo(bytes.fromhex("4e5901110000c7d318000000")) == (None, 0)
