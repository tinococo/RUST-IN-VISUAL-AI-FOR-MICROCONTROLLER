"""Fuentes de imágenes y tensores (sección 3 de la arquitectura).

Todas devuelven imágenes RGB uint8 (HxWx3). El SHA-256 se calcula sobre los bytes del
archivo de origen; en fuentes en vivo (webcam) no existe y vale `None`.
"""
from __future__ import annotations

import csv
import hashlib
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

import cv2
import numpy as np

EXT_IMAGEN = {".jpg", ".jpeg", ".png", ".bmp"}
EXT_VIDEO = {".mp4", ".avi", ".mov", ".mkv", ".webm", ".m4v"}


@dataclass
class Muestra:
    imagen: np.ndarray | None
    tensor: np.ndarray | None = None
    etiqueta: int | str | None = None
    meta: dict = field(default_factory=dict)


class Fuente(Protocol):
    tipo: str
    descripcion: str

    def __len__(self) -> int | None: ...
    def leer(self, i: int | None = None) -> Muestra: ...


def sha256_archivo(ruta: Path) -> str:
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def a_rgb_uint8(a: np.ndarray) -> np.ndarray:
    """Convierte gris, BGRA o RGB de 8 bits a RGB HxWx3 uint8 sin cambiar los valores."""
    if a.ndim == 2:
        return np.ascontiguousarray(np.repeat(a[:, :, None], 3, axis=2))
    if a.shape[2] == 1:
        return np.ascontiguousarray(np.repeat(a, 3, axis=2))
    if a.shape[2] == 4:
        return np.ascontiguousarray(a[:, :, :3])
    return np.ascontiguousarray(a)


def leer_imagen(ruta: Path) -> np.ndarray:
    """Lee JPG/PNG/BMP como RGB; usa imdecode para admitir rutas Unicode en Windows."""
    datos = np.fromfile(str(ruta), dtype=np.uint8)
    bgr = cv2.imdecode(datos, cv2.IMREAD_COLOR)
    if bgr is None:
        raise ValueError(f"No se pudo decodificar la imagen: {ruta}")
    return cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)


def _muestra_archivo(ruta: Path, etiqueta=None, indice: int | None = None) -> Muestra:
    return Muestra(leer_imagen(ruta), None, etiqueta,
                   {"ruta": str(ruta), "sha256": sha256_archivo(ruta), "indice": indice})


class FuenteImagen:
    tipo = "imagen"

    def __init__(self, ruta):
        self.ruta = Path(ruta)
        if self.ruta.suffix.lower() not in EXT_IMAGEN:
            raise ValueError(f"Formato no admitido: {self.ruta.suffix}")
        if not self.ruta.is_file():
            raise FileNotFoundError(self.ruta)
        self.descripcion = f"Imagen {self.ruta.name}"

    def __len__(self):
        return 1

    def leer(self, i=None) -> Muestra:
        return _muestra_archivo(self.ruta, None, 0)


class FuenteCarpeta:
    tipo = "carpeta"

    def __init__(self, ruta, recursiva: bool = False):
        self.ruta = Path(ruta)
        patron = self.ruta.rglob("*") if recursiva else self.ruta.glob("*")
        self.archivos = sorted(p for p in patron if p.suffix.lower() in EXT_IMAGEN)
        self.descripcion = f"Carpeta {self.ruta.name} ({len(self.archivos)} imágenes)"

    def __len__(self):
        return len(self.archivos)

    def leer(self, i=None) -> Muestra:
        i = 0 if i is None else i
        return _muestra_archivo(self.archivos[i], None, i)


class FuenteDataset:
    """Una carpeta por clase, o un CSV `ruta,etiqueta` (rutas relativas al CSV)."""
    tipo = "dataset"

    def __init__(self, ruta):
        self.ruta = Path(ruta)
        self.items: list[tuple[Path, int | str]] = []
        if self.ruta.is_file() and self.ruta.suffix.lower() == ".csv":
            with open(self.ruta, newline="", encoding="utf-8") as f:
                for fila in csv.reader(f):
                    if len(fila) < 2 or fila[0].strip().lower() == "ruta":
                        continue
                    et = fila[1].strip()
                    self.items.append((self.ruta.parent / fila[0].strip(),
                                       int(et) if et.lstrip("-").isdigit() else et))
        elif self.ruta.is_dir():
            for clase in sorted(p for p in self.ruta.iterdir() if p.is_dir()):
                for img in sorted(clase.iterdir()):
                    if img.suffix.lower() in EXT_IMAGEN:
                        self.items.append((img, clase.name))
        else:
            raise ValueError("Un dataset es una carpeta con subcarpetas por clase o un CSV")
        self.clases = sorted({str(e) for _, e in self.items})
        self.descripcion = f"Dataset {self.ruta.name} ({len(self.items)} imágenes, {len(self.clases)} clases)"

    def __len__(self):
        return len(self.items)

    def leer(self, i=None) -> Muestra:
        i = 0 if i is None else i
        ruta, et = self.items[i]
        return _muestra_archivo(ruta, et, i)


class FuenteVideo:
    tipo = "video"

    def __init__(self, ruta):
        self.ruta = Path(ruta)
        if not self.ruta.is_file():
            raise FileNotFoundError(self.ruta)
        # OpenCV no abre bien rutas Unicode en Windows; se prueba y se informa.
        self.cap = cv2.VideoCapture(str(self.ruta))
        if not self.cap.isOpened():
            raise ValueError(f"OpenCV no pudo abrir el video: {self.ruta}")
        self.n = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT)) or None
        self.fps = float(self.cap.get(cv2.CAP_PROP_FPS)) or None
        self._sha = None
        self._siguiente = 0
        self.descripcion = f"Video {self.ruta.name} ({self.n} fotogramas)"

    def __len__(self):
        return self.n

    @property
    def sha256(self) -> str:
        if self._sha is None:
            self._sha = sha256_archivo(self.ruta)
        return self._sha

    def leer(self, i=None) -> Muestra:
        i = self._siguiente if i is None else i
        if i != self._siguiente:
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, i)
        ok, bgr = self.cap.read()
        if not ok:
            raise IndexError(f"No hay fotograma {i} en {self.ruta.name}")
        self._siguiente = i + 1
        return Muestra(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB), None, None,
                       {"ruta": str(self.ruta), "sha256": self.sha256, "indice": i,
                        "fotograma": i, "timestamp": i / self.fps if self.fps else None})

    def cerrar(self):
        self.cap.release()


class FuenteWebcam:
    tipo = "webcam"

    def __init__(self, indice: int = 0):
        self.indice = indice
        self.cap = cv2.VideoCapture(indice)
        if not self.cap.isOpened():
            self.cap.release()
            raise ValueError(f"No se pudo abrir la webcam {indice}")
        self.descripcion = f"Webcam {indice}"
        self._n = 0

    def __len__(self):
        return None

    def leer(self, i=None) -> Muestra:
        ok, bgr = self.cap.read()
        if not ok:
            raise IOError(f"La webcam {self.indice} no entregó fotograma")
        self._n += 1
        return Muestra(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB), None, None,
                       {"ruta": f"webcam:{self.indice}", "sha256": None, "indice": self._n - 1,
                        "fotograma": self._n - 1, "timestamp": time.time()})

    def cerrar(self):
        self.cap.release()


class FuenteTensor:
    """`.npy` (un tensor, o un lote si ndim >= 4) o `.npz` (un tensor por clave)."""
    tipo = "tensor"

    def __init__(self, ruta):
        self.ruta = Path(ruta)
        if self.ruta.suffix.lower() not in (".npy", ".npz"):
            raise ValueError("Se espera .npy o .npz")
        self.sha256 = sha256_archivo(self.ruta)
        cargado = np.load(self.ruta, allow_pickle=False)
        if isinstance(cargado, np.lib.npyio.NpzFile):
            self.claves = list(cargado.files)
            self.arrays = [cargado[k] for k in self.claves]
        else:
            self.arrays = [cargado]
            self.claves = [self.ruta.stem]
            if cargado.ndim >= 4:  # lote: un elemento por muestra
                self.arrays = [cargado[k:k + 1] for k in range(cargado.shape[0])]
                self.claves = [f"{self.ruta.stem}[{k}]" for k in range(cargado.shape[0])]
        self.descripcion = f"Tensor {self.ruta.name} ({len(self.arrays)} elementos)"

    def __len__(self):
        return len(self.arrays)

    @staticmethod
    def _como_imagen(t: np.ndarray) -> np.ndarray | None:
        a = t[0] if t.ndim == 4 and t.shape[0] == 1 else t
        if a.dtype == np.uint8 and a.ndim == 3 and a.shape[2] in (1, 3, 4):
            return a_rgb_uint8(a)
        if a.dtype == np.uint8 and a.ndim == 2:
            return a_rgb_uint8(a)
        return None

    def leer(self, i=None) -> Muestra:
        i = 0 if i is None else i
        t = self.arrays[i]
        return Muestra(self._como_imagen(t), t, None,
                       {"ruta": str(self.ruta), "sha256": self.sha256, "indice": i,
                        "clave": self.claves[i], "dtype": str(t.dtype), "forma": list(t.shape)})


class FuenteOV2640:
    """Cámara no adquirida: se declara para que la interfaz la muestre como no disponible."""
    tipo = "ov2640"
    disponible = False
    descripcion = "OV2640 (no adquirida)"

    def __len__(self):
        return None

    def leer(self, i=None) -> Muestra:
        raise NotImplementedError("OV2640 no adquirida")


def abrir_fuente(ruta) -> Fuente:
    """Elige la fuente por la ruta: imagen, video, tensor, CSV de dataset o carpeta."""
    p = Path(ruta)
    ext = p.suffix.lower()
    if p.is_dir():
        if any(q.suffix.lower() in EXT_IMAGEN for q in p.iterdir() if q.is_file()):
            return FuenteCarpeta(p)
        return FuenteDataset(p)
    if ext in EXT_IMAGEN:
        return FuenteImagen(p)
    if ext in EXT_VIDEO:
        return FuenteVideo(p)
    if ext in (".npy", ".npz"):
        return FuenteTensor(p)
    if ext == ".csv":
        return FuenteDataset(p)
    raise ValueError(f"Tipo de archivo no reconocido: {p.name}")
