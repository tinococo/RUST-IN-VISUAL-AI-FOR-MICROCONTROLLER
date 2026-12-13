"""Cliente del firmware detector por USB Serial/JTAG. Un cuadro RGB por transacción.

Dos modos de envío, con la misma entrada del modelo en la placa:

- ``completo``: se envía el cuadro original (p. ej. 1920x1080, ~6,2 MB) y la placa hace el
  redimensionado. Sirve para validar el preprocesado en el microcontrolador, pero el USB
  tarda ~7,5 s por cuadro.
- ``reducido``: el PC aplica el mismo redimensionado que el firmware (vecino más cercano de
  SSCMA para Swift-YOLO, bicúbico de Pillow para tinyengine) y envía solo 192x192 o 160x128.
  El redimensionado de la placa se vuelve la identidad, así que el tensor de entrada es el
  mismo bit a bit (se comprueba con ``crc32_entrada_modelo``); el preprocesado de la placa
  ya no incluye la reducción.
"""
from __future__ import annotations

import hashlib
import json
import math
import time
import zlib

import numpy as np
import serial

TAM_MODELO = {"swift-yolo-person-192": (192, 192), "tinyengine-detection": (160, 128)}  # (ancho, alto)


def vecino_sscma(img: np.ndarray, ancho: int, alto: int) -> np.ndarray:
    """`rgb888_to_rgb888` de ma_cv.cpp (rotación 0): índice ((j * beta) >> 16)."""
    sh, sw = img.shape[:2]
    cols = (np.arange(ancho, dtype=np.uint64) * ((sw << 16) // ancho)) >> 16
    filas = (np.arange(alto, dtype=np.uint64) * ((sh << 16) // alto)) >> 16
    return np.ascontiguousarray(img[filas.astype(np.int64)][:, cols.astype(np.int64)])


def reducir(rgb: np.ndarray, modelo: str) -> np.ndarray:
    """Reducción que el firmware aplicaría al cuadro completo para ``modelo``."""
    ancho, alto = TAM_MODELO[modelo]
    if modelo == "tinyengine-detection":
        from PIL import Image
        return np.asarray(Image.fromarray(rgb).resize((ancho, alto)))  # eval_det.py:76
    return vecino_sscma(rgb, ancho, alto)


class DetectorUSB:
    def __init__(self, puerto):
        self.serie = serial.Serial()
        self.serie.port = puerto
        self.serie.baudrate = 115200
        self.serie.timeout = 0.25
        self.serie.write_timeout = 15
        self.serie.dtr = False
        self.serie.rts = False
        self.identidad = {}

    def conectar(self):
        self.serie.open()
        try:
            self.serie.reset_input_buffer()
            self.serie.write(b"HOLA\n")
            self.identidad = self._leer("IDENTIDAD", 6)
            if self.identidad.get("firmware") != "neuroyams-detector":
                raise ValueError("El puerto respondió con otro firmware")
            return self.identidad
        except Exception:
            self.cerrar()
            raise

    def cerrar(self):
        self.serie.close()

    def _leer(self, tipo, timeout):
        limite = time.monotonic() + timeout
        linea = bytearray()
        while time.monotonic() < limite:
            bloque = self.serie.read(self.serie.in_waiting or 1)
            linea.extend(bloque)
            if len(linea) > 512 * 1024:
                raise ValueError("Respuesta serie demasiado larga")
            while b"\n" in linea:
                datos, _, resto = linea.partition(b"\n")
                linea = bytearray(resto)
                if not datos.lstrip().startswith(b"{"):
                    continue
                respuesta = json.loads(datos)
                if respuesta.get("tipo") == "ERROR":
                    raise ValueError(respuesta.get("mensaje", "Error en placa"))
                if respuesta.get("tipo") == tipo:
                    return respuesta
        raise TimeoutError(f"El firmware detector no respondió a {tipo}")

    def medir(self, rgb, indice, modelo="swift-yolo-person-192", modo="completo", motor="tflm-esp-nn"):
    def medir(self, rgb, indice, modelo="swift-yolo-person-192", modo="completo"):
        rgb = np.ascontiguousarray(rgb)
        if rgb.dtype != np.uint8 or rgb.ndim != 3 or rgb.shape[2] != 3:
            raise ValueError("El detector requiere una imagen RGB888")
        if modelo not in self.identidad["modelos"]:
            raise ValueError("El dispositivo no ofrece el modelo seleccionado")
        if modo not in ("completo", "reducido"):
            raise ValueError("Modo de envío desconocido")
        if motor not in self.identidad["motores"]:
            raise ValueError("El dispositivo no ofrece el motor seleccionado")
        sufijo = "" if motor == "tflm-esp-nn" else f" {motor}"
        alto, ancho, _ = rgb.shape
        t0 = time.perf_counter()
        enviado = reducir(rgb, modelo) if modo == "reducido" else rgb
        ea, ew = enviado.shape[:2]
        crc = zlib.crc32(enviado)
        t_red = time.perf_counter()
        self.serie.write(f"RGB {indice} {ew} {ea} {crc} {modelo}{sufijo}\n".encode("ascii"))
        self.serie.write(f"RGB {indice} {ew} {ea} {crc} {modelo}\n".encode("ascii"))
        if self._leer("LISTO", 10).get("indice") != indice:
            raise ValueError("La placa preparó un fotograma distinto")
        datos = memoryview(enviado).cast("B")
        for inicio in range(0, len(datos), 65536):
            bloque = datos[inicio:inicio + 65536]
            if self.serie.write(bloque) != len(bloque):
                raise IOError("Transferencia RGB incompleta")
        t1 = time.perf_counter()
        # El motor Rust equivalente usa kernels de referencia y puede tardar varios segundos.
        r = self._leer("RESULTADO", 30 if motor == "tflm-esp-nn" else 180)
        t2 = time.perf_counter()
        if (r.get("indice") != indice or r.get("motor") != motor
        r = self._leer("RESULTADO", 30)
        t2 = time.perf_counter()
        if (r.get("indice") != indice or r.get("motor") not in self.identidad["motores"]
                or r.get("modelo") != modelo):
            raise ValueError("El resultado no corresponde a esta solicitud")
        cajas = r["cajas"]
        if type(r.get("personas")) is not int or r["personas"] != len(cajas):
            raise ValueError("El número de cajas difiere del conteo de la placa")
        for caja in cajas:
            if len(caja) != 5 or not all(math.isfinite(v) for v in caja):
                raise ValueError("Caja o puntuación inválida")
        for k in ("inferencia_us", "preprocesado_us", "postproceso_us", "arena_bytes", "psram_libre"):
            if type(r.get(k)) is not int or r[k] < 0:
                raise ValueError(f"La respuesta carece de una medida válida para {k}")
        if modo == "reducido":
            # Las cajas vienen en píxeles del cuadro enviado; se llevan al original.
            sx, sy = ancho / ew, alto / ea
            cajas = [[x0 * sx, y0 * sy, x1 * sx, y1 * sy, s] for x0, y0, x1, y1, s in cajas]
        return dict(r, cajas=cajas, origen="esp32s3", modo_envio=modo, ancho=ancho, alto=alto,
                    ancho_enviado=ew, alto_enviado=ea, rgb_sha256=hashlib.sha256(rgb).hexdigest(),
                    rgb_crc32=zlib.crc32(rgb), enviado_crc32=crc, reduccion_pc_ms=(t_red-t0)*1000,
                    envio_host_ms=(t1-t0)*1000, total_host_ms=(t2-t0)*1000)
