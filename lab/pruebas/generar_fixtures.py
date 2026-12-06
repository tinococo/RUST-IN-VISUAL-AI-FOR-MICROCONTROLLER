"""Genera `fixtures/tramas-v1.json`: vectores de compatibilidad del protocolo v1.

Los consumen las pruebas de Python y las del crate Rust del firmware. Son
deterministas: timestamps y sesiones fijos.
"""
import json
from pathlib import Path

from neuroyams_lab.protocolo import (Bandera, Tipo, Trama, carga_fin, carga_fragmento,
                                     carga_json, codificar, crc32)

CASOS = [
    ("hola", Trama(Tipo.HOLA, carga_json({"protocolo": 1, "host": "neuroyams-lab"}), 0, 0x1234, 0, 1_765_000_000_000_000)),
    ("ping_vacio", Trama(Tipo.PING, b"", 0, 0x1234, 1, 2)),
    ("pong_simulado", Trama(Tipo.PONG, b"abc", Bandera.RESPUESTA | Bandera.SIMULADO, 0x1234, 7, 3)),
    ("fragmento", Trama(Tipo.TENSOR_FRAGMENTO, carga_fragmento(0xDEADBEEF, 16376, bytes(range(256))), 0, 0xFFFF, 0xFFFFFFFF, 0xFFFFFFFFFFFFFFFF)),
    ("fin", Trama(Tipo.TENSOR_FIN, carga_fin(42), Bandera.REQUIERE_ACK, 1, 9, 10)),
    ("error", Trama(Tipo.ERROR, carga_json({"secuencia_ref": 3, "codigo": "tensor_desconocido", "mensaje": "ñ"}), Bandera.RESPUESTA | Bandera.ERROR, 5, 4, 11)),
]

if __name__ == "__main__":
    out = {"version": 1, "crc32_123456789": f"{crc32(b'123456789'):08x}", "casos": []}
    for nombre, t in CASOS:
        out["casos"].append({"nombre": nombre, "tipo": int(t.tipo), "banderas": int(t.banderas),
                             "sesion": t.sesion, "secuencia": t.secuencia,
                             "timestamp_us": t.timestamp_us, "carga_hex": t.carga.hex(),
                             "trama_hex": codificar(t).hex()})
    p = Path(__file__).parent / "fixtures" / "tramas-v1.json"
    p.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(p, len(out["casos"]))
