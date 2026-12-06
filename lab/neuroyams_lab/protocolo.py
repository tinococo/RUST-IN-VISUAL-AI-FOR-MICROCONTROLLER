"""Protocolo binario de NEUROYAMS LAB, versión 1.

Implementación de referencia de `docs/lab/protocolo-usb.md`. El simulador y el
firmware deben producir exactamente las mismas tramas; los vectores de
`pruebas/fixtures/tramas-v1.json` fijan esa compatibilidad.
"""
from __future__ import annotations

import enum
import json
import struct
import time
import zlib
from dataclasses import dataclass, field
from typing import Iterator

INICIO = b"NY"
VERSION = 1
MAX_CARGA = 16384
# Cabecera tras `inicio`: version, tipo, banderas, reservado, sesion, secuencia, timestamp_us, longitud.
_CABECERA = struct.Struct("<BBBBHIQI")
TAM_CABECERA = 2 + _CABECERA.size  # 24 bytes
TAM_CRC = 4
TIMEOUT_TRAMA_S = 0.25


class Tipo(enum.IntEnum):
    HOLA = 0x01
    PING = 0x02
    CONFIGURAR = 0x03
    ACK = 0x04
    REINICIAR_SESION = 0x05
    TENSOR_INICIO = 0x10
    TENSOR_FRAGMENTO = 0x11
    TENSOR_FIN = 0x12
    INFERIR = 0x20
    TELEMETRIA_PEDIR = 0x30
    SUMIDERO = 0x31
    ECO = 0x32
    LOG = 0x40
    ERROR = 0x7F
    IDENTIDAD = 0x81
    PONG = 0x82
    TENSOR_RECIBIDO = 0x92
    RESULTADO = 0xA0
    TELEMETRIA = 0xB0
    ECO_RESPUESTA = 0xB2


class Bandera(enum.IntFlag):
    NINGUNA = 0
    REQUIERE_ACK = 1 << 0
    RESPUESTA = 1 << 1
    ERROR = 1 << 2
    SIMULADO = 1 << 3


TIPOS_JSON = {
    Tipo.HOLA, Tipo.CONFIGURAR, Tipo.ACK, Tipo.ERROR, Tipo.IDENTIDAD, Tipo.TENSOR_INICIO,
    Tipo.TENSOR_RECIBIDO, Tipo.INFERIR, Tipo.RESULTADO, Tipo.TELEMETRIA,
}


def crc32(datos: bytes, inicial: int = 0) -> int:
    """CRC-32 IEEE 802.3 (igual a `zlib.crc32`). `crc32(b"123456789") == 0xCBF43926`."""
    return zlib.crc32(datos, inicial) & 0xFFFFFFFF


def ahora_us() -> int:
    return time.time_ns() // 1000


@dataclass
class Trama:
    tipo: int
    carga: bytes = b""
    banderas: int = 0
    sesion: int = 0
    secuencia: int = 0
    timestamp_us: int = 0
    version: int = VERSION

    @property
    def simulada(self) -> bool:
        return bool(self.banderas & Bandera.SIMULADO)

    def json(self) -> dict:
        return json.loads(self.carga.decode("utf-8"))

    def nombre_tipo(self) -> str:
        try:
            return Tipo(self.tipo).name
        except ValueError:
            return f"0x{self.tipo:02X}"


def codificar(t: Trama) -> bytes:
    if len(t.carga) > MAX_CARGA:
        raise ValueError(f"carga de {len(t.carga)} B > MAX_CARGA={MAX_CARGA}")
    cuerpo = _CABECERA.pack(t.version, t.tipo, t.banderas, 0, t.sesion & 0xFFFF,
                            t.secuencia & 0xFFFFFFFF, t.timestamp_us & 0xFFFFFFFFFFFFFFFF,
                            len(t.carga)) + t.carga
    return INICIO + cuerpo + struct.pack("<I", crc32(cuerpo))


def carga_json(obj: dict) -> bytes:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


# Cargas binarias de los fragmentos de tensor.
def carga_fragmento(id_tensor: int, desplazamiento: int, datos: bytes) -> bytes:
    return struct.pack("<II", id_tensor, desplazamiento) + datos


def leer_fragmento(carga: bytes) -> tuple[int, int, bytes]:
    id_tensor, desp = struct.unpack_from("<II", carga)
    return id_tensor, desp, carga[8:]


def carga_fin(id_tensor: int) -> bytes:
    return struct.pack("<I", id_tensor)


@dataclass
class Evento:
    """Resultado del decodificador: una trama válida o texto de consola."""
    trama: Trama | None = None
    consola: bytes = b""


@dataclass
class Estadisticas:
    tramas: int = 0
    errores_crc: int = 0
    cabeceras_invalidas: int = 0
    # Líneas de texto «NY,» (registros NY,1 del firmware de medición de 1chan, PR #68): empiezan
    # por el inicio de trama pero el tercer byte es ',' (0x2C), que nunca es una versión válida.
    # Se entregan como consola y se cuentan aparte para no inflar cabeceras_invalidas, que
    # mide la corrupción del enlace (propuesta de 1chan, PR #71).
    textos_ny: int = 0
    timeouts: int = 0
    bytes_consola: int = 0
    perdidas: int = 0
    ultima_secuencia: int | None = None


@dataclass
class Decodificador:
    """Decodificador incremental con resincronización (sección 2.2 del protocolo).

    Todo byte que no pertenece a una trama válida se devuelve como consola: nada se
    descarta en silencio.
    """
    buf: bytearray = field(default_factory=bytearray)
    stats: Estadisticas = field(default_factory=Estadisticas)
    _desde: float | None = None

    def alimentar(self, datos: bytes, t: float | None = None) -> Iterator[Evento]:
        t = time.monotonic() if t is None else t
        self.buf += datos
        yield from self._procesar(t)

    def vencer(self, t: float | None = None) -> Iterator[Evento]:
        """Aplica el timeout de trama incompleta (250 ms)."""
        t = time.monotonic() if t is None else t
        if self._desde is not None and t - self._desde >= TIMEOUT_TRAMA_S and self.buf:
            self.stats.timeouts += 1
            yield from self._descartar_uno()
            self._desde = None
            yield from self._procesar(t)

    def _descartar_uno(self) -> Iterator[Evento]:
        self.stats.bytes_consola += 1
        b = bytes(self.buf[:1])
        del self.buf[:1]
        yield Evento(consola=b)

    def _procesar(self, t: float) -> Iterator[Evento]:
        while self.buf:
            i = self.buf.find(INICIO)
            if i < 0:
                # Conservar un posible primer byte de `inicio` al final.
                corte = len(self.buf) - 1 if self.buf[-1:] == INICIO[:1] else len(self.buf)
                if corte:
                    self.stats.bytes_consola += corte
                    yield Evento(consola=bytes(self.buf[:corte]))
                    del self.buf[:corte]
                self._desde = t if self.buf else None
                return
            if i:
                self.stats.bytes_consola += i
                yield Evento(consola=bytes(self.buf[:i]))
                del self.buf[:i]
            if len(self.buf) >= 3 and self.buf[2] == 0x2C:
                self.stats.textos_ny += 1
                self.stats.bytes_consola += 2
                yield Evento(consola=bytes(self.buf[:2]))
                del self.buf[:2]
                continue
            if len(self.buf) < TAM_CABECERA:
                self._desde = self._desde or t
                return
            ver, tipo, band, res, ses, sec, ts, n = _CABECERA.unpack_from(self.buf, 2)
            if ver != VERSION or res != 0 or n > MAX_CARGA:
                self.stats.cabeceras_invalidas += 1
                yield from self._descartar_uno()
                continue
            total = TAM_CABECERA + n + TAM_CRC
            if len(self.buf) < total:
                self._desde = self._desde or t
                return
            cuerpo = bytes(self.buf[2:TAM_CABECERA + n])
            (crc,) = struct.unpack_from("<I", self.buf, TAM_CABECERA + n)
            if crc != crc32(cuerpo):
                self.stats.errores_crc += 1
                yield from self._descartar_uno()
                continue
            del self.buf[:total]
            self._desde = None
            u = self.stats.ultima_secuencia
            if u is not None and sec > u + 1:
                self.stats.perdidas += sec - u - 1
            self.stats.ultima_secuencia = sec
            self.stats.tramas += 1
            yield Evento(trama=Trama(tipo, cuerpo[TAM_CABECERA - 2:], band, ses, sec, ts, ver))


class Emisor:
    """Numera las tramas de un extremo (secuencia y timestamp)."""

    def __init__(self, sesion: int = 0, banderas_fijas: int = 0, reloj_us=ahora_us):
        self.sesion = sesion
        self.secuencia = 0
        self.banderas_fijas = banderas_fijas
        self.reloj_us = reloj_us

    def trama(self, tipo: int, carga: bytes = b"", banderas: int = 0) -> tuple[Trama, bytes]:
        t = Trama(int(tipo), carga, int(banderas) | self.banderas_fijas, self.sesion,
                  self.secuencia, self.reloj_us())
        self.secuencia += 1
        return t, codificar(t)


# Registro crudo (sección 7): [u8 sentido][u64 timestamp_us][u32 n][n bytes].
TX, RX = 0, 1
_REG = struct.Struct("<BQI")


def registro_crudo(sentido: int, datos: bytes, t_us: int | None = None) -> bytes:
    return _REG.pack(sentido, ahora_us() if t_us is None else t_us, len(datos)) + datos


def leer_registro_crudo(contenido: bytes) -> Iterator[tuple[int, int, bytes]]:
    i = 0
    while i + _REG.size <= len(contenido):
        s, t, n = _REG.unpack_from(contenido, i)
        i += _REG.size
        yield s, t, contenido[i:i + n]
        i += n
