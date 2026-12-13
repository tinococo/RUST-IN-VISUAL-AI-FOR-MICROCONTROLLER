"""Compara cada caja del postprocesado Rust y C en las DLL de Windows."""
import argparse
import ctypes as ct
from pathlib import Path
import random
import struct


def comparar(c, rust, nombre, datos, maximo):
    resultados = []
    for funcion in (getattr(c, "ny_" + nombre), getattr(rust, "ny_rust_" + nombre)):
        cajas = (ct.c_float * (5 * maximo))()
        funcion.argtypes = [ct.c_void_p] * (len(datos) + 1)
        funcion.restype = ct.c_uint
        n = funcion(*datos, cajas)
        assert n <= maximo
        resultados.append((n, bytes(cajas)[:20 * n]))
    assert resultados[0] == resultados[1], nombre
    return resultados[0][0]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for nombre in ("dll_c", "dll_rust", "fixtures"):
        p.add_argument(nombre, type=Path)
    args = p.parse_args()
    c, rust = (ct.CDLL(str(d.resolve())) for d in (args.dll_c, args.dll_rust))
    rng = random.Random(381)
    for modelo, nombre, maximo in [
        ("swift-yolo-person-192", "swift_personas", 2268),
        ("tinyengine-detection", "te_personas", 10),
    ]:
        fixture = (args.fixtures / modelo / "salida.bin").read_bytes()
        for caso in range(17):
            if nombre == "swift_personas":
                raw = fixture if caso == 0 else rng.randbytes(len(fixture))
                datos = [(ct.c_int8 * len(raw)).from_buffer_copy(raw)]
            else:
                raw = fixture if caso == 0 else struct.pack(
                    "<7560f", *(rng.uniform(-8, 8) for _ in range(7560))
                )
                datos = []
                desplazamiento = 0
                for longitud in (360, 1440, 5760):
                    datos.append((ct.c_float * longitud).from_buffer_copy(raw, desplazamiento))
                    desplazamiento += 4 * longitud
            n = comparar(c, rust, nombre, datos, maximo)
            if caso == 0:
                print(f"{modelo}, MOT17-09/1: {n} cajas")
        print("17/17 casos con conteo, coordenadas y puntuaciones idénticos byte a byte")


if __name__ == "__main__":
    main()
