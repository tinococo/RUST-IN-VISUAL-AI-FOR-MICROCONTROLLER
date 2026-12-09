"""Árbol de despacho de ESP-NN para ESP32-S3, reproducido a partir del código fuente.

Uso (en .tflite-venv):
    python -I scripts/vision/despacho_esp_nn.py [--salida results/runtime/kernels-esp-nn]

Reproduce, como funciones puras de Python, la selección de kernel de las tres
funciones de entrada de ESP-NN que TFLM llama en ESP32-S3:

- esp_nn_conv_s8_esp32s3           (src/convolution/esp_nn_conv_esp32s3.c:857)
- esp_nn_depthwise_conv_s8_esp32s3 (src/convolution/esp_nn_depthwise_conv_s8_esp32s3.c:725)
- esp_nn_add_elementwise_s8_mt_esp32s3 (src/basic_math/esp_nn_add_mt_esp32s3.c:41),
  que es la macro esp_nn_add_elementwise_s8 en include/esp_nn_esp32s3.h:276.

Fuente: ESP-NN (Apache-2.0), commit 9f16d67ff3fd238976f39904f8afcd8f6a1f43f6, en
D:/investigacion/NEUROYAMS-LAB/upstream/esp-nn. Todas las citas archivo:línea
son relativas a ese árbol. Es una lectura estática del código: no se compiló ni
se ejecutó nada en el ESP32-S3.

Después aplica el despacho a todos los CONV_2D, DEPTHWISE_CONV_2D y ADD de los
18 modelos TFLite del inventario y escribe:
- rutas-por-capa.csv: una fila por capa con su ruta, función final y condición;
- resumen-rutas.csv: por modelo y ruta, número de capas y fracción de MAC.

Supuestos (se repiten en docs/model-analysis/despacho-esp-nn.md):
S1  Compilación con CONFIG_NN_OPTIMIZED y CONFIG_IDF_TARGET_ESP32S3 (Kconfig.projbuild:5).
S2  Todos los tensores de activación empiezan en direcciones alineadas a 16 B
    (alineación de la arena de TFLM). Entonces input & 15 == 0 y out & 7 == 0.
S3  El scratch que pide TFLM existe y tiene el tamaño que devuelve el getter de
    ESP-NN; no se modela preferred_scratch_buffer salvo donde cambia la función final.
S4  Pesos en flash (no internos para esp_ptr_internal); el scratch (copias de
    filtro) en RAM interna. Solo afecta al troceado de paneles, no a la función.
S5  Caché de datos de 64 KB (CONFIG_ESP32S3_DATA_CACHE_64KB, como en
    bench_app/sdkconfig.defaults.esp32s3:5 y test_app/sdkconfig.defaults.esp32s3:5).
    Se calcula también el caso de 32 KB.
S6  Doble núcleo: se calcula el caso de un núcleo (ESP_NN_DUAL_CORE_SUPPORTED = 0 o
    worker no activo) y el de doble núcleo con worker libre y su scratch disponible.
S7  Parámetros que pasa el glue de TFLM (esp-tflite-micro, no presente en upstream/,
    por tanto NO verificado en fuente local): in_offset = -zp_entrada; padding =
    padding inicial (top/left) calculado por TFLM para SAME/VALID; shift y
    multiplicador por canal de QuantizeMultiplier (shift < 0 = desplazamiento a la
    derecha); dilatación > 1 y ADD con broadcast van al kernel de referencia de TFLM.
"""
import argparse
import csv
import math
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parents[2]
LAB = RAIZ.parent
CONV = "src/convolution/esp_nn_conv_esp32s3.c"
DISP = "src/convolution/esp_nn_conv_dispatch_esp32s3.h"
PANEL = "src/convolution/esp_nn_conv_1x1_panel_esp32s3.h"
ACCX = "src/convolution/esp_nn_conv_s8_1x1_accx_esp32s3.c"
C3X3 = "src/convolution/esp_nn_conv_s8_3x3_opt_esp32s3.c"
C1X1 = "src/convolution/esp_nn_conv_s8_1x1_esp32s3.c"
DW = "src/convolution/esp_nn_depthwise_conv_s8_esp32s3.c"
DWKXK = "src/convolution/esp_nn_depthwise_conv_s8_kxk_esp32s3.c"
ADDMT = "src/basic_math/esp_nn_add_mt_esp32s3.c"
ADDS = "src/basic_math/esp_nn_add_s8_esp32s3.S"

# Constantes del código fuente
ESP_NN_IM2COL_POSITIONS = 64            # DISP:273
ESP_NN_3X3_BATCH_POSITIONS = 32         # DISP:136
ESP_NN_3X3_BATCH_MIN_POSITIONS = 16     # DISP:139
ESP_NN_3X3_BATCH_POSITIONS_LARGE = 32   # DISP:145
ESP_NN_3X3_BATCH_POSITIONS_SHORT = 64   # DISP:155
ESP_NN_3X3_SHORT_STAGING_BYTES = 24 * 1024
ESP_NN_DW_S8_KXK_MAX_TAPS = 31          # DISP:410
ESP_NN_DW_S8_KX1_MAX_TAPS = 32
ACCX_MAX_BLOCKS = 6                     # ACCX:37
ACCX_LARGE_MIN_POS = 32                 # ACCX:271

# Funciones finales (hojas) y su clase de implementación
HOJAS = {
    "accx": ("esp_nn_conv_s8_1x1_accx_esp32s3", "SIMD/asm"),
    "mult8": ("esp_nn_conv_s8_mult8_1x1_esp32s3 (+1pos)", "SIMD/asm"),
    "fallback1x1": ("esp_nn_conv_s8_1x1", "mixto SIMD + C escalar"),
    "small_map": ("esp_nn_conv_s8_3x3_small_map_accx", "SIMD/asm"),
    "pixdot": ("esp_nn_dot_s8_aligned_esp32s3 (3x3 por píxel)", "SIMD/asm"),
    "general": ("esp_nn_conv_s8_filter_aligned_input_padded_esp32s3", "SIMD/asm"),
    "conv_ansi": ("esp_nn_conv_s8_ansi_mt_split", "C ANSI (referencia)"),
    "dw_kx1": ("esp_nn_depthwise_conv_s8_mult1_kx1", "SIMD/asm"),
    "dw_kxk": ("esp_nn_dw_s8_kxk_esp32s3", "SIMD/asm"),
    "dw_3x3_s8": ("esp_nn_depthwise_conv_s8_mult1_3x3_padded_esp32s3", "SIMD/asm"),
    "dw_3x3_s8_chpad": ("esp_nn_depthwise_conv_s8_mult1_3x3_padded_esp32s3 (canales a 16)", "SIMD/asm"),
    "dw_s16_3x3": ("esp_nn_depthwise_conv_s16_mult1_3x3_esp32s3", "SIMD/asm"),
    "dw_s16": ("esp_nn_depthwise_conv_s16_mult1_esp32s3", "SIMD/asm"),
    "dw_s16_chpad": ("esp_nn_depthwise_conv_s16_mult1_esp32s3 (canales a 8, conversión en C)", "mixto SIMD + C escalar"),
    "dw_s16_m8": ("esp_nn_depthwise_conv_s16_mult8(_3x3)_esp32s3", "SIMD/asm"),
    "dw_s16_m4": ("esp_nn_depthwise_conv_s16_mult4_esp32s3", "SIMD/asm"),
    "dw_opt": ("esp_nn_depthwise_conv_s8_opt", "C genérico"),
    "dw_ansi": ("esp_nn_depthwise_conv_s8_ansi", "C ANSI (referencia)"),
    "add_vec": ("esp_nn_add_elementwise_s8_esp32s3 (bucle vectorial)", "SIMD/asm"),
    "add_esc": ("esp_nn_add_elementwise_s8_esp32s3 (.process_leftover escalar)", "asm escalar"),
    "tflm_ref": ("kernel de referencia de TFLM (fuera de ESP-NN)", "C ANSI (referencia)"),
    "no_int8": ("fuera de ESP-NN (tipo no int8)", "fuera de ESP-NN"),
}
CLASES_GENERICAS = {"C genérico", "C ANSI (referencia)"}


@dataclass
class Escenario:
    """Configuración de compilación y de ejecución que el código no fija estáticamente."""
    dcache: int = 64 * 1024       # S5
    doble_nucleo: bool = False    # S6
    pesos_internos: bool = False  # S4
    scratch_interno: bool = True  # S4
    alin_entrada: int = 16        # S2: múltiplo de alineación garantizado del puntero de entrada
    alin_salida: int = 16


@dataclass
class Capa:
    operador: str
    in_h: int
    in_w: int
    in_c: int
    out_h: int
    out_w: int
    out_c: int
    k_h: int = 1
    k_w: int = 1
    f_c: int = 0                  # canales del filtro (CONV_2D: cin del grupo)
    stride_h: int = 1
    stride_w: int = 1
    pad_h: int = 0                # padding inicial (top) que recibe ESP-NN
    pad_w: int = 0
    dil_h: int = 1
    dil_w: int = 1
    ch_mult: int = 1
    in_offset: int = 0
    shifts: list = field(default_factory=list)   # out_shift por canal (convención TFLM)
    bias: list = field(default_factory=list)
    int8: bool = True
    broadcast: bool = False
    tam: int = 0                  # elementos (ADD)


class Traza:
    """Acumula condiciones evaluadas y el reparto del trabajo entre funciones finales."""

    def __init__(self):
        self.cond = []
        self.peso = defaultdict(float)   # hoja -> trabajo (posiciones x canales de salida)
        self.ruta = ""
        self.notas = []

    def c(self, texto, cita):
        self.cond.append(f"{texto} [{cita}]")

    def reparto(self):
        tot = sum(self.peso.values())
        return {h: v / tot for h, v in self.peso.items()} if tot else {}


# --------------------------------------------------------------- utilidades --
def panel_tile(in_ch, out_ch, esc):                     # PANEL:56-69
    t = ((esc.dcache // 2) // in_ch) & ~7
    t = max(t, 16)
    t = min(t, 1024)
    return min(t, out_ch)


def panel_scratch_size(in_ch, out_ch):                  # PANEL:88-93
    return 24 * in_ch + 16 * min(out_ch, 1024) + 16 * 1024 + 64


def batched_work_bytes(in_ch, out_ch):                  # PANEL:45-48
    return 24 * in_ch + 24 * out_ch


def large_filter_3x3(in_ch, out_ch):                    # DISP:147-150
    return in_ch * out_ch > (64 * 1024) // 9


def batch_positions_3x3(in_ch, out_ch):                 # DISP:157-168
    if large_filter_3x3(in_ch, out_ch):
        return ESP_NN_3X3_BATCH_POSITIONS_LARGE
    if 9 * in_ch * ESP_NN_3X3_BATCH_POSITIONS_SHORT <= ESP_NN_3X3_SHORT_STAGING_BYTES:
        return ESP_NN_3X3_BATCH_POSITIONS_SHORT
    return ESP_NN_3X3_BATCH_POSITIONS


def panel_work_3x3(wla, in_ch, out_ch, esc):            # DISP:173-183
    if not large_filter_3x3(in_ch, out_ch):
        return panel_scratch_size(wla, out_ch)
    tile = panel_tile(wla, out_ch, esc)
    return batched_work_bytes(wla, tile) + 32 * tile + 48


def small_map_fits(in_ch, out_ch, out_w, out_h, s_w, s_h, cache):   # DISP:61-71
    mp = ((out_w - 1) * s_w + 3) * ((out_h - 1) * s_h + 3) * in_ch
    return in_ch % 32 == 0 and mp + 9 * in_ch <= cache and 9 * in_ch * out_ch > cache


def im2col_wla(row_bytes, filter_ht):                   # DISP:275-290
    packed = (row_bytes * filter_ht + 15) & ~15
    if row_bytes >= 8:
        slot = 8
    else:
        slot = 16 if 16 * filter_ht <= packed + 16 else row_bytes
    tail = row_bytes - min(row_bytes, slot)
    return ((slot + tail) * filter_ht + 15) & ~15


# ---------------------------------------------- hojas del 1x1 por lotes ----
def accx_decide(in_ch, n_pos, shifts, bias, alineada):
    """esp_nn_conv_s8_1x1_accx_esp32s3 (ACCX:594-640): 1 corre, 0 rechaza, -1 rechaza (fragmento corto)."""
    if in_ch < 16 or in_ch % 16 != 0 or n_pos < 1 or not alineada:      # ACCX:603
        return 0, f"accx rechaza: in_ch={in_ch} (exige >=16 y %16==0) o entrada no alineada a 16 [{ACCX}:603]"
    if in_ch > 16 * ACCX_MAX_BLOCKS:                                     # ACCX:610
        nblk = in_ch // 16
        nchunk = -(-nblk // ACCX_MAX_BLOCKS)
        if nblk // nchunk < 4:                                           # ACCX:613
            return 0, f"accx rechaza: in_ch={in_ch}>96 con {nblk} bloques en {nchunk} trozos (<4 por trozo) [{ACCX}:613]"
        if n_pos < ACCX_LARGE_MIN_POS:                                   # ACCX:619
            return -1, f"accx rechaza fragmento de {n_pos}<32 posiciones con in_ch>96 [{ACCX}:619]"
    for sh, b in zip(shifts, bias):
        if sh > -1 or sh < -21:                                          # ACCX:627
            return 0, f"accx rechaza: out_shift={sh} fuera de [-21,-1] [{ACCX}:627]"
        if (((in_ch << 15) + abs(int(b))) >> 29) != 0:                  # ACCX:630 (ACCX:44-48)
            return 0, f"accx rechaza: |bias|={abs(int(b))} viola (in_ch<<15)+|bias|<2^29 [{ACCX}:630]"
    return 1, f"accx acepta: in_ch={in_ch}%16==0, out_shift en [-21,-1], cota de bias [{ACCX}:603-631]"


def batched_tail(tr, n_pos, in_ch, oc_lo, oc_hi, capa, alineada=True):
    """esp_nn_conv_s8_mult8_1x1_batched_tail (CONV:214-286): accx o asm mult8."""
    r, motivo = accx_decide(in_ch, n_pos, capa.shifts[oc_lo:oc_hi], capa.bias[oc_lo:oc_hi], alineada)
    hoja = "accx" if r > 0 else "mult8"
    tr.peso[hoja] += n_pos * (oc_hi - oc_lo)
    if motivo not in tr.notas:
        tr.notas.append(motivo)


def oc_panel_ex(tr, n_pos, in_ch, oc_lo, oc_hi, out_stride, work_bytes, filtro_interno, capa, esc):
    """esp_nn_conv_s8_mult8_1x1_oc_panel_ex (CONV:333-401): troceo en paneles de canales y posiciones."""
    oc = oc_hi - oc_lo
    one = min(oc, 1024)
    one_bytes = batched_work_bytes(in_ch, one) + 32
    if one != oc or out_stride != oc:
        one_bytes += 16 + 8 * one
    tile = one
    if not filtro_interno or one_bytes > work_bytes:                     # CONV:351
        tile = panel_tile(in_ch, oc, esc)
    if tile == oc and out_stride == oc:                                  # CONV:356
        batched_tail(tr, n_pos, in_ch, oc_lo, oc_hi, capa)
        return
    staging = min(work_bytes - (batched_work_bytes(in_ch, tile) + 32 + 16), 8 * 1024)
    pos_chunk = (staging // tile) & ~7                                   # CONV:373-374
    if pos_chunk < 8:
        tr.notas.append(f"oc_panel_ex: pos_chunk={pos_chunk}<8, no escribe salida [{CONV}:373-382]")
        return
    for b in range(oc_lo, oc_hi, tile):
        for p0 in range(0, n_pos, pos_chunk):
            batched_tail(tr, min(pos_chunk, n_pos - p0), in_ch, b, min(b + tile, oc_hi), capa)


# ------------------------------------------------------------- CONV_2D -----
def despacho_conv(capa, esc):
    tr = Traza()
    if not capa.int8:
        tr.ruta = "fuera_esp_nn"
        tr.c("tensor no int8: TFLM no llama a ESP-NN (S7)", "supuesto S7")
        tr.peso["no_int8"] = 1
        return tr
    if capa.dil_h > 1 or capa.dil_w > 1:
        tr.ruta = "tflm_referencia"
        tr.c(f"dilatación {capa.dil_h}x{capa.dil_w}>1: referencia de TFLM (S7, no verificado)", "supuesto S7")
        tr.peso["tflm_ref"] = 1
        return tr
    if capa.in_offset < -127:                                            # CONV:889
        tr.ruta = "ansi_referencia"
        tr.c(f"input_offset={capa.in_offset}<-127", f"{CONV}:889")
        tr.peso["conv_ansi"] = 1
        return tr
    tr.c(f"input_offset={capa.in_offset}>=-127 (siempre en int8: -zp en [-127,128])", f"{CONV}:889")
    if capa.in_c != capa.f_c:                                            # CONV:897
        tr.ruta = "agrupada"
        tr.c(f"conv agrupada: canales {capa.in_c} != canales de filtro {capa.f_c}; no modelada", f"{CONV}:897-921")
        tr.peso["conv_ansi"] = 1
        tr.notas.append("ruta agrupada no modelada (reempaquetado por grupos o referencia)")
        return tr
    ci, co = capa.in_c, capa.out_c
    pos = capa.out_h * capa.out_w
    al_in = esc.alin_entrada % 16 == 0
    al8 = esc.alin_entrada % 8 == 0 and esc.alin_salida % 8 == 0

    # --- 1x1, stride 1, sin padding
    if capa.k_w == 1 and capa.k_h == 1 and capa.pad_w == 0 and capa.pad_h == 0 \
            and capa.stride_w == 1 and capa.stride_h == 1:
        tr.c("1x1, stride 1, padding 0", f"{CONV}:925-926")
        if ci % 8 == 0 and al8:
            tr.c(f"in_ch={ci}%8==0 y punteros alineados a 8 B (S2)", f"{CONV}:929-930")
            fb = ci * co
            if fb > 24 * 1024:
                tr.ruta = "1x1_oc_panel"
                tr.c(f"filtro {fb} B > 24 KB", f"{CONV}:933")
                psize = panel_scratch_size(ci, co)
                oc0 = ((co // 2) + 7) & ~7
                if esc.doble_nucleo and co >= 32 and 0 < oc0 < co:      # CONV:949-952
                    tr.c(f"doble núcleo: out_ch={co}>=32, reparto de canales en {oc0}", f"{CONV}:949-952")
                    # el worker llama a oc_panel con out_channels=oc0 (CONV:438-446)
                    oc_panel_ex(tr, pos, ci, 0, oc0, co, panel_scratch_size(ci, oc0), esc.pesos_internos, capa, esc)
                    oc_panel_ex(tr, pos, ci, oc0, co, co, panel_scratch_size(ci, co - oc0),
                                esc.pesos_internos, capa, esc)
                else:
                    oc_panel_ex(tr, pos, ci, 0, co, co, psize, esc.pesos_internos, capa, esc)
                return tr
            tr.ruta = "1x1_batched"
            tr.c(f"filtro {fb} B <= 24 KB", f"{CONV}:933,989-1036")
            min_half = 32 if ci > 96 else 16                             # CONV:999
            if esc.doble_nucleo and pos >= 2 * min_half:                 # CONV:1000
                split = (pos // 2) & ~7
                tr.c(f"doble núcleo: {pos}>=2*{min_half} posiciones, reparto en {split}", f"{CONV}:999-1003")
                batched_tail(tr, split, ci, 0, co, capa)
                batched_tail(tr, pos - split, ci, 0, co, capa)
            else:
                batched_tail(tr, pos, ci, 0, co, capa)
            return tr
        tr.ruta = "1x1_fallback"
        tr.c(f"in_ch={ci}%8!=0 o puntero no alineado a 8 B", f"{CONV}:929-930,1037-1043")
        # esp_nn_conv_s8_1x1 (C1X1:156-255): SIMD en grupos de 8 canales y 8 posiciones;
        # canales restantes (C1X1:242) y posiciones sobrantes (<8, C1X1:258-278) en C escalar.
        simd = (pos // 8 * 8) * co * (ci // 8 * 8)
        tr.peso["fallback1x1"] = 1
        tr.escalar = 1 - simd / (pos * co * ci)
        tr.notas.append(f"esp_nn_conv_s8_1x1: {100 * tr.escalar:.1f}% de MAC en C escalar "
                        f"(canales {ci}%8={ci % 8}, posiciones {pos}%8={pos % 8}) [{C1X1}:186,242,262-283]")
        if ci % 8:
            tr.notas.append(f"transposición en C (use_simd_transpose=0) [{C1X1}:176]")
        return tr

    tr.c("no es 1x1 stride 1 sin padding", f"{CONV}:925-926")
    tr.c("scratch_buffer configurado (S3)", f"{CONV}:1047")
    row = capa.k_w * ci
    window = capa.k_w * capa.k_h * ci

    # --- 3x3 optimizado
    if capa.k_w == 3 and capa.k_h == 3 and ci >= 8 and ci % 8 == 0 and co >= 8:   # DISP:203-215
        tr.c(f"3x3, in_ch={ci}>=8 y %8==0, out_ch={co}>=8", f"{CONV}:1059; {DISP}:212-214")
        if small_map_fits(ci, co, capa.out_w, capa.out_h, capa.stride_w, capa.stride_h, esc.dcache):
            tr.ruta = "3x3_small_map"
            tr.c(f"small-map: in_ch%32==0, mapa+ventana <= caché {esc.dcache // 1024} KB, filtro > caché",
                 f"{C3X3}:204; {DISP}:61-71")
            tr.peso["small_map"] = 1
            return tr
        tr.c(f"small-map no aplica (caché {esc.dcache // 1024} KB)", f"{C3X3}:204; {DISP}:61-71")
        wl = 9 * ci
        wla = (wl + 15) & ~15
        if pos >= ESP_NN_3X3_BATCH_MIN_POSITIONS:
            tr.ruta = "3x3_staged"
            tr.c(f"{pos}>=16 posiciones de salida: ventanas por lotes al 1x1 (in_ch efectivo {wla})",
                 f"{C3X3}:214; {DISP}:191-194")
            batch = batch_positions_3x3(ci, co)
            work = panel_work_3x3(wla, ci, co, esc)
            fint = esc.scratch_interno if wla != wl else esc.pesos_internos   # copia de filtro en scratch
            by_pos = pos >= 2 * batch
            if esc.doble_nucleo and (by_pos or co >= 16):               # C3X3:236
                if by_pos:
                    split = ((pos // 2) // batch) * batch
                    tr.c(f"doble núcleo: reparto por posiciones en {split}", f"{C3X3}:232-246")
                    rangos = [(0, split, 0, co), (split, pos, 0, co)]
                else:
                    oc0 = (co // 2) & ~7
                    tr.c(f"doble núcleo: reparto por canales en {oc0}", f"{C3X3}:232-248")
                    rangos = [(0, pos, 0, oc0), (0, pos, oc0, co)]
            else:
                rangos = [(0, pos, 0, co)]
            for p_lo, p_hi, o_lo, o_hi in rangos:
                if o_hi <= o_lo:
                    continue
                for p0 in range(p_lo, p_hi, batch):                      # C3X3:101-125
                    n = min(batch, p_hi - p0)
                    oc_panel_ex(tr, n, wla, o_lo, o_hi, co, work, fint, capa, esc)
            return tr
        tr.ruta = "3x3_por_pixel"
        tr.c(f"{pos}<16 posiciones: ventana por píxel y producto escalar alineado", f"{C3X3}:214,294-355")
        tr.peso["pixdot"] = 1
        tr.notas.append(f"recuantización por salida en C (esp_nn_multiply_by_quantized_mult) [{C3X3}:350]")
        return tr
    if capa.k_w == 3 and capa.k_h == 3:
        tr.c(f"3x3 no elegible: in_ch={ci} (exige >=8 y %8==0) o out_ch={co}<8", f"{DISP}:212-214")

    # --- im2col de filas cortas
    if row < 16 and window >= 16:
        tr.ruta = "im2col_s3"
        wla = im2col_wla(row, capa.k_h)
        tr.c(f"fila de filtro {row}<16 y ventana {window}>=16: im2col (in_ch efectivo {wla})", f"{CONV}:1073")
        if esc.doble_nucleo and pos >= 2 * ESP_NN_IM2COL_POSITIONS:      # CONV:799
            split = (pos // 2) & ~7
            tr.c(f"doble núcleo: reparto por posiciones en {split}", f"{CONV}:799-803")
            rangos = [(0, split), (split, pos)]
        else:
            rangos = [(0, pos)]
        for lo, hi in rangos:
            for p0 in range(lo, hi, ESP_NN_IM2COL_POSITIONS):            # CONV:641-643
                batched_tail(tr, min(ESP_NN_IM2COL_POSITIONS, hi - p0), wla, 0, co, capa)
        return tr
    tr.c(f"no im2col: fila {row} (exige <16) o ventana {window} (exige >=16)", f"{CONV}:1073")
    tr.ruta = "general_asm"
    tr.c("kernel general: filtro alineado a 16 y entrada con padding", f"{CONV}:1080-1161")
    tr.peso["general"] = 1
    return tr


# --------------------------------------------------- DEPTHWISE_CONV_2D -----
def despacho_dw(capa, esc):
    tr = Traza()
    if not capa.int8:
        tr.ruta = "fuera_esp_nn"
        tr.c("tensor no int8: TFLM no llama a ESP-NN (S7)", "supuesto S7")
        tr.peso["no_int8"] = 1
        return tr
    if capa.dil_h > 1 or capa.dil_w > 1:
        tr.ruta = "tflm_referencia"
        tr.c(f"dilatación {capa.dil_h}x{capa.dil_w}>1: referencia de TFLM (S7, no verificado)", "supuesto S7")
        tr.peso["tflm_ref"] = 1
        return tr
    ch, m = capa.in_c, capa.ch_mult
    in_al = esc.alin_entrada % 16 == 0                                  # DW:759
    out_al = esc.alin_salida % 8 == 0                                   # DW:760
    tr.c("scratch_buffer configurado (S3)", f"{DW}:762")

    def ref(motivo, cita):
        tr.ruta = "ansi_referencia"
        tr.c(motivo, cita)
        tr.peso["dw_ansi"] = 1
        return tr

    if m == 1 and capa.in_w == 1 and capa.k_w == 1 and capa.k_h <= ESP_NN_DW_S8_KX1_MAX_TAPS \
            and capa.out_w == 1 and capa.stride_w == 1 and capa.pad_w == 0 and ch % 16 == 0:
        tr.ruta = "dw_kx1"
        tr.c("tensor de ancho 1 con filtro (K,1), ch%16==0", f"{DW}:782-785")
        tr.peso["dw_kx1"] = 1
        return tr
    tr.c("no es (K,1) sobre ancho 1", f"{DW}:782-785")
    taps = capa.k_w * capa.k_h
    # in_offset en [-127,128] y activación en int8: siempre ciertos en TFLM int8 (S7)
    if m == 1 and ch % 8 == 0 and ch >= 16 and taps <= ESP_NN_DW_S8_KXK_MAX_TAPS \
            and -127 <= capa.in_offset <= 128:
        tr.c(f"KxK s8 elegible: ch_mult=1, ch={ch}%8==0 y >=16, {taps}<=31 taps, dilatación 1",
             f"{DW}:795; {DISP}:415-430")
        cs = (ch + 15) & ~15
        pr = max(0, (capa.out_w - 1) * capa.stride_w + capa.k_w - capa.pad_w - capa.in_w)
        pb = max(0, (capa.out_h - 1) * capa.stride_h + capa.k_h - capa.pad_h - capa.in_h)
        zero_copy = cs == ch and (capa.pad_w | capa.pad_h | pr | pb) == 0
        if zero_copy and not in_al:                                      # DWKXK:1005
            tr.c("zero_copy con entrada no alineada a 16: el KxK rechaza", f"{DWKXK}:1005; {DW}:797-802")
            return ref("referencia ANSI", f"{DW}:802,1165-1168")
        tr.ruta = "dw_kxk"
        tr.c(f"entrada alineada a 16 (S2) o con copia en anillo (zero_copy={int(zero_copy)})", f"{DWKXK}:1005")
        if esc.doble_nucleo and capa.out_h >= 2:
            tr.c("doble núcleo: reparto de filas de salida", f"{DWKXK}:1079")
        tr.peso["dw_kxk"] = 1
        return tr
    tr.c(f"KxK s8 no elegible: ch_mult={m}, ch={ch}, taps={taps}", f"{DW}:795; {DISP}:425-429")
    if m == 1 and ch % 8 == 0:
        tr.c(f"ch_mult=1 y ch={ch}%8==0", f"{DW}:805")
        if capa.k_w == 3 and capa.k_h == 3:
            if ch % 16 == 0:
                if not in_al or not out_al:
                    return ref("buffers no alineados", f"{DW}:808-810")
                tr.ruta = "dw_3x3_s8"
                tr.c("3x3, ch%16==0", f"{DW}:806-807")
                tr.peso["dw_3x3_s8"] = 1
                return tr
            if ch >= 12:
                tr.ruta = "dw_3x3_s8_chpad"
                tr.c("3x3, ch%16!=0 y ch>=12: canales rellenados a 16", f"{DW}:900")
                tr.peso["dw_3x3_s8_chpad"] = 1
                tr.notas.append(f"relleno de canales y copia de salida con memcpy en C [{DW}:906-963]")
                return tr
            if not in_al or not out_al:
                return ref("buffers no alineados", f"{DW}:967-969")
            tr.ruta = "dw_s16_3x3"
            tr.c("3x3, ch<12 (ch=8): ruta s16", f"{DW}:965-974")
            tr.peso["dw_s16_3x3"] = 1
            return tr
        if not out_al:
            return ref("salida no alineada a 8", f"{DW}:980-982")
        tr.ruta = "dw_s16"
        tr.c("kernel no 3x3, ch%8==0: s16 (completo o en tiras de filas)", f"{DW}:977-1052")
        tr.peso["dw_s16"] = 1
        return tr
    if m == 1 and ch > 3:
        tr.ruta = "dw_s16_chpad"
        tr.c(f"ch_mult=1, ch={ch}>3 y %8!=0: canales rellenados a 8 y ruta s16", f"{DW}:1054")
        tr.peso["dw_s16_chpad"] = 1
        tr.notas.append(f"conversión s8->s16, relleno y copia de salida en bucles C escalares [{DW}:1067-1126]")
        return tr
    if m % 8 == 0:
        if not in_al or not out_al:
            return ref("buffers no alineados", f"{DW}:1130-1132")
        tr.ruta = "dw_s16_mult8"
        tr.c(f"ch_mult={m}%8==0", f"{DW}:1128")
        tr.peso["dw_s16_m8"] = 1
        return tr
    if m % 4 == 0:
        if not in_al or not out_al:
            return ref("buffers no alineados", f"{DW}:1149-1151")
        tr.ruta = "dw_s16_mult4"
        tr.c(f"ch_mult={m}%4==0", f"{DW}:1148")
        tr.peso["dw_s16_m4"] = 1
        return tr
    tr.ruta = "dw_s8_opt"
    tr.c(f"resto (ch_mult={m}, ch={ch}): C genérico", f"{DW}:1159-1161")
    tr.peso["dw_opt"] = 1
    return tr


# ------------------------------------------------------------------ ADD ----
def despacho_add(capa, esc):
    tr = Traza()
    if not capa.int8:
        tr.ruta = "fuera_esp_nn"
        tr.c("tensor no int8 (S7)", "supuesto S7")
        tr.peso["no_int8"] = 1
        return tr
    if capa.broadcast:
        tr.ruta = "tflm_referencia"
        tr.c("formas distintas (broadcast): referencia de TFLM (S7, no verificado)", "supuesto S7")
        tr.peso["tflm_ref"] = 1
        return tr
    n = capa.tam
    tr.c("esp_nn_add_elementwise_s8 -> _mt_esp32s3", "include/esp_nn_esp32s3.h:276")
    if esc.doble_nucleo and n >= 8192:
        tr.c(f"doble núcleo: {n}>=8192 elementos, mitades múltiplo de 16", f"{ADDMT}:58-59")
    if n >= 12 and esc.alin_entrada % 16 == 0 and esc.alin_salida % 8 == 0:
        tr.ruta = "add_s8"
        tr.c(f"{n}>=12 elementos, entradas alineadas a 16 y salida a 8 (S2)", f"{ADDS}:101-113")
        tr.peso["add_vec"] = n // 8 * 8
        if n % 8:
            tr.peso["add_esc"] = n % 8
        return tr
    tr.ruta = "add_s8"
    tr.c(f"{n}<12 elementos o buffers no alineados: bucle escalar", f"{ADDS}:101-113")
    tr.peso["add_esc"] = n
    return tr


# ------------------------------------------------------- lectura TFLite ----
MODELOS = ["mcunet-in0", "mcunet-in1", "mcunet-in2", "mcunet-in3", "mcunet-in4", "mcunet-vww0-oficial",
           "mcunet-vww1-oficial", "mcunet-vww2-oficial", "mbv2-w035-r144", "proxyless-w03-r176",
           "micronets-vww2-oficial", "micronets-vww3-oficial", "micronets-vww4-oficial", "nanou-botanicgarden",
           "nanou-tinyagri", "person-detect-tflm", "mobilenetv2-wv", "tinyengine-mcunetv2-large"]
RUTAS_EXTRA = {"person-detect-tflm": RAIZ.parent / "RUST-IN-VISUAL-AI-FOR-MICROCONTROLLER" / ".vision-data"
               / "person_detect.tflite"}


def analizar_opciones_tflite(pares):
    """Convierte las opciones repetibles --tflite nombre=ruta en un diccionario {nombre: Path}."""
    extra = {}
    for par in pares or []:
        nombre, sep, ruta = par.partition("=")
        if not sep or not nombre or not ruta:
            raise SystemExit(f"--tflite espera nombre=ruta, recibido: {par!r}")
        extra[nombre] = Path(ruta)
    return extra


def rutas_modelos(modelos=None, extra=None):
    """Rutas de los modelos del manifiesto; `extra` ({nombre: ruta}) añade modelos fuera de él."""
    extra = extra or {}
    filas = {r["nombre"]: r for r in csv.DictReader(open(RAIZ / "results/modelos/inventario-modelos/manifiesto.csv",
                                                         encoding="utf-8"))}
    res = {}
    for n in (modelos or ([] if extra else MODELOS)):
        res[n] = extra.get(n) or RUTAS_EXTRA.get(n) or (LAB / filas[n]["ruta"])
    for n, ruta in extra.items():
        res.setdefault(n, ruta)
    return res


def quantize_multiplier_shift(d):
    """Exponente de QuantizeMultiplier de TFLM (upstream/tflite-micro c30ea54c,
    tensorflow/lite/micro/kernels/internal/quantization_util.cc:54-95)."""
    if d == 0.0:
        return 0
    q, e = math.frexp(d)
    qf = math.floor(abs(q) * (1 << 31) + 0.5)   # TfLiteRound: mitad lejos de cero
    if qf == (1 << 31):
        e += 1
    if e < -31:
        e = 0
    return e


def pad_inicial(padding, entrada, salida, k, s, d):
    """Padding inicial (top/left) de TFLM (tensorflow/lite/micro/kernels/padding.h:51-65)."""
    if padding != "SAME":
        return 0
    efectivo = (k - 1) * d + 1
    total = max((salida - 1) * s + efectivo - entrada, 0)
    return total // 2


def leer_modelo(ruta):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from analizar_tflite import codigo_op, opciones, mac, NOMBRES_TIPO   # noqa: E402
    from tensorflow.lite.tools import flatbuffer_utils                  # noqa: E402
    modelo = flatbuffer_utils.read_model(str(ruta))
    sg = modelo.subgraphs[0]
    formas = {i: [int(x) for x in (t.shape if t.shape is not None else [])] for i, t in enumerate(sg.tensors)}

    def tipo(i):
        return NOMBRES_TIPO.get(sg.tensors[i].type, "?")

    def qp(i):
        q = sg.tensors[i].quantization
        if q is None or q.scale is None or not len(q.scale):
            return [], []
        return [float(x) for x in q.scale], [int(x) for x in (q.zeroPoint if q.zeroPoint is not None else [0])]

    def datos_i32(i):
        b = modelo.buffers[sg.tensors[i].buffer].data
        return np.frombuffer(np.asarray(b, np.uint8).tobytes(), dtype=np.int32) if b is not None else None

    capas = []
    for paso, op in enumerate(sg.operators, start=1):
        nop = codigo_op(modelo, op)
        if nop not in ("CONV_2D", "DEPTHWISE_CONV_2D", "ADD"):
            continue
        ent = [int(x) for x in op.inputs]
        sal = [int(x) for x in op.outputs]
        o = opciones(op)
        fila = dict(paso=paso, operador=nop, entrada=formas[ent[0]], salida=formas[sal[0]],
                    MAC=mac(nop, [x for x in ent if x >= 0], sal, formas))
        if nop == "ADD":
            a, b = formas[ent[0]], formas[ent[1]]
            fila["entrada"] = f"{a};{b}"
            capa = Capa(nop, 0, 0, 0, 0, 0, 0, int8=tipo(ent[0]) == "INT8" and tipo(ent[1]) == "INT8",
                        broadcast=a != b, tam=int(np.prod(formas[sal[0]])))
            fila.update(kernel="", stride="", padding="", multiplicador="", dilatacion="",
                        canales_shift_fuera_accx="", canales_escala_anulada="")
            capas.append((fila, capa))
            continue
        _, ih, iw, ic = formas[ent[0]]
        _, oh, ow, oc = formas[sal[0]]
        fshape = formas[ent[1]]
        kh, kw = fshape[1], fshape[2]
        sh, sw = o.get("stride_h", 1), o.get("stride_w", 1)
        dh, dw = o.get("dilatacion_h", 1), o.get("dilatacion_w", 1)
        pad = o.get("padding", "VALID")
        s_in, z_in = qp(ent[0])
        s_w, _ = qp(ent[1])
        s_out, _ = qp(sal[0])
        int8 = tipo(ent[0]) == "INT8" and tipo(ent[1]) == "INT8"
        shifts, degenerados = [], 0
        if int8 and s_in and s_w and s_out:
            for c in range(oc):
                fs = s_w[c] if len(s_w) > 1 else s_w[0]
                d = float(s_in[0]) * float(fs) / float(s_out[0])   # kernel_util.cc:413-418
                degenerados += abs(d) < 2.0 ** -32                  # QuantizeMultiplier lo anula (shift < -31, también con d < 0)
                shifts.append(quantize_multiplier_shift(d))
        bias = [0] * oc
        if len(ent) > 2 and ent[2] >= 0:
            bd = datos_i32(ent[2])
            if bd is not None and len(bd) == oc:
                bias = [int(x) for x in bd]
        capa = Capa(nop, ih, iw, ic, oh, ow, oc, k_h=kh, k_w=kw,
                    f_c=fshape[3] if nop == "CONV_2D" else ic, stride_h=sh, stride_w=sw,
                    pad_h=pad_inicial(pad, ih, oh, kh, sh, dh), pad_w=pad_inicial(pad, iw, ow, kw, sw, dw),
                    dil_h=dh, dil_w=dw, ch_mult=o.get("multiplicador", 1) if nop == "DEPTHWISE_CONV_2D" else 1,
                    in_offset=-(z_in[0] if z_in else 0), shifts=shifts, bias=bias, int8=int8)
        fila.update(kernel=f"{kh}x{kw}", stride=f"{sh}x{sw}",
                    padding=f"{pad} (top={capa.pad_h}, left={capa.pad_w})",
                    multiplicador=capa.ch_mult if nop == "DEPTHWISE_CONV_2D" else "",
                    dilatacion=f"{dh}x{dw}",
                    canales_shift_fuera_accx=sum(1 for x in shifts if x > -1 or x < -21),
                    canales_escala_anulada=degenerados)
        capas.append((fila, capa))
    return capas


def despachar(capa, esc):
    f = {"CONV_2D": despacho_conv, "DEPTHWISE_CONV_2D": despacho_dw, "ADD": despacho_add}[capa.operador]
    tr = f(capa, esc)
    if not hasattr(tr, "escalar"):
        tr.escalar = 1.0 if any(HOJAS[h][1] in CLASES_GENERICAS for h in tr.peso) else 0.0
    return tr


def texto_reparto(tr):
    rep = tr.reparto()
    return " + ".join(f"{HOJAS[h][0]} {100 * v:.1f}%" for h, v in sorted(rep.items(), key=lambda x: -x[1]))


def principal():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--salida", type=Path, default=RAIZ / "results/runtime/kernels-esp-nn")
    p.add_argument("--modelos", type=lambda s: [m for m in s.split(",") if m],
                   help="lista de modelos separada por comas que sustituye a MODELOS")
    p.add_argument("--tflite", action="append", metavar="NOMBRE=RUTA",
                   help="modelo fuera del manifiesto, nombre=ruta (repetible). Sin --modelos se analizan solo estos")
    args = p.parse_args()
    extra = analizar_opciones_tflite(args.tflite)
    rutas = rutas_modelos(args.modelos, extra)
    modelos = list(rutas)
    args.salida.mkdir(parents=True, exist_ok=True)
    base = Escenario()
    variantes = {"doble_nucleo": Escenario(doble_nucleo=True), "cache_32KB": Escenario(dcache=32 * 1024)}
    filas, resumen = [], defaultdict(lambda: dict(capas=0, MAC=0.0, elementos=0))
    tot_mac = defaultdict(float)
    for nombre, ruta in rutas.items():
        for fila, capa in leer_modelo(ruta):
            tr = despachar(capa, base)
            rep = tr.reparto()
            clase = sorted({HOJAS[h][1] for h in rep})
            fila = dict(modelo=nombre, **fila)
            fila.update(ruta=f"{capa.operador}:{tr.ruta}", funcion_final=texto_reparto(tr),
                        clase=" + ".join(clase), fraccion_mac_c_escalar=round(tr.escalar, 4),
                        condicion=" ; ".join(tr.cond), notas=" ; ".join(tr.notas))
            for clave, esc in variantes.items():
                tv = despachar(capa, esc)
                tv_txt = texto_reparto(tv)
                fila[f"funcion_final_{clave}"] = "igual" if tv_txt == fila["funcion_final"] and tv.ruta == tr.ruta \
                    else f"{tv.ruta}: {tv_txt}"
            filas.append(fila)
            tot_mac[nombre] += fila["MAC"]
            for h, v in rep.items():
                k = (nombre, capa.operador, f"{capa.operador}:{tr.ruta}", HOJAS[h][0], HOJAS[h][1])
                resumen[k]["capas"] += 1
                resumen[k]["MAC"] += fila["MAC"] * v
                resumen[k]["elementos"] += capa.tam * v if capa.operador == "ADD" else 0
            if tr.escalar and tr.ruta == "1x1_fallback":
                k = (nombre, capa.operador, f"{capa.operador}:{tr.ruta}", "parte en C escalar de esp_nn_conv_s8_1x1",
                     "C escalar (dentro de ruta mixta)")
                resumen[k]["capas"] += 1
                resumen[k]["MAC"] += fila["MAC"] * tr.escalar
    with open(args.salida / "rutas-por-capa.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(dict.fromkeys(k for r in filas for k in r)))
        w.writeheader()
        w.writerows(filas)
    salida = []
    for (m, op, ruta, hoja, clase), v in sorted(resumen.items(), key=lambda x: (modelos.index(x[0][0]), -x[1]["MAC"])):
        salida.append(dict(modelo=m, operador=op, ruta=ruta, funcion_final=hoja, clase=clase, capas=v["capas"],
                           MAC=int(round(v["MAC"])), fraccion_MAC=round(v["MAC"] / tot_mac[m], 6) if tot_mac[m] else 0,
                           elementos_ADD=int(round(v["elementos"]))))
    for m in modelos:
        filas_m = [r for r in filas if r["modelo"] == m]
        c_gen = sum(r["MAC"] * r["fraccion_mac_c_escalar"] for r in filas_m
                    if any(c in r["clase"] for c in CLASES_GENERICAS) or "mixto" in r["clase"])
        salida.append(dict(modelo=m, operador="TOTAL", ruta="TOTAL", funcion_final="MAC en caminos genéricos C/ANSI",
                           clase="C genérico + C ANSI + parte escalar de rutas mixtas",
                           capas=sum(1 for r in filas_m if r["fraccion_mac_c_escalar"] > 0),
                           MAC=int(round(c_gen)), fraccion_MAC=round(c_gen / tot_mac[m], 6) if tot_mac[m] else 0,
                           elementos_ADD=""))
    with open(args.salida / "resumen-rutas.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(salida[0]))
        w.writeheader()
        w.writerows(salida)
    print(f"{len(filas)} capas; resultados en {args.salida}")


if __name__ == "__main__":
    principal()
