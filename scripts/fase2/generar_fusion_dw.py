"""Genera el `asm!` de `recuantizar_volcados` (firmware/neuroyams-kernels/src/optimizado/dw_anillo.rs, Rust v5).

Para cada uno de los 16 canales de un bloque escribe: carga de los parámetros del canal, extracción del carril de
20 bits del volcado de QACC con desplazamientos fijos (la misma disposición que `desempaquetar_palabras`) y
recuantización ACCX con la corrección de signo y `clamps 7`, con dos píxeles intercalados por vuelta.

Antes de escribir nada, simula en Python las instrucciones de extracción sobre volcados aleatorios y las compara con
la fórmula de `desempaquetar_palabras`; si alguna difiere, se detiene.

Uso: python scripts/fase2/generar_fusion_dw.py > lineas.txt   (se pegan dentro del `asm!`)
"""
import random
import sys

def extraer(k, base, dst, tmp):
    """Instrucciones que dejan en dst el carril k (0-7) de la mitad que empieza en `base` (bytes) del volcado {q}+off."""
    w = lambda i: base + 4 * i
    L = []
    if k == 0:
        L += [f"l32i {dst}, {{q}}, {w(0)}", f"slli {dst}, {dst}, 12", f"srai {dst}, {dst}, 12"]
    elif k == 2:
        L += [f"l32i {dst}, {{q}}, {w(1)}", f"slli {dst}, {dst}, 4", f"srai {dst}, {dst}, 12"]
    elif k == 5:
        L += [f"l32i {dst}, {{q}}, {w(3)}", f"slli {dst}, {dst}, 8", f"srai {dst}, {dst}, 12"]
    elif k == 7:
        L += [f"l32i {dst}, {{q}}, {w(4)}", f"srai {dst}, {dst}, 12"]
    else:
        # (palabra baja, bit inicial, bits bajos), (palabra alta, desplazamiento a la izquierda)
        lo_w, lo_b, lo_n, hi_w, hi_sl = {1: (0, 20, 12, 1, 24), 3: (1, 28, 4, 2, 16), 4: (2, 16, 16, 3, 28),
                                          6: (3, 24, 8, 4, 20)}[k]
        L += [f"l32i {dst}, {{q}}, {w(hi_w)}", f"l32i {tmp}, {{q}}, {w(lo_w)}", f"slli {dst}, {dst}, {hi_sl}",
              f"extui {tmp}, {tmp}, {lo_b}, {lo_n}", f"srai {dst}, {dst}, 12", f"or {dst}, {dst}, {tmp}"]
    return L

def entrelazar(a, b):
    out = []
    for i in range(max(len(a), len(b))):
        if i < len(a): out.append(a[i])
        if i < len(b): out.append(b[i])
    return out

def requant(t, m):
    return [f"addx4 {t}, {t}, {{b4}}", f"mulsh {t}, {t}, {{mu}}", f"addi {m}, {t}, 1", f"srai {m}, {m}, 31",
            f"add {t}, {t}, {{rt}}", f"addx2 {t}, {m}, {t}", f"sra {t}, {t}", f"clamps {t}, {t}, 7"]

lineas = []
for j in range(16):
    h, k = divmod(j, 8)
    base = 32 * h
    lineas += [f"# canal {j}",
               "l32i {t}, {cfg}, 16", f"l32i {{b4}}, {{t}}, {16*j}", f"l32i {{mu}}, {{t}}, {16*j+4}",
               f"l32i {{rt}}, {{t}}, {16*j+8}", f"l32i {{t}}, {{t}}, {16*j+12}", "ssr {t}",
               "l32i {q}, {cfg}, 0", "l32i {ob}, {cfg}, 4", f"addi {{ob}}, {{ob}}, {j}",
               "l32i {n}, {cfg}, 8", "addi {n}, {n}, -2", "bltz {n}, 3f", "2:"]
    a = extraer(k, base, "{t}", "{x}")
    b = [s.replace("{q}, ", "{q}, ").replace("{t}", "{u}").replace("{x}", "{m}") for s in extraer(k, base, "{t}", "{x}")]
    b = [l.replace(f", {{q}}, ", ", {q}, ") for l in b]
    # el segundo píxel está 64 bytes más allá: desplazamientos + 64
    b2 = []
    for l in b:
        if l.startswith("l32i"):
            op, rest = l.split(" ", 1)
            r, base_reg, off = [x.strip() for x in rest.split(",")]
            l = f"l32i {r}, {base_reg}, {int(off) + 64}"
        b2.append(l)
    lineas += entrelazar(a, b2)
    lineas += entrelazar(requant("{t}", "{x}"), requant("{u}", "{m}"))
    lineas += ["s8i {t}, {ob}, 0", "add {ob}, {ob}, {paso}", "s8i {u}, {ob}, 0", "add {ob}, {ob}, {paso}",
               "addi {q}, {q}, 64", "addi {q}, {q}, 64", "addi {n}, {n}, -2", "bgez {n}, 2b",
               "3:", "bbci {n}, 0, 4f"]
    lineas += extraer(k, base, "{t}", "{x}") + requant("{t}", "{x}") + ["s8i {t}, {ob}, 0"]
    lineas += ["4:"]
    if j < 15:
        lineas += ["l32i {t}, {cfg}, 12", f"addi {{t}}, {{t}}, {-(j+1)}", "bnez {t}, 5f", "j 9f", "5:"]
lineas += ["9:"]
LINEAS = lineas


def _s32(x):
    x &= 0xFFFFFFFF
    return x - (1 << 32) if x >> 31 else x


def _simular(instr, mem, regs):
    """Ejecuta las instrucciones de extracción (l32i, slli, srai, extui, or) sobre `mem` (palabras por byte)."""
    for l in instr:
        op, rest = l.split(" ", 1)
        a = [x.strip() for x in rest.split(",")]
        if op == "l32i":
            regs[a[0]] = mem[int(a[2])]
        elif op == "slli":
            regs[a[0]] = (regs[a[1]] << int(a[2])) & 0xFFFFFFFF
        elif op == "srai":
            regs[a[0]] = (_s32(regs[a[1]]) >> int(a[2])) & 0xFFFFFFFF
        elif op == "extui":
            regs[a[0]] = (regs[a[1]] >> int(a[2])) & ((1 << int(a[3])) - 1)
        elif op == "or":
            regs[a[0]] = regs[a[1]] | regs[a[2]]
        else:
            raise ValueError(op)
    return _s32(regs["{t}"])


def _referencia(w, k):
    ext = lambda x: _s32((x << 12) & 0xFFFFFFFF) >> 12
    w0, w1, w2, w3, w4 = w
    return [ext(w0), ext((w0 >> 20) | (w1 << 12)), ext(w1 >> 8), ext((w1 >> 28) | (w2 << 4)),
            ext((w2 >> 16) | (w3 << 16)), ext(w3 >> 4), ext((w3 >> 24) | (w4 << 8)), ext(w4 >> 12)][k]


def comprobar(casos=20000):
    rnd = random.Random(0x5EED)
    for _ in range(casos):
        pal = [rnd.getrandbits(32) for _ in range(16)]
        mem = {4 * i: pal[i] for i in range(16)}
        for j in range(16):
            h, k = divmod(j, 8)
            got = _simular(extraer(k, 32 * h, "{t}", "{x}"), mem, {})
            exp = _referencia(pal[8 * h:8 * h + 5], k)
            if got != exp:
                sys.exit(f"extracción distinta en el canal {j}: {got} != {exp}")


if __name__ == "__main__":
    comprobar()
    print("\n".join(f'                "{l}",' for l in LINEAS))
