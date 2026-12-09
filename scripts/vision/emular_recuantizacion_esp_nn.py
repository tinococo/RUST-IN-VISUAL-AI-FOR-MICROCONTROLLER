#!/usr/bin/env python3
"""Emula en enteros las recuantizaciones de ESP-NN (ESP32-S3) y TFLM.

Compara, bit a bit, cada variante de ESP-NN con la referencia de TFLM
``MultiplyByQuantizedMultiplier`` de doble redondeo
(``tensorflow/lite/micro/kernels/internal/common.cc``, rama
``#if TFLITE_SINGLE_ROUNDING`` falsa, que es la de por defecto):

    RoundingDivideByPOT(SaturatingRoundingDoublingHighMul(x * 2^ls, m), rs)

Cada variante transcribe instrucción a instrucción el ensamblador o el C de
ESP-NN 9f16d67 (rutas en ``VARIANTES``). Las operaciones de 32 bits se emulan
con aritmética entera exacta (numpy int64) y se reducen a 32 bits con
``envolver32`` (instrucciones escalares ``add``, ``sll``, ``src``...) o
``saturar32`` (``ee.vadds.s32``/``ee.vsubs.s32``). ``mulsh``/``mull`` son la
palabra alta/baja del producto con signo de 64 bits.

Supuestos de semántica no contrastados con el TRM del ESP32-S3 (ver docs):
``ee.vadds.s32``/``ee.vsubs.s32`` saturan; ``ee.vsr.32`` es un desplazamiento
aritmético; ``ee.vsl.32`` es lógico a la izquierda.

Salida: ``results/runtime/kernels-esp-nn/recuantizacion-comparacion.csv``.
"""

from __future__ import annotations

import argparse
import csv
import random
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parents[2]
SALIDA = RAIZ / "results" / "kernels-esp-nn" / "recuantizacion-comparacion.csv"

I32_MIN = -(1 << 31)
I32_MAX = (1 << 31) - 1
SEMILLA = 20261205


def envolver32(v: np.ndarray) -> np.ndarray:
    """Reduce a int32 en complemento a dos (aritmética modular de 32 bits)."""
    return ((v + (1 << 31)) & 0xFFFFFFFF) - (1 << 31)


def saturar32(v: np.ndarray) -> np.ndarray:
    return np.clip(v, I32_MIN, I32_MAX)


def desplazamientos(s: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    ls = np.where(s > 0, s, 0)
    rs = np.where(s > 0, 0, -s)
    return ls, rs


def mulsh(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Palabra alta con signo del producto de 64 bits (floor(a*b / 2^32))."""
    return (a * b) >> 32


# --- Referencias TFLM ----------------------------------------------------------

def tflm_srdhm(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """fixedpoint.h: SaturatingRoundingDoublingHighMul<int32_t>."""
    desborde = (a == b) & (a == I32_MIN)
    ab = a * b
    nudge = np.where(ab >= 0, 1 << 30, 1 - (1 << 30))
    t = ab + nudge
    q = np.where(t >= 0, t >> 31, -((-t) >> 31))  # división C: trunca hacia 0
    return np.where(desborde, I32_MAX, envolver32(q))


def tflm_rdbpot(x: np.ndarray, e: np.ndarray) -> np.ndarray:
    """fixedpoint.h: RoundingDivideByPOT (mask con 1ll << exponent)."""
    mask = (np.int64(1) << e) - 1
    resto = x & mask
    umbral = (mask >> 1) + (x < 0)
    return (x >> e) + (resto > umbral)


def tflm_doble(x, m, s):
    """common.cc: MultiplyByQuantizedMultiplier, doble redondeo (por defecto)."""
    ls, rs = desplazamientos(s)
    return tflm_rdbpot(tflm_srdhm(envolver32(x << ls), m), rs)


def tflm_simple(x, m, s):
    """common.cc con TFLITE_SINGLE_ROUNDING=1 (solo como contexto)."""
    total = 31 - s
    redondeo = np.int64(1) << (total - 1)
    return envolver32((x * m + redondeo) >> total)


# --- Variantes de ESP-NN -------------------------------------------------------

def esp_c_exacta(x, m, s):
    """common_functions.h: esp_nn_multiply_by_quantized_mult (C)."""
    ls, rs = desplazamientos(s)
    a = envolver32(x << ls)
    desborde = (a == m) & (a == I32_MIN)
    nudge = np.where((a < 0) ^ (m < 0), 1 - (1 << 30), 1 << 30)
    v = a * m + nudge
    # esp_nn_pick_sat_high32_of64: to_add = sign & ((1ul << 31) - 1)
    r = envolver32((v + np.where(v < 0, (1 << 31) - 1, 0)) >> 31)
    r = np.where(desborde, I32_MAX, r)
    # esp_nn_div_by_power_of_two: mask = (1 << exponent) - 1 en int (envuelve)
    mask = envolver32((np.int64(1) << rs) - 1)
    resto = r & mask
    res = r >> rs
    umbral = (mask >> 1) + (res < 0)
    return res + (resto > umbral)


def esp_c_rapida(x, m, s):
    """common_functions.h: esp_nn_multiply_by_quantized_mult_fast (CONFIG_NN_SKIP_NUDGE)."""
    ls, rs = desplazamientos(s)
    a = envolver32(x << ls)
    r = envolver32((a * m + (1 << 30)) >> 31)
    # esp_nn_div_by_power_of_two_fast: (val + to_add) >> exponent en int32
    sumando = (np.int64(1) << np.maximum(rs - 1, 0)) - (r < 0)
    return np.where(rs > 0, envolver32(r + sumando) >> rs, r)


def esp_asm(x, m, s, nudge=True):
    """esp_nn_multiply_by_quantized_mult_esp32s3.S (4 carriles, un solo shift)."""
    ls = np.where(s >= 0, s, 0)
    q0 = envolver32(x << ls)                      # ee.vsl.32 si shift >= 0
    p = m * q0                                    # mulsh/mull
    r = envolver32((p + ((1 << 30) if nudge else 0)) >> 31)  # nudge con acarreo + src 31
    e = np.where(s < 0, -s, 0)
    neg = np.where(r < 0, -1, 0)                  # ee.vcmp.lt.s32 contra cero
    sumando = np.int64(1) << np.maximum(e - 1, 0)  # ssl/sll: 1 << (e - 1)
    q1 = saturar32(sumando + neg)                 # ee.vadds.s32
    q0d = saturar32(r + q1) >> e                  # ee.vadds.s32 + ee.vsr.32
    return np.where(s < 0, q0d, r)


def esp_asm_sin_nudge(x, m, s):
    return esp_asm(x, m, s, nudge=False)


def _rdbpot_vectorial(r, rs):
    """RoundingDivideByPOT de ver1 y kxk: andq, vcmp.lt, vsubs, vcmp.gt, vsubs."""
    mask = envolver32((np.int64(1) << rs) - 1)    # ssl/sll + addi -1
    resto = r & mask                              # ee.andq
    q7 = r >> rs                                  # ssr + sra
    neg = np.where(q7 < 0, -1, 0)                 # ee.vcmp.lt.s32
    umbral = saturar32((mask >> 1) - neg)         # mask >> 1, ee.vsubs.s32
    inc = np.where(resto > umbral, -1, 0)         # ee.vcmp.gt.s32
    return saturar32(q7 - inc)                    # ee.vsubs.s32


def esp_asm_ver1(x, m, s):
    """esp_nn_multiply_by_quantized_mult_ver1_esp32s3.S (shift y mult por carril)."""
    ls, rs = desplazamientos(s)
    xs = envolver32(x << ls)                      # ssl + sll
    r = envolver32((m * xs + (1 << 30)) >> 31)    # mull/mulsh, nudge con acarreo, src 31
    return _rdbpot_vectorial(r, rs)


def esp_requant_s3(x, m, s):
    """esp_nn_conv_inline_esp32s3.h: esp_nn_requant_s3 (exacta para mult >= 0)."""
    ls, rs = desplazamientos(s)
    v = envolver32(x << ls)
    r = envolver32((v * m + (1 << 30)) >> 31)     # hi << 1 | lo_n >> 31
    mask = envolver32((np.int64(1) << rs) - 1)
    resto = r & mask
    res = r >> rs
    return res + (resto > (mask >> 1) + (res < 0))


def fc_requant(x, m, s):
    """esp_nn_fc_requant_esp32s3.h: fc_requant (mult >= 0, shift >= -31)."""
    ls, rs = desplazamientos(s)
    v = envolver32(x << ls)
    p = v * m
    r = envolver32(envolver32(p >> 31) + ((p >> 30) & 1))
    res = r >> rs                                 # ssr + sra
    # ssr + sll: frac = r << (32 - rs) como uint32; 0 si rs = 0 (SAR = 0)
    frac = np.where(rs > 0, (r << (32 - rs)) & 0xFFFFFFFF, 0)
    return res + (frac > 0x7FFFFFFF + (r < 0))


def conv1x1_req4(x, m, s):
    """esp_nn_conv_s8_mult8_1x1_esp32s3.S: REQUANT4 + redondeo de .requant_done."""
    ls, rs = desplazamientos(s)
    v = envolver32(x << ls)                       # add acc+bias; ssl/sll
    p = v * m
    r = envolver32(envolver32(p >> 31) + ((p >> 30) & 1))  # src 31 + extui bit 30
    sumando = np.int64(1) << np.maximum(rs - 1, 0)          # ee.vsl.32 de 1
    q3 = saturar32(np.where(r < 0, -1, 0) + sumando)        # ee.vadds.s32
    rr = saturar32(r + q3) >> rs                            # ee.vadds.s32 + ee.vsr.32
    return np.where(rs > 0, rr, r)


def conv1x1_fastreq4(x, m, s, oy):
    """FASTREQ4 + .fast_requant_done/.fast_rs0 (desplazamiento de salida plegado).

    Devuelve y = requant + o_y antes del clamp (la ruta suma o_y dentro).
    """
    ls, rs = desplazamientos(s)
    t = envolver32(envolver32(4 * x) << ls)       # addx4 (acc*4 + 4*bias), sll
    u = mulsh(t, m)
    termino = envolver32(np.where(rs > 0, 1 + (np.int64(1) << rs), 1)
                         + envolver32(oy << (rs + 1)))       # tabla por OC
    corr = np.where(u < -1, -1, 0)                # ee.vcmp.lt.s32 contra -1
    y = saturar32(u + termino)                    # ee.vadds.s32
    y = np.where(rs > 0, saturar32(saturar32(y + corr) + corr), y)
    return y >> (rs + 1)                          # wsr.sar rs+1, ee.vsr.32


def fastreq4_valida(x, m, s):
    ls, rs = desplazamientos(s)
    return (ls <= 28) & (rs <= 21) & (np.abs(x) < (np.int64(1) << (29 - np.minimum(ls, 28))))


def accx_rapida(x, m, s, oy):
    """esp_nn_conv_s8_1x1_accx_esp32s3.c: REQUANT_STORE / accx_requant_one."""
    ls, rs = desplazamientos(s)
    t = envolver32(4 * x)                         # addx4 acc, b4
    u = mulsh(t, m)
    mm = envolver32(u + 1) >> 31                  # addi 1, srai 31
    r = envolver32(1 + (np.int64(1) << rs) + envolver32(oy << (rs + 1)))
    t2 = envolver32(envolver32(u + r) + 2 * mm)   # add, addx2
    return t2 >> (rs + 1)                         # wsr.sar rs+1, sra


def accx_valida(x, m, s):
    ls, rs = desplazamientos(s)
    return (ls == 0) & (rs >= 1) & (rs <= 21) & (np.abs(x) < (1 << 29))


def kxk_2x(x, m, s):
    """esp_nn_depthwise_conv_s8_kxk_esp32s3.c: KXK_REQ_PAIR_2X / KXK_DLANE_2PX."""
    ls, rs = desplazamientos(s)
    x2 = envolver32(2 * x)                        # el stage guarda 2x
    p = x2 * m
    r = envolver32((p >> 32) + ((p & 0xFFFFFFFF) >> 31))  # mulsh + srli(mull, 31)
    return _rdbpot_vectorial(r, rs)


def kxk_2x_valida(x, m, s):
    ls, _ = desplazamientos(s)
    return (ls == 0) & (np.abs(x) < (1 << 30))


def add_s8_asm(x, m, s):
    """esp_nn_add_s8_esp32s3.S, bucle vectorial: SRDHM y redondeo con dos vadds."""
    r = envolver32((m * x + (1 << 30)) >> 31)
    e = -s
    neg = np.where(r < 0, -1, 0)
    sumando = np.int64(1) << np.maximum(e - 1, 0)
    rr = saturar32(saturar32(r + neg) + sumando) >> e
    return np.where(e >= 1, rr, r)


def add_s8_asm_resto(x, m, s):
    """esp_nn_add_s8_esp32s3.S, .process_leftover: sub/add escalares (envuelven)."""
    r = envolver32((m * x + (1 << 30)) >> 31)
    e = -s
    sumando = (np.int64(1) << np.maximum(e - 1, 0)) - (r < 0)
    return np.where(e >= 1, envolver32(r + sumando) >> e, r)


# --- Mecanismos de discrepancia (predicados exactos) ---------------------------

def _xs_r(x, m, s):
    ls, rs = desplazamientos(s)
    xs = envolver32(x << ls)
    return xs, (xs * m + (1 << 30)) >> 31, rs


def mec_minmin(x, m, s):
    """SRDHM sin saturación: x*2^ls = m = INT32_MIN (TFLM devuelve INT32_MAX)."""
    xs, _, _ = _xs_r(x, m, s)
    return (xs == I32_MIN) & (m == I32_MIN)


def mec_suma_redondeo(x, m, s):
    """r + 2^(rs-1) desborda int32: rs >= 1 y r >= 2^31 - 2^(rs-1)."""
    _, r, rs = _xs_r(x, m, s)
    return (rs >= 1) & (r >= (np.int64(1) << 31) - (np.int64(1) << np.maximum(rs - 1, 0)))


def mec_suma_o_minmin(x, m, s):
    return mec_suma_redondeo(x, m, s) | mec_minmin(x, m, s)


# nombre, función, fuente, tipo, precondición, mecanismo que explica discrepancias
# tipo "r": devuelve el valor recuantizado (sin o_y); "y": devuelve y con o_y plegado.
TODAS = lambda x, m, s: np.ones(x.shape, dtype=bool)  # noqa: E731
MULT_NO_NEG = lambda x, m, s: m >= 0  # noqa: E731
SHIFT_NO_POS = lambda x, m, s: s <= 0  # noqa: E731
# REQUANT4, esp_requant_s3 y fc_requant calculan ⌊(x·m + 2^30)/2^31⌋, que el Lema 1 hace exacto con cualquier
# signo salvo min·min. Solo se excluye m = −2^31, que QuantizeMultiplier no produce (también con escalas < 0).
MULT_NO_MIN = lambda x, m, s: m > I32_MIN  # noqa: E731
VARIANTES = [
    ("tflm_simple", tflm_simple, "tflite-micro common.cc (TFLITE_SINGLE_ROUNDING=1)", "r", MULT_NO_NEG, None),
    ("esp_c_exacta", esp_c_exacta, "src/common/common_functions.h:esp_nn_multiply_by_quantized_mult", "r", TODAS, None),
    ("esp_c_rapida", esp_c_rapida, "src/common/common_functions.h:esp_nn_multiply_by_quantized_mult_fast", "r", TODAS, mec_suma_o_minmin),
    ("esp_asm", esp_asm, "src/common/esp_nn_multiply_by_quantized_mult_esp32s3.S", "r", TODAS, mec_suma_o_minmin),
    ("esp_asm_sin_nudge", esp_asm_sin_nudge, "idem con -DSKIP_NUDGE", "r", TODAS, None),
    ("esp_asm_ver1", esp_asm_ver1, "src/common/esp_nn_multiply_by_quantized_mult_ver1_esp32s3.S", "r", TODAS, mec_minmin),
    ("kxk_general", esp_asm_ver1, "esp_nn_depthwise_conv_s8_kxk_esp32s3.c:KXK_REQ_PAIR (misma secuencia que ver1)", "r", TODAS, mec_minmin),
    ("kxk_2x", kxk_2x, "esp_nn_depthwise_conv_s8_kxk_esp32s3.c:KXK_REQ_PAIR_2X/KXK_DLANE_2PX", "r", kxk_2x_valida, None),
    ("esp_requant_s3", esp_requant_s3, "src/convolution/esp_nn_conv_inline_esp32s3.h", "r", MULT_NO_MIN, None),
    ("fc_requant", fc_requant, "src/fully_connected/esp_nn_fc_requant_esp32s3.h", "r", MULT_NO_MIN, None),
    ("conv1x1_req4", conv1x1_req4, "esp_nn_conv_s8_mult8_1x1_esp32s3.S:REQUANT4+.requant_done", "r", MULT_NO_MIN, mec_suma_redondeo),
    ("conv1x1_fastreq4", conv1x1_fastreq4, "esp_nn_conv_s8_mult8_1x1_esp32s3.S:FASTREQ4+.fast_requant_done", "y", fastreq4_valida, None),
    ("accx_rapida", accx_rapida, "src/convolution/esp_nn_conv_s8_1x1_accx_esp32s3.c:REQUANT_STORE", "y", accx_valida, None),
    ("add_s8_asm", add_s8_asm, "src/basic_math/esp_nn_add_s8_esp32s3.S:.vector_loop", "r", SHIFT_NO_POS, mec_suma_o_minmin),
    ("add_s8_asm_resto", add_s8_asm_resto, "src/basic_math/esp_nn_add_s8_esp32s3.S:.process_leftover", "r", SHIFT_NO_POS, mec_suma_o_minmin),
]


# --- Clases de casos -----------------------------------------------------------

def _mult_tflite(rng, n):
    return rng.integers(1 << 30, 1 << 31, size=n, dtype=np.int64)


def _oy(rng, n):
    return rng.integers(-128, 128, size=n, dtype=np.int64)


def clase_tflite_aleatorio(rng, n):
    x = rng.integers(I32_MIN, I32_MAX, size=n, endpoint=True, dtype=np.int64)
    return x, _mult_tflite(rng, n), rng.integers(-31, 1, size=n, dtype=np.int64)


def clase_conv_realista(rng, n):
    x = rng.integers(-(1 << 29) + 1, 1 << 29, size=n, dtype=np.int64)
    return x, _mult_tflite(rng, n), rng.integers(-21, 0, size=n, dtype=np.int64)


def clase_conv_realista_m_negativo(rng, n):
    """Como conv_realista, pero con m ∈ [−2^31 + 1, −2^30]: escalas de peso negativas por canal.

    Aparecen en 74 canales de 14 CONV_2D de mcunet-in3 (results/runtime/kernels-esp-nn/dominio-recuantizacion.csv).
    QuantizeMultiplier da entonces m < 0. Ninguno de esos canales tiene m = −2^31.
    """
    x = rng.integers(-(1 << 29) + 1, 1 << 29, size=n, dtype=np.int64)
    m = -rng.integers(1 << 30, 1 << 31, size=n, dtype=np.int64)
    return x, m, rng.integers(-21, 0, size=n, dtype=np.int64)


def clase_salida_int8(rng, n):
    """|x| < 2^29 elegido para que la salida caiga cerca del rango int8."""
    m = _mult_tflite(rng, n)
    s = rng.integers(-21, 0, size=n, dtype=np.int64)
    objetivo = rng.uniform(-200, 200, size=n)
    x = np.floor(objetivo * np.ldexp(1.0, (31 - s).astype(int)) / m).astype(np.int64)
    x = np.clip(x, -(1 << 29) + 1, (1 << 29) - 1)
    return x, m, s


def clase_shift_positivo(rng, n):
    s = rng.integers(1, 31, size=n, dtype=np.int64)
    lim = np.int64(1) << (31 - s)
    x = (rng.random(n) * 2 * lim).astype(np.int64) - lim
    return x, _mult_tflite(rng, n), s


def clase_shift_positivo_desborde(rng, n):
    """x * 2^ls desborda int32: comportamiento indefinido en C (se emula envolviendo)."""
    s = rng.integers(1, 31, size=n, dtype=np.int64)
    x = rng.integers(I32_MIN, I32_MAX, size=n, endpoint=True, dtype=np.int64)
    return x, _mult_tflite(rng, n), s


def clase_empate_srdhm(rng, n):
    """x*m = 2^30 (mod 2^31): el producto cae exactamente en ,5 antes del >> 31.

    Equivale a v2(x) + v2(m) = 30 (valoración 2-ádica): m = 2^b * impar en
    [2^30, 2^31) y x = +-2^(30-b) * impar, con b en [0, 30].
    """
    b = rng.integers(0, 31, size=n, dtype=np.int64)
    # impar de m en [2^(30-b), 2^(31-b)): m queda en [2^30, 2^31)
    om = rng.integers(np.int64(1) << (30 - b), np.int64(1) << (31 - b), dtype=np.int64) | 1
    om = np.minimum(om, (np.int64(1) << (31 - b)) - 1)
    m = om << b
    # impar de x con |x| = 2^(30-b) * ox <= 2^31 - 1: ox < 2^(b+1)
    ox = rng.integers(0, np.int64(1) << b, dtype=np.int64) * 2 + 1
    x = ox << (30 - b)
    x = np.where(rng.random(n) < 0.5, x, -x)
    assert np.all((x >= I32_MIN) & (x <= I32_MAX) & (m >= 1 << 30) & (m <= I32_MAX))
    assert np.all(((x * m) & ((1 << 31) - 1)) == (1 << 30))
    return x, m, rng.integers(-31, 1, size=n, dtype=np.int64)


def clase_empate_rdbpot(rng, n):
    """SRDHM(x, m) = (2k+1) 2^(e-1): empate exacto en el desplazamiento final."""
    m = _mult_tflite(rng, n)
    e = rng.integers(1, 32, size=n, dtype=np.int64)
    kmax = np.maximum((np.int64(1) << 30) >> e, 1)
    k = (rng.random(n) * kmax).astype(np.int64)
    r = (2 * k + 1) << (e - 1)
    r = np.where(rng.random(n) < 0.5, r, -r)
    x = np.array([(int(ri) * (1 << 31) + int(mi) // 2) // int(mi) for ri, mi in zip(r, m)],
                 dtype=np.int64)
    x = np.clip(x, I32_MIN, I32_MAX)
    exacto = tflm_srdhm(x, m) == r                # |x*m/2^31 - r| <= m/2^32 < 1/2
    return x[exacto], m[exacto], -e[exacto]


def clase_doble_vs_simple(rng, n):
    """Casos (salida int8) en que doble y simple redondeo de TFLM difieren."""
    xs, ms, ss = [], [], []
    total = 0
    while total < n:
        x, m, s = clase_salida_int8(rng, 4 * n)
        dif = tflm_doble(x, m, s) != tflm_simple(x, m, s)
        xs.append(x[dif]); ms.append(m[dif]); ss.append(s[dif])
        total += int(dif.sum())
    return (np.concatenate(xs)[:n], np.concatenate(ms)[:n], np.concatenate(ss)[:n])


def clase_saturacion(rng, n):
    """x = m = INT32_MIN (desborde de SRDHM) y vecinos, para cada shift."""
    pares = [(I32_MIN, I32_MIN), (I32_MIN, I32_MIN + 1), (I32_MIN + 1, I32_MIN), (I32_MIN, I32_MAX)]
    xs, ms, ss = [], [], []
    for x, m in pares:
        for s in range(-31, 1):
            xs.append(x); ms.append(m); ss.append(s)
    a = lambda v: np.array(v, dtype=np.int64)  # noqa: E731
    return a(xs), a(ms), a(ss)


def clase_mult_extremos(rng, n):
    xs_base = [0, 1, -1, 2, -2, 3, -3, (1 << 29) - 1, -(1 << 29), (1 << 30) + 1, -(1 << 30) - 1,
               I32_MAX, I32_MAX - 1, I32_MIN, I32_MIN + 1, 12345, -12345]
    ms_base = [0, 1, 2, (1 << 30) - 1, 1 << 30, (1 << 30) + 1, I32_MAX - 1, I32_MAX,
               -1, -(1 << 30), I32_MIN + 1, I32_MIN]
    ss_base = [-31, -30, -24, -21, -16, -8, -1, 0, 1, 7, 15, 30]
    g = np.array(np.meshgrid(xs_base, ms_base, ss_base, indexing="ij"), dtype=np.int64)
    return g[0].ravel(), g[1].ravel(), g[2].ravel()


def clase_x_extremo(rng, n):
    """|x| cerca de 2^31 con m cerca de 2^31: estresa las sumas saturantes."""
    mitad = n // 2
    x = np.concatenate([rng.integers(I32_MAX - (1 << 25), I32_MAX, size=mitad, endpoint=True),
                        rng.integers(I32_MIN, I32_MIN + (1 << 25), size=n - mitad, endpoint=True)])
    m = rng.integers((1 << 31) - (1 << 12), 1 << 31, size=n, dtype=np.int64)
    return x.astype(np.int64), m, rng.integers(-31, 0, size=n, dtype=np.int64)


def clase_add_s8(rng, n):
    """Entrada de ADD int8: x = (q + o) << 20, multiplicador < 1 (shift <= 0)."""
    q = rng.integers(-128, 128, size=n, dtype=np.int64)
    o = rng.integers(-127, 129, size=n, dtype=np.int64)
    return (q + o) << 20, _mult_tflite(rng, n), rng.integers(-31, 1, size=n, dtype=np.int64)


CLASES = [
    ("tflite_aleatorio", clase_tflite_aleatorio, 1_000_000,
     "x uniforme en int32, m en [2^30, 2^31), shift en [-31, 0]"),
    ("conv_realista", clase_conv_realista, 1_000_000,
     "|x| < 2^29, m en [2^30, 2^31), shift en [-21, -1] (dominio de FASTREQ4/ACCX)"),
    ("salida_int8", clase_salida_int8, 1_000_000,
     "|x| < 2^29 elegido para salidas en [-200, 200], shift en [-21, -1]"),
    ("doble_vs_simple", clase_doble_vs_simple, 200_000,
     "subconjunto de salida_int8 donde TFLM doble != TFLM simple"),
    ("empate_srdhm", clase_empate_srdhm, 200_000,
     "x*m = 2^30 mod 2^31 (empate exacto en ,5 del SRDHM), shift en [-31, 0]"),
    ("empate_rdbpot", clase_empate_rdbpot, 300_000,
     "SRDHM = (2k+1) 2^(e-1), ambos signos (empate exacto en RoundingDivideByPOT)"),
    ("shift_positivo", clase_shift_positivo, 300_000,
     "shift en [1, 30] con x * 2^shift sin desbordar int32"),
    ("shift_positivo_desborde", clase_shift_positivo_desborde, 300_000,
     "shift en [1, 30] con x arbitrario: x * 2^shift desborda (UB en C; se emula envolviendo)"),
    ("saturacion_min_min", clase_saturacion, 0,
     "x = m = INT32_MIN y vecinos, shift en [-31, 0]"),
    ("mult_extremos", clase_mult_extremos, 0,
     "producto cartesiano de x, m (0, 1, 2^30, 2^31-1, negativos, INT32_MIN) y shifts"),
    ("x_extremo", clase_x_extremo, 300_000,
     "|x| a menos de 2^25 de 2^31, m a menos de 2^12 de 2^31, shift en [-31, -1]"),
    ("add_s8_entrada", clase_add_s8, 500_000,
     "x = (q + o) << 20 como en ADD int8, shift en [-31, 0]"),
    ("conv_realista_m_negativo", clase_conv_realista_m_negativo, 1_000_000,
     "como conv_realista con m en [-2^31+1, -2^30]: escalas de peso negativas (mcunet-in3)")
]


# --- Autocomprobación con enteros de Python ------------------------------------

def _trunc_div(a: int, b: int) -> int:
    q = abs(a) // abs(b)
    return q if (a >= 0) == (b > 0) else -q


def tflm_doble_python(x: int, m: int, s: int) -> int:
    """Transcripción literal de fixedpoint.h/common.cc con enteros de Python."""
    ls = s if s > 0 else 0
    rs = 0 if s > 0 else -s
    a = ((x * (1 << ls) + (1 << 31)) % (1 << 32)) - (1 << 31)
    if a == m == I32_MIN:
        r = I32_MAX
    else:
        ab = a * m
        nudge = (1 << 30) if ab >= 0 else 1 - (1 << 30)
        r = _trunc_div(ab + nudge, 1 << 31)
        r = ((r + (1 << 31)) % (1 << 32)) - (1 << 31)
    mask = (1 << rs) - 1
    resto = r & mask
    umbral = (mask >> 1) + (1 if r < 0 else 0)
    return (r >> rs) + (1 if resto > umbral else 0)


def autocomprobar(rng) -> int:
    casos = []
    for _, gen, n, _ in CLASES:
        x, m, s = gen(rng, min(n, 3000) if n else 0)
        casos.append((x, m, s))
    x = np.concatenate([c[0] for c in casos])
    m = np.concatenate([c[1] for c in casos])
    s = np.concatenate([c[2] for c in casos])
    ref = tflm_doble(x, m, s)
    fallos = sum(int(r) != tflm_doble_python(int(a), int(b), int(c))
                 for a, b, c, r in zip(x, m, s, ref))
    print(f"autocomprobación numpy vs enteros de Python: {len(x)} casos, {fallos} fallos")
    return fallos


# --- Comparación ---------------------------------------------------------------

def a_int8(y):
    return np.clip(y, -128, 127)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--salida", type=Path, default=SALIDA)
    ap.add_argument("--escala", type=float, default=1.0,
                    help="factor sobre el tamaño de cada clase (pruebas rápidas)")
    args = ap.parse_args()

    random.seed(SEMILLA)
    rng = np.random.default_rng(SEMILLA)
    if autocomprobar(np.random.default_rng(SEMILLA + 1)):
        raise SystemExit("La emulación numpy de TFLM no coincide con la transcripción en Python")

    filas = []
    for clase, gen, n, desc in CLASES:
        x, m, s = gen(rng, max(1, int(n * args.escala)) if n else 0)
        oy = _oy(rng, len(x))
        ref = tflm_doble(x, m, s)
        ref8 = a_int8(ref + oy)
        for nombre, f, fuente, tipo, valida, mecanismo in VARIANTES:
            ok = valida(x, m, s)
            if tipo == "y":
                y = f(x, m, s, oy)
                r = y - oy
                y8 = a_int8(y)
            else:
                r = f(x, m, s)
                y8 = a_int8(r + oy)
            d32 = ok & (r != ref)
            d8 = ok & (y8 != ref8)
            nd = int(d32.sum())
            ejemplo = ""
            if nd:
                i = int(np.flatnonzero(d32)[0])
                ejemplo = (f"x={x[i]};m={m[i]};shift={s[i]};o_y={oy[i]};"
                           f"tflm={ref[i]};variante={r[i]}")
            no_explicadas = casos_mecanismo = ""
            if mecanismo is not None:
                mec = mecanismo(x, m, s)
                no_explicadas = int((d32 & ~mec).sum())
                casos_mecanismo = int((ok & mec).sum())
            filas.append({
                "clase": clase, "descripcion": desc, "n_casos": len(x),
                "variante": nombre, "fuente": fuente,
                "n_en_precondicion": int(ok.sum()),
                "discrepancias_int32": nd,
                "discrepancias_int8": int(d8.sum()),
                "mecanismo": mecanismo.__name__ if mecanismo else "",
                "casos_que_cumplen_mecanismo": casos_mecanismo,
                "no_explicadas_por_mecanismo": no_explicadas,
                "max_abs_dif_int32": int(np.abs(r - ref)[ok].max()) if ok.any() else 0,
                "ejemplo": ejemplo,
            })
        print(f"{clase:24s} n={len(x):8d} " + " ".join(
            f"{fl['variante']}={fl['discrepancias_int32']}" for fl in filas[-len(VARIANTES):]
            if fl["discrepancias_int32"]))

    args.salida.parent.mkdir(parents=True, exist_ok=True)
    with args.salida.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)
    print(f"Escrito {args.salida} ({len(filas)} filas)")


if __name__ == "__main__":
    main()
