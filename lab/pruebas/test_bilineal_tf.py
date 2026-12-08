"""`redimension: "bilineal_tf"` frente a referencias guardadas de TF 2.15.1 (sin TensorFlow aquí).

El fixture `fixtures/bilineal_tf.npz` lo genera `generar_fixture_bilineal_tf.py` con imágenes
sintéticas (nunca con personas).
"""
from pathlib import Path

import numpy as np
import pytest

from neuroyams_lab.modelos import cargar_registro
from neuroyams_lab.preprocesado import preprocesar, redimension_bilineal_tf

FIXTURE = Path(__file__).parent / "fixtures" / "bilineal_tf.npz"


@pytest.fixture(scope="module")
def ref():
    return np.load(FIXTURE, allow_pickle=False)


@pytest.fixture(scope="module")
def registro():
    return {c.id: c for c in cargar_registro()}


def test_fixture_declara_la_version_de_tf(ref):
    assert str(ref["tensorflow"]) == "2.15.1"


@pytest.mark.parametrize("i", range(6))
def test_redimension_identica_a_tf_float32(ref, i):
    H, W = (int(v) for v in ref[f"rz{i}_tam"])
    r = redimension_bilineal_tf(ref[f"rz{i}_entrada"], H, W)
    assert r.dtype == np.float32 and r.shape == (H, W, 3)
    assert np.array_equal(r, ref[f"rz{i}_salida"])     # bit a bit, sin tolerancia


@pytest.mark.parametrize("id_", ["wv-apighetti", "colabnas-k2-c3"])
def test_tensor_final_identico_a_tf(ref, registro, id_):
    t, pasos = preprocesar(ref["img_modelos"], registro[id_])
    esperado = ref[f"tensor_{id_}"]
    assert t.dtype == esperado.dtype and t.shape == esperado.shape
    assert np.array_equal(t, esperado)
    assert any(p["paso"] == "cuantizacion" and p["aritmetica"] == "float32" for p in pasos)


def test_apighetti_trunca_255_a_254(ref, registro):
    """Escala 1,0000001: 255/escala < 255 y el cast a uint8 de test.py trunca, así que 255 pasa a 254
    (la referencia de TF del fixture coincide, ver `test_tensor_final_identico_a_tf`)."""
    img = np.full((50, 50, 3), 255, np.uint8)
    t, _ = preprocesar(img, registro["wv-apighetti"])
    assert set(np.unique(t)) == {254}
    t2, _ = preprocesar(img, registro["colabnas-k2-c3"])   # escala 1,0 exacta
    assert set(np.unique(t2)) == {255}


def test_tamano_igual_es_la_identidad_en_float(ref):
    a = ref["rz4_entrada"]
    assert np.array_equal(redimension_bilineal_tf(a, *a.shape[:2]), a.astype(np.float32))


def test_bilineal_tf_exige_aritmetica_float32(registro):
    c = registro["wv-samy"]
    original = dict(c.entrada)
    try:
        c.entrada.pop("aritmetica")
        with pytest.raises(ValueError, match="float32"):
            preprocesar(np.zeros((10, 10, 3), np.uint8), c)
    finally:
        c.entrada.clear()
        c.entrada.update(original)


def test_los_contratos_antiguos_no_cambian(registro):
    """Sin `aritmetica`, el camino float64 de siempre (MCUNet: p - 128 entero)."""
    c = registro["mcunet-in0"]
    img = np.random.default_rng(1).integers(0, 256, (54, 54, 3), dtype=np.uint8)
    t, _ = preprocesar(img, c)
    assert t.dtype == np.int8 and "aritmetica" not in c.entrada


def test_nanou_redimensiona_con_pillow_y_normaliza_despues(ref, registro):
    """Nano-U: Pillow BILINEAR a 80x60 sobre uint8 (fetch.py) y luego /255 y (x-0,5)/0,5 en float32.
    La equivalencia con los tensores oficiales se verificó fuera de pytest con las 181 imágenes de
    TinyAgri (docs/lab/preprocesado-modelos.md §4.2), porque el dataset no está en el repositorio."""
    from PIL import Image
    c = registro["nanou-tinyagri"]
    img = ref["img_modelos"]
    t, pasos = preprocesar(img, c)
    nombres = [p["paso"] for p in pasos]
    assert nombres.index("redimension") < nombres.index("normalizacion_previa") < nombres.index("normalizacion")
    x = np.asarray(Image.fromarray(img).resize((80, 60), Image.BILINEAR)).astype(np.float32)
    x = (x / np.float32(255.0) - np.float32(0.5)) / np.float32(0.5)
    e = c.entrada
    q = np.clip(np.rint(x / np.float32(e["escala"])) + e["punto_cero"], -128, 127).astype(np.int8)
    assert np.array_equal(t[0], q)
