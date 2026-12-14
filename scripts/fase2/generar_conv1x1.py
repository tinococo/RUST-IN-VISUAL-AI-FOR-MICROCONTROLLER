"""Genera firmware/neuroyams-kernels/src/optimizado/conv1x1.rs (Rust v5): CONV_2D 1×1 por canal de salida.

Como el 1×1 con ACCX de ESP-NN: por canal de salida, sus `nv` vectores de pesos se cargan una vez en q0..q(nv−1) y
sus parámetros de recuantización en registros escalares (SAR fijado una vez); después se recorren las posiciones
de entrada, contiguas en NHWC. Cada posición lee su ventana no alineada con `ee.ld.128.usar.ip` + `ee.src.q`
alternando q6 y q7 (un bloque más que vectores), suma en ACCX y recuantiza. El bucle va en tubería: la MAC de una
posición se intercala con la recuantización de la anterior.

Variantes por `nv` (1-6) y activación: «relu» (todos los canales con lo >= zp y hi = 127, sin corrección de signo,
Lema R2, recorte con max + clamps 7) y «plena» (act = (−128, 127), con la corrección y `clamps 7`). El resto de casos no pasa por
aquí (lo decide `conv_accx`).

Uso: python scripts/fase2/generar_conv1x1.py > firmware/neuroyams-kernels/src/optimizado/conv1x1.rs
"""

def macs(nv):
    L = ["ee.ld.128.usar.ip q6, {p}, 16", "ee.ld.128.usar.ip q7, {p}, 16", "ee.src.q q6, q6, q7",
         "ee.vmulas.s8.accx q6, q0"]
    a, b = "q7", "q6"   # a: bloque anterior, b: libre
    for s in range(1, nv):
        L += [f"ee.ld.128.usar.ip {b}, {{p}}, 16", f"ee.src.q {a}, {a}, {b}", f"ee.vmulas.s8.accx {a}, q{s}"]
        a, b = b, a
    return L

def recuant(modo):
    """Recuantización de {t} y escritura en {o} (instrucciones escalares, en orden de dependencia)."""
    if modo == "relu":
        r = ["addx4 {t}, {t}, {b4}", "mulsh {t}, {t}, {mu}", "add {t}, {t}, {rt}", "sra {t}, {t}",
             "max {t}, {t}, {lo}", "clamps {t}, {t}, 7"]
    else:
        r = ["addx4 {t}, {t}, {b4}", "mulsh {t}, {t}, {mu}", "addi {w}, {t}, 1", "srai {w}, {w}, 31",
             "add {t}, {t}, {rt}", "addx2 {t}, {w}, {t}", "sra {t}, {t}", "clamps {t}, {t}, 7"]
    return r + ["s8i {t}, {o}, 0", "add {o}, {o}, {cout}"]


def entrelazar(a, b):
    out = []
    for i in range(max(len(a), len(b))):
        if i < len(a):
            out.append(a[i])
        if i < len(b):
            out.append(b[i])
    return out


def cuerpo(nv, modo):
    """En tubería: la vuelta k hace la MAC de la posición k y, intercalada, la recuantización de la k−1, así ninguna
    instrucción espera al resultado de la anterior. La primera posición va antes del bucle (solo MAC) y la última
    recuantización después."""
    pesos = [f"ee.vld.128.ip q{s}, {{w}}, 16" for s in range(nv)]
    mac = ["ee.zero.accx", "mov {p}, {px}"] + macs(nv)
    cierre = ["add {px}, {px}, {cin}", "rur.accx_0 {t}"]
    return (pesos + ["ssr {p}"] + mac + cierre + ["addi {n}, {n}, -1", "beqz {n}, 4f", "2:"]
            + ["ee.zero.accx", "mov {p}, {px}"] + entrelazar(macs(nv), recuant(modo))
            + ["add {px}, {px}, {cin}", "addi {n}, {n}, -1", "rur.accx_0 {t}", "bnez {n}, 2b", "4:"]
            + recuant(modo))


def macs_alineado(nv):
    """MAC de una posición con la entrada alineada a 16 (cin múltiplo de 16): q6 trae el primer vector; cada
    `vmulas.accx.ld.ip` multiplica un vector y carga el siguiente; al final se carga en q6 el primero de la posición
    siguiente."""
    L, cur, sig = [], "q6", "q7"
    for s in range(nv - 1):
        L.append(f"ee.vmulas.s8.accx.ld.ip {sig}, {{p}}, 16, {cur}, q{s}")
        cur, sig = sig, cur
    L += [f"ee.vmulas.s8.accx {cur}, q{nv - 1}", "ee.vld.128.ip q6, {p}, 16"]
    return L


def cuerpo_alineado(nv, modo):
    pesos = [f"ee.vld.128.ip q{s}, {{w}}, 16" for s in range(nv)]
    return (pesos + ["ssr {sh}", "ee.vld.128.ip q6, {p}, 16", "ee.zero.accx"] + macs_alineado(nv)
            + ["rur.accx_0 {t}", "addi {n}, {n}, -1", "beqz {n}, 4f", "2:", "ee.zero.accx"]
            + entrelazar(macs_alineado(nv), recuant(modo))
            + ["addi {n}, {n}, -1", "rur.accx_0 {t}", "bnez {n}, 2b", "4:"] + recuant(modo))


def bloque_alineado(nv, modo):
    lineas = "\n".join(f'                "{l}",' for l in cuerpo_alineado(nv, modo))
    extra = ("                lo = in(reg) lo,\n" if modo == "relu" else "")
    return f'''            ({nv}, {"true" if modo == "relu" else "false"}) => core::arch::asm!(
{lineas}
                w = inout(reg) w => _,
                p = inout(reg) e => _,
                o = inout(reg) o => _,
                n = inout(reg) n => _,
                cout = in(reg) cout,
                b4 = in(reg) q[0],
                mu = in(reg) q[1],
                rt = in(reg) q[2],
                sh = in(reg) q[3],
{extra}                t = out(reg) _,
                options(nostack),
            ),'''


def recuant_t(modo, t):
    return [l.replace("{t}", t) for l in recuant(modo)]


def macs_pares(m):
    """MAC de una pareja de posiciones con cin = 16·m + 8 (3 vectores alineados para m = 1). q6 trae V0.
    A: V0..Vm con q0..qm (Vm con peso 0 en los carriles 8-15). B: Vm..V2m con q(m+1)..q(2m+1) (pesos desplazados
    8 bytes: carriles 0-7 de Vm con peso 0). Devuelve (MAC de A, MAC de B); B deja en q6 el V0 de la pareja
    siguiente."""
    a, cur, sig = [], "q6", "q7"
    for s in range(m):
        a.append(f"ee.vmulas.s8.accx.ld.ip {sig}, {{p}}, 16, {cur}, q{s}")
        cur, sig = sig, cur
    a.append(f"ee.vmulas.s8.accx {cur}, q{m}")
    b = []
    for s in range(m):
        b.append(f"ee.vmulas.s8.accx.ld.ip {sig}, {{p}}, 16, {cur}, q{m + 1 + s}")
        cur, sig = sig, cur
    if m == 0:
        pass
    # V2m llega con la última carga de B; si m = 0 no hay más.
    b.append(f"ee.vmulas.s8.accx {cur}, q{2 * m + 1}")
    b.append("ee.vld.128.ip q6, {p}, 16")
    return a, b


def cuerpo_pares(m, modo):
    pa_ = [f"ee.vld.128.ip q{s}, {{w}}, 16" for s in range(m + 1)]
    pb_ = [f"ee.vld.128.ip q{m + 1 + s}, {{wb}}, 16" for s in range(m + 1)]
    A, B = macs_pares(m)
    # Antes de A: la V1 de A se carga con el primer vmulas; para m = 1, A tiene 2 instrucciones y B 3.
    return (pa_ + pb_ + ["ssr {tb}", "ee.vld.128.ip q6, {p}, 16", "ee.zero.accx"] + A
            + ["rur.accx_0 {ta}", "ee.zero.accx"] + entrelazar(B, recuant_t(modo, "{ta}"))
            + ["rur.accx_0 {tb}", "addi {n}, {n}, -1", "beqz {n}, 4f", "2:", "ee.zero.accx"]
            + entrelazar(A, recuant_t(modo, "{tb}")) + ["rur.accx_0 {ta}", "ee.zero.accx"]
            + entrelazar(B, recuant_t(modo, "{ta}"))
            + ["addi {n}, {n}, -1", "rur.accx_0 {tb}", "bnez {n}, 2b", "4:"] + recuant_t(modo, "{tb}"))


def bloque_pares(m, modo):
    lineas = "\n".join(f'                "{l}",' for l in cuerpo_pares(m, modo))
    extra = ("                lo = in(reg) lo,\n" if modo == "relu" else "")
    return f'''            ({m}, {"true" if modo == "relu" else "false"}) => core::arch::asm!(
{lineas}
                w = inout(reg) w => _,
                wb = inout(reg) wb.0.as_ptr() => _,
                p = inout(reg) e => _,
                o = inout(reg) o => _,
                n = inout(reg) n => _,
                cout = in(reg) cout,
                b4 = in(reg) q[0],
                mu = in(reg) q[1],
                rt = in(reg) q[2],
                tb = inout(reg) q[3] => _,
{extra}                ta = out(reg) _,
                options(nostack),
            ),'''


def bloque(nv, modo):
    lineas = "\n".join(f'                "{l}",' for l in cuerpo(nv, modo))
    extra = ("                lo = in(reg) lo,\n" if modo == "relu" else "")
    return f'''            ({nv}, {"true" if modo == "relu" else "false"}) => core::arch::asm!(
{lineas}
                w = inout(reg) w => _,
                px = inout(reg) px => _,
                o = inout(reg) o => _,
                n = inout(reg) n => _,
                cin = in(reg) cin,
                cout = in(reg) cout,
                b4 = in(reg) q[0],
                mu = in(reg) q[1],
                rt = in(reg) q[2],
{extra}                p = inout(reg) q[3] => _,
                t = out(reg) _,
                options(nostack),
            ),'''

CABECERA = '''//! v5: CONV_2D 1×1 (paso 1, sin relleno) **por canal de salida**, como el 1×1 con ACCX de ESP-NN.
//!
//! Archivo generado por `scripts/fase2/generar_conv1x1.py`; no editar a mano.
//!
//! [`super::conv_accx`] recorre los píxeles y, por cada uno, todos los canales de salida, recargando en cada salida
//! los pesos y los cuatro parámetros de recuantización. Aquí el orden es el contrario: por canal de salida, sus `nv`
//! vectores de pesos se cargan una vez en q0..q(nv−1), sus parámetros en registros y SAR una vez; después se recorren
//! las posiciones de entrada, contiguas en NHWC. Cada posición lee su ventana no alineada con
//! `ee.ld.128.usar.ip` + `ee.src.q` (q6 y q7 alternados), suma en ACCX y recuantiza en registros, en tubería: la
//! MAC de una posición se intercala con la recuantización de la anterior.
//!
//! La suma y la recuantización son las de [`super::conv_accx`] (mismos pesos empaquetados, sesgo plegado y Lema 3),
//! así que el resultado es bit a bit el mismo. Variantes: con ReLU (`lo >= zp` en todos los canales, sin corrección
//! de signo, Lema R2) y sin activación (`act = (−128, 127)`, con la corrección y `clamps 7`). Las posiciones cuya
//! lectura saldría de la entrada (la última lee hasta 16 bytes de más, alineados) las hace el llamador por el camino
//! de siempre.

use super::aritmetica::ParamAccx;

/// Variantes que tiene este kernel: `nv` en 1..=6 y activación ReLU con techo 127 (`max lo` + `clamps 7`) o plena.
/// Con 12 registros escalares no caben a la vez `lo`, `hi` y la corrección de signo.
pub fn admite(nv: usize, relu: bool, act: (i8, i8)) -> bool {
    (1..=6).contains(&nv) && act.1 == 127 && (relu || act.0 == -128)
}

/// Para cada canal de salida `oc < cout` y posición `k < npos`:
/// `s[k·cout + oc] = recuantizar_accx(Σ ventana(e + k·cin)·pesos[oc], params[oc], act)`.
///
/// `e` apunta a la primera posición; la ventana de cada posición son `nv` vectores de 16 bytes desde `e + k·cin`, y
/// se leen los bloques alineados que la cubren más uno (precondición: dentro de la entrada).
///
/// # Safety
/// `e` válido para leer los bloques alineados de 16 bytes que cubren `[e, e + (npos−1)·cin + 16·nv]` más uno;
/// `pesos` con `cout·nv·16` bytes alineados a 16; `s` con `npos·cout` bytes; `params` con `cout` elementos.
#[allow(clippy::too_many_arguments)]
#[cfg(all(feature = "pie", target_arch = "xtensa"))]
pub unsafe fn conv1x1_canales(e: *const i8, npos: usize, cin: usize, nv: usize, pesos: *const i8, params: &[ParamAccx],
                              act: (i8, i8), relu: bool, s: *mut i8, cout: usize) {
    let lo = act.0 as i32;
    debug_assert!(admite(nv, relu, act));
    for oc in 0..cout {
        let q = params[oc];
        // SAFETY: precondiciones de la función.
        unsafe {
            let w = pesos.add(oc * nv * 16);
            let (px, o, n) = (e, s.add(oc), npos);
            if n == 0 {
                return;
            }
            match (nv, relu) {
'''

PIE = '''            _ => unreachable!("variante no generada"),
            }
        }
    }
}

/// Como [`conv1x1_canales`], con la entrada **alineada a 16** y `cin = 16·nv`: las posiciones forman un flujo
/// continuo de vectores alineados, y cada `ee.vmulas.s8.accx.ld.ip` multiplica uno y carga el siguiente (como el
/// 1×1 ACCX de ESP-NN). En tubería, como [`conv1x1_canales`].
///
/// # Safety
/// `e` alineado a 16 y válido para `npos·cin + 16` bytes (la última posición carga un vector más); `pesos` con
/// `cout·nv·16` bytes alineados a 16; `s` con `npos·cout` bytes; `params` con `cout` elementos.
#[allow(clippy::too_many_arguments)]
#[cfg(all(feature = "pie", target_arch = "xtensa"))]
pub unsafe fn conv1x1_canales_alineado(e: *const i8, npos: usize, nv: usize, pesos: *const i8, params: &[ParamAccx],
                                       act: (i8, i8), relu: bool, s: *mut i8, cout: usize) {
    let lo = act.0 as i32;
    debug_assert!(admite(nv, relu, act) && e as usize % 16 == 0);
    if npos == 0 {
        return;
    }
    for oc in 0..cout {
        let q = params[oc];
        // SAFETY: precondiciones de la función.
        unsafe {
            let w = pesos.add(oc * nv * 16);
            let (o, n) = (s.add(oc), npos);
            match (nv, relu) {
@@ALINEADO@@
            _ => unreachable!("variante no generada"),
            }
        }
    }
}

/// Pesos de la posición B de una pareja: 8 ceros y los `cin` pesos del canal, alineados a 16.
#[repr(C, align(16))]
#[cfg(all(feature = "pie", target_arch = "xtensa"))]
struct PesosB([i8; 48]);

/// Parejas de posiciones con `cin = 16·m + 8` (m = 1 o 2) y la entrada alineada a 16 al comienzo de cada pareja: dos
/// posiciones ocupan `2m + 1` vectores alineados. La A multiplica V0..Vm por los pesos empaquetados (los carriles
/// 8-15 de Vm tienen peso 0); la B multiplica Vm..V2m por los mismos pesos desplazados 8 bytes (`[0 × 8, w]`, que
/// se preparan una vez por canal de salida). Todo con cargas alineadas fusionadas y en tubería, como
/// [`conv1x1_canales_alineado`]. Escribe las posiciones `0 .. 2·npares`.
///
/// # Safety
/// `e` alineado a 16 y válido para `2·npares·cin + 16` bytes; `pesos` con `cout·(m+1)·16` bytes alineados a 16; `s`
/// con `2·npares·cout` bytes; `params` con `cout` elementos.
#[allow(clippy::too_many_arguments)]
#[cfg(all(feature = "pie", target_arch = "xtensa"))]
pub unsafe fn conv1x1_pares(e: *const i8, npares: usize, cin: usize, pesos: *const i8, params: &[ParamAccx],
                            act: (i8, i8), relu: bool, s: *mut i8, cout: usize) {
    let m = cin / 16;
    debug_assert!(cin % 16 == 8 && (1..=2).contains(&m) && e as usize % 16 == 0 && admite(m + 1, relu, act));
    let lo = act.0 as i32;
    if npares == 0 {
        return;
    }
    let mut wb = PesosB([0; 48]);
    for oc in 0..cout {
        let q = params[oc];
        // SAFETY: precondiciones de la función.
        unsafe {
            let w = pesos.add(oc * (m + 1) * 16);
            for j in 0..cin {
                wb.0[8 + j] = *w.add(j);
            }
            let (o, n) = (s.add(oc), npares);
            match (m, relu) {
@@PARES@@
            _ => unreachable!("variante no generada"),
            }
        }
    }
}

/// Modelo portable de [`conv1x1_canales`] (mismo orden de recorrido) para las pruebas del host.
#[allow(clippy::too_many_arguments)]
pub fn conv1x1_canales_modelo(e: &[i8], npos: usize, cin: usize, nv: usize, pesos: &[i8], params: &[ParamAccx],
                              act: (i8, i8), s: &mut [i8], cout: usize) {
    for oc in 0..cout {
        let w = &pesos[oc * nv * 16..(oc + 1) * nv * 16];
        for k in 0..npos {
            let mut acc = 0i32;
            for (j, &wj) in w.iter().enumerate() {
                if wj != 0 {
                    acc += e[k * cin + j] as i32 * wj as i32;
                }
            }
            s[k * cout + oc] = super::aritmetica::recuantizar_accx(acc, &params[oc], act.0 as i32, act.1 as i32);
        }
    }
}
'''

if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    partes = [CABECERA]
    for nv in range(1, 7):
        for modo in ("relu", "plena"):
            partes.append(bloque(nv, modo) + "\n")
    al = "".join(bloque_alineado(nv, modo) + "\n" for nv in range(1, 7) for modo in ("relu", "plena"))
    pr = "".join(bloque_pares(m, modo) + "\n" for m in (1, 2) for modo in ("relu", "plena"))
    partes.append(PIE.replace("@@ALINEADO@@\n", al).replace("@@PARES@@\n", pr))
    print("".join(partes), end="")
