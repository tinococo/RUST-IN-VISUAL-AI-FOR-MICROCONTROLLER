"""Carrera C++ contra Rust con un dispositivo simulado (sin hardware, sin puertos COM).

Los ciclos son sintéticos: se comprueba la lógica (orden alterno, ms, razón, salidas idénticas,
CSV y CLI), no ninguna medición.
"""
import csv
import json

import numpy as np
import pytest

from dispositivo_carrera import DispositivoCarrera
from neuroyams_lab import carrera as ca
from neuroyams_lab.cliente import Cliente
from neuroyams_lab.fuentes import FuenteImagen, FuenteVideo
from neuroyams_lab.modelos import cargar_registro
from neuroyams_lab.transporte import TransporteSimulado
from test_continuo import video_sintetico

ID = "wv-benx13"


@pytest.fixture(scope="module")
def contrato():
    c = next((c for c in cargar_registro() if c.id == ID), None)
    if c is None or not c.sha256:
        pytest.skip(f"el registro no tiene {ID}")
    return c


def cliente_con(contrato, **kw):
    disp = DispositivoCarrera([contrato], **kw)
    c = Cliente(TransporteSimulado(disp), reconectar=False)
    c.conectar()
    return c, disp


@pytest.fixture
def banco(contrato):
    c, disp = cliente_con(contrato)
    yield c, disp
    c.cerrar()


def imagen(k=0, h=64, w=64):
    return np.random.default_rng(k).integers(0, 256, (h, w, 3), dtype=np.uint8)


def test_motores_ofrecidos_y_aviso(contrato, banco):
    cl, _ = banco
    assert ca.motores_ofrecidos(cl.identidad, contrato) == {ca.MOTOR_CPP: None, ca.MOTOR_RUST: None}
    assert ca.contratos_de_carrera([contrato], cl.identidad) == [contrato]
    assert ca.aviso_motores(cl.identidad, contrato) is None
    # un dispositivo sin Rust: el motivo se dice con claridad
    c2, _ = cliente_con(contrato, motores=("tflm-esp-nn",))
    try:
        est = ca.motores_ofrecidos(c2.identidad, contrato)
        assert est[ca.MOTOR_CPP] is None and "rust-optimizado" in est[ca.MOTOR_RUST]
        assert "Rust optimizado" in ca.aviso_motores(c2.identidad, contrato)
        assert ca.contratos_de_carrera([contrato], c2.identidad) == []
        with pytest.raises(ValueError, match="No se puede hacer la carrera"):
            ca.Carrera(c2, contrato).verificar()
    finally:
        c2.cerrar()
    assert "sin modelo" in ca.motores_ofrecidos(cl.identidad, None)[ca.MOTOR_CPP]


def test_medir_alterna_orden_convierte_ciclos_y_compara_bytes(contrato, banco):
    cl, disp = banco
    car = ca.Carrera(cl, contrato, permitir_supuesto=True)
    car.verificar()
    cuadros = ca.correr_carrera(car, (imagen(k) for k in range(4)))
    assert [c.orden for c in cuadros] == [ca.MOTORES, ca.MOTORES[::-1], ca.MOTORES, ca.MOTORES[::-1]]
    c = cuadros[0]
    assert c.ciclos == {ca.MOTOR_CPP: 240_000, ca.MOTOR_RUST: 180_000}
    assert c.ms[ca.MOTOR_CPP] == pytest.approx(1.0) and c.ms[ca.MOTOR_RUST] == pytest.approx(0.75)
    assert all(x.identicas for x in cuadros) and c.sintetico and c.origen == "simulador"
    # C,R | R,C | C,R | R,C: un CONFIGURAR inicial y uno por cada cambio de motor (1 por cuadro)
    assert car.n_cambios_motor == 1 + len(cuadros)
    assert disp.configuraciones == car.n_cambios_motor
    assert car.n_cambios_motor < 2 * len(cuadros)
    r = ca.resumen_carrera(cuadros)
    assert r["razon_cpp_sobre_rust"] == pytest.approx(1.0 / 0.75)
    assert r["texto_razon"] == "Rust ×1,33 más rápido que C++"
    assert r["texto_identicas"] == "salidas idénticas: 4/4"
    assert r["fps"][ca.MOTOR_CPP] == pytest.approx(1000.0) and r["fps"][ca.MOTOR_RUST] == pytest.approx(1333.333, rel=1e-4)
    assert r["acumulado_ms"][ca.MOTOR_RUST] == pytest.approx(3.0)
    # el tiempo USB es el del PC y va aparte: no se confunde con los ms de placa
    assert r["usb_mediana_ms"][ca.MOTOR_CPP] is not None


def test_salidas_distintas_se_detectan_y_rust_mas_lento(contrato):
    cl, _ = cliente_con(contrato, rust_difiere=True, ciclos={"tflm-esp-nn": 100_000, "rust-optimizado": 200_000})
    try:
        car = ca.Carrera(cl, contrato, True)
        cuadros = ca.correr_carrera(car, (imagen(k) for k in range(3)))
    finally:
        cl.cerrar()
    assert not any(c.identicas for c in cuadros)
    r = ca.resumen_carrera(cuadros)
    assert r["texto_identicas"] == "salidas idénticas: 0/3"
    assert r["texto_razon"] == "Rust ×2,00 más lento que C++"


def test_linea_de_tiempo_al_ritmo_medido(contrato, banco):
    cl, _ = banco
    cuadros = ca.correr_carrera(ca.Carrera(cl, contrato, True), (imagen(k) for k in range(5)))
    fc, fr = ca.finales_de_cuadro(cuadros, ca.MOTOR_CPP), ca.finales_de_cuadro(cuadros, ca.MOTOR_RUST)
    assert fc == pytest.approx([1, 2, 3, 4, 5]) and fr == pytest.approx([.75, 1.5, 2.25, 3, 3.75])
    # a t = 2,2 ms el panel C++ muestra el cuadro 2 y el de Rust ya el 2 (índice) / en 3,0 el de Rust pasa al 4
    assert ca.cuadro_en(0.0, fc) == 0 and ca.cuadro_en(2.2, fc) == 2 and ca.cuadro_en(2.2, fr) == 2
    assert ca.cuadro_en(3.0, fr) == 4 and ca.cuadro_en(99, fc) == 4


def test_cuadro_sin_ciclos_no_inventa_tiempos(contrato):
    c = ca.CuadroCarrera(0, ca.MOTORES, {m: None for m in ca.MOTORES}, {m: None for m in ca.MOTORES},
                         {m: None for m in ca.MOTORES}, {m: np.zeros(2, np.uint8) for m in ca.MOTORES},
                         {m: {"texto": "x"} for m in ca.MOTORES}, True)
    r = ca.resumen_carrera([c])
    assert r["mediana_ms"] == {ca.MOTOR_CPP: None, ca.MOTOR_RUST: None} and r["fps"][ca.MOTOR_CPP] is None
    assert "no disponible" in r["texto_razon"]
    with pytest.raises(ValueError):
        ca.finales_de_cuadro([c], ca.MOTOR_CPP)


def test_texto_resultado():
    assert ca.texto_resultado({"etiqueta": "persona", "probabilidad": 0.9731}) == "persona 97,3 %"
    assert ca.texto_resultado({"texto": "tensor"}) == "tensor"


def test_inspeccion_por_capas(contrato, banco):
    cl, _ = banco
    car = ca.Carrera(cl, contrato, True)
    p = ca.inspeccionar(car, imagen(3))
    assert p["entrada_modelo"].shape == (48, 48, 3) and p["identicas"]
    assert [f["operador"] for f in p["filas"][ca.MOTOR_CPP]] == ["CONV_2D", "DEPTHWISE_CONV_2D", "FULLY_CONNECTED"]
    assert len(p["filas"][ca.MOTOR_RUST]) == 2 and p["alineadas"] is False     # Rust fusiona pasos
    assert p["filas"][ca.MOTOR_CPP][0]["ms"] == pytest.approx(240_000 / 3 / 240e3)
    assert p["invoke_ms"][ca.MOTOR_RUST] == pytest.approx(0.75) and p["origen"] == "simulador"
    assert ca.filas_capas(None, 240) == [] and ca.filas_capas([{"operador": "A", "ciclos": 5}], None)[0]["ms"] is None


def test_fuentes_de_imagenes(tmp_path):
    ruta = video_sintetico(tmp_path / "v.avi", n=12, fps=25)
    f = FuenteVideo(ruta)
    assert len(list(ca.imagenes_de_fuente(f, 100))) == 12
    assert len(list(ca.imagenes_de_fuente(f, 100, cada=3))) == 4     # se reinicia al inicio y salta cuadros
    assert len(list(ca.imagenes_de_fuente(f, 5))) == 5
    f.cerrar()
    import cv2
    png = tmp_path / "a.png"
    cv2.imwrite(str(png), imagen(1, 20, 30))
    assert len(list(ca.imagenes_de_fuente(FuenteImagen(png), 7))) == 7


def test_guardar_csv_y_manifiesto(contrato, banco, tmp_path):
    cl, _ = banco
    car = ca.Carrera(cl, contrato, True)
    cuadros = ca.correr_carrera(car, (imagen(k) for k in range(3)))
    ruta = ca.guardar_carrera(tmp_path / "c", cuadros, car, {"fuente": {"tipo": "imagen"}})
    filas = list(csv.DictReader(open(ruta, encoding="utf-8")))
    assert list(filas[0]) == ca.COLUMNAS_CSV and len(filas) == 3
    assert filas[0]["ciclos_cpp"] == "240000.0" and filas[0]["identicas"] == "1"
    assert filas[0]["salida_cpp_hex"] == filas[0]["salida_rust_hex"] and filas[1]["orden"] == "rust-optimizado>tflm-esp-nn"
    m = json.loads((tmp_path / "c" / "manifiesto-carrera.json").read_text(encoding="utf-8"))
    assert m["imagenes_guardadas"] is False and m["modelo"]["id"] == ID and m["resumen"]["identicas"] == 3
    assert not list((tmp_path / "c").glob("*.png"))
    assert ca.dir_carrera(tmp_path, "esp32s3").parent == tmp_path / "esp32s3" / "carrera"


def test_cli_con_dispositivo_simulado(contrato, tmp_path, capsys):
    video = video_sintetico(tmp_path / "v.avi", n=8, fps=25)

    def fabrica(puerto, dir_sesion):
        assert puerto == "COMX"
        return Cliente(TransporteSimulado(DispositivoCarrera([contrato])), dir_sesion=dir_sesion, reconectar=False)
    rc = ca.principal(["--puerto", "COMX", "--video", str(video), "--modelo", ID, "--salida", str(tmp_path / "s"),
                       "--permitir-supuesto"], fabrica_cliente=fabrica)
    out = capsys.readouterr().out
    assert rc == 0 and "Rust ×1,33 más rápido" in out and "salidas idénticas: 8/8" in out and "SIMULADO" in out
    assert len(list(csv.DictReader(open(tmp_path / "s" / "carrera.csv", encoding="utf-8")))) == 8


def test_cli_sin_motor_rust_falla_con_mensaje(contrato, tmp_path, capsys):
    video = video_sintetico(tmp_path / "v.avi", n=3, fps=25)
    rc = ca.principal(["--puerto", "COMX", "--video", str(video), "--modelo", ID, "--salida", str(tmp_path / "s"),
                       "--permitir-supuesto"],
                      fabrica_cliente=lambda p, d: Cliente(TransporteSimulado(
                          DispositivoCarrera([contrato], motores=("tflm-esp-nn",))), reconectar=False))
    assert rc == 1 and "rust-optimizado" in capsys.readouterr().err
    assert ca.principal(["--puerto", "X", "--video", str(video), "--modelo", "no-existe",
                         "--salida", str(tmp_path)]) == 2
