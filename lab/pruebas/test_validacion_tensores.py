"""El CLI de validación por tensores, con el motor host (ensayo en seco)."""
import csv
import json

import pytest

from neuroyams_lab import validacion_tensores as vt
from neuroyams_lab.rutas import tflite_disponible

pytestmark = pytest.mark.skipif(
    not tflite_disponible() or not (vt.DIR_TENSORES / "SHA256SUMS").is_file(),
    reason="faltan TFLite del host o los tensores de referencia")


def test_cli_motor_host_todo_identico(tmp_path):
    rc = vt.principal(["--motor-host", "--salida", str(tmp_path), "--modelos", "wv-samy", "colabnas-k2-c3"])
    assert rc == 0
    filas = list(csv.DictReader(open(tmp_path / "validacion-tensores.csv", encoding="utf-8")))
    assert len(filas) == 16 and all(f["identica"] == "True" and f["bytes_distintos"] == "0" for f in filas)
    assert len(list(csv.DictReader(open(tmp_path / "resumen.csv", encoding="utf-8")))) == 2
    prov = json.loads((tmp_path / "procedencia.json").read_text(encoding="utf-8"))
    assert prov["todo_identico"] and prov["puerto_o_host"].startswith("motor host")


def test_diferencia_da_codigo_1(tmp_path, monkeypatch):
    orig = vt.casos_wv_colabnas

    def alterado(*a, **k):
        casos = orig(*a, **k)
        casos[0]["referencia"] = bytes(b ^ 1 for b in casos[0]["referencia"])
        return casos
    monkeypatch.setattr(vt, "casos_wv_colabnas", alterado)
    assert vt.principal(["--motor-host", "--salida", str(tmp_path), "--modelos", "wv-samy"]) == 1
