"""Motores de inferencia intercambiables (sección 5).

Los campos que un motor no expone valen `None`; nunca se rellenan con estimaciones.
"""
from __future__ import annotations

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
            raise FileNotFoundError(f"No existe el modelo: {contrato.ruta_absoluta}")
        g = self.proceso.cargar(contrato.ruta_absoluta)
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
            self.contrato.ruta_absoluta, x, modo, repeticiones if modo == "benchmark" else 1,
            self._producidos() if modo == "inspeccion" else None)
        return ResultadoMotor(
            salida=salida, activaciones=acts, tiempos_us=resp["tiempos_us"], origen="host",
            sintetico=False,
            extra={"indice_salida": resp["indice_salida"], "no_leidos": resp.get("no_leidos"),
                   "resolver": "BUILTIN_REF, 1 hilo", "tiempos": "host; no extrapolables al ESP32-S3",
                   "tensorflow": self.proceso.tensorflow})

    def cerrar(self):
        self.proceso.cerrar()


class MotorDispositivo:
    """Motor sobre un `Cliente` (ESP32-S3 real o simulador). El origen lo dicta la identidad."""
    nombre = "Dispositivo"
    capacidades = {"salida", "tiempo_total", "ciclos", "memoria"}

    def __init__(self, cliente, motor_dispositivo: str = "identidad"):
        self.cliente = cliente
        self.motor_dispositivo = motor_dispositivo
        self.contrato: ContratoModelo | None = None

    @property
    def origen(self) -> str:
        ident = self.cliente.identidad
        if ident is None:
            raise RuntimeError("El cliente no tiene identidad: conecte primero")
        if ident.get("simulado"):  # bandera SIMULADO de la trama IDENTIDAD
            return "simulador"
        return ident["origen"]

    def cargar(self, contrato: ContratoModelo | None) -> dict:
        self.contrato = contrato
        return {"ejecutable": True, "tensores": {}, "operadores": None, "entradas": [], "salidas": [],
                "nota": "el dispositivo no expone el grafo"}

    def inferir(self, x: np.ndarray, modo: str, repeticiones: int = 1) -> ResultadoMotor:
        if modo not in MODOS:
            raise ValueError(f"Modo desconocido: {modo}")
        e = self.contrato.entrada if self.contrato else {}
        self.cliente.configurar(modo, self.motor_dispositivo,
                                self.contrato.id if self.contrato else None)
        id_t = self.cliente.enviar_tensor(x, escala=e.get("escala"), punto_cero=e.get("punto_cero"))
        r, meta, salida = self.cliente.inferir(id_t, repeticiones if modo == "benchmark" else 1)
        simulado = bool(r.get("simulado"))
        sintetico = r.get("sintetico")
        return ResultadoMotor(
            salida=salida, activaciones=None, tiempos_us=r.get("tiempo_us"), ciclos=r.get("ciclos"),
            por_operador=r.get("por_operador"), memoria=r.get("memoria"),
            origen="simulador" if simulado else r.get("origen", self.origen),
            sintetico=bool(simulado if sintetico is None else sintetico),
            extra={"motor_dispositivo": r.get("motor"), "modelo": r.get("modelo"),
                   "modo_dispositivo": r.get("modo"), "meta_salida": meta})


def crear_motor(tipo: str, cliente=None, motor_dispositivo: str = "identidad", proceso=None):
    """Fábrica: `tflite_host` o `dispositivo` (ESP32-S3 o simulador, según el cliente)."""
    if tipo == "tflite_host":
        return MotorTFLiteHost(proceso)
    if tipo == "dispositivo":
        if cliente is None:
            raise ValueError("El motor de dispositivo necesita un Cliente")
        return MotorDispositivo(cliente, motor_dispositivo)
    raise ValueError(f"Tipo de motor desconocido: {tipo}")
