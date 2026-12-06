"""Ejecuciones y almacenamiento (sección 7).

Cada ejecución se guarda en `<raíz>/lab-ejecuciones/<origen>/<modo>/<AAAAMMDD-HHMMSS>-<id>/`,
fuera del repositorio. Una ejecución pertenece a un único origen y a un único modo; mezclar
resultados lanza `ValueError`, tanto al agregarlos como al guardar.
"""
from __future__ import annotations

import csv
import json
import platform
import shutil
import subprocess
import uuid
from datetime import datetime
from importlib import metadata
from pathlib import Path

import numpy as np

from .motores import MODOS, ResultadoMotor
from .rutas import dir_ejecuciones

ORIGENES = ("host", "simulador", "esp32s3")
VERSION_MANIFIESTO = 1
COLUMNAS = ["indice", "origen", "modo", "sintetico", "n_repeticiones", "tiempo_us_mediana",
            "tiempo_us_min", "tiempo_us_max", "ciclos_mediana", "salida_dtype", "salida_forma",
            "etiqueta", "muestra_ruta", "muestra_sha256", "params_estimulo"]


def info_git(directorio: Path | None = None) -> dict:
    d = Path(directorio) if directorio else Path(__file__).resolve().parents[2]

    def git(*a):
        r = subprocess.run(["git", "-C", str(d), *a], capture_output=True, text=True, timeout=20)
        if r.returncode != 0:
            raise RuntimeError(r.stderr.strip())
        return r.stdout.strip()
    try:
        return {"commit": git("rev-parse", "HEAD"), "sucio": bool(git("status", "--porcelain"))}
    except (OSError, RuntimeError, subprocess.SubprocessError) as e:
        return {"commit": None, "sucio": None, "error": str(e)}


def versiones_paquetes(extra: dict | None = None) -> dict:
    v = {"python": platform.python_version()}
    for p in ("numpy", "opencv-python-headless", "pyserial", "PySide6", "pyqtgraph", "neuroyams-lab"):
        try:
            v[p] = metadata.version(p)
        except metadata.PackageNotFoundError:
            v[p] = None
    v.update(extra or {})
    return v


def _mediana(l):
    return float(np.median(l)) if l else None


class Ejecucion:
    def __init__(self, origen: str, modo: str, manifiesto: dict | None = None):
        if origen not in ORIGENES:
            raise ValueError(f"Origen desconocido: {origen}")
        if modo not in MODOS:
            raise ValueError(f"Modo desconocido: {modo}")
        self.id = uuid.uuid4().hex[:8]
        self.fecha = datetime.now().astimezone()
        self.origen, self.modo = origen, modo
        self.manifiesto = dict(manifiesto or {})
        self.filas: list[dict] = []
        self.salidas: dict[str, np.ndarray] = {}
        self.activaciones: dict[str, np.ndarray] = {}
        self.dir_comunicacion: Path | None = None
        self.ruta: Path | None = None
        self.resultados: list = []      # solo en memoria (interfaz)
        self.fotogramas: list = []
        self.pasos: list | None = None

    def agregar(self, resultado: ResultadoMotor, modo: str, meta: dict | None = None,
                params_estimulo: list | None = None, etiqueta=None) -> dict:
        if resultado.origen != self.origen or modo != self.modo:
            raise ValueError(
                f"No se mezclan resultados: la ejecución es ({self.origen}, {self.modo}) y el "
                f"resultado es ({resultado.origen}, {modo})")
        meta = meta or {}
        i = len(self.filas)
        t = resultado.tiempos_us
        fila = {"indice": i, "origen": resultado.origen, "modo": modo,
                "sintetico": resultado.sintetico, "n_repeticiones": len(t) if t else None,
                "tiempo_us_mediana": _mediana(t), "tiempo_us_min": min(t) if t else None,
                "tiempo_us_max": max(t) if t else None, "ciclos_mediana": _mediana(resultado.ciclos),
                "salida_dtype": str(resultado.salida.dtype) if resultado.salida is not None else None,
                "salida_forma": list(resultado.salida.shape) if resultado.salida is not None else None,
                "etiqueta": etiqueta if etiqueta is not None else meta.get("etiqueta"),
                "muestra_ruta": meta.get("ruta"), "muestra_sha256": meta.get("sha256"),
                "params_estimulo": params_estimulo}
        self.filas.append(fila)
        if resultado.salida is not None:
            self.salidas[f"salida_{i}"] = resultado.salida
        if modo == "inspeccion" and resultado.activaciones:
            for idx, a in resultado.activaciones.items():
                self.activaciones[f"f{i}_t{idx}"] = a
        return fila

    def verificar(self):
        for f in self.filas:
            if f["origen"] != self.origen or f["modo"] != self.modo:
                raise ValueError("Ejecución con resultados de orígenes o modos mezclados: "
                                 f"{(f['origen'], f['modo'])} frente a {(self.origen, self.modo)}")
        if self.modo != "inspeccion" and self.activaciones:
            raise ValueError("Solo el modo inspección guarda activaciones")


class Almacen:
    def __init__(self, raiz: Path | None = None):
        self.raiz = Path(raiz) if raiz else dir_ejecuciones()

    def guardar(self, e: Ejecucion) -> Path:
        e.verificar()
        d = self.raiz / e.origen / e.modo / f"{e.fecha:%Y%m%d-%H%M%S}-{e.id}"
        d.mkdir(parents=True, exist_ok=False)
        man = dict(e.manifiesto)
        man.update({"version_manifiesto": VERSION_MANIFIESTO, "id": e.id,
                    "fecha": e.fecha.isoformat(timespec="seconds"), "origen": e.origen,
                    "modo": e.modo, "n_filas": len(e.filas),
                    "sintetico": any(f["sintetico"] for f in e.filas)})
        (d / "manifiesto.json").write_text(
            json.dumps(man, indent=2, ensure_ascii=False, default=_json_defecto) + "\n", "utf-8")
        with open(d / "resultados.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, COLUMNAS)
            w.writeheader()
            for fila in e.filas:
                w.writerow({k: (json.dumps(v, default=_json_defecto) if isinstance(v, (list, dict))
                                else v) for k, v in fila.items()})
        if e.salidas:
            np.savez(d / "salidas.npz", **e.salidas)
        if e.modo == "inspeccion" and e.activaciones:
            np.savez(d / "activaciones.npz", **e.activaciones)
        if e.dir_comunicacion:
            for nombre in ("comunicacion.bin", "consola.log", "tramas.jsonl"):
                p = Path(e.dir_comunicacion) / nombre
                if p.is_file():
                    shutil.copy2(p, d / nombre)
        e.ruta = d
        return d

    def _directorios(self):
        return sorted(p.parent for p in self.raiz.glob("*/*/*/manifiesto.json"))

    def historial(self) -> list[dict]:
        """Ejecuciones guardadas, más recientes primero, reconstruidas desde los manifiestos."""
        out = []
        for d in self._directorios():
            try:
                m = json.loads((d / "manifiesto.json").read_text("utf-8"))
            except (OSError, ValueError):
                continue
            out.append({"id": m.get("id"), "ruta": str(d), "fecha": m.get("fecha"),
                        "origen": m.get("origen"), "modo": m.get("modo"),
                        "sintetico": m.get("sintetico"),
                        "modelo": (m.get("modelo") or {}).get("id"),
                        "motor": (m.get("motor") or {}).get("nombre"),
                        "n_filas": m.get("n_filas"), "manifiesto": m})
        return sorted(out, key=lambda r: r["fecha"] or "", reverse=True)

    def ruta_de(self, id: str) -> Path:
        for d in self._directorios():
            if d.name.endswith("-" + id):
                return d
        raise KeyError(f"No existe la ejecución {id}")

    def filas(self, id: str) -> list[dict]:
        with open(self.ruta_de(id) / "resultados.csv", newline="", encoding="utf-8") as f:
            return list(csv.DictReader(f))

    def exportar(self, id: str, destino: Path) -> Path:
        """Copia la ejecución a `destino/<carpeta>/` con CSV y JSON (y los demás archivos)."""
        origen = self.ruta_de(id)
        dest = Path(destino) / origen.name
        shutil.copytree(origen, dest)
        return dest


def _json_defecto(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, Path):
        return str(o)
    raise TypeError(f"No serializable: {type(o)}")


def construir_manifiesto(*, fuente: dict | None, estimulos: dict | None, preprocesado: list | None,
                         contrato, motor, modo: str, identidad: dict | None = None,
                         versiones_extra: dict | None = None) -> dict:
    """Manifiesto de reproducibilidad (arquitectura §1.4)."""
    modelo = None
    if contrato is not None:
        modelo = {"id": contrato.id, "nombre": contrato.nombre, "ruta": contrato.ruta,
                  "sha256": contrato.sha256, "hash_coincide": contrato.hash_coincide,
                  "validacion": contrato.validacion}
    return {"git": info_git(), "versiones": versiones_paquetes(versiones_extra), "fuente": fuente,
            "estimulos": estimulos, "preprocesado": preprocesado, "modelo": modelo,
            "motor": {"nombre": getattr(motor, "nombre", str(motor)), "origen": motor.origen,
                      "capacidades": sorted(motor.capacidades),
                      "motor_dispositivo": getattr(motor, "motor_dispositivo", None)},
            "modo": modo, "dispositivo": identidad}


def descripcion_fuente(fuente, meta: dict | None = None) -> dict:
    meta = meta or {}
    return {"tipo": fuente.tipo, "descripcion": fuente.descripcion, "ruta": meta.get("ruta"),
            "sha256": meta.get("sha256"), "indice": meta.get("indice")}
