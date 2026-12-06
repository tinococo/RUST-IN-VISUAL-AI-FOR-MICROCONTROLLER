"""Cliente del proceso auxiliar de TFLite (`tflite_worker.py`) en `.tflite-venv`.

El intérprete de `.tflite-venv` se usa sin modificarlo y con `-I` (modo aislado). Las
órdenes van en JSON por stdin/stdout; los arrays, en `.npy`/`.npz` dentro de un
directorio temporal.
"""
from __future__ import annotations

import json
import os
import subprocess
import tempfile
import threading
from pathlib import Path

import numpy as np

from .rutas import python_tflite

WORKER = Path(__file__).with_name("tflite_worker.py")


class ErrorTFLite(RuntimeError):
    pass


class ProcesoTFLite:
    """Proceso persistente (importar TensorFlow tarda segundos): se arranca la primera vez."""

    def __init__(self, timeout_arranque: float = 120.0):
        self._p: subprocess.Popen | None = None
        self._lock = threading.Lock()
        self._tmp = tempfile.TemporaryDirectory(prefix="neuroyams-tflite-")
        self.dir = Path(self._tmp.name)
        self.timeout_arranque = timeout_arranque
        self.tensorflow: str | None = None

    def _arrancar(self):
        py = python_tflite()
        if not py.is_file():
            raise ErrorTFLite(f"No existe el intérprete de TFLite: {py}")
        env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}
        env["TF_CPP_MIN_LOG_LEVEL"] = "2"
        self._log = open(self.dir / "worker.stderr.log", "wb")
        self._p = subprocess.Popen([str(py), "-I", str(WORKER)], stdin=subprocess.PIPE,
                                   stdout=subprocess.PIPE, stderr=self._log, env=env,
                                   text=True, encoding="utf-8", bufsize=1)
        hola = self._leer()
        if not hola.get("listo"):
            raise ErrorTFLite(f"El worker no arrancó: {hola}")
        self.tensorflow = hola.get("tensorflow")

    def _leer(self) -> dict:
        linea = self._p.stdout.readline()
        if not linea:
            raise ErrorTFLite("El worker de TFLite terminó inesperadamente "
                              f"(véase {self.dir / 'worker.stderr.log'})")
        return json.loads(linea)

    def orden(self, **cmd) -> dict:
        with self._lock:
            if self._p is None or self._p.poll() is not None:
                self._arrancar()
            self._p.stdin.write(json.dumps(cmd) + "\n")
            self._p.stdin.flush()
            resp = self._leer()
        if not resp.get("ok"):
            raise ErrorTFLite(resp.get("error", "error desconocido"))
        return resp

    def cargar(self, ruta: Path) -> dict:
        return self.orden(orden="cargar", ruta=str(ruta))

    def inferir(self, ruta: Path, x: np.ndarray, modo: str, repeticiones: int = 1,
                producidos: list[int] | None = None) -> tuple[dict, np.ndarray, dict | None]:
        with tempfile.TemporaryDirectory(dir=self.dir) as d:
            np.save(os.path.join(d, "entrada.npy"), x)
            resp = self.orden(orden="inferir", ruta=str(ruta), modo=modo, repeticiones=repeticiones,
                              entrada=os.path.join(d, "entrada.npy"), dir=d,
                              producidos=producidos or [])
            salida = np.load(os.path.join(d, "salida.npy"))
            acts = None
            if modo == "inspeccion":
                with np.load(os.path.join(d, "activaciones.npz")) as z:
                    acts = {int(k[1:]): z[k].copy() for k in z.files}
        return resp, salida, acts

    def cerrar(self):
        if self._p is not None and self._p.poll() is None:
            try:
                self._p.stdin.write('{"orden": "salir"}\n')
                self._p.stdin.flush()
                self._p.wait(5)
            except Exception:  # noqa: BLE001
                self._p.kill()
        self._p = None
        try:
            self._log.close()
        except Exception:  # noqa: BLE001
            pass
        try:
            self._tmp.cleanup()
        except OSError:
            pass
