import json
import random
from pathlib import Path

import numpy as np
import pytest

from neuroyams_lab import protocolo as P
from neuroyams_lab.cliente import Cliente, ErrorDispositivo
from neuroyams_lab.simulador import DispositivoSimulado, motor_estadisticas
from neuroyams_lab.transporte import Desconectado, Fallos, TransporteSimulado

FIX = json.loads((Path(__file__).parent / "fixtures" / "tramas-v1.json").read_text("utf-8"))


def test_crc_valor_de_comprobacion():
    assert P.crc32(b"123456789") == 0xCBF43926
    assert FIX["crc32_123456789"] == "cbf43926"


@pytest.mark.parametrize("caso", FIX["casos"], ids=lambda c: c["nombre"])
def test_vectores_codificar_y_decodificar(caso):
    t = P.Trama(caso["tipo"], bytes.fromhex(caso["carga_hex"]), caso["banderas"], caso["sesion"],
                caso["secuencia"], caso["timestamp_us"])
    assert P.codificar(t).hex() == caso["trama_hex"]
    ev = list(P.Decodificador().alimentar(bytes.fromhex(caso["trama_hex"])))
    assert len(ev) == 1 and ev[0].trama == t


def test_resincronizacion_con_ruido_y_crc_corrupto():
    rng = random.Random(1)
    tramas = [P.Trama(P.Tipo.ECO, rng.randbytes(rng.randrange(0, 300)), 0, 1, i, i) for i in range(50)]
    flujo, esperado, texto = bytearray(), [], bytearray()
    for i, t in enumerate(tramas):
        ruido = b"I (12) boot: NY ruido N" if i % 7 == 0 else b""
        flujo += ruido
        texto += ruido
        b = bytearray(P.codificar(t))
        if i % 11 == 5:  # corromper un bit de la carga o del CRC
            b[-1] ^= 0x10
        else:
            esperado.append(t)
        flujo += b
    dec = P.Decodificador()
    recibidas, consola = [], bytearray()
    for k in range(0, len(flujo), 13):  # alimentar en trozos arbitrarios
        for ev in dec.alimentar(bytes(flujo[k:k + 13]), t=0.0):
            if ev.trama:
                recibidas.append(ev.trama)
            consola += ev.consola
    assert recibidas == esperado
    assert dec.stats.errores_crc == sum(1 for i in range(50) if i % 11 == 5)
    # Cada trama corrupta deja un hueco de secuencia, salvo la última (49): no la sigue ninguna.
    assert dec.stats.perdidas == dec.stats.errores_crc - 1
    # El texto intercalado llega íntegro a la consola: nada se descarta en silencio.
    assert bytes(consola).count(b"I (12) boot: ") == sum(1 for i in range(50) if i % 7 == 0)


def test_timeout_de_trama_incompleta():
    dec = P.Decodificador()
    b = P.codificar(P.Trama(P.Tipo.PING, b"x" * 10))
    assert list(dec.alimentar(b[:15], t=0.0)) == []
    ev = list(dec.vencer(t=0.3))
    assert ev and ev[0].consola == b"N" and dec.stats.timeouts == 1


def test_carga_maxima():
    with pytest.raises(ValueError):
        P.codificar(P.Trama(P.Tipo.ECO, b"\0" * (P.MAX_CARGA + 1)))


@pytest.fixture
def cliente(tmp_path):
    c = Cliente(TransporteSimulado(), dir_sesion=tmp_path, reconectar=False)
    ident = c.conectar()
    assert ident["origen"] == "simulador" and ident["simulado"]
    yield c
    c.cerrar()


def test_sesion_completa_en_simulador(cliente, tmp_path):
    assert cliente.ping(b"hola") >= 0
    x = np.random.default_rng(0).integers(-128, 128, (1, 96, 96, 3), dtype=np.int8)
    i = cliente.enviar_tensor(x, escala=0.5, punto_cero=-1)
    r, meta, y = cliente.inferir(i, repeticiones=3)
    assert r["simulado"] and r["sintetico"] and r["origen"] == "simulador"
    assert np.array_equal(y, x) and meta["crc_correcto"] and meta["escala"] == 0.5
    cliente.configurar("inspeccion", "estadisticas")
    r, _, y = cliente.inferir(i)
    assert np.array_equal(y, motor_estadisticas(x, "int8"))
    tel = cliente.telemetria()
    assert tel["simulado"] and tel["errores_crc"] == 0
    filas = cliente.medir_enlace((64, 4096), repeticiones=3)
    assert all(f["simulado"] for f in filas)
    with pytest.raises(ErrorDispositivo):
        cliente.configurar("benchmark", "motor_inexistente")
    # Registro crudo: se puede reprocesar sin el dispositivo.
    regs = list(P.leer_registro_crudo((tmp_path / "comunicacion.bin").read_bytes()))
    rx = b"".join(d for s, _, d in regs if s == P.RX)
    tramas = [e.trama for e in P.Decodificador().alimentar(rx) if e.trama]
    assert tramas and all(t.simulada for t in tramas)
    assert "simulador listo" in (tmp_path / "consola.log").read_text("utf-8")


def test_bits_invertidos_se_detectan(tmp_path):
    c = Cliente(TransporteSimulado(fallos=Fallos(semilla=3, prob_bit_invertido=1.0)),
                reconectar=False)
    with pytest.raises(TimeoutError):
        c.conectar(timeout=0.5)
    assert c.dec.stats.errores_crc + c.dec.stats.cabeceras_invalidas >= 1
    c.cerrar()


def test_desconexion_falla_las_peticiones():
    c = Cliente(TransporteSimulado(fallos=Fallos(desconectar_tras_bytes=200)), reconectar=False)
    c.conectar()
    with pytest.raises((Desconectado, TimeoutError)):
        for _ in range(20):
            c.ping(b"x" * 64)
    c.cerrar()


def test_escritura_bloqueada_no_es_desconexion(monkeypatch):
    """Comportamiento observado en COM12 con un firmware que no lee el puerto."""
    import serial
    from neuroyams_lab.transporte import EscrituraBloqueada, TransporteSerie

    class SerieFalsa:
        def write(self, datos):
            raise serial.SerialTimeoutException("Write timeout")

    t = TransporteSerie("COM_FALSO")
    t.ser = SerieFalsa()
    with pytest.raises(EscrituraBloqueada) as e:
        t.escribir(b"NY")
    assert not isinstance(e.value, Desconectado) and "no consume datos" in str(e.value)


CRLF = bytes([13, 10])


def test_lineas_ny_de_texto_no_cuentan_como_cabeceras_invalidas():
    from neuroyams_lab.protocolo import Decodificador, Emisor, Tipo
    _, trama = Emisor(7).trama(Tipo.PING, b"x")
    texto = b"NY,1,SALIDA,mcunet-in0,identica=1" + CRLF + b"NY,1,OP,0,CONV_2D,123" + CRLF
    d = Decodificador()
    ev = list(d.alimentar(texto + trama))
    consola = b"".join(e.consola for e in ev if e.trama is None)
    tramas = [e.trama for e in ev if e.trama is not None]
    assert consola == texto and len(tramas) == 1 and tramas[0].carga == b"x"
    assert d.stats.textos_ny == 2 and d.stats.cabeceras_invalidas == 0
