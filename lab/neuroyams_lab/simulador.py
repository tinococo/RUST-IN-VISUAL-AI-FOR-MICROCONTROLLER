"""Dispositivo simulado: implementación ejecutable del lado ESP32-S3 del protocolo v1.

Es la referencia de comportamiento del firmware (`firmware/neuroyams-lab-fw`).
Toda trama que emite lleva la bandera SIMULADO y `"origen": "simulador"`. Los
ciclos y tiempos que informa son **sintéticos** (modelo de coste fijo y
determinista, `"sintetico": true`); no son mediciones de ningún hardware.
"""
from __future__ import annotations

import json
import struct

import numpy as np

from .protocolo import (MAX_CARGA, Bandera, Decodificador, Emisor, Tipo, carga_fin,
                        carga_fragmento, carga_json, crc32, leer_fragmento)

DTYPES = {"uint8": np.uint8, "int8": np.int8, "int16": np.int16, "int32": np.int32,
          "float32": np.float32}
SATURACION = {"uint8": (0, 255), "int8": (-128, 127)}
# Modelo de coste sintético (no medido): ciclos = BASE + POR_BYTE · bytes.
CICLOS_BASE, CICLOS_POR_BYTE, CPU_MHZ = 1000, 4, 240
MAX_TENSORES_RETENIDOS = 4  # igual que nucleo/src/sesion.rs
MAX_TENSOR_BYTES = 4 * 1024 * 1024
FRAGMENTO = MAX_CARGA - 8
# Igual que el firmware: RESULTADO debe caber en MAX_CARGA.
MAX_REPETICIONES = 512


def motor_estadisticas(x: np.ndarray, dtype: str) -> np.ndarray:
    """Por canal (último eje): mínimo, máximo, suma y saturaciones, como int32 [C, 4]."""
    c = x.reshape(-1, x.shape[-1]).astype(np.int64)
    lo, hi = SATURACION[dtype]  # solo uint8 e int8
    sat = ((c == lo) | (c == hi)).sum(0)
    return np.stack([c.min(0), c.max(0), c.sum(0), sat], 1).astype(np.int32)


class DispositivoSimulado:
    """Recibe bytes del host y devuelve los bytes de respuesta."""

    motores = [{"nombre": "identidad", "tipo": "diagnostico", "modelos": []},
               {"nombre": "estadisticas", "tipo": "diagnostico", "modelos": []}]

    def __init__(self, reloj_us=None):
        self._t0 = 0
        self._reloj = reloj_us
        self.dec = Decodificador()
        self.em = Emisor(banderas_fijas=Bandera.SIMULADO, reloj_us=self._uptime)
        self.reiniciar()
        self.bytes_rx = self.bytes_tx = self.sumidero_bytes = 0
        self.arranque = b"ESP-ROM:esp32s3-20210327 (SIMULADO)\r\nneuroyams-lab-fw simulador listo\r\n"

    def _uptime(self) -> int:
        if self._reloj:
            return self._reloj()
        self._t0 += 1
        return self._t0  # reloj lógico determinista (µs simulados)

    def reiniciar(self):
        self.tensores: dict[int, dict] = {}
        self.modo, self.motor, self.modelo = "observacion", "identidad", None
        self.siguiente_id = 0x8000_0000

    # ---- entrada ----
    def recibir(self, datos: bytes) -> bytes:
        self.bytes_rx += len(datos)
        salida = bytearray()
        for ev in self.dec.alimentar(datos, t=0.0):
            if ev.trama is not None:
                salida += self._atender(ev.trama)
        self.bytes_tx += len(salida)
        return bytes(salida)

    def _tx(self, tipo, carga=b"", banderas=0) -> bytes:
        return self.em.trama(tipo, carga, banderas)[1]

    def _resp(self, tipo, obj: dict) -> bytes:
        return self._tx(tipo, carga_json(obj), Bandera.RESPUESTA)

    def _error(self, ref: int, codigo: str, mensaje: str) -> bytes:
        return self._tx(Tipo.ERROR, carga_json({"secuencia_ref": ref, "codigo": codigo,
                                                "mensaje": mensaje}),
                        Bandera.RESPUESTA | Bandera.ERROR)

    def _atender(self, t) -> bytes:
        try:
            return self._despachar(t)
        except (ValueError, KeyError, json.JSONDecodeError, struct.error) as e:
            return self._error(t.secuencia, "peticion_invalida", str(e))

    def _despachar(self, t) -> bytes:
        tipo, ref = t.tipo, t.secuencia
        ack = (self._resp(Tipo.ACK, {"secuencia_ref": ref})
               if t.banderas & Bandera.REQUIERE_ACK else b"")
        if tipo == Tipo.HOLA:
            self.em.sesion = t.sesion
            self.reiniciar()
            return self._resp(Tipo.IDENTIDAD, self.identidad() | {"secuencia_ref": ref})
        if tipo == Tipo.PING:
            return self._tx(Tipo.PONG, t.carga, Bandera.RESPUESTA)
        if tipo == Tipo.ECO:
            return self._tx(Tipo.ECO_RESPUESTA, t.carga, Bandera.RESPUESTA)
        if tipo == Tipo.SUMIDERO:
            self.sumidero_bytes += len(t.carga)
            return ack
        if tipo == Tipo.REINICIAR_SESION:
            self.reiniciar()
            return self._resp(Tipo.ACK, {"secuencia_ref": ref})
        if tipo == Tipo.CONFIGURAR:
            c = t.json()
            if c["modo"] not in ("observacion", "inspeccion", "benchmark"):
                return self._error(ref, "modo_desconocido", c["modo"])
            if c["motor"] not in {m["nombre"] for m in self.motores}:
                return self._error(ref, "motor_desconocido", c["motor"])
            self.modo, self.motor, self.modelo = c["modo"], c["motor"], c.get("modelo")
            return self._resp(Tipo.ACK, {"secuencia_ref": ref})
        if tipo == Tipo.TENSOR_INICIO:
            d = t.json()
            if d["bytes"] > MAX_TENSOR_BYTES:
                return self._error(ref, "tensor_demasiado_grande", str(d["bytes"]))
            d["datos"] = bytearray(d["bytes"])
            self.tensores.pop(d["id_tensor"], None)
            # Como el firmware (MAX_TENSORES_RETENIDOS): se libera el más antiguo.
            while len(self.tensores) >= MAX_TENSORES_RETENIDOS:
                del self.tensores[next(iter(self.tensores))]
            self.tensores[d["id_tensor"]] = d
            return ack
        if tipo == Tipo.TENSOR_FRAGMENTO:
            i, desp, datos = leer_fragmento(t.carga)
            d = self.tensores.get(i)
            if d is None:
                return self._error(ref, "tensor_desconocido", str(i))
            if desp + len(datos) > d["bytes"]:
                return self._error(ref, "fragmento_fuera_de_rango", f"{desp}+{len(datos)}")
            d["datos"][desp:desp + len(datos)] = datos
            return ack
        if tipo == Tipo.TENSOR_FIN:
            (i,) = struct.unpack_from("<I", t.carga)
            d = self.tensores.get(i)
            if d is None:
                return self._error(ref, "tensor_desconocido", str(i))
            c = crc32(bytes(d["datos"]))
            d["correcto"] = c == d["crc32"]
            return self._resp(Tipo.TENSOR_RECIBIDO, {"secuencia_ref": ref, "id_tensor": i,
                                                     "bytes": d["bytes"], "crc32": c,
                                                     "correcto": d["correcto"]})
        if tipo == Tipo.INFERIR:
            return self._inferir(t)
        if tipo == Tipo.TELEMETRIA_PEDIR:
            return self._resp(Tipo.TELEMETRIA, self.telemetria() | {"secuencia_ref": ref})
        return self._error(ref, "tipo_desconocido", f"0x{tipo:02X}")

    def identidad(self) -> dict:
        return {"protocolo": 1, "origen": "simulador", "firmware": "neuroyams-lab-fw",
                "version": "0.1.0-sim", "commit": None, "chip": "esp32s3", "revision": None,
                "flash_bytes": 16 * 2**20, "psram_bytes": 8 * 2**20, "cpu_mhz": CPU_MHZ,
                "max_carga": MAX_CARGA, "max_tensor_bytes": MAX_TENSOR_BYTES,
                "motores": self.motores}

    def telemetria(self) -> dict:
        usados = sum(d["bytes"] for d in self.tensores.values())
        return {"origen": "simulador", "sintetico": True, "uptime_us": self._t0,
                "ciclos": self._t0 * CPU_MHZ, "cpu_mhz": CPU_MHZ,
                "sram_libre": 300_000, "sram_minima": 300_000,
                "psram_libre": 8 * 2**20 - usados, "tramas_rx": self.dec.stats.tramas,
                "tramas_tx": self.em.secuencia, "errores_crc": self.dec.stats.errores_crc,
                "tramas_perdidas": self.dec.stats.perdidas,
                "cabeceras_invalidas": self.dec.stats.cabeceras_invalidas,
                "timeouts": self.dec.stats.timeouts, "bytes_consola": self.dec.stats.bytes_consola,
                "bytes_rx": self.bytes_rx,
                "bytes_tx": self.bytes_tx}

    def _inferir(self, t) -> bytes:
        ref = t.secuencia
        p = t.json()
        d = self.tensores.get(p["id_tensor"])
        if d is None or not d.get("correcto"):
            return self._error(ref, "tensor_no_valido", str(p["id_tensor"]))
        rep = max(1, int(p.get("repeticiones", 1)))
        if rep > MAX_REPETICIONES:
            return self._error(ref, "repeticiones_excesivas", str(rep))
        x = np.frombuffer(bytes(d["datos"]), DTYPES[d["dtype"]]).reshape(d["forma"])
        if self.motor == "estadisticas" and d["dtype"] not in SATURACION:
            return self._error(ref, "dtype_no_admitido", d["dtype"])
        if self.motor == "identidad":
            y, nombre, escala, zp = x, "salida_identidad", d.get("escala"), d.get("punto_cero")
        else:
            y, nombre, escala, zp = motor_estadisticas(x, d["dtype"]), "estadisticas", None, None
        ciclos = CICLOS_BASE + CICLOS_POR_BYTE * x.nbytes
        salida = bytearray()
        id_sal = self.siguiente_id
        self.siguiente_id += 1
        datos = np.ascontiguousarray(y).tobytes()
        dt = {np.dtype(v): k for k, v in DTYPES.items()}[y.dtype]
        salida += self._tx(Tipo.TENSOR_INICIO, carga_json({
            "id_tensor": id_sal, "nombre": nombre, "dtype": dt, "forma": list(y.shape),
            "escala": escala, "punto_cero": zp, "bytes": len(datos), "crc32": crc32(datos),
            "destino": "auto"}))
        for desp in range(0, len(datos), FRAGMENTO):
            salida += self._tx(Tipo.TENSOR_FRAGMENTO,
                               carga_fragmento(id_sal, desp, datos[desp:desp + FRAGMENTO]))
        salida += self._tx(Tipo.TENSOR_FIN, carga_fin(id_sal))
        salida += self._resp(Tipo.RESULTADO, {
            "secuencia_ref": ref, "id_tensor_entrada": p["id_tensor"], "id_tensor_salida": id_sal,
            "motor": self.motor, "modelo": self.modelo, "modo": self.modo, "origen": "simulador",
            "sintetico": True, "repeticiones": rep, "ciclos": [ciclos] * rep,
            "tiempo_us": [ciclos // CPU_MHZ] * rep, "por_operador": None,
            "memoria": {"sram_libre": 300_000, "psram_libre": 8 * 2**20, "arena_bytes": None,
                        "scratch_bytes": None, "persistente_bytes": None,
                        "pila_bytes": None}})
        return bytes(salida)
