"""Evolución del motor Rust optimizado frente a C++ (TFLM + ESP-NN), con las medidas de la placa del repositorio.

Lee los resultados del arnés de la Fase III (`results/fases/fase3/<carpeta>/resumen.csv`) de cada versión de los
kernels Rust y el perfil por etapas de la DEPTHWISE (`perfil_dw_etapas.csv`). No mide nada: muestra lo que ya se
midió en la placa, con la carpeta de origen de cada cifra. Los milisegundos son `ciclos_mediana / cpu_mhz`.
"""
from __future__ import annotations

import csv
import json
from dataclasses import dataclass, field
from pathlib import Path

MOTOR_CPP = "tflm-esp-nn"
MOTOR_RUST = "rust-optimizado"
MODELOS = ("colabnas-k2-c3", "wv-anas-benalla", "wv-benx13")
NOMBRE_MODELO = {"colabnas-k2-c3": "ColabNAS-k2-c3", "wv-anas-benalla": "WV-Anas-Benalla", "wv-benx13": "WV-Benx13"}

# (etiqueta, carpeta de results/fases/fase3, qué cambió). En orden; la última es la actual.
VERSIONES = (
    ("v2", "2026-12-09-v2-arranque1", "ACCX con ventanas no alineadas y DEPTHWISE con anillo de filas"),
    ("v3", "2026-12-14-v3-arranque1", "recuantización por tesela, canal a canal, sin corrección con ReLU"),
    ("v4", "2026-12-14-v4-arranque1", "recuantización con dos salidas intercaladas"),
    ("v5", "2026-12-14-v5-arranque1", "DEPTHWISE con copia PIE, recuantización desde QACC y MAC desenrollada; "
                                      "CONV 1×1 por canal de salida, en tubería y por parejas"),
)
CARPETA_PERFIL = "2026-12-14-v5-arranque1"

# Etapas del perfil de la DEPTHWISE (v5): (variante en el CSV, texto). En la v5 el desempaquetado va dentro de la
# recuantización.
ETAPAS = (("filas", "Copia de filas"), ("mac", "MAC + volcado"), ("recuant", "Desempaquetado + recuantización"))


def dir_fase3() -> Path:
    return Path(__file__).resolve().parents[2] / "results" / "fases" / "fase3"


@dataclass
class Medida:
    ciclos: float
    cpu_mhz: float

    @property
    def ms(self) -> float:
        return self.ciclos / (self.cpu_mhz * 1e3)


@dataclass
class Evolucion:
    # modelo -> versión -> medida de Rust
    rust: dict[str, dict[str, Medida]] = field(default_factory=dict)
    # modelo -> medida de C++ (de la versión más reciente con dato)
    cpp: dict[str, Medida] = field(default_factory=dict)
    # versiones con datos, en orden
    versiones: list[str] = field(default_factory=list)
    # capa -> etapa -> ciclos por salida; y capa -> total
    perfil: dict[str, dict[str, float]] = field(default_factory=dict)
    perfil_total: dict[str, float] = field(default_factory=dict)
    perfil_igual: bool | None = None
    faltan: list[str] = field(default_factory=list)

    def veces(self, modelo: str, version: str | None = None) -> float | None:
        """Cuántas veces tarda Rust lo que C++ (>1: Rust más lento)."""
        version = version or (self.versiones[-1] if self.versiones else None)
        r, c = self.rust.get(modelo, {}).get(version), self.cpp.get(modelo)
        return r.ciclos / c.ciclos if r and c else None


def _cpu_mhz(carpeta: Path) -> float:
    try:
        return float(json.loads((carpeta / "procedencia.json").read_text(encoding="utf-8"))["identidad"]["cpu_mhz"])
    except (OSError, KeyError, ValueError):
        return 240.0


def cargar(base: Path | None = None) -> Evolucion:
    base = base or dir_fase3()
    ev = Evolucion()
    for etiqueta, carpeta, _ in VERSIONES:
        f = base / carpeta / "resumen.csv"
        if not f.is_file():
            ev.faltan.append(str(f))
            continue
        mhz = _cpu_mhz(base / carpeta)
        ev.versiones.append(etiqueta)
        for r in csv.DictReader(f.open(encoding="utf-8")):
            if r.get("estado") != "medido" or r.get("modelo") not in MODELOS:
                continue
            m = Medida(float(r["ciclos_mediana"]), mhz)
            if r["motor"] == MOTOR_RUST:
                ev.rust.setdefault(r["modelo"], {})[etiqueta] = m
            elif r["motor"] == MOTOR_CPP:
                ev.cpp[r["modelo"]] = m
    fp = base / CARPETA_PERFIL / "perfil_dw_etapas.csv"
    if fp.is_file():
        filas = list(csv.DictReader(fp.open(encoding="utf-8")))
        v = {(r["capa"], r["variante"]): float(r["ciclos_por_salida"]) for r in filas}
        ev.perfil_igual = all(r["igual_referencia"] == "1" for r in filas)
        for capa in dict.fromkeys(r["capa"] for r in filas):
            ev.perfil[capa] = {clave: v[(capa, clave)] for clave, _ in ETAPAS}
            ev.perfil_total[capa] = v[(capa, "total")]
    else:
        ev.faltan.append(str(fp))
    return ev
