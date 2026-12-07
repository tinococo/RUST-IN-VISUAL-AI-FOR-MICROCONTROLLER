"""Motores de inferencia intercambiables (sección 5).

Los campos que un motor no expone valen `None`; nunca se rellenan con estimaciones.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Protocol

import numpy as np

from .modelos import ContratoModelo

MODOS = ("observacion", "inspeccion", "benchmark")


@dataclass
class ResultadoMotor:
    salida: np.ndarray | None
    activaciones: dict[int, np.ndarray] | None = None
    tiempos_us: list[float] | None = None
    ciclos: list[int] | None = None
    por_operador: list[dict] | None = None
    memoria: dict | None = None
    origen: str = "host"
    sintetico: bool = False
    extra: dict = field(default_factory=dict)


class Motor(Protocol):
    nombre: str
    origen: str
    capacidades: set[str]

    def cargar(self, contrato: ContratoModelo | None) -> dict: ...
    def inferir(self, x: np.ndarray, modo: str, repeticiones: int = 1) -> ResultadoMotor: ...


class MotorTFLiteHost:
    """`tf.lite.Interpreter` (kernels de referencia, 1 hilo) en un proceso aparte.

    Los tiempos son del host y **no se extrapolan al ESP32-S3**. Solo el modo inspección
    preserva todos los tensores intermedios.
    """
    nombre = "TFLite host"
    origen = "host"
    capacidades = {"salida", "activaciones", "tiempo_total"}

    def __init__(self, proceso=None):
        from .tflite_host import ProcesoTFLite
        self.proceso = proceso or ProcesoTFLite()
        self.contrato: ContratoModelo | None = None
        self.grafo: dict | None = None

    def cargar(self, contrato: ContratoModelo | None) -> dict:
        if contrato is None:
            raise ValueError("MotorTFLiteHost necesita un modelo")
        if not contrato.presente:
            raise FileNotFoundError(f"No existe el modelo: {contrato.ruta_referencia_host}")
        g = self.proceso.cargar(contrato.ruta_referencia_host)
        g["tensores"] = {t["indice"]: t for t in g["tensores"]}
        self.contrato, self.grafo = contrato, g
        return g

    def _producidos(self) -> list[int]:
        g = self.grafo
        idx = set(g["entradas"])
        for o in g["operadores"] or []:
            idx.update(o["salidas"])
        return sorted(idx)

    def inferir(self, x: np.ndarray, modo: str, repeticiones: int = 1) -> ResultadoMotor:
        if self.grafo is None:
            raise RuntimeError("Cargue primero un modelo con cargar()")
        if modo not in MODOS:
            raise ValueError(f"Modo desconocido: {modo}")
        if not self.grafo.get("ejecutable", True):
            raise RuntimeError("TFLite del host no puede ejecutar este modelo: "
                               + str(self.grafo.get("motivo_ejecucion")))
        resp, salida, acts = self.proceso.inferir(
            self.contrato.ruta_referencia_host, x, modo, repeticiones if modo == "benchmark" else 1,
            self._producidos() if modo == "inspeccion" else None)
        return ResultadoMotor(
            salida=salida, activaciones=acts, tiempos_us=resp["tiempos_us"], origen="host",
            sintetico=False,
            extra={"indice_salida": resp["indice_salida"], "no_leidos": resp.get("no_leidos"),
                   "resolver": "BUILTIN_REF, 1 hilo", "tiempos": "host; no extrapolables al ESP32-S3",
                   "tensorflow": self.proceso.tensorflow})

    def cerrar(self):
        self.proceso.cerrar()


class ModeloNoCoincide(ValueError):
    """El modelo del dispositivo no es el del contrato (hash, forma o cuantización)."""


class MotorDispositivo:
    """Motor sobre un `Cliente` (ESP32-S3 real o simulador). El origen lo dicta la identidad.

    Con un motor neuronal del firmware (p. ej. `tflm-esp-nn`), antes de inferir comprueba
    que el SHA-256 que calculó el dispositivo sobre su modelo embebido coincide con el del
    contrato, y que la entrada y la salida preparadas por el runtime coinciden con las del
    contrato. Solo reconfigura el dispositivo cuando cambian el modo, el motor o el modelo.
    """
    nombre = "Dispositivo"
    capacidades = {"salida", "tiempo_total", "ciclos", "memoria"}

    def __init__(self, cliente, motor_dispositivo: str = "identidad"):
        self.cliente = cliente
        self.motor_dispositivo = motor_dispositivo
        self.contrato: ContratoModelo | None = None
        self._configurado: tuple | None = None
        self.preparado: dict | None = None

    @property
    def origen(self) -> str:
        ident = self.cliente.identidad
        if ident is None:
            raise RuntimeError("El cliente no tiene identidad: conecte primero")
        if ident.get("simulado"):  # bandera SIMULADO de la trama IDENTIDAD
            return "simulador"
        return ident["origen"]

    @property
    def neuronal(self) -> bool:
        ident = self.cliente.identidad or {}
        return any(m.get("nombre") == self.motor_dispositivo and m.get("tipo") == "neuronal"
                   for m in ident.get("motores", []))

    def modelo_en_dispositivo(self) -> dict | None:
        ident = self.cliente.identidad or {}
        nombre = self.contrato.id_dispositivo if self.contrato else None
        return next((m for m in ident.get("modelos", []) if m.get("motor") == self.motor_dispositivo
                     and m.get("nombre") == nombre), None)

    def cargar(self, contrato: ContratoModelo | None) -> dict:
        self.contrato = contrato
        self._configurado = None
        self.preparado = None
        if self.neuronal:
            if contrato is None:
                raise ValueError(f"El motor {self.motor_dispositivo} necesita un modelo (contrato)")
            m = self.modelo_en_dispositivo()
            if m is None:
                raise ModeloNoCoincide(f"El dispositivo no tiene el modelo {contrato.id_dispositivo}")
            if m.get("sha256") != contrato.sha256:
                raise ModeloNoCoincide(f"SHA-256 del dispositivo {m.get('sha256')} != contrato "
                                       f"{contrato.sha256} ({contrato.id})")
        return {"ejecutable": True, "tensores": {}, "operadores": None, "entradas": [], "salidas": [],
                "nota": "el dispositivo no expone el grafo"}

    def _configurar(self, modo: str):
        modelo = self.contrato.id_dispositivo if self.contrato else None
        # Incluye el número de HOLA: tras reconectar, el dispositivo puede haber reiniciado.
        clave = (modo, self.motor_dispositivo, modelo, getattr(self.cliente, "conexiones", 0))
        if self._configurado == clave:
            return
        ack = self.cliente.configurar(modo, self.motor_dispositivo, modelo)
        if self.neuronal and self.contrato is not None:
            self._comprobar_preparado(ack)
        self.preparado = ack
        self._configurado = clave

    def _comprobar_preparado(self, ack: dict):
        c = self.contrato
        for lado, esperado in (("entrada", c.entrada), ("salida", c.salida)):
            r = ack.get(lado) or {}
            dif = [k for k in ("forma", "dtype", "punto_cero") if r.get(k) != esperado.get(k)]
            if r.get("escala") is None or abs(r["escala"] - esperado["escala"]) > 1e-6 * abs(esperado["escala"]):
                dif.append("escala")
            if dif:
                raise ModeloNoCoincide(f"{lado} preparada por el dispositivo distinta del contrato en "
                                       f"{dif}: {r} frente a {esperado}")

    def inferir(self, x: np.ndarray, modo: str, repeticiones: int = 1) -> ResultadoMotor:
        if modo not in MODOS:
            raise ValueError(f"Modo desconocido: {modo}")
        e = self.contrato.entrada if self.contrato else {}
        self._configurar(modo)
        # Relojes del PC (perf_counter) alrededor de cada fase USB; no son tiempos del dispositivo.
        t0 = time.perf_counter()
        id_t = self.cliente.enviar_tensor(x, escala=e.get("escala"), punto_cero=e.get("punto_cero"))
        t1 = time.perf_counter()
        r, meta, salida = self.cliente.inferir(id_t, repeticiones if modo == "benchmark" else 1)
        t2 = time.perf_counter()
        if self.neuronal and self.contrato is not None and (
                r.get("motor") != self.motor_dispositivo or r.get("modelo") != self.contrato.id_dispositivo):
            self._configurado = None
            raise RuntimeError(f"El dispositivo ejecutó {r.get('motor')}/{r.get('modelo')} en lugar de "
                               f"{self.motor_dispositivo}/{self.contrato.id_dispositivo}; se reconfigurará")
        simulado = bool(r.get("simulado"))
        sintetico = r.get("sintetico")
        return ResultadoMotor(
            salida=salida, activaciones=None, tiempos_us=r.get("tiempo_us"), ciclos=r.get("ciclos"),
            por_operador=r.get("por_operador"), memoria=r.get("memoria"),
            origen="simulador" if simulado else r.get("origen", self.origen),
            sintetico=bool(simulado if sintetico is None else sintetico),
            extra={"motor_dispositivo": r.get("motor"), "modelo": r.get("modelo"),
                   "modo_dispositivo": r.get("modo"), "meta_salida": meta,
                   "ciclos_motor": r.get("ciclos_motor"),
                   "preparado": self.preparado,
                   "usb_host_ms": {"envio_tensor": (t1 - t0) * 1e3, "peticion_inferir": (t2 - t1) * 1e3,
                                   "fuente": "reloj del PC; la petición INFERIR incluye el Invoke() "
                                             "del dispositivo y la devolución de la salida"}})


def crear_motor(tipo: str, cliente=None, motor_dispositivo: str = "identidad", proceso=None):
    """Fábrica: `tflite_host` o `dispositivo` (ESP32-S3 o simulador, según el cliente)."""
    if tipo == "tflite_host":
        return MotorTFLiteHost(proceso)
    if tipo == "dispositivo":
        if cliente is None:
            raise ValueError("El motor de dispositivo necesita un Cliente")
        return MotorDispositivo(cliente, motor_dispositivo)
    raise ValueError(f"Tipo de motor desconocido: {tipo}")
