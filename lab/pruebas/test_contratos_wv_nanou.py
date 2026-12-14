"""Carga y coherencia de los 11 contratos de ColabNAS, Wake Vision y Nano-U."""
import numpy as np
import pytest

from neuroyams_lab.modelos import cargar_registro
from neuroyams_lab.rutas import tflite_disponible

# Modelos de la Fase II validados en el LAB con los tres motores (2026-12-09, PR #88).
VALIDADOS_LAB = {"colabnas-k2-c3", "wv-anas-benalla", "wv-benx13"}
IDS = ["colabnas-k2-c3", "colabnas-k4-c5", "colabnas-k8-c5", "wv-anas-benalla", "wv-apighetti",
       "wv-benx13", "wv-mohammad-hallaq", "wv-samy", "wv-ymac", "nanou-tinyagri", "nanou-botanicgarden"]
ARCHIVOS = {
    "colabnas-k2-c3": "Wake_Vision/model_zoo/wv_quality_k_2_c_3.tflite",
    "colabnas-k4-c5": "Wake_Vision/model_zoo/wv_quality_k_4_c_5.tflite",
    "colabnas-k8-c5": "Wake_Vision/model_zoo/wv_quality_k_8_c_5.tflite",
    "wv-anas-benalla": "Wake_Vision/model_zoo/wv_quality_anas_benalla.tflite",
    "wv-apighetti": "Wake_Vision/model_zoo/wv_quality_apighetti.tflite",
    "wv-benx13": "Wake_Vision/model_zoo/wv_quality_benx13.tflite",
    "wv-mohammad-hallaq": "Wake_Vision/model_zoo/wv_quality_mohammad_hallaq.tflite",
    "wv-samy": "Wake_Vision/model_zoo/wv_quality_samy.tflite",
    "wv-ymac": "Wake_Vision/model_zoo/wv_quality_ymac.tflite",
    "nanou-tinyagri": "Nano-U/models/TinyAgri/nanou.tflite",
    "nanou-botanicgarden": "Nano-U/models/BotanicGarden/nanou.tflite"}


@pytest.fixture(scope="module")
def reg():
    return {c.id: c for c in cargar_registro()}


def test_se_cargan_los_11_contratos(reg):
    assert set(IDS) <= set(reg)
    for i in IDS:
        assert reg[i].ruta == "upstream/" + ARCHIVOS[i]


@pytest.mark.parametrize("id_", IDS)
def test_coherencia_del_contrato(reg, id_):
    c = reg[id_]
    e, s = c.entrada, c.salida
    assert e["bytes"] == int(np.prod(e["forma"])) and s["bytes"] == int(np.prod(s["forma"]))
    esperado = "bilineal_pil" if id_.startswith("nanou-") else "bilineal_tf"
    assert e["redimension"] == esperado and e["aritmetica"] == "float32"
    assert e["estado_preprocesado"] != "hipotesis"
    assert "test.py" in e["normalizacion_origen"] or "evaluar_nanou_tinyagri.py" in e["normalizacion_origen"]
    if c.presente:
        assert c.hash_coincide is True


@pytest.mark.parametrize("id_", IDS)
def test_validacion_separa_medicion_lab_y_semantica(reg, id_):
    v = reg[id_].validacion
    assert v["numerica"]["pr"] == 79 and v["numerica"]["commit_integracion"] == "5d1a5c6"
    assert "tflm-esp-nn-arena" in v["numerica"]["firmware"]
    assert v["numerica"]["f1"]["identicos"] == v["numerica"]["f1"]["validos"] > 0
    if id_ in VALIDADOS_LAB:
        # Validados con el firmware del LAB B3-v2 (PR #88) y revalidados con B3-v5 (2026-12-14): los tres motores y su evidencia.
        assert v["lab"]["estado"] == "validado"
        assert v["lab"]["motores_validados"] == ["tflm-esp-nn", "rust-equivalente", "rust-optimizado"]
        assert len(v["lab"]["imagen_referencia_sha256"]) == 64
        assert v["semantica"]["estado"] == "parcial"
    else:
        assert v["lab"]["estado"] == "pendiente" and v["semantica"]["estado"] == "pendiente"


def test_tipos_de_salida_y_etiquetas(reg):
    for i in ("colabnas-k2-c3", "wv-benx13", "wv-ymac"):
        s = reg[i].salida
        assert s["tipo"] == "clasificacion" and s["forma"] == [1, 2]
        assert s["etiquetas"] == ["no_person", "person"] and s["indice_positivo"] == 1
    assert reg["colabnas-k2-c3"].salida["softmax"] is True and reg["wv-ymac"].salida["softmax"] is False
    a = reg["wv-apighetti"].salida
    assert a["tipo"] == "binaria_umbral" and a["forma"] == [1, 1] and a["umbral"] == 0.5
    assert a["etiquetas"] == ["no_person", "person"]
    for i in ("nanou-tinyagri", "nanou-botanicgarden"):
        s = reg[i].salida
        assert s["tipo"] == "segmentacion" and s["forma"] == [1, 60, 80, 1]
        assert reg[i].entrada["forma"] == [1, 60, 80, 3] and reg[i].entrada["dtype"] == "int8"


def test_exactitud_181_solo_en_tinyagri(reg):
    n = reg["nanou-tinyagri"].validacion["numerica"]
    assert n["exactitud_181_imagenes"]["imagenes"] == 181
    assert "exactitud_181_imagenes" not in reg["nanou-botanicgarden"].validacion["numerica"]


@pytest.mark.skipif(not tflite_disponible(), reason="falta .tflite-venv")
def test_el_contrato_coincide_con_el_tflite(reg):
    """Forma, dtype, escala y punto cero se releen del archivo con TF 2.15.1."""
    from neuroyams_lab.tflite_host import ProcesoTFLite
    p = ProcesoTFLite()
    try:
        for i in IDS:
            c = reg[i]
            if not c.presente:
                continue
            g = p.cargar(c.ruta_absoluta)
            t = {x["indice"]: x for x in g["tensores"]}
            ti, ts = t[g["entradas"][0]], t[g["salidas"][0]]
            for lado, tens in ((c.entrada, ti), (c.salida, ts)):
                assert lado["forma"] == tens["forma"] and lado["dtype"] == tens["dtype"]
                assert lado["escala"] == tens["escalas"][0] and lado["punto_cero"] == tens["puntos_cero"][0]
    finally:
        p.cerrar()
