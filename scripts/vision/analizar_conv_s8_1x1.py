#!/usr/bin/env python3
"""Coste estático de ``esp_nn_conv_s8_1x1`` (ruta ``1x1_fallback`` de ESP-NN).

La función está en ``src/convolution/esp_nn_conv_s8_1x1_esp32s3.c`` de ESP-NN
9f16d67 (v1.6.0). La analiza el desensamblado del **objeto que se enlazó en el
firmware medido en F2** (PR #68): GCC 14.2.0 de ESP-IDF v5.5.4, con las
banderas de ``compile_commands.json`` de ``tmp-mcu/b-f2-base``.

Modos:

* ``--generar``: desensambla el objeto y ``memcpy`` de la ROM del ESP32-S3,
  comprueba que el ``.text`` del objeto coincide byte a byte con el del ELF
  medido (salvo los desplazamientos de ``l32r``) y guarda los listados en
  ``results/runtime/kernels-esp-nn/desensamblado/``. Necesita el toolchain de ESP-IDF.
* Sin ``--generar`` (por defecto): lee esos listados y

  1. divide la función en bloques básicos y comprueba que coinciden con la
     tabla de bloques de este script;
  2. asigna a cada bloque su número de pasadas en función de la forma de la
     capa y **verifica la conservación del flujo** (lo que entra en cada
     bloque es igual a sus pasadas) y el total de MAC (= P·C·K) en un banco de
     formas;
  3. cuenta las instrucciones ejecutadas por capa para las capas
     ``CONV_2D:1x1_fallback`` de MicroNets VWW-2, VWW-3 y VWW-4;
  4. contrasta el recuento con los ciclos por operador **ya medidos** en F2
     (micronets-vww2-oficial) y deriva de ese contraste la predicción para
     VWW-4 y VWW-3.

Es un recuento estático de instrucciones ejecutadas, no de ciclos. No mide
nada: los ciclos proceden de ``results/runtime/mcu-arena-tflm-esp32s3/f2/``.

Uso (Git Bash, Python del sistema; no necesita numpy):

    python scripts/vision/analizar_conv_s8_1x1.py --generar   # opcional
    python scripts/vision/analizar_conv_s8_1x1.py
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import re
import struct
import subprocess
from dataclasses import dataclass
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
LAB = RAIZ.parent
DIR_RES = RAIZ / "results" / "kernels-esp-nn"
DIR_DES = DIR_RES / "desensamblado"
DES_FUNC = DIR_DES / "conv_s8_1x1_fallback_f2.txt"
DES_ROM = DIR_DES / "rom_memcpy_esp32s3.txt"
RUTAS = DIR_RES / "rutas-por-capa.csv"
F2_OPS = RAIZ / "results" / "mcu-arena-tflm-esp32s3" / "f2" / "operadores.csv"
F2_RATIO = RAIZ / "results" / "mcu-arena-tflm-esp32s3" / "f2" / "ratio-por-operador.csv"

FUNC = "esp_nn_conv_s8_1x1"
MODELOS = ("micronets-vww2-oficial", "micronets-vww3-oficial", "micronets-vww4-oficial")
MODELO_MEDIDO = "micronets-vww2-oficial"
CONFIG_BASE = "1-base-inicio"

# --- Generación de los listados (opcional) -----------------------------------

TC_DEF = "C:/Espressif/tools/xtensa-esp-elf/esp-14.2.0_20260121/xtensa-esp-elf/bin"
BUILD_DEF = LAB / "tmp-mcu" / "b-f2-base"
OBJ_REL = "esp-idf/esp-nn/CMakeFiles/__idf_esp-nn.dir/src/convolution/esp_nn_conv_s8_1x1_esp32s3.c.obj"
ROM_DEF = Path("C:/Espressif/tools/esp-rom-elfs/20241011/esp32s3_rev0_rom.elf")
ROM_RANGOS = [(0x400011F4, 0x400011FA), (0x40056F04, 0x4005703C)]  # __call_memcpy, __memcpy_aux y memcpy


def sha256(ruta: Path) -> str:
    return hashlib.sha256(ruta.read_bytes()).hexdigest()


def seccion_elf(datos: bytes, nombre: str) -> tuple[int, int, int]:
    """Devuelve (dirección, desplazamiento, tamaño) de una sección de un ELF32 LE."""
    shoff = struct.unpack_from("<I", datos, 0x20)[0]
    shentsize, shnum, shstrndx = struct.unpack_from("<HHH", datos, 0x2E)
    cab = [struct.unpack_from("<10I", datos, shoff + i * shentsize) for i in range(shnum)]
    tabla = cab[shstrndx]
    nombres = datos[tabla[4]:tabla[4] + tabla[5]]
    for s in cab:
        n = nombres[s[0]:nombres.index(b"\0", s[0])].decode()
        if n == nombre:
            return s[3], s[4], s[5]
    raise SystemExit(f"Sección {nombre} no encontrada")


def generar(tc: Path, build: Path, rom: Path) -> None:
    objdump = str(tc / "xtensa-esp32s3-elf-objdump")
    objcopy = str(tc / "xtensa-esp32s3-elf-objcopy")
    nm = str(tc / "xtensa-esp32s3-elf-nm")
    obj = build / OBJ_REL
    elf = build / "tflm_esp_nn_arena.elf"
    binario = build / "tflm_esp_nn_arena.bin"
    DIR_DES.mkdir(parents=True, exist_ok=True)

    # 1. ¿El código del objeto es el que se enlazó en el ELF medido?
    tmp = DIR_DES / "_texto.bin"
    subprocess.run([objcopy, "-O", "binary", "-j", f".text.{FUNC}", str(obj), str(tmp)], check=True)
    texto = tmp.read_bytes()
    tmp.unlink()
    simbolos = subprocess.run([nm, "-S", str(elf)], capture_output=True, text=True, check=True).stdout
    m = re.search(rf"^([0-9a-f]+) ([0-9a-f]+) T {FUNC}$", simbolos, re.M)
    dir_func, tam_func = int(m.group(1), 16), int(m.group(2), 16)
    datos = elf.read_bytes()
    base, off, _ = seccion_elf(datos, ".flash.text")
    enlazado = datos[off + dir_func - base: off + dir_func - base + len(texto)]
    difieren = [i for i, (a, b) in enumerate(zip(texto, enlazado)) if a != b]
    m_memcpy = re.search(r"^([0-9a-f]+) ([0-9a-f]+) A memcpy$", simbolos, re.M)

    listado = subprocess.run([objdump, "-d", "-r", "-l", str(obj)], capture_output=True, text=True,
                             check=True).stdout
    # Rutas locales -> marcadores (como compilar_kernels_esp_nn.sh)
    for ruta, marca in ((LAB / "tmp-mcu" / "esp-nn", "<esp-nn>"), (build, "<build>")):
        listado = listado.replace(str(ruta).replace("\\", "/"), marca).replace(str(ruta), marca)
    cab = [
        f"# {FUNC}: objeto enlazado en el firmware F2 base (PR #68), ESP-NN 9f16d67",
        f"# objeto: <build>/{OBJ_REL}",
        f"# sha256 objeto: {sha256(obj)}",
        f"# sha256 ELF: {sha256(elf)}; sha256 .bin: {sha256(binario)}",
        f"# {FUNC} en el ELF: 0x{dir_func:08x}, {tam_func} B; .text del objeto: {len(texto)} B;"
        f" bytes distintos frente al ELF: {len(difieren)} (desplazamientos de l32r: "
        f"{', '.join(hex(i) for i in difieren)})",
        f"# memcpy en el ELF: 0x{m_memcpy.group(1)} (símbolo absoluto de la ROM)",
        "# toolchain: " + subprocess.run([str(tc / "xtensa-esp32s3-elf-gcc"), "--version"], capture_output=True,
                                         text=True).stdout.splitlines()[0],
        "# orden: objdump -d -r -l <objeto>",
        "",
    ]
    DES_FUNC.write_text("\n".join(cab) + listado, encoding="utf-8")
    # Los únicos bytes distintos deben ser el campo de 16 bits de un l32r (bytes 1-2 de la instrucción)
    l32r = {i.dir for i in leer_funcion(DES_FUNC, FUNC) if i.mnem == "l32r"}
    ajenos = [i for i in difieren if i - 1 not in l32r and i - 2 not in l32r]
    if ajenos:
        raise SystemExit(f"El objeto y el ELF difieren fuera de los l32r: {[hex(i) for i in ajenos]}")

    partes = [f"# memcpy de la ROM del ESP32-S3 (llamada desde {FUNC} con callx8)",
              f"# ROM ELF: esp-rom-elfs/20241011/{rom.name}, sha256 {sha256(rom)}", ""]
    for a, b in ROM_RANGOS:
        salida = subprocess.run([objdump, "-d", f"--start-address=0x{a:x}", f"--stop-address=0x{b:x}", str(rom)],
                                capture_output=True, text=True, check=True).stdout
        partes.append("\n".join(salida.splitlines()[3:]))
    DES_ROM.write_text("\n".join(partes) + "\n", encoding="utf-8")
    print(f"Listados en {DIR_DES} (bytes distintos objeto/ELF: {len(difieren)})")


# --- Lectura del desensamblado ------------------------------------------------

RE_CAB = re.compile(r"^([0-9a-f]{8}) <([^>]+)>:$")
RE_INSTR = re.compile(r"^\s*([0-9a-f]+):\t([0-9a-f]+)\s*\t(\S+)\s*(.*)$")
RE_SALTO = re.compile(r"^(j|b[a-z0-9]*(\.n)?|loop|loopnez|loopgtz)$")


@dataclass
class Instr:
    dir: int
    tam: int
    mnem: str
    ops: str


def leer_funcion(ruta: Path, funcion: str) -> list[Instr]:
    instrs, dentro = [], False
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        m = RE_CAB.match(linea)
        if m:
            dentro = m.group(2) == funcion
            continue
        m = RE_INSTR.match(linea)
        if dentro and m and not m.group(3).startswith(".byte"):
            instrs.append(Instr(int(m.group(1), 16), len(m.group(2)) // 2, m.group(3),
                                m.group(4).split("<")[0].strip()))
    if not instrs:
        raise SystemExit(f"{funcion} no aparece en {ruta}")
    return instrs


def destino(i: Instr) -> int:
    return int(i.ops.split(",")[-1].strip(), 16)


def bloques_basicos(instrs: list[Instr]) -> dict[int, list[Instr]]:
    lideres = {instrs[0].dir}
    for i in instrs:
        if RE_SALTO.match(i.mnem):
            lideres.add(destino(i))
            lideres.add(i.dir + i.tam)
        elif i.mnem == "retw.n":
            lideres.add(i.dir + i.tam)
    fin = instrs[-1].dir + instrs[-1].tam
    lideres = sorted(x for x in lideres if x < fin)
    bloques = {}
    for k, ini in enumerate(lideres):
        sig = lideres[k + 1] if k + 1 < len(lideres) else fin
        cuerpo = [i for i in instrs if ini <= i.dir < sig]
        if cuerpo:
            bloques[ini] = cuerpo
    return bloques


# --- Forma de la capa y pasadas por bloque -----------------------------------

@dataclass(frozen=True)
class Forma:
    P: int            # posiciones (H*W)
    C: int            # canales de entrada
    K: int            # canales de salida
    bias: int = 1     # 1 si hay sesgo (MicroNets: sí, verificado en el flatbuffer)
    simd: int = 0     # use_simd_transpose: C % 8 == 0 y entrada alineada a 8 (.c:176-177)
    ov: int = 0       # casos x == m == INT32_MIN en la recuantización de las teselas
    ov2: int = 0      # ídem en las posiciones sobrantes
    alin_filtro: int = 0  # dirección del filtro módulo 4 (0: alineado; flatbuffer y .balign 16)

    @property
    def T(self):
        return self.P // 8

    @property
    def L(self):
        return self.P % 8

    @property
    def G(self):
        return self.C // 8

    @property
    def R(self):
        return self.C % 8

    @property
    def n3(self):
        return self.C // 3 if self.C >= 3 else 0

    @property
    def r3(self):
        return self.C - 3 * self.n3


def I(x: bool) -> int:
    return 1 if x else 0


# dirección de inicio: (categoría, pasadas, saltos tomados del salto condicional final o None, MAC por pasada)
# Las fórmulas se derivan de la fuente (.c:156-285) y del flujo del desensamblado; el script las
# comprueba con la conservación del flujo en cada bloque.
TABLA = {
    0x000: ("prologo", lambda f: 1, lambda f: I(f.P >= 8), 0),
    0x048: ("prologo", lambda f: I(f.P < 8), None, 0),
    0x04B: ("prologo", lambda f: I(f.P >= 8), None, 0),
    0x080: ("control_tesela", lambda f: f.T, lambda f: f.T * I(f.G > 0), 0),
    0x085: ("control_tesela", lambda f: f.T, lambda f: f.T * I(f.K > 0), 0),
    0x08B: ("control_tesela", lambda f: f.T * I(f.K == 0), None, 0),
    0x090: ("control_tesela", lambda f: f.T * I(f.G > 0), lambda f: f.T * I(f.G > 0) * (1 - f.simd), 0),
    0x093: ("transposicion_simd", lambda f: f.T * I(f.G > 0) * f.simd, None, 0),
    0x0A6: ("transposicion_simd", lambda f: f.T * f.G * f.simd, lambda f: f.T * max(f.G - 1, 0) * f.simd, 0),
    0x12E: ("transposicion_simd", lambda f: f.T * I(f.G > 0) * f.simd, None, 0),
    0x131: ("transposicion_c", lambda f: f.T * I(f.G > 0) * (1 - f.simd), None, 0),
    0x144: ("transposicion_c", lambda f: f.T * f.G * (1 - f.simd), None, 0),
    0x14D: ("transposicion_c", lambda f: 64 * f.T * f.G * (1 - f.simd), lambda f: 56 * f.T * f.G * (1 - f.simd), 0),
    0x161: ("transposicion_c", lambda f: 8 * f.T * f.G * (1 - f.simd), lambda f: f.T * f.G * (1 - f.simd), 0),
    0x169: ("transposicion_c", lambda f: 8 * f.T * f.G * (1 - f.simd), None, 0),
    0x174: ("transposicion_simd", lambda f: f.T * max(f.G - 1, 0) * f.simd, None, 0),
    0x179: ("transposicion_c", lambda f: f.T * f.G * (1 - f.simd),
            lambda f: f.T * max(f.G - 1, 0) * (1 - f.simd), 0),
    0x185: ("transposicion_c", lambda f: f.T * I(f.G > 0) * (1 - f.simd), None, 0),
    0x18D: ("control_tesela", lambda f: f.T, lambda f: I(f.T >= 1), 0),
    0x1AE: ("control_tesela", lambda f: f.T - I(f.T >= 1), None, 0),
    0x1B1: ("control_tesela", lambda f: I(f.P >= 8), None, 0),
    0x1BC: ("control_oc", lambda f: f.T * I(f.K > 0), None, 0),
    0x1EC: ("control_oc", lambda f: f.T * f.K, lambda f: f.T * f.K * I(f.G > 0), 0),
    0x1FA: ("extraccion_qacc", lambda f: f.T * f.K, lambda f: f.T * f.K * I(f.R > 0), 0),
    0x2BB: ("control_oc", lambda f: f.T * f.K * I(f.R == 0), None, 0),
    0x2BE: ("grupo_8x8", lambda f: f.T * f.K * f.G, lambda f: f.T * f.K * max(f.G - 1, 0), 64),
    0x30A: ("control_oc", lambda f: f.T * f.K * I(f.G > 0), None, 0),
    0x30D: ("recuantizacion", lambda f: f.T * f.K, None, 0),
    0x338: ("resto_canales", lambda f: f.T * f.K * I(f.R > 0), None, 0),
    0x33E: ("resto_canales", lambda f: f.T * f.K * f.R, None, 0),           # termina en `loop a11 (=8)`
    0x350: ("resto_canales", lambda f: 8 * f.T * f.K * f.R, "bucle", 1),   # cuerpo del bucle hardware
    0x365: ("resto_canales", lambda f: f.T * f.K * f.R, lambda f: f.T * f.K * max(f.R - 1, 0), 0),
    0x36A: ("resto_canales", lambda f: f.T * f.K * I(f.R > 0), None, 0),
    0x36D: ("recuantizacion", lambda f: 7 * f.T * f.K, None, 0),
    0x370: ("recuantizacion", lambda f: 8 * f.T * f.K, lambda f: 8 * f.T * f.K * (1 - f.bias), 0),
    0x37C: ("recuantizacion", lambda f: 8 * f.T * f.K * f.bias, None, 0),
    0x384: ("recuantizacion", lambda f: 8 * f.T * f.K, lambda f: f.ov, 0),
    0x3F6: ("recuantizacion", lambda f: 8 * f.T * f.K - f.ov, None, 0),
    0x3FC: ("recuantizacion", lambda f: 8 * f.T * f.K, lambda f: 7 * f.T * f.K, 0),
    0x432: ("control_oc", lambda f: f.T * f.K, lambda f: f.T * I(f.K > 0), 0),
    0x464: ("control_oc", lambda f: f.T * max(f.K - 1, 0), None, 0),
    0x467: ("control_tesela", lambda f: f.T * I(f.K > 0), None, 0),
    0x474: ("posiciones_sobrantes", lambda f: I(f.P < 8), None, 0),
    0x476: ("epilogo", lambda f: 1, lambda f: I(f.L > 0), 0),
    0x479: ("epilogo", lambda f: I(f.L == 0), None, 0),
    0x47C: ("posiciones_sobrantes", lambda f: I(f.L > 0), lambda f: I(f.L > 0) * I(f.K == 0), 0),
    0x49B: ("posiciones_sobrantes", lambda f: I(f.L > 0) * I(f.K > 0), None, 0),
    0x4AD: ("posiciones_sobrantes", lambda f: I(f.L > 0) * I(f.K == 0), None, 0),
    0x4B0: ("posiciones_sobrantes", lambda f: f.L * I(f.K > 0), None, 0),
    0x4D0: ("posiciones_sobrantes", lambda f: f.L * f.K, lambda f: f.L * f.K * I(f.C < 3), 0),
    0x4D5: ("posiciones_sobrantes", lambda f: f.L * f.K * I(f.C >= 3), None, 0),
    0x4DC: ("posiciones_sobrantes", lambda f: f.L * f.K * f.n3, lambda f: f.L * f.K * max(f.n3 - 1, 0), 3),
    0x520: ("posiciones_sobrantes", lambda f: f.L * f.K * I(f.C >= 3), None, 0),
    0x525: ("posiciones_sobrantes", lambda f: f.L * f.K * I(f.C < 3), None, 0),
    0x527: ("posiciones_sobrantes", lambda f: f.L * f.K, lambda f: f.L * f.K * I(f.r3 == 0), 0),
    0x52A: ("posiciones_sobrantes", lambda f: f.L * f.K * I(f.r3 > 0), None, 0),
    0x52D: ("posiciones_sobrantes", lambda f: f.L * f.K * f.r3, lambda f: f.L * f.K * max(f.r3 - 1, 0), 1),
    0x549: ("posiciones_sobrantes", lambda f: f.L * f.K, lambda f: f.L * f.K * (1 - f.bias), 0),
    0x54E: ("posiciones_sobrantes", lambda f: f.L * f.K * f.bias, None, 0),
    0x555: ("posiciones_sobrantes", lambda f: f.L * f.K, lambda f: f.ov2, 0),
    0x594: ("posiciones_sobrantes", lambda f: f.L * f.K - f.ov2, None, 0),
    0x5B8: ("posiciones_sobrantes", lambda f: f.L * f.K, lambda f: f.L * I(f.K > 0), 0),
    0x608: ("posiciones_sobrantes", lambda f: f.L * max(f.K - 1, 0), None, 0),
    0x60B: ("posiciones_sobrantes", lambda f: f.L * I(f.K > 0), lambda f: I(f.L > 0) * I(f.K > 0), 0),
    0x626: ("posiciones_sobrantes", lambda f: max(f.L - 1, 0) * I(f.K > 0), None, 0),
    0x629: ("epilogo", lambda f: 1, None, 0),
}

# Llamada a memcpy (0x2c4 l32r + 0x2c7 callx8) dentro del bloque 0x2be. Caminos de la ROM para
# n = 8 y destino alineado a 16 (f_aligned en la pila): tramos [inicio, fin) ejecutados.
MEMCPY_ALINEADO = [(0x400011F4, 0x400011FA), (0x40056F44, 0x40056F5C), (0x40056F72, 0x40056F8C)]
MEMCPY_DESALINEADO = [(0x400011F4, 0x400011FA), (0x40056F44, 0x40056F59), (0x40056FB4, 0x40056FC5),
                      (0x40056FE7, 0x40057003), (0x40057010, 0x4005701A)]


def leer_rom(ruta: Path) -> list[Instr]:
    instrs = []
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        m = RE_INSTR.match(linea)
        if m and not m.group(3).startswith(".byte"):
            instrs.append(Instr(int(m.group(1), 16), len(m.group(2)) // 2, m.group(3), m.group(4)))
    return instrs


def contar_tramos(instrs: list[Instr], tramos) -> int:
    return sum(1 for i in instrs if any(a <= i.dir < b for a, b in tramos))


def memcpy_desalineadas(f: Forma) -> int:
    """Llamadas con origen no alineado a 4: filt = filtro + oc*C + cg*8 (.c:204, :210)."""
    por_tesela = sum(1 for oc in range(f.K) if (f.alin_filtro + oc * f.C) % 4) * f.G
    return f.T * por_tesela


def verificar_flujo(bloques: dict[int, list[Instr]], f: Forma) -> None:
    n = {b: TABLA[b][1](f) for b in bloques}
    entra = {b: 0 for b in bloques}
    entra[0] = 1
    orden = sorted(bloques)
    for k, b in enumerate(orden):
        ultima = bloques[b][-1]
        sig = orden[k + 1] if k + 1 < len(orden) else None
        t_fn = TABLA[b][2]
        if t_fn == "bucle":
            # cuerpo de un bucle hardware: vuelve a su inicio y sale por la etiqueta de fin
            previo = orden[k - 1]
            entra[b] += n[b] - n[previo]
            entra[sig] += n[previo]
            continue
        if ultima.mnem == "retw.n":
            continue
        if ultima.mnem == "j":
            entra[destino(ultima)] += n[b]
        elif ultima.mnem.startswith("loop"):
            entra[sig] += n[b]
        elif RE_SALTO.match(ultima.mnem):
            t = t_fn(f)
            if t < 0 or t > n[b]:
                raise SystemExit(f"Saltos tomados fuera de rango en 0x{b:x} con {f}")
            entra[destino(ultima)] += t
            entra[sig] += n[b] - t
        else:
            entra[sig] += n[b]
    malos = [hex(b) for b in orden if entra[b] != n[b]]
    if malos:
        raise SystemExit(f"Conservación del flujo violada en {malos} con {f}")
    mac = sum(n[b] * TABLA[b][3] for b in orden)
    if mac != f.P * f.C * f.K:
        raise SystemExit(f"MAC = {mac} != P·C·K = {f.P * f.C * f.K} con {f}")


def contar(bloques: dict[int, list[Instr]], f: Forma, l_alin: int, l_desal: int) -> dict:
    por_cat: dict[str, int] = {}
    for b, cuerpo in bloques.items():
        cat, n_fn, _, _ = TABLA[b]
        por_cat[cat] = por_cat.get(cat, 0) + n_fn(f) * len(cuerpo)
    llamadas = TABLA[0x2BE][1](f)
    desal = memcpy_desalineadas(f)
    por_cat["memcpy_rom"] = (llamadas - desal) * l_alin + desal * l_desal
    por_cat["total"] = sum(v for k, v in por_cat.items())
    por_cat["mac_escalares"] = sum(TABLA[b][1](f) * TABLA[b][3] for b in (0x350, 0x4DC, 0x52D))
    por_cat["memcpy_llamadas"] = llamadas
    por_cat["memcpy_desalineadas"] = desal
    return por_cat


CATEGORIAS = ["grupo_8x8", "memcpy_rom", "transposicion_c", "transposicion_simd", "extraccion_qacc",
              "resto_canales", "recuantizacion", "control_oc", "control_tesela", "posiciones_sobrantes",
              "prologo", "epilogo"]


# --- Capas y mediciones --------------------------------------------------------

def capas_fallback() -> list[dict]:
    capas = []
    with RUTAS.open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r["modelo"] in MODELOS and r["ruta"] == "CONV_2D:1x1_fallback":
                _, h, w, c = (int(x) for x in r["entrada"].strip("[]").split(","))
                k = int(r["salida"].strip("[]").split(",")[3])
                # Con S2 (arena alineada a 16 B) la única causa de 1x1_fallback es C % 8 != 0
                # (esp_nn_conv_esp32s3.c:929-930, :1037-1043).
                assert c % 8, f"{r['modelo']} paso {r['paso']}: C={c} es múltiplo de 8"
                capas.append(dict(modelo=r["modelo"], paso=int(r["paso"]), H=h, W=w, C=c, K=k,
                                  MAC=int(r["MAC"]), frac_escalar_despacho=float(r["fraccion_mac_c_escalar"])))
    return capas


def f2_ciclos(config: str) -> dict[tuple[str, int], tuple[str, int]]:
    datos = {}
    with F2_OPS.open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r["config"] == config:
                datos[(r["modelo"], int(r["indice"]))] = (r["op"], int(r["mediana_de_medianas"]))
    return datos


def f2_cociente(config: str) -> dict[tuple[str, int], float]:
    datos = {}
    with F2_RATIO.open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r["config"] == config:
                datos[(r["modelo"], int(r["indice"]))] = float(r["cociente_config_sobre_base"])
    return datos


def mult8_medido(modelo: str, base: dict, rutas: tuple[str, ...]) -> tuple[int, int, int]:
    """Capas cuyo 100 % de MAC ejecuta mult8 por las rutas dadas, con sus ciclos F2."""
    ciclos = mac = n = 0
    with RUTAS.open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if (r["modelo"] == modelo and r["ruta"] in rutas
                    and r["funcion_final"].startswith("esp_nn_conv_s8_mult8_1x1_esp32s3 (+1pos) 100.0%")):
                op, c = base[(modelo, int(r["paso"]) - 1)]
                assert op == "CONV_2D"
                ciclos += c
                mac += int(r["MAC"])
                n += 1
    return ciclos, mac, n


def rutas_medidas(base: dict, r160: dict) -> list[dict]:
    """Ciclos por MAC medidos en F2 por ruta de CONV_2D (reanálisis; no es una medición nueva)."""
    agg: dict[tuple, list] = {}
    with RUTAS.open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r["modelo"] not in ("mcunet-in0", MODELO_MEDIDO) or r["operador"] != "CONV_2D":
                continue
            idx = int(r["paso"]) - 1
            op, cic = base[(r["modelo"], idx)]
            assert op == "CONV_2D"
            funcion = r["funcion_final"].split(" ")[0] if "100.0%" in r["funcion_final"] else "reparto mixto"
            a = agg.setdefault((r["modelo"], r["ruta"], funcion), [0, 0, 0, []])
            a[0] += 1
            a[1] += int(r["MAC"])
            a[2] += cic
            a[3].append(r160[(r["modelo"], idx)])
    return [dict(modelo=m, ruta=ru, funcion=fu, capas=v[0], MAC=v[1], ciclos_f2=v[2],
                 ciclos_por_mac=round(v[2] / v[1], 3), cociente_160_sobre_240_min=min(v[3]),
                 cociente_160_sobre_240_max=max(v[3]))
            for (m, ru, fu), v in sorted(agg.items())]


def minimos_cuadrados(X: list[list[float]], y: list[float]) -> list[float]:
    """Ecuaciones normales (X^T X) p = X^T y resueltas por eliminación gaussiana con pivoteo."""
    n = len(X[0])
    A = [[sum(f[i] * f[j] for f in X) for j in range(n)] + [sum(f[i] * v for f, v in zip(X, y))]
         for i in range(n)]
    for c in range(n):
        piv = max(range(c, n), key=lambda r: abs(A[r][c]))
        A[c], A[piv] = A[piv], A[c]
        for r in range(n):
            if r != c:
                k = A[r][c] / A[c][c]
                A[r] = [a - k * b for a, b in zip(A[r], A[c])]
    return [A[i][n] / A[i][i] for i in range(n)]


def escribir(ruta: Path, filas: list[dict]) -> None:
    with ruta.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--generar", action="store_true", help="regenera los listados con el toolchain")
    ap.add_argument("--tc", type=Path, default=Path(TC_DEF))
    ap.add_argument("--build", type=Path, default=BUILD_DEF)
    ap.add_argument("--rom", type=Path, default=ROM_DEF)
    a = ap.parse_args()
    if a.generar:
        generar(a.tc, a.build, a.rom)

    instrs = leer_funcion(DES_FUNC, FUNC)
    bloques = bloques_basicos(instrs)
    if set(bloques) != set(TABLA):
        raise SystemExit(f"Bloques del desensamblado != TABLA: sobran {sorted(set(bloques) - set(TABLA))}, "
                         f"faltan {sorted(set(TABLA) - set(bloques))}")
    rom = leer_rom(DES_ROM)
    l_alin, l_desal = contar_tramos(rom, MEMCPY_ALINEADO), contar_tramos(rom, MEMCPY_DESALINEADO)

    # Banco de formas para la verificación del flujo: bordes (P < 8, C < 3, G = 0, R = 0, K = 1,
    # sin sesgo, transposición SIMD, desbordes min·min) y las capas reales.
    capas = capas_fallback()
    banco = [Forma(P, C, K, bias, simd, ov, ov2)
             for P in (1, 7, 8, 9, 16, 49, 625) for C in (1, 2, 3, 4, 8, 12, 14, 28, 76)
             for K in (1, 2, 5) for bias in (0, 1) for simd in (0, 1)
             for ov, ov2 in ((0, 0), (1, 1)) if (not simd or C % 8 == 0)
             and ov <= 8 * (P // 8) * K and ov2 <= (P % 8) * K]
    banco += [Forma(c["H"] * c["W"], c["C"], c["K"]) for c in capas]
    for f in banco:
        verificar_flujo(bloques, f)

    filas_bloques = []
    for b, cuerpo in sorted(bloques.items()):
        filas_bloques.append(dict(
            inicio=f"0x{b:03x}", fin=f"0x{cuerpo[-1].dir + cuerpo[-1].tam:03x}", instrucciones=len(cuerpo),
            categoria=TABLA[b][0], mac_por_pasada=TABLA[b][3],
            pasadas_capa_vww4_paso31=TABLA[b][1](Forma(64, 268, 40)),
            ultima=f"{cuerpo[-1].mnem} {cuerpo[-1].ops}".strip(),
            mnemonicos=" ".join(sorted({i.mnem for i in cuerpo}))))
    filas_bloques.append(dict(inicio="rom", fin="rom", instrucciones=l_alin, categoria="memcpy_rom",
                              mac_por_pasada=0, pasadas_capa_vww4_paso31="", ultima="retw.n",
                              mnemonicos="memcpy n=8, origen alineado a 4 (incluye __call_memcpy)"))
    filas_bloques.append(dict(inicio="rom", fin="rom", instrucciones=l_desal, categoria="memcpy_rom",
                              mac_por_pasada=0, pasadas_capa_vww4_paso31="", ultima="retw.n",
                              mnemonicos="memcpy n=8, origen no alineado a 4 (incluye __call_memcpy)"))
    escribir(DIR_RES / "conv-s8-1x1-bloques.csv", filas_bloques)

    # Recuento por capa y contraste con F2
    base = f2_ciclos(CONFIG_BASE)
    fin = f2_ciclos("5-base-fin")
    r160 = f2_cociente("4-cpu160")
    o_max = min(c for (m, _), (op, c) in base.items() if m == MODELO_MEDIDO and op == "CONV_2D")
    filas = []
    for c in capas:
        f = Forma(c["H"] * c["W"], c["C"], c["K"])
        cnt = contar(bloques, f, l_alin, l_desal)
        assert f.P * f.C * f.K == c["MAC"]
        fila = dict(modelo=c["modelo"], paso=c["paso"], H=c["H"], W=c["W"], C=c["C"], K=c["K"],
                    T=f.T, L=f.L, G=f.G, R=f.R, MAC=c["MAC"], instrucciones=cnt["total"],
                    instr_por_mac=round(cnt["total"] / c["MAC"], 3))
        for k in CATEGORIAS:
            fila[f"i_{k}"] = cnt.get(k, 0)
        frac = cnt["mac_escalares"] / c["MAC"]
        if round(frac, 4) != round(c["frac_escalar_despacho"], 4):
            raise SystemExit(f"Fracción escalar {frac:.4f} != despacho {c['frac_escalar_despacho']} en {c}")
        fila["fraccion_mac_escalar"] = round(frac, 4)
        fila["fraccion_instr_grupo_y_memcpy"] = round((cnt["grupo_8x8"] + cnt["memcpy_rom"]) / cnt["total"], 4)
        fila["memcpy_llamadas"] = cnt["memcpy_llamadas"]
        fila["memcpy_desalineadas"] = cnt["memcpy_desalineadas"]
        fila.update(f2_ciclos="", f2_ciclos_fin="", cpi_bruto="", cpi_neto_min="", f2_ciclos_por_mac="",
                    cociente_160_sobre_240="")
        if c["modelo"] == MODELO_MEDIDO:
            op, cic = base[(c["modelo"], c["paso"] - 1)]
            assert op == "CONV_2D"
            fila.update(f2_ciclos=cic, f2_ciclos_fin=fin[(c["modelo"], c["paso"] - 1)][1],
                        cpi_bruto=round(cic / cnt["total"], 4),
                        cpi_neto_min=round((cic - o_max) / cnt["total"], 4),
                        f2_ciclos_por_mac=round(cic / c["MAC"], 3),
                        cociente_160_sobre_240=r160[(c["modelo"], c["paso"] - 1)])
        filas.append(fila)

    # --- Calibración con los ciclos medidos de vww2 (F2) y predicción ---------------------
    # Modelo de dos componentes, fijado antes de conocer ninguna medición de vww3 o vww4:
    #   ciclos = a * I_g + b * I_r + O
    # I_g: instrucciones del bloque 0x2be (grupo 8x8: llamada, PIE y control) más memcpy de la ROM;
    # I_r: el resto (código C escalar: transposición, extracción, resto de canales, recuantización,
    # control); O: constante por operador (envoltorio de TFLM, despacho, perfilador, fallos fríos).
    medidas = [x for x in filas if x["modelo"] == MODELO_MEDIDO]

    def comp(x):
        ig = x["i_grupo_8x8"] + x["i_memcpy_rom"]
        return ig, x["instrucciones"] - ig

    def ajustar(sel):
        return minimos_cuadrados([[*comp(x), 1.0] for x in sel], [x["f2_ciclos"] for x in sel])

    def predecir(par, x):
        ig, ir = comp(x)
        return par[0] * ig + par[1] * ir + par[2]

    par = ajustar(medidas)
    e_max = max(abs(x["f2_ciclos"] - predecir(par, x)) / x["f2_ciclos"] for x in medidas)
    formas = sorted({(x["H"], x["W"], x["C"], x["K"]) for x in medidas})
    loo = {fm: ajustar([x for x in medidas if (x["H"], x["W"], x["C"], x["K"]) != fm]) for fm in formas}
    e_loo = 0.0
    for x in medidas:
        fm = (x["H"], x["W"], x["C"], x["K"])
        x["residuo_ajuste_pct"] = round(100 * (x["f2_ciclos"] - predecir(par, x)) / x["f2_ciclos"], 2)
        x["residuo_sin_su_forma_pct"] = round(100 * (x["f2_ciclos"] - predecir(loo[fm], x)) / x["f2_ciclos"], 2)
        e_loo = max(e_loo, abs(x["residuo_sin_su_forma_pct"]) / 100)

    # CPI único observado en vww2 (descriptivo; no se usa para predecir porque el ajuste muestra
    # que el grupo 8x8 + memcpy tiene más ciclos por instrucción que el código escalar)
    cpi_hi = max(x["cpi_bruto"] for x in medidas)
    cpi_lo = min(x["cpi_neto_min"] for x in medidas)

    for x in filas:
        x.setdefault("residuo_ajuste_pct", "")
        x.setdefault("residuo_sin_su_forma_pct", "")
        p_c = predecir(par, x)
        p_loo = [predecir(q, x) for q in loo.values()] + [p_c]
        lo, hi = min(p_loo) * (1 - e_max), max(p_loo) * (1 + e_max)
        x["pred_ciclos"] = round(p_c)
        x["pred_ciclos_min"] = round(lo)
        x["pred_ciclos_max"] = round(hi)
        x["pred_ciclos_por_mac"] = round(p_c / x["MAC"], 3)
        x["pred_ciclos_por_mac_min"] = round(lo / x["MAC"], 3)
        x["pred_ciclos_por_mac_max"] = round(hi / x["MAC"], 3)
    escribir(DIR_RES / "conv-s8-1x1-coste-capas.csv", filas)

    # Referencias medidas de mult8 (F2) para expresar la predicción como cociente
    ciclos_m8, mac_m8, n_m8 = mult8_medido("mcunet-in0", base, ("CONV_2D:1x1_batched",))
    ciclos_m8v, mac_m8v, n_m8v = mult8_medido(MODELO_MEDIDO, base, ("CONV_2D:1x1_batched",))
    cpm_m8, cpm_m8v = ciclos_m8 / mac_m8, ciclos_m8v / mac_m8v

    resumen = []
    for m in MODELOS:
        sel = [x for x in filas if x["modelo"] == m]
        ins, mac = sum(x["instrucciones"] for x in sel), sum(x["MAC"] for x in sel)
        p_c = sum(predecir(par, x) for x in sel)
        p_loo = [sum(predecir(q, x) for x in sel) for q in loo.values()] + [p_c]
        lo, hi = min(p_loo) * (1 - e_max), max(p_loo) * (1 + e_max)
        med = sum(x["f2_ciclos"] for x in sel) if m == MODELO_MEDIDO else ""
        resumen.append(dict(
            modelo=m, capas=len(sel), MAC=mac, instrucciones=ins, instr_por_mac=round(ins / mac, 3),
            pred_ciclos=round(p_c), pred_ciclos_min=round(lo), pred_ciclos_max=round(hi),
            pred_ciclos_por_mac=round(p_c / mac, 3), pred_ciclos_por_mac_min=round(lo / mac, 3),
            pred_ciclos_por_mac_max=round(hi / mac, 3),
            pred_ms_240MHz_min=round(lo / 240e3, 2), pred_ms_240MHz_max=round(hi / 240e3, 2),
            f2_ciclos=med, f2_ciclos_por_mac=round(med / mac, 3) if med else "",
            mult8_mcunet_in0_ciclos_por_mac=round(cpm_m8, 4),
            cociente_sobre_mult8_in0_min=round(lo / mac / cpm_m8, 2),
            cociente_sobre_mult8_in0_max=round(hi / mac / cpm_m8, 2),
            mult8_vww2_ciclos_por_mac=round(cpm_m8v, 4),
            cociente_sobre_mult8_vww2_min=round(lo / mac / cpm_m8v, 2),
            cociente_sobre_mult8_vww2_max=round(hi / mac / cpm_m8v, 2)))
    escribir(DIR_RES / "conv-s8-1x1-prediccion.csv", resumen)
    escribir(DIR_RES / "conv-s8-1x1-rutas-f2.csv", rutas_medidas(base, r160))
    escribir(DIR_RES / "conv-s8-1x1-calibracion.csv", [dict(
        modelo="ciclos = a*I_g + b*I_r + O", datos=f"{MODELO_MEDIDO}, {CONFIG_BASE}, {len(medidas)} capas",
        a=round(par[0], 4), b=round(par[1], 4), O=round(par[2]), residuo_max_pct=round(100 * e_max, 2),
        residuo_max_sin_su_forma_pct=round(100 * e_loo, 2), formas_distintas=len(formas),
        cpi_unico_min_neto=cpi_lo, cpi_unico_max_bruto=cpi_hi, O_max=o_max,
        mult8_mcunet_in0=f"{n_m8} capas, {mac_m8} MAC, {ciclos_m8} ciclos",
        mult8_vww2=f"{n_m8v} capas, {mac_m8v} MAC, {ciclos_m8v} ciclos")])

    print(f"Bloques: {len(bloques)} (coinciden con TABLA); memcpy ROM n=8: {l_alin} instr. alineado, "
          f"{l_desal} no alineado")
    print(f"Flujo y MAC verificados en {len(banco)} formas")
    print(f"Ajuste vww2: a={par[0]:.4f} b={par[1]:.4f} O={par[2]:.0f}; residuo máx {100 * e_max:.2f} %; "
          f"sin su forma {100 * e_loo:.2f} %")
    print(f"CPI único vww2: {cpi_lo}-{cpi_hi}; O_max = {o_max}")
    print(f"mult8 medido (F2, 1x1_batched): mcunet-in0 {cpm_m8:.4f} c/MAC ({n_m8} capas); "
          f"vww2 {cpm_m8v:.4f} c/MAC ({n_m8v} capas)")
    for r in resumen:
        print(r)

if __name__ == "__main__":
    main()
