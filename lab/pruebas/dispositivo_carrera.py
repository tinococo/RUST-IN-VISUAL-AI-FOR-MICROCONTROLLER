"""Dispositivo simulado con los dos motores neuronales de la carrera, solo para pruebas.

`tflm-esp-nn` y `rust-optimizado` devuelven una salida falsa determinista (función de la entrada);
los ciclos son SINTÉTICOS (Rust más rápido que C++ por defecto) y nada de esto es una medición.
En modo `inspeccion` devuelve ciclos por paso: 3 pasos en C++ y 2 (fusionados) en Rust.
"""
import numpy as np

from neuroyams_lab.protocolo import Tipo, carga_fin, carga_fragmento, carga_json, crc32
from neuroyams_lab.simulador import DispositivoSimulado

MOTORES_NEURONALES = ("tflm-esp-nn", "rust-optimizado")


def salida_falsa(x: np.ndarray) -> bytes:
    s = int(x.astype(np.int64).sum())
    return bytes([s % 251, (s * 7 + 3) % 251])


class DispositivoCarrera(DispositivoSimulado):
    def __init__(self, contratos, ciclos=None, rust_difiere=False, motores=MOTORES_NEURONALES):
        super().__init__()
        self.contratos = {c.id_dispositivo: c for c in contratos}
        self.ciclos = ciclos or {"tflm-esp-nn": 240_000, "rust-optimizado": 180_000}   # 1,00 ms y 0,75 ms
        self.rust_difiere = rust_difiere
        self.neuronales = tuple(motores)
        self.motores = ([{"nombre": "identidad", "tipo": "diagnostico", "modelos": []}]
                        + [{"nombre": m, "tipo": "neuronal", "modelos": list(self.contratos)}
                           for m in self.neuronales])
        self.configuraciones = 0

    def identidad(self):
        d = super().identidad()
        d["modelos"] = [{"motor": m, "nombre": n, "bytes": 1, "sha256": c.sha256}
                        for m in self.neuronales for n, c in self.contratos.items()]
        return d

    def _despachar(self, t):
        if t.tipo == Tipo.CONFIGURAR and t.json()["motor"] in self.neuronales:
            c = t.json()
            self.modo, self.motor, self.modelo = c["modo"], c["motor"], c["modelo"]
            self.configuraciones += 1
            k = self.contratos[c["modelo"]]
            return self._resp(Tipo.ACK, {"secuencia_ref": t.secuencia, "entrada": k.entrada, "salida": k.salida,
                                         "memoria": {"arena_total": 1 << 20}})
        return super()._despachar(t)

    def _inferir(self, t):
        if self.motor not in self.neuronales:
            return super()._inferir(t)
        p = t.json()
        d = self.tensores[p["id_tensor"]]
        datos = salida_falsa(np.frombuffer(bytes(d["datos"]), np.uint8))
        if self.rust_difiere and self.motor == "rust-optimizado":
            datos = bytes([(datos[0] + 1) % 251, datos[1]])
        id_sal = self.siguiente_id
        self.siguiente_id += 1
        out = self._tx(Tipo.TENSOR_INICIO, carga_json({
            "id_tensor": id_sal, "nombre": "salida", "dtype": "uint8", "forma": [1, 2],
            "escala": 0.0039, "punto_cero": 0, "bytes": 2, "crc32": crc32(datos), "destino": "auto"}))
        out += self._tx(Tipo.TENSOR_FRAGMENTO, carga_fragmento(id_sal, 0, datos))
        out += self._tx(Tipo.TENSOR_FIN, carga_fin(id_sal))
        ciclos = self.ciclos[self.motor]
        if self.modo == "inspeccion":
            n = 3 if self.motor == "tflm-esp-nn" else 2
            ops = [{"indice": i, "operador": ("CONV_2D", "DEPTHWISE_CONV_2D", "FULLY_CONNECTED")[i],
                    "ciclos": ciclos // n} for i in range(n)]
        else:
            ops = None
        out += self._resp(Tipo.RESULTADO, {
            "secuencia_ref": t.secuencia, "id_tensor_entrada": p["id_tensor"], "id_tensor_salida": id_sal,
            "motor": self.motor, "modelo": self.modelo, "modo": self.modo, "origen": "simulador",
            "sintetico": True, "repeticiones": 1, "ciclos": [ciclos + 5000], "ciclos_motor": [ciclos],
            "tiempo_us": [ciclos // 240], "por_operador": ops,
            "memoria": {"arena_total": 1 << 20, "arena_bytes": 1000, "sram_libre": 1, "psram_libre": 1}})
        return out
