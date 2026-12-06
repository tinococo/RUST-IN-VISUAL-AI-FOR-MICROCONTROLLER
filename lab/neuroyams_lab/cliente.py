"""Cliente del protocolo v1: sesión, peticiones síncronas, tensores, registro crudo y reconexión."""
from __future__ import annotations

import json
import random
import struct
import threading
import time
from collections import deque
from pathlib import Path
from typing import Callable

import numpy as np

from .protocolo import (MAX_CARGA, RX, TX, Bandera, Decodificador, Emisor, Tipo, Trama,
                        ahora_us, carga_fin, carga_fragmento, carga_json, crc32,
                        leer_fragmento, registro_crudo)
from .simulador import DTYPES
from .transporte import Desconectado, Transporte

FRAGMENTO = MAX_CARGA - 8
REINTENTOS = 3
TIMEOUT_FRAGMENTO_S = 1.0
_RESP_FIFO = {Tipo.PONG, Tipo.ECO_RESPUESTA}


class DispositivoReiniciado(Desconectado):
    """El dispositivo respondió con otra `sesion`: se reinició sin que el USB se desconectara.

    Observado el 2026-12-06 en el ESP32-S3: un reinicio del chip por RTS no retira el puerto
    USB-Serial-JTAG del host, así que el transporte no ve ninguna desconexión.
    """


class ErrorDispositivo(RuntimeError):
    def __init__(self, carga: dict):
        super().__init__(f"{carga.get('codigo')}: {carga.get('mensaje')}")
        self.carga = carga


class _Espera:
    def __init__(self, tipos: set[int]):
        self.tipos, self.evento, self.trama = tipos, threading.Event(), None


class Cliente:
    """Un único hilo lector; las peticiones se bloquean hasta su respuesta o timeout."""

    def __init__(self, transporte: Transporte, dir_sesion: Path | None = None,
                 al_consola: Callable[[str], None] | None = None,
                 al_trama: Callable[[int, Trama], None] | None = None,
                 al_estado: Callable[[str], None] | None = None,
                 reconectar: bool = True):
        self.tr = transporte
        self.sesion = random.randrange(1, 0xFFFF)
        self.em = Emisor(self.sesion)
        self.dec = Decodificador()
        self.al_consola = al_consola or (lambda s: None)
        self.al_trama = al_trama or (lambda d, t: None)
        self.al_estado = al_estado or (lambda s: None)
        self.reconectar = reconectar
        self.identidad: dict | None = None
        # HOLA completados. Tras una reconexión el dispositivo pudo reiniciarse y perder su
        # configuración: quien la cachee (MotorDispositivo) debe compararlo y reconfigurar.
        self.conexiones = 0
        self.reinicios_detectados = 0  # tramas con otra sesión tras HOLA (reinicio silencioso)
        self._reabriendo_sesion = False
        self.reintentos = 0  # fragmentos reenviados por falta de ACK
        self.estado = "cerrado"
        self._lock_tx = threading.Lock()
        self._lock_esp = threading.Lock()
        self._por_ref: dict[int, _Espera] = {}
        self._fifo: dict[int, deque[_Espera]] = {t: deque() for t in _RESP_FIFO}
        self._entrantes: dict[int, dict] = {}
        self.tensores_recibidos: dict[int, tuple[dict, np.ndarray | None]] = {}
        self._parar = threading.Event()
        self._hilo: threading.Thread | None = None
        self.dir_sesion = dir_sesion
        self._crudo = self._consola = self._tramas = None
        if dir_sesion is not None:
            dir_sesion.mkdir(parents=True, exist_ok=True)
            self._crudo = open(dir_sesion / "comunicacion.bin", "ab")
            self._consola = open(dir_sesion / "consola.log", "a", encoding="utf-8")
            self._tramas = open(dir_sesion / "tramas.jsonl", "a", encoding="utf-8")

    # ---- ciclo de vida ----
    def conectar(self, timeout: float = 3.0) -> dict:
        self.tr.abrir()
        self._estado("conectado")
        self._parar.clear()
        self._hilo = threading.Thread(target=self._leer, name="lector-usb", daemon=True)
        self._hilo.start()
        return self.hola(timeout)

    def cerrar(self):
        self._parar.set()
        self.tr.cerrar()
        if self._hilo:
            self._hilo.join(2)
        for f in (self._crudo, self._consola, self._tramas):
            if f:
                f.close()
        self._crudo = self._consola = self._tramas = None
        self._estado("cerrado")

    def vaciar_registros(self):
        """Fuerza la escritura en disco de los registros de la sesión (crudo, consola y tramas)."""
        for f in (self._crudo, self._consola, self._tramas):
            if f:
                f.flush()

    def _estado(self, e: str):
        self.estado = e
        self.al_estado(e)
        self._log_consola(f"[estado] {e}\n")

    def _log_consola(self, texto: str):
        if self._consola:
            self._consola.write(f"{ahora_us()} {texto}" if texto.startswith("[") else texto)
            self._consola.flush()

    # ---- E/S ----
    def _enviar(self, tipo: int, carga: bytes = b"", banderas: int = 0) -> Trama:
        with self._lock_tx:
            t, datos = self.em.trama(tipo, carga, banderas)
            if self._crudo:
                self._crudo.write(registro_crudo(TX, datos))
            self._anotar(TX, t)
            self.tr.escribir(datos)
            return t

    def _anotar(self, sentido: int, t: Trama):
        if self._tramas:
            self._tramas.write(json.dumps({
                "t_host_us": ahora_us(), "sentido": "tx" if sentido == TX else "rx",
                "tipo": t.nombre_tipo(), "banderas": t.banderas, "simulada": t.simulada,
                "sesion": t.sesion, "secuencia": t.secuencia, "timestamp_us": t.timestamp_us,
                "bytes": len(t.carga)}) + "\n")
        self.al_trama(sentido, t)

    def _leer(self):
        while not self._parar.is_set():
            try:
                datos = self.tr.leer(0.05)
            except Desconectado as e:
                self._fallar_pendientes(Desconectado(str(e)))
                if self._parar.is_set() or not self.reconectar:
                    self._estado("desconectado")
                    return
                self._estado(f"desconectado: {e}; reintentando")
                self._reabrir()
                continue
            if datos and self._crudo:
                self._crudo.write(registro_crudo(RX, datos))
            eventos = list(self.dec.alimentar(datos)) if datos else list(self.dec.vencer())
            texto = bytearray()
            for ev in eventos:
                if ev.trama is None:
                    texto += ev.consola
                    continue
                if texto:
                    self._emitir_consola(bytes(texto))
                    texto.clear()
                self._entregar(ev.trama)
            if texto:
                self._emitir_consola(bytes(texto))

    def _emitir_consola(self, b: bytes):
        s = b.decode("utf-8", errors="replace")
        self._log_consola(s)
        self.al_consola(s)

    def _reabrir(self):
        while not self._parar.is_set():
            time.sleep(1.0)
            try:
                self.tr.cerrar()
                self.tr.abrir()
            except (OSError, Desconectado):
                continue
            self.dec = Decodificador()
            self._estado("reconectado")
            threading.Thread(target=self._rehola, daemon=True).start()
            return

    def _rehola(self):
        try:
            self.hola()
        except (TimeoutError, Desconectado, ErrorDispositivo) as e:
            self._log_consola(f"[estado] HOLA tras reconexión falló: {e}\n")

    def _rehola_tras_reinicio(self):
        try:
            self._rehola()
        finally:
            self._reabriendo_sesion = False

    def _fallar_pendientes(self, exc: Exception):
        with self._lock_esp:
            esperas = list(self._por_ref.values()) + [e for q in self._fifo.values() for e in q]
            self._por_ref.clear()
            for q in self._fifo.values():
                q.clear()
        for e in esperas:
            e.trama = exc
            e.evento.set()

    def _entregar(self, t: Trama):
        self._anotar(RX, t)
        if self.identidad is not None and t.sesion != self.sesion:
            # Tras HOLA, el dispositivo repite nuestra sesión en todas sus tramas. Otra sesión
            # significa que se reinició y perdió la sesión (y su configuración).
            if not self._reabriendo_sesion:
                self._reabriendo_sesion = True
                self.reinicios_detectados += 1
                motivo = (f"dispositivo reiniciado: trama {t.nombre_tipo()} con sesión {t.sesion}, "
                          f"esperada {self.sesion}; se repite HOLA")
                self._estado(motivo)
                self._fallar_pendientes(DispositivoReiniciado(motivo))
                threading.Thread(target=self._rehola_tras_reinicio, daemon=True).start()
            return
        if t.tipo == Tipo.LOG:
            self._emitir_consola(b"[LOG] " + t.carga + b"\n")
            return
        if t.tipo in (Tipo.TENSOR_INICIO, Tipo.TENSOR_FRAGMENTO, Tipo.TENSOR_FIN):
            self._tensor_entrante(t)
            return
        espera = None
        with self._lock_esp:
            if t.tipo in _RESP_FIFO and self._fifo[t.tipo]:
                espera = self._fifo[t.tipo].popleft()
            elif t.banderas & Bandera.RESPUESTA:
                try:
                    espera = self._por_ref.pop(t.json().get("secuencia_ref"), None)
                except (ValueError, UnicodeDecodeError):
                    espera = None
        if espera is not None:
            espera.trama = t
            espera.evento.set()

    def _tensor_entrante(self, t: Trama):
        if t.tipo == Tipo.TENSOR_INICIO:
            d = t.json()
            d["datos"] = bytearray(d["bytes"])
            d["simulado"] = t.simulada
            self._entrantes[d["id_tensor"]] = d
        elif t.tipo == Tipo.TENSOR_FRAGMENTO:
            i, desp, datos = leer_fragmento(t.carga)
            d = self._entrantes.get(i)
            if d is not None and desp + len(datos) <= d["bytes"]:
                d["datos"][desp:desp + len(datos)] = datos
        else:
            (i,) = struct.unpack_from("<I", t.carga)
            d = self._entrantes.pop(i, None)
            if d is None:
                return
            datos = bytes(d.pop("datos"))
            d["crc_correcto"] = crc32(datos) == d["crc32"]
            arr = (np.frombuffer(datos, DTYPES[d["dtype"]]).reshape(d["forma"]).copy()
                   if d["crc_correcto"] else None)
            self.tensores_recibidos[i] = (d, arr)

    # ---- peticiones ----
    def _peticion(self, tipo: int, carga: bytes = b"", banderas: int = 0,
                  timeout: float = 3.0, fifo: int | None = None) -> Trama:
        espera = _Espera(set())
        with self._lock_tx:  # reservar la secuencia antes de enviar
            seq = self.em.secuencia
            with self._lock_esp:
                if fifo is not None:
                    self._fifo[fifo].append(espera)
                else:
                    self._por_ref[seq] = espera
        self._enviar(tipo, carga, banderas)
        if not espera.evento.wait(timeout):
            with self._lock_esp:
                self._por_ref.pop(seq, None)
                if fifo is not None and espera in self._fifo[fifo]:
                    self._fifo[fifo].remove(espera)
            raise TimeoutError(f"sin respuesta a {Tipo(tipo).name} (secuencia {seq})")
        if isinstance(espera.trama, Exception):
            raise espera.trama
        t = espera.trama
        if t.tipo == Tipo.ERROR:
            raise ErrorDispositivo(t.json())
        return t

    def hola(self, timeout: float = 3.0) -> dict:
        t = self._peticion(Tipo.HOLA, carga_json({"protocolo": 1, "host": "neuroyams-lab"}),
                           timeout=timeout)
        self.identidad = t.json() | {"simulado": t.simulada}
        self.conexiones += 1
        return self.identidad

    def ping(self, carga: bytes = b"ping", timeout: float = 2.0) -> float:
        t0 = time.perf_counter()
        t = self._peticion(Tipo.PING, carga, timeout=timeout, fifo=Tipo.PONG)
        if t.carga != carga:
            raise ValueError("PONG con carga distinta")
        return time.perf_counter() - t0

    def configurar(self, modo: str, motor: str, modelo: str | None = None,
                   timeout: float = 10.0) -> dict:
        """Devuelve el ACK. Con un motor neuronal incluye `entrada`, `salida`, `operadores`
        y `memoria` del modelo preparado (AllocateTensors en el dispositivo)."""
        t = self._peticion(Tipo.CONFIGURAR, carga_json({"modo": modo, "motor": motor,
                                                         "modelo": modelo}), timeout=timeout)
        return t.json() | {"simulado": t.simulada}

    def telemetria(self) -> dict:
        t = self._peticion(Tipo.TELEMETRIA_PEDIR)
        return t.json() | {"simulado": t.simulada}

    def enviar_tensor(self, x: np.ndarray, nombre: str = "entrada", escala: float | None = None,
                      punto_cero: int | None = None, destino: str = "auto",
                      timeout: float = 10.0) -> int:
        x = np.ascontiguousarray(x)
        dt = {np.dtype(v): k for k, v in DTYPES.items()}.get(x.dtype)
        if dt is None:
            raise ValueError(f"dtype no admitido: {x.dtype}")
        datos = x.tobytes()
        id_t = random.randrange(1, 0x7FFF_FFFF)
        self._peticion(Tipo.TENSOR_INICIO, carga_json({
            "id_tensor": id_t, "nombre": nombre, "dtype": dt, "forma": list(x.shape),
            "escala": escala, "punto_cero": punto_cero, "bytes": len(datos),
            "crc32": crc32(datos), "destino": destino}), Bandera.REQUIERE_ACK)
        # Parada y espera: cada fragmento pide ACK y se reenvía si no llega. En el ESP32-S3 real
        # (2026-12-06), las ráfagas de tramas sin control de flujo perdían entre el 1 y el 11 %
        # de las tramas por una alteración al inicio de las transferencias USB (ver diario);
        # con ACK por trama no se perdió ninguna de 600 y el caudal no cambió (748 kB/s).
        for desp in range(0, len(datos), FRAGMENTO):
            carga = carga_fragmento(id_t, desp, datos[desp:desp + FRAGMENTO])
            for intento in range(REINTENTOS + 1):
                try:
                    self._peticion(Tipo.TENSOR_FRAGMENTO, carga, Bandera.REQUIERE_ACK,
                                   timeout=TIMEOUT_FRAGMENTO_S)
                    break
                except TimeoutError:
                    self.reintentos += 1
                    if intento == REINTENTOS:
                        raise
        r = self._peticion(Tipo.TENSOR_FIN, carga_fin(id_t), timeout=timeout).json()
        if not r.get("correcto"):
            raise IOError(f"CRC del tensor {id_t} incorrecto en el dispositivo: {r}")
        return id_t

    def inferir(self, id_tensor: int, repeticiones: int = 1, timeout: float = 30.0
                ) -> tuple[dict, dict | None, np.ndarray | None]:
        t = self._peticion(Tipo.INFERIR, carga_json({"id_tensor": id_tensor,
                                                     "repeticiones": repeticiones}),
                           timeout=timeout)
        r = t.json() | {"simulado": t.simulada}
        meta, arr = self.tensores_recibidos.pop(r.get("id_tensor_salida"), (None, None))
        return r, meta, arr

    def medir_enlace(self, tamanos=(64, 1024, 4096, 16384), repeticiones: int = 20,
                     modos=("parada_y_espera", "rafaga")) -> list[dict]:
        """Caudal H→D (SUMIDERO) y latencia de ida y vuelta (ECO), medidos en el host.

        - `parada_y_espera`: cada trama pide ACK antes de enviar la siguiente.
        - `rafaga`: tramas seguidas sin control de flujo; solo la última pide ACK.

        Las pérdidas se leen de los contadores del dispositivo (TELEMETRIA) antes y después.
        """
        filas = []
        simulado = bool(self.identidad and self.identidad.get("simulado"))
        for modo in modos:
            for n in tamanos:
                carga = bytes(random.Random(n).randbytes(n))
                antes = self.telemetria()
                t0 = time.perf_counter()
                ack_final = True
                for i in range(repeticiones):
                    pide = modo == "parada_y_espera" or i == repeticiones - 1
                    if pide:
                        try:
                            self._peticion(Tipo.SUMIDERO, carga, Bandera.REQUIERE_ACK, timeout=5)
                        except TimeoutError:
                            ack_final = False
                    else:
                        self._enviar(Tipo.SUMIDERO, carga)
                dt = time.perf_counter() - t0
                despues = self.telemetria()
                rtt = [self.ping_eco(carga) for _ in range(repeticiones)] if modo == modos[0] else []
                filas.append({
                    "modo": modo, "bytes_carga": n, "repeticiones": repeticiones,
                    "sumidero_s": dt, "sumidero_bytes_s": n * repeticiones / dt,
                    "acks_completos": ack_final,
                    "tramas_perdidas_disp": despues["tramas_perdidas"] - antes["tramas_perdidas"],
                    "errores_crc_disp": despues["errores_crc"] - antes["errores_crc"],
                    "eco_rtt_s_mediana": float(np.median(rtt)) if rtt else None,
                    "eco_rtt_s_min": min(rtt) if rtt else None,
                    "eco_rtt_s_max": max(rtt) if rtt else None,
                    "origen": self.tr.origen, "simulado": simulado})
        return filas

    def ping_eco(self, carga: bytes, timeout: float = 5.0) -> float:
        t0 = time.perf_counter()
        t = self._peticion(Tipo.ECO, carga, timeout=timeout, fifo=Tipo.ECO_RESPUESTA)
        if t.carga != carga:
            raise ValueError("ECO con carga distinta")
        return time.perf_counter() - t0
