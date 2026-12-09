#!/usr/bin/env python3
"""Coste estático de los bucles internos de ESP-NN a partir del desensamblado.

Lee los desensamblados generados por ``compilar_kernels_esp_nn.sh``
(``results/runtime/kernels-esp-nn/desensamblado/*.txt``) y produce:

* ``bucles-hw.csv``: todos los bucles de cero overhead (``loop``,
  ``loopnez``, ``loopgtz``) de cada objeto, con su cuerpo contado.
* ``bucles-internos.csv``: las regiones que ejecutan los MAC dominantes de
  NEUROYAMS, con instrucciones, MAC y bytes por iteración.

Es un recuento estático: cuenta instrucciones, no ciclos. El número de MAC de
cada mnemónico se basa en el ancho de los registros q (128 bits) y en los
comentarios del propio ESP-NN (16 carriles s8 por ``ee.vmulas.s8.*``, 8
carriles s16 por ``ee.vmulas.s16.*``/``ee.vsmulas.s16.*``); no se contrastó con
el manual técnico de referencia (TRM) del ESP32-S3.
"""

from __future__ import annotations

import argparse
import csv
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
DIR_DES = RAIZ / "results" / "kernels-esp-nn" / "desensamblado"
DIR_RES = RAIZ / "results" / "kernels-esp-nn"

RE_CABECERA = re.compile(r"^([0-9a-f]{8}) <([^>]+)>:$")
RE_INSTR = re.compile(r"^\s*([0-9a-f]+):\t([0-9a-f]+)\s*\t(\S+)\s*(.*)$")
RE_LOOP = re.compile(r"^(a\d+),\s*([0-9a-f]+)\s")


@dataclass
class Instr:
    funcion: str
    simbolo: str
    dir: int
    tam: int
    mnem: str
    ops: str


@dataclass
class Objeto:
    nombre: str
    instrs: list[Instr] = field(default_factory=list)

    def de_funcion(self, funcion: str) -> list[Instr]:
        return [i for i in self.instrs if i.funcion == funcion]


def leer_objeto(ruta: Path) -> Objeto:
    obj = Objeto(ruta.stem)
    funcion = simbolo = ""
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        m = RE_CABECERA.match(linea)
        if m:
            simbolo = m.group(2)
            if not simbolo.startswith(".literal") and not simbolo.startswith(".L"):
                # Las etiquetas locales de los .S (.mac_done, ...) siguen
                # dentro de la función global que las contiene.
                if not simbolo.startswith(".") or not funcion:
                    funcion = simbolo
            continue
        m = RE_INSTR.match(linea)
        if not m or simbolo.startswith(".literal"):
            continue
        dir_, hexa, mnem, ops = m.groups()
        if mnem.startswith(".byte"):
            continue
        obj.instrs.append(Instr(funcion, simbolo, int(dir_, 16), len(hexa) // 2,
                                mnem, ops.split("<")[0].strip()))
    return obj


# --- Semántica mínima por mnemónico -----------------------------------------

def mac(m: str) -> int:
    if re.match(r"ee\.v(s)?mulas\.[su]8\.", m):
        return 16
    if re.match(r"ee\.v(s)?mulas\.[su]16\.", m):
        return 8
    return 0


def bytes_carga_vec(m: str) -> int:
    if m.startswith("ee.") and re.search(r"\.ld\.(incp|ip|xp)", m):
        return 16  # carga fusionada en una operación vectorial
    if re.match(r"ee\.vld\.128\.|ee\.ld\.128\.usar\.|ld\.qr$|ee\.vldhbc\.16\.incp|ee\.ldqa\.", m):
        return 16
    if re.match(r"ee\.vld\.[lh]\.64\.", m):
        return 8
    m2 = re.match(r"ee\.vldbc\.(8|16|32)", m)
    if m2:
        return int(m2.group(1)) // 8
    if m.startswith("ee.ld.accx"):
        return 8
    return 0


def bytes_carga_esc(m: str) -> int:
    if m in ("l32i", "l32i.n", "l32r"):
        return 4
    if m in ("l16ui", "l16si"):
        return 2
    if m == "l8ui":
        return 1
    return 0


def bytes_almacen(m: str) -> int:
    if re.match(r"ee\.vst\.128\.|st\.qr$", m) or m.endswith(".st.incp"):
        return 16
    if re.match(r"ee\.vst\.[lh]\.64\.", m):
        return 8
    if re.match(r"ee\.st\.qacc_[lh]\.l\.128", m):
        return 16
    if re.match(r"ee\.st\.qacc_[lh]\.h\.32", m):
        return 4
    if m.startswith("ee.st.accx"):
        return 8
    return {"s32i": 4, "s32i.n": 4, "s16i": 2, "s8i": 1}.get(m, 0)


CONTROL = re.compile(r"^(b[a-z]*(\.n)?|j|jx|call\d+|callx\d+|retw?(\.n)?|entry|loop[a-z]*)$")


def clase(m: str) -> str:
    if mac(m):
        return "mac"
    if bytes_carga_vec(m):
        return "carga_vec"
    if m.startswith("ee.") and bytes_almacen(m):
        return "almacen_vec"
    if m.startswith("ee.") or m in ("st.qr", "ld.qr"):
        return "ee_otro"
    if bytes_carga_esc(m) or bytes_almacen(m):
        return "mem_escalar"
    if CONTROL.match(m):
        return "control"
    return "alu_escalar"


def resumir(instrs: list[Instr]) -> dict:
    cl = Counter(clase(i.mnem) for i in instrs)
    return {
        "instrucciones": len(instrs),
        "bytes_codigo": sum(i.tam for i in instrs),
        "mac": sum(mac(i.mnem) for i in instrs),
        "bytes_carga_vec": sum(bytes_carga_vec(i.mnem) for i in instrs),
        "bytes_carga_esc": sum(bytes_carga_esc(i.mnem) for i in instrs),
        "bytes_almacen": sum(bytes_almacen(i.mnem) for i in instrs),
        "n_mac": cl["mac"],
        "n_carga_vec": cl["carga_vec"],
        "n_ee_otro": cl["ee_otro"] + cl["almacen_vec"],
        "n_escalar": cl["alu_escalar"] + cl["mem_escalar"],
        "n_control": cl["control"],
        "mnemonicos": " ".join(f"{k}x{v}" for k, v in
                                sorted(Counter(i.mnem for i in instrs).items())),
    }


def bucles_hw(obj: Objeto) -> list[tuple[Instr, list[Instr]]]:
    salida = []
    for k, ins in enumerate(obj.instrs):
        if ins.mnem not in ("loop", "loopnez", "loopgtz"):
            continue
        m = RE_LOOP.match(ins.ops + " ")
        fin = int(m.group(2), 16)
        cuerpo = [j for j in obj.instrs[k + 1:]
                  if j.funcion == ins.funcion and ins.dir < j.dir < fin]
        salida.append((ins, cuerpo))
    return salida


def rango(obj: Objeto, funcion: str, tramos: list[tuple[int, int]]) -> list[Instr]:
    fun = obj.de_funcion(funcion)
    sel = [i for i in fun if any(a <= i.dir < b for a, b in tramos)]
    if not sel:
        raise SystemExit(f"Región vacía: {obj.nombre}:{funcion} {tramos}")
    return sel


def ruta(obj: Objeto, funcion: str, tramos: list[tuple[int, int, int]]) -> list[Instr]:
    """Camino ejecutado: tramos [inicio, fin) con su número de pasadas."""
    sel: list[Instr] = []
    for a, b, veces in tramos:
        sel += rango(obj, funcion, [(a, b)]) * veces
    return sel


def bucle_en(obj: Objeto, funcion: str, dir_loop: int) -> list[Instr]:
    for ins, cuerpo in bucles_hw(obj):
        if ins.funcion == funcion and ins.dir == dir_loop:
            return cuerpo
    raise SystemExit(f"No hay bucle en {obj.nombre}:{funcion}@{dir_loop:#x}")


# --- Regiones de interés ------------------------------------------------------
# Cada entrada: kernel, objeto, función, selector, unidades de trabajo por
# iteración y notas. El selector es ("loop", dirección del loop*),
# ("tramos", [(inicio, fin), ...]) o ("ruta", [(inicio, fin, pasadas), ...])
# con direcciones del desensamblado (fin excluido).

# Cola común de la ruta rápida por pares de kxk_row: preparación y volcado de B,
# recuantización de las dos mitades, salida, y bucle de clamp/empaquetado/escritura
# de los dos píxeles (salida alineada a 16).
_KXK_COLA = [(0x458, 0x47D, 1), (0x47D, 0x722, 2), (0x722, 0x734, 1),
             (0x3AE, 0x3C8, 1), (0x3C8, 0x404, 2), (0x404, 0x409, 1)]

F_1X1 = "esp_nn_conv_s8_mult8_1x1_esp32s3"
F_ACCX = "esp_nn_conv_s8_1x1_accx_esp32s3"
REGIONES = [
    ("conv1x1_mult8_mac16", "conv_s8_mult8_1x1", F_1X1, ("loop", 0x1E9),
     "16 canales de entrada x 8 posiciones x 1 OC",
     "Ruta común (in_ch%16==0, filtro alineado a 16). Activaciones ya en s16 con "
     "o_x sumado en el transpuesto; 16 ee.vsmulas.s16.qacc.ld.incp (vector de 8 "
     "posiciones x peso escalar) + 1 ee.vld.128 de filtro + vcmp/vzip para extender "
     "el filtro a s16. QACC en modo 8x40 bits."),
    ("conv1x1_mult8_mac16u", "conv_s8_mult8_1x1", F_1X1, ("loop", 0x399),
     "16 canales de entrada x 8 posiciones x 1 OC",
     "Filtro no alineado a 16: carga en par ee.ld.128.usar + ee.src.q."),
    ("conv1x1_mult8_mac8", "conv_s8_mult8_1x1", F_1X1, ("loop", 0x46D),
     "8 canales de entrada x 8 posiciones x 1 OC",
     "in_ch%16==8: un bloque de 8 canales por iteración con carga USAR."),
    ("conv1x1_mult8_transpuesta", "conv_s8_mult8_1x1", F_1X1, ("loop", 0x13A),
     "8 canales x 8 posiciones (una vez por tesela de 8 posiciones)",
     "Transpone 8 filas NHWC a s16 y suma o_x con ee.vadds.s16 (saturante): el "
     "offset de entrada se suma una vez por elemento y se reutiliza en todos los OC."),
    ("conv1x1_mult8_epilogo_rapido", "conv_s8_mult8_1x1", F_1X1,
     ("tramos", [(0x1C5, 0x1D4), (0x1D7, 0x1EC), (0x235, 0x28F),
                 (0x292, 0x2F3), (0x2F6, 0x34D), (0x350, 0x358)]),
     "1 OC x 8 posiciones (fuera del bucle MAC)",
     "Cabecera por OC, bloque final pelado (16 vsmulas), volcado de QACC, "
     "FASTREQ4 x2 (u = mulsh(4(acc+b), m)), redondeo plegado "
     "(u+1+2^rs-2[u<-1]+o_y 2^(rs+1))>>(rs+1), clamp y escritura en la tesela 8x8; "
     "ruta con ls=0, rs>=1 y OC%8!=7."),
    ("dw_kxk_mac55", "dw_s8_kxk", "kxk_row", ("tramos", [(0x24, 0xF0)]),
     "1 píxel x 16 canales, 25 tomas (5x5)",
     "int8 directo, 16 carriles por ee.vmulas.s8.qacc (QACC 16x20 bits); o_x "
     "plegado en el sesgo (b + o_x*sum(w)); el padding vale -o_x. Totalmente "
     "desenrollado: 5 filas con 3 registros de entrada rotando."),
    ("dw_kxk_mac33", "dw_s8_kxk", "kxk_row", ("tramos", [(0x120, 0x174)]),
     "1 píxel x 16 canales, 9 tomas (3x3)",
     "Igual que 5x5 con 3 filas."),
    ("dw_kxk_par_5x5_ruta_rapida", "dw_s8_kxk", "kxk_row",
     ("ruta", [(0x0C, 0x21, 1), (0x24, 0xF0, 2), (0xF0, 0xF6, 2), (0xF9, 0xFC, 1),
               (0xFF, 0x102, 1), (0x105, 0x11D, 1), (0xF9, 0xFF, 1)] + _KXK_COLA),
     "2 píxeles x 16 canales (5x5), de la carga de la fila al int8 escrito",
     "Camino completo de un par con recuantización rápida: cabecera, 2 cuerpos MAC_55, "
     "despacho MAC_DONE, volcado de QACC del píxel A, recuantización KXK_DGROUP_2PX de "
     "las dos mitades, clamp/empaquetado y 2 ee.vst.128."),
    ("dw_kxk_par_3x3_ruta_rapida", "dw_s8_kxk", "kxk_row",
     ("ruta", [(0x0C, 0x24, 1), (0x11D, 0x120, 1), (0x120, 0x174, 2), (0x174, 0x17A, 2),
               (0x17A, 0x17D, 1), (0x180, 0x19B, 1), (0x17A, 0x180, 1)] + _KXK_COLA),
     "2 píxeles x 16 canales (3x3), de la carga de la fila al int8 escrito",
     "Igual que 5x5 con dos cuerpos MAC_33."),
    ("dw_kxk_mac_generico", "dw_s8_kxk", "kxk_row", ("loop", 0x1B9),
     "1 toma x 16 canales",
     "Cuerpo genérico (k!=3,5 con k_w*k_h<=31): 1 ee.vmulas.s8.qacc.ld.xp + 1 "
     "ee.vld.128.xp por toma; la última toma de cada fila va fuera del bucle."),
    ("dw_kxk_requant_2x", "dw_s8_kxk", "kxk_row", ("loop", 0x315),
     "4 canales x 1 píxel",
     "Recuantización rápida (ls=0, |x|<2^30): r = hi(2x*m) + bit31(lo(2x*m)), "
     "luego RoundingDivideByPOT vectorial (máscara, umbral, vcmp.gt)."),
    ("dw_kxk_requant_par_rapido", "dw_s8_kxk", "kxk_row", ("tramos", [(0x47D, 0x722)]),
     "8 canales x 2 píxeles",
     "Ruta rápida por pares de píxeles (KXK_DGROUP_2PX): desempaqueta los carriles "
     "de 20 bits de dos volcados de QACC (src/sext), suma 2*sesgo con addx2, "
     "mull/mulsh + bit 31 y RoundingDivideByPOT vectorial."),
    ("dw_kxk_requant_general", "dw_s8_kxk", "kxk_row", ("loop", 0x73D),
     "4 canales x 1 píxel",
     "Recuantización general (ls>0 o sesgo grande): sll, mull/mulsh, nudge 2^30 "
     "con acarreo (saltu), src 31 y RoundingDivideByPOT; paso a paso como ver1."),
    ("dw_s16_mult1_interno", "dw_s16_mult1", "esp_nn_depthwise_conv_s16_mult1_esp32s3",
     ("loop", 0x22E), "1 toma x 8 canales",
     "Ruta s16 (k=7 y otros k con k_w*k_h>31, ch%8==0): entrada ya convertida a "
     "s16 con o_x sumado; 2 ee.vld.128.xp + 1 ee.vmulas.s16.qacc por toma."),
    ("dw_s16_mult1_fila", "dw_s16_mult1", "esp_nn_depthwise_conv_s16_mult1_esp32s3",
     ("tramos", [(0x208, 0x231), (0x23A, 0x257)]), "1 fila del filtro x 8 canales (sin el bucle interno)",
     "Sobrecoste por fila: cálculo de punteros (mull, addx2), loopgtz y avance."),
    ("dw_s16_mult1_grupo", "dw_s16_mult1", "esp_nn_depthwise_conv_s16_mult1_esp32s3",
     ("tramos", [(0x1E5, 0x1F1), (0x1F4, 0x208), (0xDA, 0x1E2)]),
     "1 píxel x 8 canales (sin filas ni el cuerpo de ver1)",
     "Inicio del grupo, volcado de QACC y reconstrucción de 32 bits con "
     "ee.srcmb.s16.qacc, sesgo con ee.vadds.s32, 2 callx8 a ver1, o_y, clamp, "
     "empaquetado y ee.vst.l.64."),
    ("dw_s8_3x3_padded_mac", "dw_s8_mult1_3x3_padded",
     "esp_nn_depthwise_conv_s8_mult1_3x3_padded_esp32s3", ("tramos", [(0x1F4, 0x243)]),
     "1 píxel x 16 canales, 9 tomas (3x3)",
     "3x3 s8 con padding (solo si kxk no es elegible). Recuantiza con 4 llamadas "
     "a ver1 fuera de esta región."),
    ("s8_a_s16_con_offset", "common_s8_to_s16", "esp_nn_aligned_s8_to_s16_with_offset_esp32s3",
     ("loop", 0x41), "32 elementos (ver mnemónicos)",
     "Conversión previa de la ruta s16: extiende s8->s16 y suma o_x."),
    ("dot_s8_alineado", "dot_s8", "esp_nn_dot_s8_aligned_esp32s3", ("loop", 0x19),
     "16 elementos", "Producto punto ACCX usado por la posición suelta (1pos)."),
    ("add_s8_vectorial", "add_s8", "esp_nn_add_elementwise_s8_esp32s3",
     ("tramos", [(0x7D, 0x3B0)]), "8 elementos",
     "Una vuelta de .vector_loop con los tres desplazamientos a la derecha >=1: "
     "x+o (s16 saturante), <<left_shift, SRDHM escalar con nudge 2^30 por "
     "carril, redondeo vectorial con ee.vadds.s32 saturante."),
    ("mqm_asm_4carriles", "mqm_asm", "esp_nn_multiply_by_quantized_mult_asm_esp32s3",
     ("tramos", [(0x0, 0xC), (0xF, 0x200)]), "4 carriles",
     "Variante vectorial de un solo shift; ruta shift<0. Sin llamadores en el "
     "commit analizado."),
    ("mqm_ver1_4carriles", "mqm_ver1_asm", "esp_nn_multiply_by_quantized_mult_ver1_esp32s3",
     ("tramos", [(0x0, 0x400)]), "4 carriles",
     "Variante por canal llamada por los depthwise .S (s16_mult1, 3x3_padded, kx1)."),
]


def accx_pares(obj: Objeto) -> list[tuple[str, list[Instr], int]]:
    """Bucles de pares del kernel ACCX: 2*nblk MAC y dos rur.accx_0."""
    salida = []
    for ins, cuerpo in bucles_hw(obj):
        if ins.funcion != F_ACCX:
            continue
        mn = Counter(i.mnem for i in cuerpo)
        n_mac = sum(v for k, v in mn.items() if mac(k))
        if mn["rur.accx_0"] == 2:
            salida.append((f"conv1x1_accx_par_nblk{n_mac // 2}", cuerpo, n_mac // 2))
        elif mn["rur.accx_0"] == 1:
            salida.append((f"conv1x1_accx_uno_nblk{n_mac}", cuerpo, n_mac))
    return salida


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--desensamblado", type=Path, default=DIR_DES)
    ap.add_argument("--salida", type=Path, default=DIR_RES)
    args = ap.parse_args()

    objetos = {p.stem: leer_objeto(p) for p in sorted(args.desensamblado.glob("*.txt"))
               if p.stem != "simbolos"}

    campos = ["instrucciones", "bytes_codigo", "mac", "bytes_carga_vec", "bytes_carga_esc",
              "bytes_almacen", "n_mac", "n_carga_vec", "n_ee_otro", "n_escalar",
              "n_control", "mnemonicos"]
    with (args.salida / "bucles-hw.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["objeto", "funcion", "dir_loop", "tipo", "contador"] + campos)
        for nombre, obj in objetos.items():
            for ins, cuerpo in bucles_hw(obj):
                r = resumir(cuerpo)
                w.writerow([nombre, ins.funcion, f"{ins.dir:#x}", ins.mnem,
                            ins.ops.split(",")[0]] + [r[c] for c in campos])

    filas = []
    for kernel, nombre, funcion, sel, unidad, notas in REGIONES:
        obj = objetos[nombre]
        if sel[0] == "loop":
            cuerpo = bucle_en(obj, funcion, sel[1])
            region = f"cuerpo de {sel[1]:#x}"
        elif sel[0] == "ruta":
            cuerpo = ruta(obj, funcion, sel[1])
            region = " ".join(f"[{a:#x},{b:#x})x{v}" for a, b, v in sel[1])
        else:
            cuerpo = rango(obj, funcion, sel[1])
            region = " ".join(f"[{a:#x},{b:#x})" for a, b in sel[1])
        filas.append((kernel, nombre, funcion, region, unidad, resumir(cuerpo), notas))

    for kernel, cuerpo, nblk in accx_pares(objetos["conv_s8_1x1_accx"]):
        par = "par" in kernel
        unidad = (f"{2 if par else 1} posición(es) x 1 OC x {16 * nblk} canales")
        notas = ("ACCX: fila de filtro residente en q0-q5, entrada en flujo con "
                 "ee.vmulas.s8.accx.ld.ip (16 MAC, ACCX de 40 bits). o_x plegado: "
                 "b' = b + o_x*sum(w). Recuantización escalar inline: addx4, mulsh, "
                 "corrección de signo, sra, min/max, s8i.")
        filas.append((kernel, "conv_s8_1x1_accx", F_ACCX, "bucle hw (detectado)",
                      unidad, resumir(cuerpo), notas))

    with (args.salida / "bucles-internos.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["kernel", "archivo", "funcion", "region", "unidad_por_iteracion",
                    "instrucciones_por_iteracion", "mac_por_iteracion",
                    "bytes_cargados_por_iteracion", "bytes_cargados_vectoriales",
                    "bytes_cargados_escalares", "bytes_almacenados", "mac_por_instruccion",
                    "instr_mac", "instr_carga_vec", "instr_ee_otras", "instr_escalares",
                    "instr_control", "notas", "mnemonicos"])
        for kernel, nombre, funcion, region, unidad, r, notas in filas:
            mpi = r["mac"] / r["instrucciones"] if r["instrucciones"] else 0
            w.writerow([kernel, f"desensamblado/{nombre}.txt", funcion, region, unidad,
                        r["instrucciones"], r["mac"],
                        r["bytes_carga_vec"] + r["bytes_carga_esc"], r["bytes_carga_vec"],
                        r["bytes_carga_esc"], r["bytes_almacen"], f"{mpi:.3f}",
                        r["n_mac"], r["n_carga_vec"], r["n_ee_otro"], r["n_escalar"],
                        r["n_control"], notas, r["mnemonicos"]])
            print(f"{kernel:32s} instr={r['instrucciones']:4d} mac={r['mac']:4d} "
                  f"ld={r['bytes_carga_vec']}+{r['bytes_carga_esc']} st={r['bytes_almacen']} "
                  f"mac/instr={mpi:.2f}")


if __name__ == "__main__":
    main()
