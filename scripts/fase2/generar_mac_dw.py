"""Genera la MAC desenrollada de la DEPTHWISE con anillo (Rust v5) para núcleos kh×kw fijos.

Para un píxel y un bloque de 16 canales: QACC = Σ_r Σ_c x[r][c] ⊙ w[r·kw + c], sin bucles. Los pesos alternan
entre q1 y q2 (el de la toma t+2 se carga justo después de usar el de la toma t), la entrada de las filas pares va en
q0 y la de las impares en q3 (así el primer vector de la fila siguiente se carga antes de terminar la actual), y la
dirección de cada fila (tabla `tab` + `off`) se calcula una fila antes, alternando dos registros. Al final vuelca
QACC en `pv`.

Uso: python scripts/fase2/generar_mac_dw.py 5 5   (imprime las líneas del asm!)
"""
import sys


def mac(kh, kw):
    T = kh * kw
    W = lambda t: "q1" if t % 2 == 0 else "q2"
    X = lambda r: "q0" if r % 2 == 0 else "q3"
    P = lambda r: "{pa}" if r % 2 == 0 else "{pb}"
    L = ["ee.zero.qacc", "l32i {pa}, {tab}, 0", "ee.vld.128.ip q1, {pw}, 16"]
    if T > 1:
        L.append("ee.vld.128.ip q2, {pw}, 16")
    L += ["add {pa}, {pa}, {off}"]
    if kh > 1:
        L += ["l32i {pb}, {tab}, 4"]
    L += [f"ee.vld.128.xp {X(0)}, {P(0)}, {{paso}}"]
    if kh > 1:
        L += ["add {pb}, {pb}, {off}"]
    for r in range(kh):
        for c in range(kw):
            t = r * kw + c
            if c < kw - 1:
                L.append(f"ee.vmulas.s8.qacc.ld.xp {X(r)}, {P(r)}, {{paso}}, {X(r)}, {W(t)}")
            else:
                # Última toma de la fila: antes, el primer vector de la fila siguiente (otro registro).
                if r + 1 < kh:
                    L.append(f"ee.vld.128.xp {X(r + 1)}, {P(r + 1)}, {{paso}}")
                L.append(f"ee.vmulas.s8.qacc {X(r)}, {W(t)}")
                # Dirección de la fila r+2 en el registro que deja libre la fila r.
                if r + 2 < kh:
                    L += [f"l32i {P(r)}, {{tab}}, {4 * (r + 2)}", f"add {P(r)}, {P(r)}, {{off}}"]
            if t + 2 < T:
                L.append(f"ee.vld.128.ip {W(t)}, {{pw}}, 16")
    L += ["ee.st.qacc_l.l.128.ip {pv}, 16", "ee.st.qacc_l.h.32.ip {pv}, 16", "ee.st.qacc_h.l.128.ip {pv}, 16",
          "ee.st.qacc_h.h.32.ip {pv}, 0"]
    return L


def simular(kh, kw):
    """Comprueba el orden: cada toma usa el peso y la entrada correctos y todo vector se carga antes de usarse."""
    regs, pw, filas, cargas = {}, 0, {}, []
    tab = {4 * r: f"fila{r}" for r in range(kh)}
    sum_ = []
    for l in mac(kh, kw):
        op, *rest = l.replace(",", " ").split()
        if op == "l32i":
            regs[rest[0]] = (tab[int(rest[2])], 0)
        elif op == "add":
            pass
        elif op == "ee.vld.128.ip":
            regs[rest[0]] = ("w", pw); pw += 1
        elif op in ("ee.vld.128.xp",):
            f, c = regs[rest[1]]; regs[rest[0]] = (f, c); regs[rest[1]] = (f, c + 1)
        elif op == "ee.vmulas.s8.qacc.ld.xp":
            sum_.append((regs[rest[3]], regs[rest[4]]))
            f, c = regs[rest[1]]; regs[rest[0]] = (f, c); regs[rest[1]] = (f, c + 1)
        elif op == "ee.vmulas.s8.qacc":
            sum_.append((regs[rest[0]], regs[rest[1]]))
    esperado = [((f"fila{r}", c), ("w", r * kw + c)) for r in range(kh) for c in range(kw)]
    assert sum_ == esperado, (kh, kw, sum_)


if __name__ == "__main__":
    kh, kw = int(sys.argv[1]), int(sys.argv[2])
    simular(kh, kw)
    print("\n".join(f'                    "{l}",' for l in mac(kh, kw)))
