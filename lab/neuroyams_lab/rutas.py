"""Resolución de rutas del entorno NEUROYAMS-LAB (fuera del repositorio)."""
from __future__ import annotations

import os
from pathlib import Path


def raiz_neuroyams() -> Path:
    """Raíz de NEUROYAMS-LAB: `NEUROYAMS_LAB_RAIZ` o el primer ancestro con `upstream/`."""
    env = os.environ.get("NEUROYAMS_LAB_RAIZ")
    if env:
        return Path(env).resolve()
    p = Path(__file__).resolve()
    for anc in p.parents:
        if (anc / "upstream").is_dir():
            return anc
    raise FileNotFoundError("No se encontró la raíz de NEUROYAMS-LAB (defina NEUROYAMS_LAB_RAIZ)")


def python_tflite() -> Path:
    """Intérprete de `.tflite-venv` (TensorFlow); se usa sin modificarlo."""
    nombre = "Scripts/python.exe" if os.name == "nt" else "bin/python"
    return raiz_neuroyams() / ".tflite-venv" / nombre


def tflite_disponible() -> bool:
    try:
        return python_tflite().is_file()
    except FileNotFoundError:
        return False


def dir_modelos() -> Path:
    return Path(__file__).resolve().parents[1] / "modelos"


def dir_ejecuciones() -> Path:
    """Almacén de ejecuciones; `NEUROYAMS_LAB_EJECUCIONES` lo redirige (pruebas)."""
    env = os.environ.get("NEUROYAMS_LAB_EJECUCIONES")
    return Path(env) if env else raiz_neuroyams() / "lab-ejecuciones"
