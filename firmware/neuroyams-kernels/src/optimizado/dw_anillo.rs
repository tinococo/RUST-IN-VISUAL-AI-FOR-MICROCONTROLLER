//! v2: DEPTHWISE_CONV_2D (multiplicador 1) con carriles = 16 canales, anillo de filas y cargas fusionadas
//! (diseño v2 §2.3).
//!
//! - **Anillo:** `kh` filas de entrada rellenas, cada una de `Wp = (W_out−1)·sw + kw` columnas × `C16` bytes
//!   (canales de relleno a 0; columnas y filas de relleno espacial, o del PAD fusionado, con `−o_x`). La fila
//!   rellena `rp` (fila de entrada `rp − pt`) va a la ranura `rp mod kh` y se copia **una sola vez**, con palabras de
//!   32 bits si `C mod 4 = 0`.
//! - **MAC:** por píxel y bloque de 16 canales, [`MacAnillo::bloque`] acumula las `kh·kw` tomas en QACC
//!   (`ee.vmulas.s8.qacc.ld.xp` + `ee.vld.128.ip`, 2 instrucciones por toma) y vuelca QACC.
//! - **Epílogo (v3, intercalado en la v4, traspuesto y en un solo `asm!` en la v5):** por bloque de 16 canales, teselas de hasta [`TESELA`] píxeles. Cada píxel se desempaqueta
//!   (20 bits, cargas de palabra, [`desempaquetar_palabras`]) en la tesela, y la tesela se recuantiza canal a canal
//!   ([`super::aritmetica::recuantizar_tesela`]): parámetros en registros y, con ReLU, sin la corrección de signo
//!   (Lema R2). En la v2 era un bucle de 21 instrucciones por salida que recargaba los parámetros. En la v4 el bucle
//!   de píxeles lleva dos salidas intercaladas para no esperar a la carga ni a `mulsh`.
//!
//! **Equivalencia con `referencia::depthwise`.** Sesgo plegado y relleno virtual como en la v1 y en
//! [`super::conv_accx`]. Los carriles de relleno de canal tienen peso 0. Con `kh·kw <= 31` tomas,
//! `|suma parcial| <= 31·2^14 < 2^19`, así que ningún carril sale de 20 bits (la cota de la v1 y de
//! `ESP_NN_DW_S8_KXK_MAX_TAPS`). La recuantización es el Lema 3 de la Fase I.

use super::aritmetica::{ParamAccx, TESELA_T, TeselaT, recuantizar_tesela_t};
use super::carriles::{Modelo, Volcado, empaquetar};
use crate::Forma;

/// Filas de núcleo admitidas como máximo (tabla de punteros del `asm!`).
pub const KH_MAX: usize = 8;

/// Parámetros del DEPTHWISE con anillo. Tuplas `(alto, ancho)`; `pad = (arriba, izquierda)`.
#[derive(Clone, Copy, Debug)]
pub struct DwAnillo<'a> {
    pub kernel: (u8, u8),
    pub stride: (u8, u8),
    pub pad: (u8, u8),
    pub off_entrada: i32,
    pub act: (i8, i8),
    /// Parámetros ACCX por canal ([`super::aritmetica::param_accx`]).
    pub params: &'a [ParamAccx],
    /// Pesos `[bloque][toma][16]`, `toma = ky·kw + kx`, con 0 en los canales de relleno; alineados a 16.
    pub pesos: &'a [i8],
}

/// MAC de un bloque de 16 canales de un píxel sobre el anillo.
pub trait MacAnillo {
    /// QACC = `Σ_{r<kh} Σ_{c<kw} x[r][c] ⊙ w[r·kw + c]` (16 carriles de 20 bits), con `x[r][c]` los 16 bytes que
    /// empiezan en la dirección `dirs[r] + off + c·paso` (dentro de `anillo`) y `w[t]` los de `w[16·t ..]`;
    /// después vuelca QACC en `v`. `dirs` son las direcciones absolutas de las filas del anillo (la tabla que lee
    /// el `asm!`). Todos los vectores, alineados a 16.
    #[allow(clippy::too_many_arguments)]
    fn bloque(&mut self, anillo: &[i8], dirs: &[usize; KH_MAX], kh: usize, off: usize, paso: usize, kw: usize, w: &[i8],
              v: &mut Volcado);
}

impl MacAnillo for Modelo {
    fn bloque(&mut self, anillo: &[i8], dirs: &[usize; KH_MAX], kh: usize, off: usize, paso: usize, kw: usize, w: &[i8],
              v: &mut Volcado) {
        assert!(kh >= 1 && kh <= KH_MAX && kw >= 1 && kh * kw <= 31);
        assert!(w.len() >= 16 * kh * kw && w.as_ptr() as usize % 16 == 0, "pesos del bloque");
        let base = anillo.as_ptr() as usize;
        let mut carr = [0i32; 16];
        for (r, &d) in dirs[..kh].iter().enumerate() {
            assert!(d >= base, "fila fuera del anillo");
            let f = d - base;
            for c in 0..kw {
                let o = f + off + c * paso;
                assert!((anillo.as_ptr() as usize + o) % 16 == 0, "vector del anillo no alineado");
                let x = &anillo[o..o + 16];
                let wv = &w[16 * (r * kw + c)..16 * (r * kw + c + 1)];
                for j in 0..16 {
                    let sm = carr[j] + x[j] as i32 * wv[j] as i32;
                    assert!((-(1 << 19)..(1 << 19)).contains(&sm), "suma parcial fuera de 20 bits");
                    carr[j] = sm;
                }
            }
        }
        self.carriles = carr;
        empaquetar(&carr, v);
    }
}

/// MAC de un bloque sobre el anillo para `kw` 3 o 5: por fila, carga fusionada de la entrada
/// (`ee.vmulas.s8.qacc.ld.xp`) y pesos alternando entre q1 y q2 (v5), de modo que cada `vmulas` usa un vector de pesos
/// cargado una toma antes y no el que se acaba de cargar (en la v2 esperaba a la carga); al final vuelca QACC. Para `kw` impar:
/// `$tomas` carga el segundo peso en q2, hace las `kw − 1` primeras tomas y deja el último peso en q1.
#[cfg(all(feature = "pie", target_arch = "xtensa"))]
macro_rules! bloque_asm_alterno {
    ($tab:ident, $n:ident, $off:ident, $paso:ident, $pw:ident, $pv:ident, $tomas:expr) => {
        core::arch::asm!(
            "ee.zero.qacc",
            "2:",
            "l32i {px}, {tab}, 0",
            "addi {tab}, {tab}, 4",
            "add {px}, {px}, {off}",
            "ee.vld.128.ip q1, {pw}, 16",
            "ee.vld.128.xp q0, {px}, {paso}",
            $tomas,
            "ee.vmulas.s8.qacc q0, q1",
            "addi {n}, {n}, -1",
            "bnez {n}, 2b",
            "ee.st.qacc_l.l.128.ip {pv}, 16",
            "ee.st.qacc_l.h.32.ip {pv}, 16",
            "ee.st.qacc_h.l.128.ip {pv}, 16",
            "ee.st.qacc_h.h.32.ip {pv}, 0",
            tab = inout(reg) $tab => _,
            n = inout(reg) $n => _,
            off = in(reg) $off,
            paso = in(reg) $paso,
            pw = inout(reg) $pw => _,
            pv = inout(reg) $pv => _,
            px = out(reg) _,
            options(nostack),
        )
    };
}

#[cfg(all(feature = "pie", target_arch = "xtensa"))]
impl MacAnillo for super::carriles::Pie {
    #[inline(always)]
    fn bloque(&mut self, anillo: &[i8], dirs: &[usize; KH_MAX], kh: usize, off: usize, paso: usize, kw: usize, w: &[i8],
              v: &mut Volcado) {
        assert!(kh >= 1 && kh <= KH_MAX && kw >= 1 && kh * kw <= 31 && w.len() >= 16 * kh * kw);
        // Las direcciones de las filas las comprueba el modelo en el host con las mismas formas; en depuración,
        // también aquí.
        debug_assert!(dirs[..kh].iter().all(|&d| d >= anillo.as_ptr() as usize
            && d - anillo.as_ptr() as usize + off + (kw - 1) * paso + 16 <= anillo.len()));
        let (tp, pw, pv) = (dirs.as_ptr(), w.as_ptr(), v.0.as_mut_ptr());
        let n = kh;
        // SAFETY: lee kh·kw vectores alineados del anillo y de `w` (dentro de los tramos, precondición del trait)
        // y la tabla `tab`; escribe 64 bytes de `v` (alineado a 16). Usa q0-q3 y QACC, que el compilador no
        // usa.
        unsafe {
            // v5: 5×5 y 3×3 desenrolladas por completo (scripts/fase2/generar_mac_dw.py): sin bucle de filas, con la
            // dirección de la fila siguiente calculada antes y la entrada alternando q0/q3.
            if (kh, kw) == (5, 5) {
                core::arch::asm!(
                    "ee.zero.qacc",
                    "l32i {pa}, {tab}, 0",
                    "ee.vld.128.ip q1, {pw}, 16",
                    "ee.vld.128.ip q2, {pw}, 16",
                    "add {pa}, {pa}, {off}",
                    "l32i {pb}, {tab}, 4",
                    "ee.vld.128.xp q0, {pa}, {paso}",
                    "add {pb}, {pb}, {off}",
                    "ee.vmulas.s8.qacc.ld.xp q0, {pa}, {paso}, q0, q1",
                    "ee.vld.128.ip q1, {pw}, 16",
                    "ee.vmulas.s8.qacc.ld.xp q0, {pa}, {paso}, q0, q2",
                    "ee.vld.128.ip q2, {pw}, 16",
                    "ee.vmulas.s8.qacc.ld.xp q0, {pa}, {paso}, q0, q1",
                    "ee.vld.128.ip q1, {pw}, 16",
                    "ee.vmulas.s8.qacc.ld.xp q0, {pa}, {paso}, q0, q2",
                    "ee.vld.128.ip q2, {pw}, 16",
                    "ee.vld.128.xp q3, {pb}, {paso}",
                    "ee.vmulas.s8.qacc q0, q1",
                    "l32i {pa}, {tab}, 8",
                    "add {pa}, {pa}, {off}",
                    "ee.vld.128.ip q1, {pw}, 16",
                    "ee.vmulas.s8.qacc.ld.xp q3, {pb}, {paso}, q3, q2",
                    "ee.vld.128.ip q2, {pw}, 16",
                    "ee.vmulas.s8.qacc.ld.xp q3, {pb}, {paso}, q3, q1",
                    "ee.vld.128.ip q1, {pw}, 16",
                    "ee.vmulas.s8.qacc.ld.xp q3, {pb}, {paso}, q3, q2",
                    "ee.vld.128.ip q2, {pw}, 16",
                    "ee.vmulas.s8.qacc.ld.xp q3, {pb}, {paso}, q3, q1",
                    "ee.vld.128.ip q1, {pw}, 16",
                    "ee.vld.128.xp q0, {pa}, {paso}",
                    "ee.vmulas.s8.qacc q3, q2",
                    "l32i {pb}, {tab}, 12",
                    "add {pb}, {pb}, {off}",
                    "ee.vld.128.ip q2, {pw}, 16",
                    "ee.vmulas.s8.qacc.ld.xp q0, {pa}, {paso}, q0, q1",
                    "ee.vld.128.ip q1, {pw}, 16",
                    "ee.vmulas.s8.qacc.ld.xp q0, {pa}, {paso}, q0, q2",
                    "ee.vld.128.ip q2, {pw}, 16",
                    "ee.vmulas.s8.qacc.ld.xp q0, {pa}, {paso}, q0, q1",
                    "ee.vld.128.ip q1, {pw}, 16",
                    "ee.vmulas.s8.qacc.ld.xp q0, {pa}, {paso}, q0, q2",
                    "ee.vld.128.ip q2, {pw}, 16",
                    "ee.vld.128.xp q3, {pb}, {paso}",
                    "ee.vmulas.s8.qacc q0, q1",
                    "l32i {pa}, {tab}, 16",
                    "add {pa}, {pa}, {off}",
                    "ee.vld.128.ip q1, {pw}, 16",
                    "ee.vmulas.s8.qacc.ld.xp q3, {pb}, {paso}, q3, q2",
                    "ee.vld.128.ip q2, {pw}, 16",
                    "ee.vmulas.s8.qacc.ld.xp q3, {pb}, {paso}, q3, q1",
                    "ee.vld.128.ip q1, {pw}, 16",
                    "ee.vmulas.s8.qacc.ld.xp q3, {pb}, {paso}, q3, q2",
                    "ee.vld.128.ip q2, {pw}, 16",
                    "ee.vmulas.s8.qacc.ld.xp q3, {pb}, {paso}, q3, q1",
                    "ee.vld.128.ip q1, {pw}, 16",
                    "ee.vld.128.xp q0, {pa}, {paso}",
                    "ee.vmulas.s8.qacc q3, q2",
                    "ee.vld.128.ip q2, {pw}, 16",
                    "ee.vmulas.s8.qacc.ld.xp q0, {pa}, {paso}, q0, q1",
                    "ee.vld.128.ip q1, {pw}, 16",
                    "ee.vmulas.s8.qacc.ld.xp q0, {pa}, {paso}, q0, q2",
                    "ee.vld.128.ip q2, {pw}, 16",
                    "ee.vmulas.s8.qacc.ld.xp q0, {pa}, {paso}, q0, q1",
                    "ee.vld.128.ip q1, {pw}, 16",
                    "ee.vmulas.s8.qacc.ld.xp q0, {pa}, {paso}, q0, q2",
                    "ee.vmulas.s8.qacc q0, q1",
                    "ee.st.qacc_l.l.128.ip {pv}, 16",
                    "ee.st.qacc_l.h.32.ip {pv}, 16",
                    "ee.st.qacc_h.l.128.ip {pv}, 16",
                    "ee.st.qacc_h.h.32.ip {pv}, 0",
                    tab = in(reg) tp,
                    off = in(reg) off,
                    paso = in(reg) paso,
                    pw = inout(reg) pw => _,
                    pv = inout(reg) pv => _,
                    pa = out(reg) _,
                    pb = out(reg) _,
                    options(nostack),
                );
                return;
            }
            if (kh, kw) == (3, 3) {
                core::arch::asm!(
                    "ee.zero.qacc",
                    "l32i {pa}, {tab}, 0",
                    "ee.vld.128.ip q1, {pw}, 16",
                    "ee.vld.128.ip q2, {pw}, 16",
                    "add {pa}, {pa}, {off}",
                    "l32i {pb}, {tab}, 4",
                    "ee.vld.128.xp q0, {pa}, {paso}",
                    "add {pb}, {pb}, {off}",
                    "ee.vmulas.s8.qacc.ld.xp q0, {pa}, {paso}, q0, q1",
                    "ee.vld.128.ip q1, {pw}, 16",
                    "ee.vmulas.s8.qacc.ld.xp q0, {pa}, {paso}, q0, q2",
                    "ee.vld.128.ip q2, {pw}, 16",
                    "ee.vld.128.xp q3, {pb}, {paso}",
                    "ee.vmulas.s8.qacc q0, q1",
                    "l32i {pa}, {tab}, 8",
                    "add {pa}, {pa}, {off}",
                    "ee.vld.128.ip q1, {pw}, 16",
                    "ee.vmulas.s8.qacc.ld.xp q3, {pb}, {paso}, q3, q2",
                    "ee.vld.128.ip q2, {pw}, 16",
                    "ee.vmulas.s8.qacc.ld.xp q3, {pb}, {paso}, q3, q1",
                    "ee.vld.128.ip q1, {pw}, 16",
                    "ee.vld.128.xp q0, {pa}, {paso}",
                    "ee.vmulas.s8.qacc q3, q2",
                    "ee.vld.128.ip q2, {pw}, 16",
                    "ee.vmulas.s8.qacc.ld.xp q0, {pa}, {paso}, q0, q1",
                    "ee.vld.128.ip q1, {pw}, 16",
                    "ee.vmulas.s8.qacc.ld.xp q0, {pa}, {paso}, q0, q2",
                    "ee.vmulas.s8.qacc q0, q1",
                    "ee.st.qacc_l.l.128.ip {pv}, 16",
                    "ee.st.qacc_l.h.32.ip {pv}, 16",
                    "ee.st.qacc_h.l.128.ip {pv}, 16",
                    "ee.st.qacc_h.h.32.ip {pv}, 0",
                    tab = in(reg) tp,
                    off = in(reg) off,
                    paso = in(reg) paso,
                    pw = inout(reg) pw => _,
                    pv = inout(reg) pv => _,
                    pa = out(reg) _,
                    pb = out(reg) _,
                    options(nostack),
                );
                return;
            }
            match kw {
                3 => bloque_asm_alterno!(tp, n, off, paso, pw, pv, concat!(
                    "ee.vld.128.ip q2, {pw}, 16\n",
                    "ee.vmulas.s8.qacc.ld.xp q0, {px}, {paso}, q0, q1\n", "ee.vld.128.ip q1, {pw}, 16\n",
                    "ee.vmulas.s8.qacc.ld.xp q0, {px}, {paso}, q0, q2")),
                5 => bloque_asm_alterno!(tp, n, off, paso, pw, pv, concat!(
                    "ee.vld.128.ip q2, {pw}, 16\n",
                    "ee.vmulas.s8.qacc.ld.xp q0, {px}, {paso}, q0, q1\n", "ee.vld.128.ip q1, {pw}, 16\n",
                    "ee.vmulas.s8.qacc.ld.xp q0, {px}, {paso}, q0, q2\n", "ee.vld.128.ip q2, {pw}, 16\n",
                    "ee.vmulas.s8.qacc.ld.xp q0, {px}, {paso}, q0, q1\n", "ee.vld.128.ip q1, {pw}, 16\n",
                    "ee.vmulas.s8.qacc.ld.xp q0, {px}, {paso}, q0, q2")),
                _ => {
                    // kw genérico: bucle interno de kw − 1 tomas con carga fusionada.
                    let m = kw - 1;
                    core::arch::asm!(
                        "ee.zero.qacc",
                        "2:",
                        "l32i {px}, {tab}, 0",
                        "addi {tab}, {tab}, 4",
                        "add {px}, {px}, {off}",
                        "ee.vld.128.xp q0, {px}, {paso}",
                        "ee.vld.128.ip q1, {pw}, 16",
                        "beqz {m}, 4f",
                        "mov {k}, {m}",
                        "3:",
                        "ee.vmulas.s8.qacc.ld.xp q0, {px}, {paso}, q0, q1",
                        "ee.vld.128.ip q1, {pw}, 16",
                        "addi {k}, {k}, -1",
                        "bnez {k}, 3b",
                        "4:",
                        "ee.vmulas.s8.qacc q0, q1",
                        "addi {n}, {n}, -1",
                        "bnez {n}, 2b",
                        "ee.st.qacc_l.l.128.ip {pv}, 16",
                        "ee.st.qacc_l.h.32.ip {pv}, 16",
                        "ee.st.qacc_h.l.128.ip {pv}, 16",
                        "ee.st.qacc_h.h.32.ip {pv}, 0",
                        tab = inout(reg) tp => _,
                        n = inout(reg) n => _,
                        off = in(reg) off,
                        paso = in(reg) paso,
                        pw = inout(reg) pw => _,
                        pv = inout(reg) pv => _,
                        m = in(reg) m,
                        px = out(reg) _,
                        k = out(reg) _,
                        options(nostack),
                    )
                }
            }
        }
    }
}

/// Desempaqueta los 16 carriles de 20 bits de un volcado con cargas de palabra alineadas (misma disposición que
/// [`super::carriles::desempaquetar`]; Xtensa y x86 son little-endian).
#[inline(always)]
pub fn desempaquetar_palabras(v: &Volcado, out: &mut [i32; 16]) {
    #[inline(always)]
    fn ext20(x: u32) -> i32 {
        ((x << 12) as i32) >> 12
    }
    let p = v.0.as_ptr() as *const u32;
    for mitad in 0..2 {
        // SAFETY: `Volcado` está alineado a 16 y tiene 64 bytes; se leen las palabras 0-4 y 8-12.
        let w = |i: usize| unsafe { core::ptr::read(p.add(mitad * 8 + i)) };
        let (w0, w1, w2, w3, w4) = (w(0), w(1), w(2), w(3), w(4));
        let o = &mut out[mitad * 8..mitad * 8 + 8];
        o[0] = ext20(w0);
        o[1] = ext20((w0 >> 20) | (w1 << 12));
        o[2] = ext20(w1 >> 8);
        o[3] = ext20((w1 >> 28) | (w2 << 4));
        o[4] = ext20((w2 >> 16) | (w3 << 16));
        o[5] = ext20(w3 >> 4);
        o[6] = ext20((w3 >> 24) | (w4 << 8));
        o[7] = ext20(w4 >> 12);
    }
}

/// Como [`desempaquetar_palabras`], pero escribe el carril `j` en `tt[j][t]` (tesela traspuesta de la v5).
#[inline(always)]
pub fn desempaquetar_traspuesto(v: &Volcado, tt: &mut TeselaT, t: usize) {
    let mut c = [0i32; 16];
    desempaquetar_palabras(v, &mut c);
    for j in 0..16 {
        tt[j][t] = c[j];
    }
}

/// Estado de [`recuantizar_volcados`] que lee el `asm!` (desplazamientos fijos 0, 4, 8, 12 y 16).
#[repr(C)]
#[cfg_attr(not(all(feature = "pie", target_arch = "xtensa")), allow(dead_code))]
struct MarcoV {
    volcados: *const Volcado,
    out: *mut i8,
    np: i32,
    canales: i32,
    params: *const ParamAccx,
}

/// **v5.** Recuantiza `np` píxeles de un bloque de 16 canales directamente desde sus volcados de QACC:
/// `s[ini + t·paso + j] = recuantizar_accx(carril_j(volcados[t]), &params[j], act)` para `j < params.len()`.
///
/// En la placa, sin activación (`act = (−128, 127)`), un solo `asm!` con los 16 canales desenrollados. Cada canal
/// extrae su carril de 20 bits del volcado con desplazamientos fijos (2 a 6 instrucciones, como
/// [`desempaquetar_palabras`]) y lo recuantiza en el mismo registro, dos píxeles intercalados por vuelta: no hay
/// tesela intermedia ni bucle de canales. El código del `asm!` lo genera `scripts/fase2/generar_fusion_dw.py`. Con
/// otra activación (o en el host), desempaqueta a una [`TeselaT`] y usa [`recuantizar_tesela_t`].
#[inline(always)]
pub fn recuantizar_volcados(volcados: &[Volcado; TESELA_T], np: usize, params: &[ParamAccx], act: (i8, i8), s: &mut [i8],
                            ini: usize, paso: usize) {
    let n = params.len();
    if np == 0 || n == 0 {
        return;
    }
    assert!(np <= TESELA_T && n <= 16 && paso >= n && ini + (np - 1) * paso + n <= s.len(), "tesela fuera de la salida");
    #[cfg(all(feature = "pie", target_arch = "xtensa"))]
    if act == (-128, 127) {
        let marco = MarcoV {
            volcados: volcados.as_ptr(),
            // SAFETY: `ini` está dentro de `s` (comprobado arriba).
            out: unsafe { s.as_mut_ptr().add(ini) },
            np: np as i32,
            canales: n as i32,
            params: params.as_ptr(),
        };
        // SAFETY: lee `n` parámetros de `params`, los volcados `0 .. np` (64 bytes cada uno) y `marco`; escribe `np`
        // bytes de `s` por canal con paso `paso`, dentro del tramo comprobado arriba. Solo usa registros escalares
        // y SAR.
        unsafe {
            core::arch::asm!(
                "# canal 0",
                "l32i {t}, {cfg}, 16",
                "l32i {b4}, {t}, 0",
                "l32i {mu}, {t}, 4",
                "l32i {rt}, {t}, 8",
                "l32i {t}, {t}, 12",
                "ssr {t}",
                "l32i {q}, {cfg}, 0",
                "l32i {ob}, {cfg}, 4",
                "addi {ob}, {ob}, 0",
                "l32i {n}, {cfg}, 8",
                "addi {n}, {n}, -2",
                "bltz {n}, 3f",
                "2:",
                "l32i {t}, {q}, 0",
                "l32i {u}, {q}, 64",
                "slli {t}, {t}, 12",
                "slli {u}, {u}, 12",
                "srai {t}, {t}, 12",
                "srai {u}, {u}, 12",
                "addx4 {t}, {t}, {b4}",
                "addx4 {u}, {u}, {b4}",
                "mulsh {t}, {t}, {mu}",
                "mulsh {u}, {u}, {mu}",
                "addi {x}, {t}, 1",
                "addi {m}, {u}, 1",
                "srai {x}, {x}, 31",
                "srai {m}, {m}, 31",
                "add {t}, {t}, {rt}",
                "add {u}, {u}, {rt}",
                "addx2 {t}, {x}, {t}",
                "addx2 {u}, {m}, {u}",
                "sra {t}, {t}",
                "sra {u}, {u}",
                "clamps {t}, {t}, 7",
                "clamps {u}, {u}, 7",
                "s8i {t}, {ob}, 0",
                "add {ob}, {ob}, {paso}",
                "s8i {u}, {ob}, 0",
                "add {ob}, {ob}, {paso}",
                "addi {q}, {q}, 64",
                "addi {q}, {q}, 64",
                "addi {n}, {n}, -2",
                "bgez {n}, 2b",
                "3:",
                "bbci {n}, 0, 4f",
                "l32i {t}, {q}, 0",
                "slli {t}, {t}, 12",
                "srai {t}, {t}, 12",
                "addx4 {t}, {t}, {b4}",
                "mulsh {t}, {t}, {mu}",
                "addi {x}, {t}, 1",
                "srai {x}, {x}, 31",
                "add {t}, {t}, {rt}",
                "addx2 {t}, {x}, {t}",
                "sra {t}, {t}",
                "clamps {t}, {t}, 7",
                "s8i {t}, {ob}, 0",
                "4:",
                "l32i {t}, {cfg}, 12",
                "addi {t}, {t}, -1",
                "bnez {t}, 5f",
                "j 9f",
                "5:",
                "# canal 1",
                "l32i {t}, {cfg}, 16",
                "l32i {b4}, {t}, 16",
                "l32i {mu}, {t}, 20",
                "l32i {rt}, {t}, 24",
                "l32i {t}, {t}, 28",
                "ssr {t}",
                "l32i {q}, {cfg}, 0",
                "l32i {ob}, {cfg}, 4",
                "addi {ob}, {ob}, 1",
                "l32i {n}, {cfg}, 8",
                "addi {n}, {n}, -2",
                "bltz {n}, 3f",
                "2:",
                "l32i {t}, {q}, 4",
                "l32i {u}, {q}, 68",
                "l32i {x}, {q}, 0",
                "l32i {m}, {q}, 64",
                "slli {t}, {t}, 24",
                "slli {u}, {u}, 24",
                "extui {x}, {x}, 20, 12",
                "extui {m}, {m}, 20, 12",
                "srai {t}, {t}, 12",
                "srai {u}, {u}, 12",
                "or {t}, {t}, {x}",
                "or {u}, {u}, {m}",
                "addx4 {t}, {t}, {b4}",
                "addx4 {u}, {u}, {b4}",
                "mulsh {t}, {t}, {mu}",
                "mulsh {u}, {u}, {mu}",
                "addi {x}, {t}, 1",
                "addi {m}, {u}, 1",
                "srai {x}, {x}, 31",
                "srai {m}, {m}, 31",
                "add {t}, {t}, {rt}",
                "add {u}, {u}, {rt}",
                "addx2 {t}, {x}, {t}",
                "addx2 {u}, {m}, {u}",
                "sra {t}, {t}",
                "sra {u}, {u}",
                "clamps {t}, {t}, 7",
                "clamps {u}, {u}, 7",
                "s8i {t}, {ob}, 0",
                "add {ob}, {ob}, {paso}",
                "s8i {u}, {ob}, 0",
                "add {ob}, {ob}, {paso}",
                "addi {q}, {q}, 64",
                "addi {q}, {q}, 64",
                "addi {n}, {n}, -2",
                "bgez {n}, 2b",
                "3:",
                "bbci {n}, 0, 4f",
                "l32i {t}, {q}, 4",
                "l32i {x}, {q}, 0",
                "slli {t}, {t}, 24",
                "extui {x}, {x}, 20, 12",
                "srai {t}, {t}, 12",
                "or {t}, {t}, {x}",
                "addx4 {t}, {t}, {b4}",
                "mulsh {t}, {t}, {mu}",
                "addi {x}, {t}, 1",
                "srai {x}, {x}, 31",
                "add {t}, {t}, {rt}",
                "addx2 {t}, {x}, {t}",
                "sra {t}, {t}",
                "clamps {t}, {t}, 7",
                "s8i {t}, {ob}, 0",
                "4:",
                "l32i {t}, {cfg}, 12",
                "addi {t}, {t}, -2",
                "bnez {t}, 5f",
                "j 9f",
                "5:",
                "# canal 2",
                "l32i {t}, {cfg}, 16",
                "l32i {b4}, {t}, 32",
                "l32i {mu}, {t}, 36",
                "l32i {rt}, {t}, 40",
                "l32i {t}, {t}, 44",
                "ssr {t}",
                "l32i {q}, {cfg}, 0",
                "l32i {ob}, {cfg}, 4",
                "addi {ob}, {ob}, 2",
                "l32i {n}, {cfg}, 8",
                "addi {n}, {n}, -2",
                "bltz {n}, 3f",
                "2:",
                "l32i {t}, {q}, 4",
                "l32i {u}, {q}, 68",
                "slli {t}, {t}, 4",
                "slli {u}, {u}, 4",
                "srai {t}, {t}, 12",
                "srai {u}, {u}, 12",
                "addx4 {t}, {t}, {b4}",
                "addx4 {u}, {u}, {b4}",
                "mulsh {t}, {t}, {mu}",
                "mulsh {u}, {u}, {mu}",
                "addi {x}, {t}, 1",
                "addi {m}, {u}, 1",
                "srai {x}, {x}, 31",
                "srai {m}, {m}, 31",
                "add {t}, {t}, {rt}",
                "add {u}, {u}, {rt}",
                "addx2 {t}, {x}, {t}",
                "addx2 {u}, {m}, {u}",
                "sra {t}, {t}",
                "sra {u}, {u}",
                "clamps {t}, {t}, 7",
                "clamps {u}, {u}, 7",
                "s8i {t}, {ob}, 0",
                "add {ob}, {ob}, {paso}",
                "s8i {u}, {ob}, 0",
                "add {ob}, {ob}, {paso}",
                "addi {q}, {q}, 64",
                "addi {q}, {q}, 64",
                "addi {n}, {n}, -2",
                "bgez {n}, 2b",
                "3:",
                "bbci {n}, 0, 4f",
                "l32i {t}, {q}, 4",
                "slli {t}, {t}, 4",
                "srai {t}, {t}, 12",
                "addx4 {t}, {t}, {b4}",
                "mulsh {t}, {t}, {mu}",
                "addi {x}, {t}, 1",
                "srai {x}, {x}, 31",
                "add {t}, {t}, {rt}",
                "addx2 {t}, {x}, {t}",
                "sra {t}, {t}",
                "clamps {t}, {t}, 7",
                "s8i {t}, {ob}, 0",
                "4:",
                "l32i {t}, {cfg}, 12",
                "addi {t}, {t}, -3",
                "bnez {t}, 5f",
                "j 9f",
                "5:",
                "# canal 3",
                "l32i {t}, {cfg}, 16",
                "l32i {b4}, {t}, 48",
                "l32i {mu}, {t}, 52",
                "l32i {rt}, {t}, 56",
                "l32i {t}, {t}, 60",
                "ssr {t}",
                "l32i {q}, {cfg}, 0",
                "l32i {ob}, {cfg}, 4",
                "addi {ob}, {ob}, 3",
                "l32i {n}, {cfg}, 8",
                "addi {n}, {n}, -2",
                "bltz {n}, 3f",
                "2:",
                "l32i {t}, {q}, 8",
                "l32i {u}, {q}, 72",
                "l32i {x}, {q}, 4",
                "l32i {m}, {q}, 68",
                "slli {t}, {t}, 16",
                "slli {u}, {u}, 16",
                "extui {x}, {x}, 28, 4",
                "extui {m}, {m}, 28, 4",
                "srai {t}, {t}, 12",
                "srai {u}, {u}, 12",
                "or {t}, {t}, {x}",
                "or {u}, {u}, {m}",
                "addx4 {t}, {t}, {b4}",
                "addx4 {u}, {u}, {b4}",
                "mulsh {t}, {t}, {mu}",
                "mulsh {u}, {u}, {mu}",
                "addi {x}, {t}, 1",
                "addi {m}, {u}, 1",
                "srai {x}, {x}, 31",
                "srai {m}, {m}, 31",
                "add {t}, {t}, {rt}",
                "add {u}, {u}, {rt}",
                "addx2 {t}, {x}, {t}",
                "addx2 {u}, {m}, {u}",
                "sra {t}, {t}",
                "sra {u}, {u}",
                "clamps {t}, {t}, 7",
                "clamps {u}, {u}, 7",
                "s8i {t}, {ob}, 0",
                "add {ob}, {ob}, {paso}",
                "s8i {u}, {ob}, 0",
                "add {ob}, {ob}, {paso}",
                "addi {q}, {q}, 64",
                "addi {q}, {q}, 64",
                "addi {n}, {n}, -2",
                "bgez {n}, 2b",
                "3:",
                "bbci {n}, 0, 4f",
                "l32i {t}, {q}, 8",
                "l32i {x}, {q}, 4",
                "slli {t}, {t}, 16",
                "extui {x}, {x}, 28, 4",
                "srai {t}, {t}, 12",
                "or {t}, {t}, {x}",
                "addx4 {t}, {t}, {b4}",
                "mulsh {t}, {t}, {mu}",
                "addi {x}, {t}, 1",
                "srai {x}, {x}, 31",
                "add {t}, {t}, {rt}",
                "addx2 {t}, {x}, {t}",
                "sra {t}, {t}",
                "clamps {t}, {t}, 7",
                "s8i {t}, {ob}, 0",
                "4:",
                "l32i {t}, {cfg}, 12",
                "addi {t}, {t}, -4",
                "bnez {t}, 5f",
                "j 9f",
                "5:",
                "# canal 4",
                "l32i {t}, {cfg}, 16",
                "l32i {b4}, {t}, 64",
                "l32i {mu}, {t}, 68",
                "l32i {rt}, {t}, 72",
                "l32i {t}, {t}, 76",
                "ssr {t}",
                "l32i {q}, {cfg}, 0",
                "l32i {ob}, {cfg}, 4",
                "addi {ob}, {ob}, 4",
                "l32i {n}, {cfg}, 8",
                "addi {n}, {n}, -2",
                "bltz {n}, 3f",
                "2:",
                "l32i {t}, {q}, 12",
                "l32i {u}, {q}, 76",
                "l32i {x}, {q}, 8",
                "l32i {m}, {q}, 72",
                "slli {t}, {t}, 28",
                "slli {u}, {u}, 28",
                "extui {x}, {x}, 16, 16",
                "extui {m}, {m}, 16, 16",
                "srai {t}, {t}, 12",
                "srai {u}, {u}, 12",
                "or {t}, {t}, {x}",
                "or {u}, {u}, {m}",
                "addx4 {t}, {t}, {b4}",
                "addx4 {u}, {u}, {b4}",
                "mulsh {t}, {t}, {mu}",
                "mulsh {u}, {u}, {mu}",
                "addi {x}, {t}, 1",
                "addi {m}, {u}, 1",
                "srai {x}, {x}, 31",
                "srai {m}, {m}, 31",
                "add {t}, {t}, {rt}",
                "add {u}, {u}, {rt}",
                "addx2 {t}, {x}, {t}",
                "addx2 {u}, {m}, {u}",
                "sra {t}, {t}",
                "sra {u}, {u}",
                "clamps {t}, {t}, 7",
                "clamps {u}, {u}, 7",
                "s8i {t}, {ob}, 0",
                "add {ob}, {ob}, {paso}",
                "s8i {u}, {ob}, 0",
                "add {ob}, {ob}, {paso}",
                "addi {q}, {q}, 64",
                "addi {q}, {q}, 64",
                "addi {n}, {n}, -2",
                "bgez {n}, 2b",
                "3:",
                "bbci {n}, 0, 4f",
                "l32i {t}, {q}, 12",
                "l32i {x}, {q}, 8",
                "slli {t}, {t}, 28",
                "extui {x}, {x}, 16, 16",
                "srai {t}, {t}, 12",
                "or {t}, {t}, {x}",
                "addx4 {t}, {t}, {b4}",
                "mulsh {t}, {t}, {mu}",
                "addi {x}, {t}, 1",
                "srai {x}, {x}, 31",
                "add {t}, {t}, {rt}",
                "addx2 {t}, {x}, {t}",
                "sra {t}, {t}",
                "clamps {t}, {t}, 7",
                "s8i {t}, {ob}, 0",
                "4:",
                "l32i {t}, {cfg}, 12",
                "addi {t}, {t}, -5",
                "bnez {t}, 5f",
                "j 9f",
                "5:",
                "# canal 5",
                "l32i {t}, {cfg}, 16",
                "l32i {b4}, {t}, 80",
                "l32i {mu}, {t}, 84",
                "l32i {rt}, {t}, 88",
                "l32i {t}, {t}, 92",
                "ssr {t}",
                "l32i {q}, {cfg}, 0",
                "l32i {ob}, {cfg}, 4",
                "addi {ob}, {ob}, 5",
                "l32i {n}, {cfg}, 8",
                "addi {n}, {n}, -2",
                "bltz {n}, 3f",
                "2:",
                "l32i {t}, {q}, 12",
                "l32i {u}, {q}, 76",
                "slli {t}, {t}, 8",
                "slli {u}, {u}, 8",
                "srai {t}, {t}, 12",
                "srai {u}, {u}, 12",
                "addx4 {t}, {t}, {b4}",
                "addx4 {u}, {u}, {b4}",
                "mulsh {t}, {t}, {mu}",
                "mulsh {u}, {u}, {mu}",
                "addi {x}, {t}, 1",
                "addi {m}, {u}, 1",
                "srai {x}, {x}, 31",
                "srai {m}, {m}, 31",
                "add {t}, {t}, {rt}",
                "add {u}, {u}, {rt}",
                "addx2 {t}, {x}, {t}",
                "addx2 {u}, {m}, {u}",
                "sra {t}, {t}",
                "sra {u}, {u}",
                "clamps {t}, {t}, 7",
                "clamps {u}, {u}, 7",
                "s8i {t}, {ob}, 0",
                "add {ob}, {ob}, {paso}",
                "s8i {u}, {ob}, 0",
                "add {ob}, {ob}, {paso}",
                "addi {q}, {q}, 64",
                "addi {q}, {q}, 64",
                "addi {n}, {n}, -2",
                "bgez {n}, 2b",
                "3:",
                "bbci {n}, 0, 4f",
                "l32i {t}, {q}, 12",
                "slli {t}, {t}, 8",
                "srai {t}, {t}, 12",
                "addx4 {t}, {t}, {b4}",
                "mulsh {t}, {t}, {mu}",
                "addi {x}, {t}, 1",
                "srai {x}, {x}, 31",
                "add {t}, {t}, {rt}",
                "addx2 {t}, {x}, {t}",
                "sra {t}, {t}",
                "clamps {t}, {t}, 7",
                "s8i {t}, {ob}, 0",
                "4:",
                "l32i {t}, {cfg}, 12",
                "addi {t}, {t}, -6",
                "bnez {t}, 5f",
                "j 9f",
                "5:",
                "# canal 6",
                "l32i {t}, {cfg}, 16",
                "l32i {b4}, {t}, 96",
                "l32i {mu}, {t}, 100",
                "l32i {rt}, {t}, 104",
                "l32i {t}, {t}, 108",
                "ssr {t}",
                "l32i {q}, {cfg}, 0",
                "l32i {ob}, {cfg}, 4",
                "addi {ob}, {ob}, 6",
                "l32i {n}, {cfg}, 8",
                "addi {n}, {n}, -2",
                "bltz {n}, 3f",
                "2:",
                "l32i {t}, {q}, 16",
                "l32i {u}, {q}, 80",
                "l32i {x}, {q}, 12",
                "l32i {m}, {q}, 76",
                "slli {t}, {t}, 20",
                "slli {u}, {u}, 20",
                "extui {x}, {x}, 24, 8",
                "extui {m}, {m}, 24, 8",
                "srai {t}, {t}, 12",
                "srai {u}, {u}, 12",
                "or {t}, {t}, {x}",
                "or {u}, {u}, {m}",
                "addx4 {t}, {t}, {b4}",
                "addx4 {u}, {u}, {b4}",
                "mulsh {t}, {t}, {mu}",
                "mulsh {u}, {u}, {mu}",
                "addi {x}, {t}, 1",
                "addi {m}, {u}, 1",
                "srai {x}, {x}, 31",
                "srai {m}, {m}, 31",
                "add {t}, {t}, {rt}",
                "add {u}, {u}, {rt}",
                "addx2 {t}, {x}, {t}",
                "addx2 {u}, {m}, {u}",
                "sra {t}, {t}",
                "sra {u}, {u}",
                "clamps {t}, {t}, 7",
                "clamps {u}, {u}, 7",
                "s8i {t}, {ob}, 0",
                "add {ob}, {ob}, {paso}",
                "s8i {u}, {ob}, 0",
                "add {ob}, {ob}, {paso}",
                "addi {q}, {q}, 64",
                "addi {q}, {q}, 64",
                "addi {n}, {n}, -2",
                "bgez {n}, 2b",
                "3:",
                "bbci {n}, 0, 4f",
                "l32i {t}, {q}, 16",
                "l32i {x}, {q}, 12",
                "slli {t}, {t}, 20",
                "extui {x}, {x}, 24, 8",
                "srai {t}, {t}, 12",
                "or {t}, {t}, {x}",
                "addx4 {t}, {t}, {b4}",
                "mulsh {t}, {t}, {mu}",
                "addi {x}, {t}, 1",
                "srai {x}, {x}, 31",
                "add {t}, {t}, {rt}",
                "addx2 {t}, {x}, {t}",
                "sra {t}, {t}",
                "clamps {t}, {t}, 7",
                "s8i {t}, {ob}, 0",
                "4:",
                "l32i {t}, {cfg}, 12",
                "addi {t}, {t}, -7",
                "bnez {t}, 5f",
                "j 9f",
                "5:",
                "# canal 7",
                "l32i {t}, {cfg}, 16",
                "l32i {b4}, {t}, 112",
                "l32i {mu}, {t}, 116",
                "l32i {rt}, {t}, 120",
                "l32i {t}, {t}, 124",
                "ssr {t}",
                "l32i {q}, {cfg}, 0",
                "l32i {ob}, {cfg}, 4",
                "addi {ob}, {ob}, 7",
                "l32i {n}, {cfg}, 8",
                "addi {n}, {n}, -2",
                "bltz {n}, 3f",
                "2:",
                "l32i {t}, {q}, 16",
                "l32i {u}, {q}, 80",
                "srai {t}, {t}, 12",
                "srai {u}, {u}, 12",
                "addx4 {t}, {t}, {b4}",
                "addx4 {u}, {u}, {b4}",
                "mulsh {t}, {t}, {mu}",
                "mulsh {u}, {u}, {mu}",
                "addi {x}, {t}, 1",
                "addi {m}, {u}, 1",
                "srai {x}, {x}, 31",
                "srai {m}, {m}, 31",
                "add {t}, {t}, {rt}",
                "add {u}, {u}, {rt}",
                "addx2 {t}, {x}, {t}",
                "addx2 {u}, {m}, {u}",
                "sra {t}, {t}",
                "sra {u}, {u}",
                "clamps {t}, {t}, 7",
                "clamps {u}, {u}, 7",
                "s8i {t}, {ob}, 0",
                "add {ob}, {ob}, {paso}",
                "s8i {u}, {ob}, 0",
                "add {ob}, {ob}, {paso}",
                "addi {q}, {q}, 64",
                "addi {q}, {q}, 64",
                "addi {n}, {n}, -2",
                "bgez {n}, 2b",
                "3:",
                "bbci {n}, 0, 4f",
                "l32i {t}, {q}, 16",
                "srai {t}, {t}, 12",
                "addx4 {t}, {t}, {b4}",
                "mulsh {t}, {t}, {mu}",
                "addi {x}, {t}, 1",
                "srai {x}, {x}, 31",
                "add {t}, {t}, {rt}",
                "addx2 {t}, {x}, {t}",
                "sra {t}, {t}",
                "clamps {t}, {t}, 7",
                "s8i {t}, {ob}, 0",
                "4:",
                "l32i {t}, {cfg}, 12",
                "addi {t}, {t}, -8",
                "bnez {t}, 5f",
                "j 9f",
                "5:",
                "# canal 8",
                "l32i {t}, {cfg}, 16",
                "l32i {b4}, {t}, 128",
                "l32i {mu}, {t}, 132",
                "l32i {rt}, {t}, 136",
                "l32i {t}, {t}, 140",
                "ssr {t}",
                "l32i {q}, {cfg}, 0",
                "l32i {ob}, {cfg}, 4",
                "addi {ob}, {ob}, 8",
                "l32i {n}, {cfg}, 8",
                "addi {n}, {n}, -2",
                "bltz {n}, 3f",
                "2:",
                "l32i {t}, {q}, 32",
                "l32i {u}, {q}, 96",
                "slli {t}, {t}, 12",
                "slli {u}, {u}, 12",
                "srai {t}, {t}, 12",
                "srai {u}, {u}, 12",
                "addx4 {t}, {t}, {b4}",
                "addx4 {u}, {u}, {b4}",
                "mulsh {t}, {t}, {mu}",
                "mulsh {u}, {u}, {mu}",
                "addi {x}, {t}, 1",
                "addi {m}, {u}, 1",
                "srai {x}, {x}, 31",
                "srai {m}, {m}, 31",
                "add {t}, {t}, {rt}",
                "add {u}, {u}, {rt}",
                "addx2 {t}, {x}, {t}",
                "addx2 {u}, {m}, {u}",
                "sra {t}, {t}",
                "sra {u}, {u}",
                "clamps {t}, {t}, 7",
                "clamps {u}, {u}, 7",
                "s8i {t}, {ob}, 0",
                "add {ob}, {ob}, {paso}",
                "s8i {u}, {ob}, 0",
                "add {ob}, {ob}, {paso}",
                "addi {q}, {q}, 64",
                "addi {q}, {q}, 64",
                "addi {n}, {n}, -2",
                "bgez {n}, 2b",
                "3:",
                "bbci {n}, 0, 4f",
                "l32i {t}, {q}, 32",
                "slli {t}, {t}, 12",
                "srai {t}, {t}, 12",
                "addx4 {t}, {t}, {b4}",
                "mulsh {t}, {t}, {mu}",
                "addi {x}, {t}, 1",
                "srai {x}, {x}, 31",
                "add {t}, {t}, {rt}",
                "addx2 {t}, {x}, {t}",
                "sra {t}, {t}",
                "clamps {t}, {t}, 7",
                "s8i {t}, {ob}, 0",
                "4:",
                "l32i {t}, {cfg}, 12",
                "addi {t}, {t}, -9",
                "bnez {t}, 5f",
                "j 9f",
                "5:",
                "# canal 9",
                "l32i {t}, {cfg}, 16",
                "l32i {b4}, {t}, 144",
                "l32i {mu}, {t}, 148",
                "l32i {rt}, {t}, 152",
                "l32i {t}, {t}, 156",
                "ssr {t}",
                "l32i {q}, {cfg}, 0",
                "l32i {ob}, {cfg}, 4",
                "addi {ob}, {ob}, 9",
                "l32i {n}, {cfg}, 8",
                "addi {n}, {n}, -2",
                "bltz {n}, 3f",
                "2:",
                "l32i {t}, {q}, 36",
                "l32i {u}, {q}, 100",
                "l32i {x}, {q}, 32",
                "l32i {m}, {q}, 96",
                "slli {t}, {t}, 24",
                "slli {u}, {u}, 24",
                "extui {x}, {x}, 20, 12",
                "extui {m}, {m}, 20, 12",
                "srai {t}, {t}, 12",
                "srai {u}, {u}, 12",
                "or {t}, {t}, {x}",
                "or {u}, {u}, {m}",
                "addx4 {t}, {t}, {b4}",
                "addx4 {u}, {u}, {b4}",
                "mulsh {t}, {t}, {mu}",
                "mulsh {u}, {u}, {mu}",
                "addi {x}, {t}, 1",
                "addi {m}, {u}, 1",
                "srai {x}, {x}, 31",
                "srai {m}, {m}, 31",
                "add {t}, {t}, {rt}",
                "add {u}, {u}, {rt}",
                "addx2 {t}, {x}, {t}",
                "addx2 {u}, {m}, {u}",
                "sra {t}, {t}",
                "sra {u}, {u}",
                "clamps {t}, {t}, 7",
                "clamps {u}, {u}, 7",
                "s8i {t}, {ob}, 0",
                "add {ob}, {ob}, {paso}",
                "s8i {u}, {ob}, 0",
                "add {ob}, {ob}, {paso}",
                "addi {q}, {q}, 64",
                "addi {q}, {q}, 64",
                "addi {n}, {n}, -2",
                "bgez {n}, 2b",
                "3:",
                "bbci {n}, 0, 4f",
                "l32i {t}, {q}, 36",
                "l32i {x}, {q}, 32",
                "slli {t}, {t}, 24",
                "extui {x}, {x}, 20, 12",
                "srai {t}, {t}, 12",
                "or {t}, {t}, {x}",
                "addx4 {t}, {t}, {b4}",
                "mulsh {t}, {t}, {mu}",
                "addi {x}, {t}, 1",
                "srai {x}, {x}, 31",
                "add {t}, {t}, {rt}",
                "addx2 {t}, {x}, {t}",
                "sra {t}, {t}",
                "clamps {t}, {t}, 7",
                "s8i {t}, {ob}, 0",
                "4:",
                "l32i {t}, {cfg}, 12",
                "addi {t}, {t}, -10",
                "bnez {t}, 5f",
                "j 9f",
                "5:",
                "# canal 10",
                "l32i {t}, {cfg}, 16",
                "l32i {b4}, {t}, 160",
                "l32i {mu}, {t}, 164",
                "l32i {rt}, {t}, 168",
                "l32i {t}, {t}, 172",
                "ssr {t}",
                "l32i {q}, {cfg}, 0",
                "l32i {ob}, {cfg}, 4",
                "addi {ob}, {ob}, 10",
                "l32i {n}, {cfg}, 8",
                "addi {n}, {n}, -2",
                "bltz {n}, 3f",
                "2:",
                "l32i {t}, {q}, 36",
                "l32i {u}, {q}, 100",
                "slli {t}, {t}, 4",
                "slli {u}, {u}, 4",
                "srai {t}, {t}, 12",
                "srai {u}, {u}, 12",
                "addx4 {t}, {t}, {b4}",
                "addx4 {u}, {u}, {b4}",
                "mulsh {t}, {t}, {mu}",
                "mulsh {u}, {u}, {mu}",
                "addi {x}, {t}, 1",
                "addi {m}, {u}, 1",
                "srai {x}, {x}, 31",
                "srai {m}, {m}, 31",
                "add {t}, {t}, {rt}",
                "add {u}, {u}, {rt}",
                "addx2 {t}, {x}, {t}",
                "addx2 {u}, {m}, {u}",
                "sra {t}, {t}",
                "sra {u}, {u}",
                "clamps {t}, {t}, 7",
                "clamps {u}, {u}, 7",
                "s8i {t}, {ob}, 0",
                "add {ob}, {ob}, {paso}",
                "s8i {u}, {ob}, 0",
                "add {ob}, {ob}, {paso}",
                "addi {q}, {q}, 64",
                "addi {q}, {q}, 64",
                "addi {n}, {n}, -2",
                "bgez {n}, 2b",
                "3:",
                "bbci {n}, 0, 4f",
                "l32i {t}, {q}, 36",
                "slli {t}, {t}, 4",
                "srai {t}, {t}, 12",
                "addx4 {t}, {t}, {b4}",
                "mulsh {t}, {t}, {mu}",
                "addi {x}, {t}, 1",
                "srai {x}, {x}, 31",
                "add {t}, {t}, {rt}",
                "addx2 {t}, {x}, {t}",
                "sra {t}, {t}",
                "clamps {t}, {t}, 7",
                "s8i {t}, {ob}, 0",
                "4:",
                "l32i {t}, {cfg}, 12",
                "addi {t}, {t}, -11",
                "bnez {t}, 5f",
                "j 9f",
                "5:",
                "# canal 11",
                "l32i {t}, {cfg}, 16",
                "l32i {b4}, {t}, 176",
                "l32i {mu}, {t}, 180",
                "l32i {rt}, {t}, 184",
                "l32i {t}, {t}, 188",
                "ssr {t}",
                "l32i {q}, {cfg}, 0",
                "l32i {ob}, {cfg}, 4",
                "addi {ob}, {ob}, 11",
                "l32i {n}, {cfg}, 8",
                "addi {n}, {n}, -2",
                "bltz {n}, 3f",
                "2:",
                "l32i {t}, {q}, 40",
                "l32i {u}, {q}, 104",
                "l32i {x}, {q}, 36",
                "l32i {m}, {q}, 100",
                "slli {t}, {t}, 16",
                "slli {u}, {u}, 16",
                "extui {x}, {x}, 28, 4",
                "extui {m}, {m}, 28, 4",
                "srai {t}, {t}, 12",
                "srai {u}, {u}, 12",
                "or {t}, {t}, {x}",
                "or {u}, {u}, {m}",
                "addx4 {t}, {t}, {b4}",
                "addx4 {u}, {u}, {b4}",
                "mulsh {t}, {t}, {mu}",
                "mulsh {u}, {u}, {mu}",
                "addi {x}, {t}, 1",
                "addi {m}, {u}, 1",
                "srai {x}, {x}, 31",
                "srai {m}, {m}, 31",
                "add {t}, {t}, {rt}",
                "add {u}, {u}, {rt}",
                "addx2 {t}, {x}, {t}",
                "addx2 {u}, {m}, {u}",
                "sra {t}, {t}",
                "sra {u}, {u}",
                "clamps {t}, {t}, 7",
                "clamps {u}, {u}, 7",
                "s8i {t}, {ob}, 0",
                "add {ob}, {ob}, {paso}",
                "s8i {u}, {ob}, 0",
                "add {ob}, {ob}, {paso}",
                "addi {q}, {q}, 64",
                "addi {q}, {q}, 64",
                "addi {n}, {n}, -2",
                "bgez {n}, 2b",
                "3:",
                "bbci {n}, 0, 4f",
                "l32i {t}, {q}, 40",
                "l32i {x}, {q}, 36",
                "slli {t}, {t}, 16",
                "extui {x}, {x}, 28, 4",
                "srai {t}, {t}, 12",
                "or {t}, {t}, {x}",
                "addx4 {t}, {t}, {b4}",
                "mulsh {t}, {t}, {mu}",
                "addi {x}, {t}, 1",
                "srai {x}, {x}, 31",
                "add {t}, {t}, {rt}",
                "addx2 {t}, {x}, {t}",
                "sra {t}, {t}",
                "clamps {t}, {t}, 7",
                "s8i {t}, {ob}, 0",
                "4:",
                "l32i {t}, {cfg}, 12",
                "addi {t}, {t}, -12",
                "bnez {t}, 5f",
                "j 9f",
                "5:",
                "# canal 12",
                "l32i {t}, {cfg}, 16",
                "l32i {b4}, {t}, 192",
                "l32i {mu}, {t}, 196",
                "l32i {rt}, {t}, 200",
                "l32i {t}, {t}, 204",
                "ssr {t}",
                "l32i {q}, {cfg}, 0",
                "l32i {ob}, {cfg}, 4",
                "addi {ob}, {ob}, 12",
                "l32i {n}, {cfg}, 8",
                "addi {n}, {n}, -2",
                "bltz {n}, 3f",
                "2:",
                "l32i {t}, {q}, 44",
                "l32i {u}, {q}, 108",
                "l32i {x}, {q}, 40",
                "l32i {m}, {q}, 104",
                "slli {t}, {t}, 28",
                "slli {u}, {u}, 28",
                "extui {x}, {x}, 16, 16",
                "extui {m}, {m}, 16, 16",
                "srai {t}, {t}, 12",
                "srai {u}, {u}, 12",
                "or {t}, {t}, {x}",
                "or {u}, {u}, {m}",
                "addx4 {t}, {t}, {b4}",
                "addx4 {u}, {u}, {b4}",
                "mulsh {t}, {t}, {mu}",
                "mulsh {u}, {u}, {mu}",
                "addi {x}, {t}, 1",
                "addi {m}, {u}, 1",
                "srai {x}, {x}, 31",
                "srai {m}, {m}, 31",
                "add {t}, {t}, {rt}",
                "add {u}, {u}, {rt}",
                "addx2 {t}, {x}, {t}",
                "addx2 {u}, {m}, {u}",
                "sra {t}, {t}",
                "sra {u}, {u}",
                "clamps {t}, {t}, 7",
                "clamps {u}, {u}, 7",
                "s8i {t}, {ob}, 0",
                "add {ob}, {ob}, {paso}",
                "s8i {u}, {ob}, 0",
                "add {ob}, {ob}, {paso}",
                "addi {q}, {q}, 64",
                "addi {q}, {q}, 64",
                "addi {n}, {n}, -2",
                "bgez {n}, 2b",
                "3:",
                "bbci {n}, 0, 4f",
                "l32i {t}, {q}, 44",
                "l32i {x}, {q}, 40",
                "slli {t}, {t}, 28",
                "extui {x}, {x}, 16, 16",
                "srai {t}, {t}, 12",
                "or {t}, {t}, {x}",
                "addx4 {t}, {t}, {b4}",
                "mulsh {t}, {t}, {mu}",
                "addi {x}, {t}, 1",
                "srai {x}, {x}, 31",
                "add {t}, {t}, {rt}",
                "addx2 {t}, {x}, {t}",
                "sra {t}, {t}",
                "clamps {t}, {t}, 7",
                "s8i {t}, {ob}, 0",
                "4:",
                "l32i {t}, {cfg}, 12",
                "addi {t}, {t}, -13",
                "bnez {t}, 5f",
                "j 9f",
                "5:",
                "# canal 13",
                "l32i {t}, {cfg}, 16",
                "l32i {b4}, {t}, 208",
                "l32i {mu}, {t}, 212",
                "l32i {rt}, {t}, 216",
                "l32i {t}, {t}, 220",
                "ssr {t}",
                "l32i {q}, {cfg}, 0",
                "l32i {ob}, {cfg}, 4",
                "addi {ob}, {ob}, 13",
                "l32i {n}, {cfg}, 8",
                "addi {n}, {n}, -2",
                "bltz {n}, 3f",
                "2:",
                "l32i {t}, {q}, 44",
                "l32i {u}, {q}, 108",
                "slli {t}, {t}, 8",
                "slli {u}, {u}, 8",
                "srai {t}, {t}, 12",
                "srai {u}, {u}, 12",
                "addx4 {t}, {t}, {b4}",
                "addx4 {u}, {u}, {b4}",
                "mulsh {t}, {t}, {mu}",
                "mulsh {u}, {u}, {mu}",
                "addi {x}, {t}, 1",
                "addi {m}, {u}, 1",
                "srai {x}, {x}, 31",
                "srai {m}, {m}, 31",
                "add {t}, {t}, {rt}",
                "add {u}, {u}, {rt}",
                "addx2 {t}, {x}, {t}",
                "addx2 {u}, {m}, {u}",
                "sra {t}, {t}",
                "sra {u}, {u}",
                "clamps {t}, {t}, 7",
                "clamps {u}, {u}, 7",
                "s8i {t}, {ob}, 0",
                "add {ob}, {ob}, {paso}",
                "s8i {u}, {ob}, 0",
                "add {ob}, {ob}, {paso}",
                "addi {q}, {q}, 64",
                "addi {q}, {q}, 64",
                "addi {n}, {n}, -2",
                "bgez {n}, 2b",
                "3:",
                "bbci {n}, 0, 4f",
                "l32i {t}, {q}, 44",
                "slli {t}, {t}, 8",
                "srai {t}, {t}, 12",
                "addx4 {t}, {t}, {b4}",
                "mulsh {t}, {t}, {mu}",
                "addi {x}, {t}, 1",
                "srai {x}, {x}, 31",
                "add {t}, {t}, {rt}",
                "addx2 {t}, {x}, {t}",
                "sra {t}, {t}",
                "clamps {t}, {t}, 7",
                "s8i {t}, {ob}, 0",
                "4:",
                "l32i {t}, {cfg}, 12",
                "addi {t}, {t}, -14",
                "bnez {t}, 5f",
                "j 9f",
                "5:",
                "# canal 14",
                "l32i {t}, {cfg}, 16",
                "l32i {b4}, {t}, 224",
                "l32i {mu}, {t}, 228",
                "l32i {rt}, {t}, 232",
                "l32i {t}, {t}, 236",
                "ssr {t}",
                "l32i {q}, {cfg}, 0",
                "l32i {ob}, {cfg}, 4",
                "addi {ob}, {ob}, 14",
                "l32i {n}, {cfg}, 8",
                "addi {n}, {n}, -2",
                "bltz {n}, 3f",
                "2:",
                "l32i {t}, {q}, 48",
                "l32i {u}, {q}, 112",
                "l32i {x}, {q}, 44",
                "l32i {m}, {q}, 108",
                "slli {t}, {t}, 20",
                "slli {u}, {u}, 20",
                "extui {x}, {x}, 24, 8",
                "extui {m}, {m}, 24, 8",
                "srai {t}, {t}, 12",
                "srai {u}, {u}, 12",
                "or {t}, {t}, {x}",
                "or {u}, {u}, {m}",
                "addx4 {t}, {t}, {b4}",
                "addx4 {u}, {u}, {b4}",
                "mulsh {t}, {t}, {mu}",
                "mulsh {u}, {u}, {mu}",
                "addi {x}, {t}, 1",
                "addi {m}, {u}, 1",
                "srai {x}, {x}, 31",
                "srai {m}, {m}, 31",
                "add {t}, {t}, {rt}",
                "add {u}, {u}, {rt}",
                "addx2 {t}, {x}, {t}",
                "addx2 {u}, {m}, {u}",
                "sra {t}, {t}",
                "sra {u}, {u}",
                "clamps {t}, {t}, 7",
                "clamps {u}, {u}, 7",
                "s8i {t}, {ob}, 0",
                "add {ob}, {ob}, {paso}",
                "s8i {u}, {ob}, 0",
                "add {ob}, {ob}, {paso}",
                "addi {q}, {q}, 64",
                "addi {q}, {q}, 64",
                "addi {n}, {n}, -2",
                "bgez {n}, 2b",
                "3:",
                "bbci {n}, 0, 4f",
                "l32i {t}, {q}, 48",
                "l32i {x}, {q}, 44",
                "slli {t}, {t}, 20",
                "extui {x}, {x}, 24, 8",
                "srai {t}, {t}, 12",
                "or {t}, {t}, {x}",
                "addx4 {t}, {t}, {b4}",
                "mulsh {t}, {t}, {mu}",
                "addi {x}, {t}, 1",
                "srai {x}, {x}, 31",
                "add {t}, {t}, {rt}",
                "addx2 {t}, {x}, {t}",
                "sra {t}, {t}",
                "clamps {t}, {t}, 7",
                "s8i {t}, {ob}, 0",
                "4:",
                "l32i {t}, {cfg}, 12",
                "addi {t}, {t}, -15",
                "bnez {t}, 5f",
                "j 9f",
                "5:",
                "# canal 15",
                "l32i {t}, {cfg}, 16",
                "l32i {b4}, {t}, 240",
                "l32i {mu}, {t}, 244",
                "l32i {rt}, {t}, 248",
                "l32i {t}, {t}, 252",
                "ssr {t}",
                "l32i {q}, {cfg}, 0",
                "l32i {ob}, {cfg}, 4",
                "addi {ob}, {ob}, 15",
                "l32i {n}, {cfg}, 8",
                "addi {n}, {n}, -2",
                "bltz {n}, 3f",
                "2:",
                "l32i {t}, {q}, 48",
                "l32i {u}, {q}, 112",
                "srai {t}, {t}, 12",
                "srai {u}, {u}, 12",
                "addx4 {t}, {t}, {b4}",
                "addx4 {u}, {u}, {b4}",
                "mulsh {t}, {t}, {mu}",
                "mulsh {u}, {u}, {mu}",
                "addi {x}, {t}, 1",
                "addi {m}, {u}, 1",
                "srai {x}, {x}, 31",
                "srai {m}, {m}, 31",
                "add {t}, {t}, {rt}",
                "add {u}, {u}, {rt}",
                "addx2 {t}, {x}, {t}",
                "addx2 {u}, {m}, {u}",
                "sra {t}, {t}",
                "sra {u}, {u}",
                "clamps {t}, {t}, 7",
                "clamps {u}, {u}, 7",
                "s8i {t}, {ob}, 0",
                "add {ob}, {ob}, {paso}",
                "s8i {u}, {ob}, 0",
                "add {ob}, {ob}, {paso}",
                "addi {q}, {q}, 64",
                "addi {q}, {q}, 64",
                "addi {n}, {n}, -2",
                "bgez {n}, 2b",
                "3:",
                "bbci {n}, 0, 4f",
                "l32i {t}, {q}, 48",
                "srai {t}, {t}, 12",
                "addx4 {t}, {t}, {b4}",
                "mulsh {t}, {t}, {mu}",
                "addi {x}, {t}, 1",
                "srai {x}, {x}, 31",
                "add {t}, {t}, {rt}",
                "addx2 {t}, {x}, {t}",
                "sra {t}, {t}",
                "clamps {t}, {t}, 7",
                "s8i {t}, {ob}, 0",
                "4:",
                "9:",
                cfg = in(reg) &marco as *const MarcoV,
                paso = in(reg) paso,
                b4 = out(reg) _,
                mu = out(reg) _,
                rt = out(reg) _,
                q = out(reg) _,
                ob = out(reg) _,
                n = out(reg) _,
                t = out(reg) _,
                x = out(reg) _,
                u = out(reg) _,
                m = out(reg) _,
                options(nostack),
            );
        }
        return;
    }
    let mut tt: TeselaT = [[0i32; TESELA_T]; 16];
    for t in 0..np {
        desempaquetar_traspuesto(&volcados[t], &mut tt, t);
    }
    recuantizar_tesela_t(&tt, np, params, act, s, ini, paso);
}

/// Geometría del anillo: `(c16, wp, fila_bytes)`.
pub fn geometria(p: &DwAnillo, fe: Forma, fs: Forma) -> (usize, usize, usize) {
    let c16 = (fe.c as usize).div_ceil(16) * 16;
    let wp = (fs.w as usize - 1) * p.stride.1 as usize + p.kernel.1 as usize;
    (c16, wp, wp * c16)
}

/// Bytes de scratch del anillo, con 15 de holgura para alinear (el mismo tamaño que el scratch de la v1).
pub fn bytes_scratch(p: &DwAnillo, fe: Forma, fs: Forma) -> usize {
    let (_, _, fila) = geometria(p, fe, fs);
    p.kernel.0 as usize * fila + 15
}

/// Prepara el anillo una sola vez (v5): en cada columna, los `ch` canales reales a `relleno` y los de relleno de canal
/// a 0. Las columnas de relleno espacial y los canales de relleno ya no se vuelven a escribir; [`cargar_fila`] solo
/// escribe los canales reales de las columnas interiores.
fn preparar_anillo(anillo: &mut [i8], columnas: usize, ch: usize, c16: usize, relleno: i8) {
    assert!(anillo.len() >= columnas * c16 && anillo.as_ptr() as usize % 4 == 0);
    let rell32 = (relleno as u8 as u32) * 0x0101_0101;
    for col in 0..columnas {
        let d = &mut anillo[col * c16..(col + 1) * c16];
        if ch % 4 == 0 {
            // SAFETY: `c16` bytes de la columna, alineados a 4 (anillo alineado y `c16` múltiplo de 16).
            unsafe {
                llenar_palabras(d.as_mut_ptr() as *mut u32, rell32, ch / 4);
                llenar_palabras(d.as_mut_ptr().add(ch) as *mut u32, 0, (c16 - ch) / 4);
            }
        } else {
            d[..ch].fill(relleno);
            d[ch..].fill(0);
        }
    }
}

/// Escribe la fila rellena `rp` (fila de entrada `iy = rp − pt`) en `dst`: solo los `ch` canales reales de las columnas
/// interiores `pl .. pl + wi` (recortadas a `wp`); el resto lo dejó [`preparar_anillo`]. Si la fila es de relleno,
/// esas columnas van a `relleno`.
#[allow(clippy::too_many_arguments)]
fn cargar_fila(dst: &mut [i8], e: &[i8], iy: isize, fe: Forma, pl: usize, wp: usize, c16: usize, relleno: i8, palabras: bool) {
    let ch = fe.c as usize;
    let (hi, wi) = (fe.h as isize, fe.w as usize);
    if pl >= wp {
        return;
    }
    let ncol = wi.min(wp - pl);
    let dentro = iy >= 0 && iy < hi;
    assert!(dst.len() >= (pl + ncol) * c16);
    if dentro {
        let o = iy as usize * wi * ch;
        assert!(e.len() >= o + ncol * ch);
        if palabras && ch == c16 {
            // Fila contigua en los dos lados: un solo bloque de palabras.
            // SAFETY: `ncol·ch` bytes dentro de `e` desde `o` y de `dst` desde `pl·c16` (comprobado); los dos alineados
            // a 4 (`palabras`, `c16` y el anillo múltiplos de 4).
            unsafe { copiar_palabras(dst.as_mut_ptr().add(pl * c16) as *mut u32, e.as_ptr().add(o) as *const u32,
                                     ncol * ch / 4) }
        } else if palabras {
            let n4 = ch / 4;
            // v5: con 16 < C < 32 (c16 = 32), columnas enteras de 32 bytes con PIE (ventana no alineada de la entrada
            // → dos vectores alineados del anillo). Los bytes 24-31 de la columna reciben los primeros canales del
            // píxel siguiente: son carriles de relleno de canal, con peso 0, y la recuantización no los lee, así que su
            // valor no importa. Las columnas cuya lectura saldría de la entrada van palabra a palabra.
            #[allow(unused_mut)]
            let mut col0 = 0;
            #[cfg(all(feature = "pie", target_arch = "xtensa"))]
            if c16 == 32 && ch > 16 {
                let (ini_e, fin_e) = (e.as_ptr() as usize, e.as_ptr() as usize + e.len());
                let base = ini_e + o;
                // Bloques leídos por la columna k: desde (base + k·ch) & !15, tres de 16 bytes.
                let dentro = |k: usize| {
                    let d = (base + k * ch) & !15;
                    d >= ini_e && d + 48 <= fin_e
                };
                let mut n = 0;
                if dentro(0) {
                    n = ncol;
                    while n > 0 && !dentro(n - 1) {
                        n -= 1;
                    }
                }
                if n > 0 {
                    // SAFETY: las columnas 0 .. n leen bloques dentro de `e` (`dentro`) y escriben 32 bytes alineados
                    // de `dst` cada una, dentro de las columnas interiores (comprobado arriba). Usa q0-q2.
                    unsafe {
                        core::arch::asm!(
                            "loopgtz {n}, 2f",
                            "ee.ld.128.usar.ip q0, {s}, 16",
                            "ee.ld.128.usar.ip q1, {s}, 16",
                            "ee.ld.128.usar.xp q2, {s}, {atras}",
                            "ee.src.q q0, q0, q1",
                            "ee.vst.128.ip q0, {d}, 16",
                            "ee.src.q q1, q1, q2",
                            "ee.vst.128.ip q1, {d}, 16",
                            "2:",
                            n = in(reg) n,
                            s = inout(reg) base => _,
                            d = inout(reg) dst.as_mut_ptr().add(pl * c16) => _,
                            atras = in(reg) ch as isize - 32,
                            options(nostack),
                        )
                    }
                    col0 = n;
                }
            }
            for col in col0..ncol {
                // SAFETY: como arriba, columna a columna (`ch` bytes de cada lado).
                unsafe { copiar_palabras(dst.as_mut_ptr().add((pl + col) * c16) as *mut u32,
                                         e.as_ptr().add(o + col * ch) as *const u32, n4) }
            }
        } else {
            for col in 0..ncol {
                dst[(pl + col) * c16..(pl + col) * c16 + ch].copy_from_slice(&e[o + col * ch..o + (col + 1) * ch]);
            }
        }
    } else if palabras {
        let rell32 = (relleno as u8 as u32) * 0x0101_0101;
        for col in 0..ncol {
            // SAFETY: `ch` bytes de la columna, dentro de `dst` (comprobado) y alineados a 4.
            unsafe { llenar_palabras(dst.as_mut_ptr().add((pl + col) * c16) as *mut u32, rell32, ch / 4) }
        }
    } else {
        for col in 0..ncol {
            dst[(pl + col) * c16..(pl + col) * c16 + ch].fill(relleno);
        }
    }
}

/// Copia `n` palabras de 32 bits. En la placa, con `asm!` (si no, LLVM la convierte en una llamada al `memcpy` de la
/// ROM, unos 10 ciclos por palabra): bloques de 128 bits con PIE (`ee.vld.128.ip` / `ee.vst.128.ip`) cuando los dos
/// punteros y la longitud son múltiplos de 16 bytes, y si no palabra a palabra; las dos con el bucle sin coste de
/// Xtensa (`loopgtz`).
///
/// # Safety
/// `src` y `dst` válidos para `n` palabras, alineados a 4 y sin solaparse.
#[inline(always)]
unsafe fn copiar_palabras(dst: *mut u32, src: *const u32, n: usize) {
    #[cfg(all(feature = "pie", target_arch = "xtensa"))]
    {
        if (dst as usize | src as usize) % 16 == 0 && n % 4 == 0 {
            // SAFETY: precondición de la función; usa q0, que el compilador no usa.
            unsafe {
                core::arch::asm!(
                    "loopgtz {n}, 2f",
                    "ee.vld.128.ip q0, {s}, 16",
                    "ee.vst.128.ip q0, {d}, 16",
                    "2:",
                    n = in(reg) n / 4,
                    s = inout(reg) src => _,
                    d = inout(reg) dst => _,
                    options(nostack),
                )
            }
        } else {
            // SAFETY: precondición de la función.
            unsafe {
                core::arch::asm!(
                    "loopgtz {n}, 2f",
                    "l32i {a}, {s}, 0",
                    "addi {s}, {s}, 4",
                    "s32i {a}, {d}, 0",
                    "addi {d}, {d}, 4",
                    "2:",
                    n = in(reg) n,
                    s = inout(reg) src => _,
                    d = inout(reg) dst => _,
                    a = out(reg) _,
                    options(nostack),
                )
            }
        }
    }
    #[cfg(not(all(feature = "pie", target_arch = "xtensa")))]
    for k in 0..n {
        // SAFETY: precondición de la función.
        unsafe { dst.add(k).write(src.add(k).read()) }
    }
}

/// Escribe `n` palabras de 32 bits iguales a `x` (mismo motivo que [`copiar_palabras`]).
///
/// # Safety
/// `dst` válido para `n` palabras y alineado a 4.
#[inline(always)]
unsafe fn llenar_palabras(dst: *mut u32, x: u32, n: usize) {
    #[cfg(all(feature = "pie", target_arch = "xtensa"))]
    // SAFETY: precondición de la función.
    unsafe {
        core::arch::asm!(
            "loopgtz {n}, 2f",
            "s32i {x}, {d}, 0",
            "addi {d}, {d}, 4",
            "2:",
            n = in(reg) n,
            x = in(reg) x,
            d = inout(reg) dst => _,
            options(nostack),
        )
    }
    #[cfg(not(all(feature = "pie", target_arch = "xtensa")))]
    for k in 0..n {
        // SAFETY: precondición de la función.
        unsafe { dst.add(k).write(x) }
    }
}

/// Etapas de [`dw_anillo_etapas`] (máscara de bits), para medir en la placa cada parte del kernel por separado
/// ([`super::perfil_dw`]). Solo [`etapas::TODO`] calcula la salida.
pub mod etapas {
    /// Copia de filas al anillo.
    pub const FILAS: u8 = 1;
    /// MAC de las tomas en QACC y volcado.
    pub const MAC: u8 = 2;
    /// Desempaquetado de los carriles de 20 bits y recuantización, desde los volcados (v5: juntos).
    pub const RECUANT: u8 = 8;
    pub const TODO: u8 = FILAS | MAC | RECUANT;
}

/// DEPTHWISE con anillo (batch 1, multiplicador 1, dilatación 1, `kh·kw <= 31`, `kh <= 8`).
/// Escribe todos los elementos de `s`.
pub fn dw_anillo<C: MacAnillo>(c: &mut C, p: &DwAnillo, fe: Forma, e: &[i8], fs: Forma, s: &mut [i8], scratch: &mut [i8]) {
    dw_anillo_etapas::<C, { etapas::TODO }>(c, p, fe, e, fs, s, scratch)
}

/// [`dw_anillo`] con solo las etapas de `E` ([`etapas`]); el resto del recorrido (bucles, punteros del anillo) es
/// el mismo. Con `E = TODO` es el kernel; las demás máscaras sirven para medir.
pub fn dw_anillo_etapas<C: MacAnillo, const E: u8>(c: &mut C, p: &DwAnillo, fe: Forma, e: &[i8], fs: Forma,
                                                   s: &mut [i8], scratch: &mut [i8]) {
    assert!(fe.n == 1 && fs.n == 1 && fe.c == fs.c);
    let (kh, kw) = (p.kernel.0 as usize, p.kernel.1 as usize);
    assert!(kh >= 1 && kh <= KH_MAX && kh * kw <= 31);
    let (sh, sw) = (p.stride.0 as usize, p.stride.1 as usize);
    let (pt, pl) = (p.pad.0 as usize, p.pad.1 as usize);
    let ch = fe.c as usize;
    let (ho, wo) = (fs.h as usize, fs.w as usize);
    let (c16, wp, fila) = geometria(p, fe, fs);
    let bloques = c16 / 16;
    assert!(p.pesos.len() >= bloques * kh * kw * 16 && p.params.len() >= ch);
    assert!(p.pesos.as_ptr() as usize % 16 == 0, "pesos no alineados a 16");
    assert!(e.len() >= fe.len() && s.len() >= fs.len());
    let relleno = (-p.off_entrada) as i8;
    let desplaz = (16 - scratch.as_ptr() as usize % 16) % 16;
    let anillo = &mut scratch[desplaz..];
    assert!(anillo.len() >= kh * fila, "scratch insuficiente");
    let anillo = &mut anillo[..kh * fila];
    let palabras = ch % 4 == 0 && e.as_ptr() as usize % 4 == 0;
    let mut volcados = [Volcado::default(); TESELA_T];
    let mut dirs = [0usize; KH_MAX];
    let mut cargadas = 0usize; // filas rellenas [0, cargadas) ya pasaron por el anillo
    if E & etapas::FILAS != 0 {
        preparar_anillo(anillo, kh * wp, ch, c16, relleno);
    }
    for oy in 0..ho {
        let rp0 = oy * sh;
        for rp in cargadas.max(rp0)..rp0 + kh {
            let ranura = rp % kh;
            if E & etapas::FILAS == 0 {
                continue;
            }
            cargar_fila(&mut anillo[ranura * fila..(ranura + 1) * fila], e, rp as isize - pt as isize, fe, pl, wp, c16,
                        relleno, palabras);
        }
        cargadas = rp0 + kh;
        let an: &[i8] = anillo;
        for r in 0..kh {
            dirs[r] = an.as_ptr() as usize + ((rp0 + r) % kh) * fila;
        }
        // Por bloque de 16 canales, teselas de hasta TESELA_T píxeles: la MAC deja un volcado por píxel y la
        // recuantización los lee directamente, con todos los canales en un solo `asm!` (v5).
        for b in 0..bloques {
            let wb = &p.pesos[b * kh * kw * 16..(b + 1) * kh * kw * 16];
            let n_real = (ch - 16 * b).min(16);
            let mut ox0 = 0;
            while ox0 < wo {
                let np = (wo - ox0).min(TESELA_T);
                if E & etapas::MAC != 0 {
                    for t in 0..np {
                        c.bloque(an, &dirs, kh, (ox0 + t) * sw * c16 + 16 * b, c16, kw, wb, &mut volcados[t]);
                    }
                }
                let (pr, ini) = (&p.params[16 * b..16 * b + n_real], (oy * wo + ox0) * ch + 16 * b);
                if E & etapas::RECUANT != 0 {
                    recuantizar_volcados(&volcados, np, pr, p.act, s, ini, ch);
                }
                ox0 += np;
            }
        }
    }
}

/// Pesos 1HWC `(tomas, C)` → `[bloque][toma][16]` con ceros en los canales de relleno (lo mismo que el
/// generador). `out` debe tener `⌈C/16⌉·tomas·16` bytes.
pub fn empaquetar_pesos(w: &[i8], tomas: usize, c: usize, out: &mut [i8]) {
    let bloques = c.div_ceil(16);
    out[..bloques * tomas * 16].fill(0);
    for t in 0..tomas {
        for k in 0..c {
            out[(k / 16) * tomas * 16 + t * 16 + k % 16] = w[t * c + k];
        }
    }
}
