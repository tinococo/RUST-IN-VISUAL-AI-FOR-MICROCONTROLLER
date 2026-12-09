"""Fixtures de entrada y salida de referencia para el firmware tflm-esp-nn-arena.

Uso (en .tflite-venv, TensorFlow 2.15):
    python -I scripts/vision/fixtures_mcu_arena.py

Reutiliza `referencia()` de analizar_tflite.py: intérprete de TFLite en host,
un hilo, kernels de referencia (BUILTIN_REF), entrada int8 pseudoaleatoria de
rango completo con numpy.random.default_rng(0). Es el mismo método con el que
se generaron las fixtures de results/modelos/tinyai-tflite-auditado/<modelo>/fixtures.

- person-detect-tflm no tiene fixture previa: se escribe en
  results/runtime/mcu-arena-tflm-esp32s3/fixtures/person-detect-tflm/fixtures.
- person_detect.tflite (SHA-256 808cfdfc…) no carga en tf.lite.Interpreter: 14
  sesgos INT32 1-D con cuantización por canal (una escala por elemento) declaran
  quantized_dimension=3, que no existe en un tensor 1-D. Para la referencia de
  host se repara una copia temporal igual que scripts/vision/prepare_person_detect.py
  (ese campo a 0, la única dimensión; resultado SHA-256 77cac99d…). Ni las escalas
  ni los datos cambian, y los kernels int8 de convolución usan el sesgo int32 tal
  cual. El firmware embebe el modelo original sin reparar.
- mcunet-in0 y micronets-vww2-oficial se regeneran en un directorio temporal
  y se comprueba que coinciden byte a byte con las fixtures ya publicadas.
"""
import hashlib
import json
import sys
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
from analizar_tflite import referencia  # noqa: E402
from arena_tflm_esp_nn import rutas_modelos  # noqa: E402

RAIZ = AQUI.parents[1]
DESTINO = RAIZ / "results/runtime/mcu-arena-tflm-esp32s3/fixtures"
PREVIAS = {"mcunet-in0", "micronets-vww2-oficial"}


PD_ORIGINAL = "808cfdfc0cf3a6fa6f6fa26bfa379ea97c16d5db7334637766e39c3408502e9d"
PD_REPARADO = "77cac99d46416295fc3ec9cf752dec8e0c8aafd9421475da6c86439aee22e1c4"
PD_INDICES = (33, 36, 40, 44, 48, 52, 56, 60, 64, 68, 72, 76, 80, 84)


def reparar_person_detect(ruta, destino):
    """Copia de prepare_person_detect.py:35-48; además comprueba una escala por elemento."""
    import struct
    from tensorflow.lite.python import schema_py_generated as s
    raw = bytearray(Path(ruta).read_bytes())
    assert hashlib.sha256(raw).hexdigest() == PD_ORIGINAL
    grafo = s.Model.GetRootAsModel(raw, 0).Subgraphs(0)
    posiciones = set()
    for idx in PD_INDICES:
        t = grafo.Tensors(idx)
        q = t.Quantization()
        assert t.ShapeLength() == 1 and t.Type() == s.TensorType.INT32
        assert q.QuantizedDimension() == 3 and q.ScaleLength() == t.Shape(0) == q.ZeroPointLength()
        off = q._tab.Offset(16)
        assert off != 0
        posiciones.add(q._tab.Pos + off)
    for pos in posiciones:
        struct.pack_into("<i", raw, pos, 0)
    assert hashlib.sha256(raw).hexdigest() == PD_REPARADO
    destino.write_bytes(raw)
    return destino


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    rutas = rutas_modelos()
    informe = {}
    for nombre in ["mcunet-in0", "micronets-vww2-oficial", "person-detect-tflm"]:
        ruta = rutas[nombre]
        if nombre in PREVIAS:
            with tempfile.TemporaryDirectory() as tmp:
                d = Path(tmp)
                referencia(ruta, d)
                previa = RAIZ / "results/modelos/tinyai-tflite-auditado" / nombre / "fixtures"
                iguales = all((d / "fixtures" / f).read_bytes() == (previa / f).read_bytes()
                              for f in ("entrada.bin", "salida_tflite.bin"))
                informe[nombre] = dict(origen=f"results/modelos/tinyai-tflite-auditado/{nombre}/fixtures",
                                       regenerada_coincide=iguales,
                                       sha256_entrada=sha(previa / "entrada.bin"),
                                       sha256_salida=sha(previa / "salida_tflite.bin"))
        else:
            d = DESTINO / nombre
            d.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory() as tmp:
                referencia(reparar_person_detect(ruta, Path(tmp) / "person_detect_reparado.tflite"), d)
            informe[nombre] = dict(origen=f"results/runtime/mcu-arena-tflm-esp32s3/fixtures/{nombre}/fixtures",
                                   regenerada_coincide=None,
                                   sha256_entrada=sha(d / "fixtures/entrada.bin"),
                                   sha256_salida=sha(d / "fixtures/salida_tflite.bin"),
                                   sha256_modelo_host=PD_REPARADO,
                                   nota="referencia calculada con la copia reparada (quantized_dimension 3->0 en 14 sesgos INT32 1-D por canal)")
        informe[nombre]["sha256_modelo"] = sha(Path(ruta))
    import tensorflow as tf
    import numpy as np
    informe["_metodo"] = dict(
        funcion="scripts/vision/analizar_tflite.py:referencia",
        interprete="tf.lite.Interpreter(num_threads=1, OpResolverType.BUILTIN_REF)",
        entrada="numpy.random.default_rng(0).integers(min, max, endpoint=True) con la forma y el dtype de la entrada",
        tensorflow=tf.__version__, numpy=np.__version__)
    DESTINO.mkdir(parents=True, exist_ok=True)
    (DESTINO / "fixtures.json").write_text(json.dumps(informe, indent=2, ensure_ascii=False) + "\n",
                                           encoding="utf-8")
    print(json.dumps(informe, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
