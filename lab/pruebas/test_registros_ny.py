"""Pruebas del lector de registros NY,1 con los registros reales del PR #68 (fixtures sin modificar)."""
import hashlib
import json
import random
import re
from pathlib import Path

import pytest

from neuroyams_lab import registros_ny as ny

FIX = Path(__file__).resolve().parents[2] / "results/runtime/mcu-arena-tflm-esp32s3/registros"
PYSERIAL = FIX / "placa-espnn__2026-12-06-pyserial-sin-reinicio.txt"
ESPFLASH = FIX / "placa-espnn__2026-12-06-reinicio-espflash-monitor.txt"
QEMU = FIX / "qemu-espnn__2026-12-06.txt"


def _esperado(ruta, tipo):
    """Líneas que empiezan por NY,1,<tipo> (equivale a grep -c) más los registros intercalados."""
    texto = ruta.read_bytes().decode("utf-8", errors="replace")
    inicio = len(re.findall(rf"^NY,1,{tipo},", texto, re.M))
    # Apariciones a mitad de línea: son registros pegados a otra línea por captura iniciada a mitad de línea.
    medio = len(re.findall(rf"(?<!^)(?<!\n)NY,1,{tipo},", texto))
    return inicio + medio


@pytest.fixture(scope="module")
def pyserial():
    return ny.leer_registro(PYSERIAL)


def test_recuentos_pyserial(pyserial):
    t = pyserial.tipos()
    # Valores de grep -c '^NY,1,<TIPO>'
    for tipo, n in {"OP": 609, "TIEMPO": 9, "SALIDA": 17, "ARENA": 12, "ASIGNACION": 42, "CABECERA": 13}.items():
        assert t[tipo] == n
    # DATOS: 25 al inicio de línea más 1 intercalado en la línea 1 (pegado tras fw_git=...-dirty).
    assert t["DATOS"] == 25 + 1
    for tipo, n in t.items():
        assert n == _esperado(PYSERIAL, tipo), tipo


@pytest.mark.parametrize("ruta", [ESPFLASH, QEMU])
def test_recuentos_otros(ruta):
    for tipo, n in ny.leer_registro(ruta).tipos().items():
        assert n == _esperado(ruta, tipo), tipo


def test_anomalia_linea1(pyserial):
    an = pyserial.anomalias()
    assert (1, "CABECERA", "truncado_por_intercalado") in an
    assert (1, "DATOS", "intercalado") in an
    assert len(an) == 2
    cab = [r for r in pyserial.por_tipo("CABECERA") if r.linea == 1][0]
    assert cab.campos["fw_git"] == "23279ebe2013-dirty"


def test_otros_sin_anomalias():
    assert ny.leer_registro(ESPFLASH).anomalias() == []
    assert ny.leer_registro(QEMU).anomalias() == []


def test_tiempo_mcunet_ciclo4(pyserial):
    f = [t for t in pyserial.tiempos() if t["modelo"] == "mcunet-in0" and t["ciclo"] == 4]
    assert len(f) == 1
    assert f[0]["us_mediana"] == 54309
    assert f[0]["ciclos_mediana"] == 13034090


@pytest.mark.parametrize("ruta", [PYSERIAL, ESPFLASH])
def test_suma_op_vs_total(ruta):
    reg = ny.leer_registro(ruta)
    totales = reg.por_tipo("OP_TOTAL")
    assert totales
    for t in totales:
        ops, comp = reg.operadores(t.campos["modelo"], t.campos["ciclo"])
        assert comp["coincide"], comp
        assert comp["n_ops"] == t.campos["operadores"]
        assert [o[0] for o in ops] == list(range(len(ops)))


def test_datos_vs_sha256(pyserial):
    """DATOS contiene el tensor de salida completo (bytes=1000 en mcunet, 2 en los demás), en fragmentos
    de hasta 128 B; su SHA-256 coincide con sha256_disp de SALIDA y de MINIMA_INVOKE. Única excepción:
    mcunet-in0 ciclo 4 del registro pyserial, donde la captura empezó a mitad de línea y faltan los
    primeros 512 B (el primer fragmento es offset=512): ahí datos() debe lanzar ValueError."""
    for ruta in (PYSERIAL, ESPFLASH):
        reg = ny.leer_registro(ruta)
        n = 0
        for r in reg.por_tipo("SALIDA") + reg.por_tipo("MINIMA_INVOKE"):
            m, c = r.campos["modelo"], r.campos["ciclo"]
            if ruta == PYSERIAL and m == "mcunet-in0" and c == 4:
                with pytest.raises(ValueError, match="falta el tramo"):
                    reg.datos(m, c)
                continue
            b = reg.datos(m, c)
            assert hashlib.sha256(b).hexdigest() == r.campos["sha256_disp"], (ruta.name, m, c)
            if r.tipo == "SALIDA":
                assert len(b) == r.campos["bytes"]
            n += 1
        assert n > 20


def test_datos_errores():
    r = ny.analizar_texto(
        "NY,1,DATOS,ciclo=1,modelo=m,offset=0,bytes=2,hex=0102\n"
        "NY,1,DATOS,ciclo=1,modelo=m,offset=4,bytes=2,hex=0304\n"
        "NY,1,DATOS,ciclo=2,modelo=m,offset=0,bytes=3,hex=0102\n"
        "NY,1,DATOS,ciclo=3,modelo=m,offset=0,bytes=2,hex=0102\n"
        "NY,1,DATOS,ciclo=3,modelo=m,offset=1,bytes=2,hex=0203\n")
    for c in (1, 2, 3, 9):
        with pytest.raises(ValueError):
            r.datos("m", c)


def test_qemu_sin_excepciones():
    reg = ny.leer_registro(QEMU)
    assert reg.registros and reg.texto
    assert reg.tipos()["MODELO"] == 3


@pytest.mark.parametrize("ruta", [PYSERIAL, ESPFLASH, QEMU])
def test_incremental_igual_a_completo(ruta):
    texto = ruta.read_bytes().decode("utf-8", errors="replace")
    completo = ny.analizar_texto(texto)
    esperado = completo.registros + completo.texto
    rng = random.Random(1234)
    lector = ny.LectorNY()
    obtenido, i = [], 0
    while i < len(texto):
        k = rng.randint(1, 300)
        obtenido += lector.alimentar(texto[i:i + k])
        i += k
    obtenido += lector.cerrar()
    # Misma secuencia exacta, en el mismo orden
    uno = ny.LectorNY()
    ref = uno.alimentar(texto) + uno.cerrar()
    assert obtenido == ref
    assert len([x for x in obtenido if isinstance(x, ny.RegistroNY)]) == len(completo.registros)
    assert sorted(map(repr, obtenido)) == sorted(map(repr, esperado))


def test_crlf_y_parcial():
    lector = ny.LectorNY()
    assert lector.alimentar("NY,1,FIN,ciclo=1\r") == []
    r = lector.alimentar("\nhola")
    assert r[0].tipo == "FIN" and r[0].crudo == "NY,1,FIN,ciclo=1"
    assert lector.cerrar()[0].texto == "hola"


def test_hex_solo_digitos_es_str():
    (r,) = ny.parsear_linea("NY,1,DATOS,ciclo=1,modelo=m,offset=0,bytes=2,hex=1234", 7)
    assert r.campos["hex"] == "1234" and isinstance(r.campos["hex"], str)
    assert r.campos["offset"] == 0 and r.linea == 7
    (r,) = ny.parsear_linea("NY,1,CABECERA,fw_git=12345678,sha256_x=0123,dir=0x3c,v=1.5,e=2e3,s=abc", 1)
    assert r.campos["fw_git"] == "12345678" and r.campos["sha256_x"] == "0123"
    assert r.campos["v"] == 1.5 and r.campos["e"] == 2000.0 and r.campos["s"] == "abc"


def test_campo_sin_igual_y_texto():
    (r,) = ny.parsear_linea("NY,1,X,a=1,roto,b=2", 3)
    assert r.campos == {"a": 1, "b": 2}
    assert r.anomalias == ["campo_sin_igual:roto"]
    (t,) = ny.parsear_linea("Failed to allocate tail memory", 4)
    assert isinstance(t, ny.LineaTexto) and t.linea == 4


@pytest.mark.parametrize("ruta", [PYSERIAL, ESPFLASH, QEMU])
def test_cli(ruta, tmp_path):
    assert ny.main([str(ruta), "--salida", str(tmp_path)]) == 0
    res = json.loads((tmp_path / "resumen.json").read_text(encoding="utf-8"))
    assert res["sha256_entrada"] == hashlib.sha256(ruta.read_bytes()).hexdigest()
    assert res["recuento_por_tipo"] == ny.leer_registro(ruta).tipos()
    for tipo in res["recuento_por_tipo"]:
        assert (tmp_path / f"{tipo}.csv").exists()
