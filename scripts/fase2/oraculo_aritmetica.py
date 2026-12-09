#!/usr/bin/env python3
"""Oráculo de la aritmética de punto fijo de TFLM (Fase II, PT1.1).

Transcripción en Python, con enteros de precisión arbitraria, de:
  - SaturatingRoundingDoublingHighMul   (fixedpoint.h:327-337)
  - RoundingDivideByPOT                 (fixedpoint.h:355-367)
  - MultiplyByQuantizedMultiplier int32 (common.cc:79-87)
  - ...SmallerThanOneExp / ...GreaterThanOne (common.h:390-400)
  - forma suelo de SRDHM (Lema 1)
Rutas bajo upstream/tflite-micro/tensorflow/lite/micro/kernels/internal/.

Genera los vectores de la §9.1 del diseño: bordes y 10^6 casos aleatorios por función
con semilla fija. Los mismos vectores se regeneran en `tests/aritmetica.rs` con el mismo
PRNG (splitmix64) y se comparan mediante un hash FNV-1a de 64 bits de las salidas
(int32 little-endian, en orden de generación). Uso:

  python -I scripts/fase2/oraculo_aritmetica.py                  # imprime hashes (JSON)
  python -I scripts/fase2/oraculo_aritmetica.py --salida DIR     # además vuelca vectores CSV
"""
import argparse
import json
import os
import struct
import sys

M64 = (1 << 64) - 1
SEMILLA = 0x4E4555524F59414D  # "NEUROYAM"
N_ALEATORIOS = 1_000_000
I32_MIN, I32_MAX = -(1 << 31), (1 << 31) - 1

BORDES = [
    I32_MIN, I32_MIN + 1, -(1 << 30) - 1, -(1 << 30), -(1 << 30) + 1, -1, 0, 1,
    (1 << 30) - 1, 1 << 30, (1 << 30) + 1, I32_MAX - 1, I32_MAX,
]


def envolver32(v):
    """Reducción a int32 con complemento a dos (como la conversión de C)."""
    v &= 0xFFFFFFFF
    return v - (1 << 32) if v >= (1 << 31) else v


def div_trunc(a, b):
    """División entera truncando hacia cero (como `/` de C)."""
    q = abs(a) // abs(b)
    return q if (a >= 0) == (b > 0) else -q


def srdhm(a, b):
    overflow = a == b and a == I32_MIN
    ab = a * b
    nudge = (1 << 30) if ab >= 0 else (1 - (1 << 30))
    r = envolver32(div_trunc(ab + nudge, 1 << 31))
    return I32_MAX if overflow else r


def rdbpot(x, e):
    assert 0 <= e <= 31
    mask = (1 << e) - 1
    remainder = x & mask  # x negativo: el AND de Python equivale al de complemento a dos
    threshold = (mask >> 1) + (1 if x < 0 else 0)
    return (x >> e) + (1 if remainder > threshold else 0)


def mbqm(x, mult, shift):
    ls = shift if shift > 0 else 0
    rs = 0 if shift > 0 else -shift
    return rdbpot(srdhm(envolver32(x * (1 << ls)), mult), rs)


def mbqm_menor(x, mult, shift):
    assert shift <= 0
    return rdbpot(srdhm(x, mult), -shift)


def mbqm_mayor(x, mult, shift):
    assert shift >= 0
    return srdhm(envolver32(x * (1 << shift)), mult)


def srdhm_suelo(a, b):
    assert not (a == I32_MIN and b == I32_MIN)
    return envolver32((a * b + (1 << 30)) >> 31)


class SplitMix64:
    def __init__(self, semilla):
        self.s = semilla & M64

    def sig(self):
        self.s = (self.s + 0x9E3779B97F4A7C15) & M64
        z = self.s
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & M64
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & M64
        return z ^ (z >> 31)


def casos():
    """Generador de (x, y, mult, e, shift_full, shift_menor, shift_mayor), con bordes primero.

    Los bordes se emiten por separado en `vectores()`; aquí solo los aleatorios.
    Definición exacta (idéntica en Rust):
      r1 -> x = int32(r1 & 0xFFFFFFFF), y = int32(r1 >> 32)
      r2 -> mult = 2^30 + (r2 & 0x3FFFFFFF); sel = r2 >> 32 (32 bits)
      e = sel % 32; k = (sel >> 8) % 39
      shift_full = k - 31; shift_menor = -((sel >> 8) % 32); shift_mayor = (sel >> 8) % 8
    """
    rng = SplitMix64(SEMILLA)
    for _ in range(N_ALEATORIOS):
        r1 = rng.sig()
        r2 = rng.sig()
        x = envolver32(r1 & 0xFFFFFFFF)
        y = envolver32(r1 >> 32)
        mult = (1 << 30) + (r2 & 0x3FFFFFFF)
        sel = r2 >> 32
        e = sel % 32
        k = (sel >> 8) % 39
        yield x, y, mult, e, k - 31, -((sel >> 8) % 32), (sel >> 8) % 8


FUNCIONES = ["srdhm", "rdbpot", "mbqm", "mbqm_menor", "mbqm_mayor", "srdhm_suelo"]


def vectores():
    """Produce (función, entradas, salida) en el orden canónico: bordes y luego aleatorios."""
    for a in BORDES:
        for b in BORDES:
            yield "srdhm", (a, b), srdhm(a, b)
            if not (a == I32_MIN and b == I32_MIN):
                yield "srdhm_suelo", (a, b), srdhm_suelo(a, b)
    for x in BORDES:
        for e in range(32):
            yield "rdbpot", (x, e), rdbpot(x, e)
    for x in BORDES:
        for m in BORDES:
            for s in range(-31, 8):
                yield "mbqm", (x, m, s), mbqm(x, m, s)
            for s in range(-31, 1):
                yield "mbqm_menor", (x, m, s), mbqm_menor(x, m, s)
            for s in range(0, 8):
                yield "mbqm_mayor", (x, m, s), mbqm_mayor(x, m, s)
    for x, y, mult, e, sf, sm, sy in casos():
        yield "srdhm", (x, y), srdhm(x, y)
        yield "srdhm", (x, mult), srdhm(x, mult)
        if not (x == I32_MIN and y == I32_MIN):
            yield "srdhm_suelo", (x, y), srdhm_suelo(x, y)
        yield "srdhm_suelo", (x, mult), srdhm_suelo(x, mult)
        yield "rdbpot", (x, e), rdbpot(x, e)
        yield "mbqm", (x, mult, sf), mbqm(x, mult, sf)
        yield "mbqm_menor", (x, mult, sm), mbqm_menor(x, mult, sm)
        yield "mbqm_mayor", (x, mult, sy), mbqm_mayor(x, mult, sy)


FNV_BASE = 0xCBF29CE484222325
FNV_PRIMO = 0x100000001B3


def fnv1a(h, valor_i32):
    for byte in struct.pack("<i", valor_i32):
        h = ((h ^ byte) * FNV_PRIMO) & M64
    return h


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--salida", help="directorio (fuera del repositorio) donde volcar los vectores CSV")
    args = ap.parse_args()
    hashes = {f: FNV_BASE for f in FUNCIONES}
    cuentas = {f: 0 for f in FUNCIONES}
    archivos = {}
    if args.salida:
        os.makedirs(args.salida, exist_ok=True)
        for f in FUNCIONES:
            archivos[f] = open(os.path.join(args.salida, f + ".csv"), "w", encoding="utf-8")
    for f, entradas, salida in vectores():
        hashes[f] = fnv1a(hashes[f], salida)
        cuentas[f] += 1
        if archivos:
            archivos[f].write(",".join(map(str, entradas + (salida,))) + "\n")
    for a in archivos.values():
        a.close()
    resultado = {
        "semilla": f"0x{SEMILLA:016X}",
        "aleatorios_por_funcion": N_ALEATORIOS,
        "funciones": {f: {"casos": cuentas[f], "fnv1a64": f"0x{hashes[f]:016X}"} for f in FUNCIONES},
    }
    json.dump(resultado, sys.stdout, indent=2)
    print()


if __name__ == "__main__":
    main()
