//! v2: DEPTHWISE_CONV_2D (multiplicador 1) con carriles = 16 canales, anillo de filas y cargas fusionadas
//! (diseño v2 §2.3).
//!
//! - **Anillo:** `kh` filas de entrada rellenas, cada una de `Wp = (W_out−1)·sw + kw` columnas × `C16` bytes
//!   (canales de relleno a 0; columnas y filas de relleno espacial, o del PAD fusionado, con `−o_x`). La fila
//!   rellena `rp` (fila de entrada `rp − pt`) va a la ranura `rp mod kh` y se copia **una sola vez**, con palabras de
//!   32 bits si `C mod 4 = 0`.
//! - **MAC:** por píxel y bloque de 16 canales, [`MacAnillo::bloque`] acumula las `kh·kw` tomas en QACC
//!   (`ee.vmulas.s8.qacc.ld.xp` + `ee.vld.128.ip`, 2 instrucciones por toma) y vuelca QACC.
//! - **Epílogo (v3, intercalado en la v4):** por bloque de 16 canales, teselas de hasta [`TESELA`] píxeles. Cada píxel se desempaqueta
//!   (20 bits, cargas de palabra, [`desempaquetar_palabras`]) en la tesela, y la tesela se recuantiza canal a canal
//!   ([`super::aritmetica::recuantizar_tesela`]): parámetros en registros y, con ReLU, sin la corrección de signo
//!   (Lema R2). En la v2 era un bucle de 21 instrucciones por salida que recargaba los parámetros. En la v4 el bucle
//!   de píxeles lleva dos salidas intercaladas para no esperar a la carga ni a `mulsh`.
//!
//! **Equivalencia con `referencia::depthwise`.** Sesgo plegado y relleno virtual como en la v1 y en
//! [`super::conv_accx`]. Los carriles de relleno de canal tienen peso 0. Con `kh·kw <= 31` tomas,
//! `|suma parcial| <= 31·2^14 < 2^19`, así que ningún carril sale de 20 bits (la cota de la v1 y de
//! `ESP_NN_DW_S8_KXK_MAX_TAPS`). La recuantización es el Lema 3 de la Fase I.

use super::aritmetica::{ParamAccx, TESELA, recuantizar_tesela, recuantizar_tesela_v3};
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

#[cfg(all(feature = "pie", target_arch = "xtensa"))]
macro_rules! bloque_asm {
    ($tab:ident, $n:ident, $off:ident, $paso:ident, $pw:ident, $pv:ident, $tomas:expr) => {
        core::arch::asm!(
            "ee.zero.qacc",
            "2:",
            "l32i {px}, {tab}, 0",
            "addi {tab}, {tab}, 4",
            "add {px}, {px}, {off}",
            "ee.vld.128.xp q0, {px}, {paso}",
            "ee.vld.128.ip q1, {pw}, 16",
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
        // y la tabla `tab`; escribe 64 bytes de `v` (alineado a 16). Usa q0, q1 y QACC, que el compilador no usa.
        unsafe {
            match kw {
                3 => bloque_asm!(tp, n, off, paso, pw, pv, concat!(
                    "ee.vmulas.s8.qacc.ld.xp q0, {px}, {paso}, q0, q1\n", "ee.vld.128.ip q1, {pw}, 16\n",
                    "ee.vmulas.s8.qacc.ld.xp q0, {px}, {paso}, q0, q1\n", "ee.vld.128.ip q1, {pw}, 16")),
                5 => bloque_asm!(tp, n, off, paso, pw, pv, concat!(
                    "ee.vmulas.s8.qacc.ld.xp q0, {px}, {paso}, q0, q1\n", "ee.vld.128.ip q1, {pw}, 16\n",
                    "ee.vmulas.s8.qacc.ld.xp q0, {px}, {paso}, q0, q1\n", "ee.vld.128.ip q1, {pw}, 16\n",
                    "ee.vmulas.s8.qacc.ld.xp q0, {px}, {paso}, q0, q1\n", "ee.vld.128.ip q1, {pw}, 16\n",
                    "ee.vmulas.s8.qacc.ld.xp q0, {px}, {paso}, q0, q1\n", "ee.vld.128.ip q1, {pw}, 16")),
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

/// Copia la fila rellena `rp` (fila de entrada `rp − pt`) a `dst` (`wp` columnas de `c16` bytes).
#[allow(clippy::too_many_arguments)]
fn cargar_fila(dst: &mut [i8], e: &[i8], iy: isize, fe: Forma, pl: usize, wp: usize, c16: usize, relleno: i8, palabras: bool) {
    let ch = fe.c as usize;
    let (hi, wi) = (fe.h as isize, fe.w as usize);
    let rell32 = (relleno as u8 as u32) * 0x0101_0101;
    for cp in 0..wp {
        let d = &mut dst[cp * c16..(cp + 1) * c16];
        let dentro = iy >= 0 && iy < hi && cp >= pl && cp - pl < wi;
        if palabras {
            // C mod 4 = 0, entrada y destino alineados a 4: palabras de 32 bits.
            let dp = d.as_mut_ptr() as *mut u32;
            if dentro {
                let o = (iy as usize * wi + (cp - pl)) * ch;
                let src = &e[o..o + ch];
                let sp = src.as_ptr() as *const u32;
                for k in 0..ch / 4 {
                    // SAFETY: `src` y `d` tienen al menos `ch` bytes y están alineados a 4 (comprobado al elegir
                    // `palabras`).
                    unsafe { dp.add(k).write(sp.add(k).read()) }
                }
            } else {
                for k in 0..ch / 4 {
                    // SAFETY: `d` tiene `c16 >= ch` bytes, alineado a 4.
                    unsafe { dp.add(k).write(rell32) }
                }
            }
            for k in ch / 4..c16 / 4 {
                // SAFETY: igual que arriba (`c16` bytes).
                unsafe { dp.add(k).write(0) }
            }
        } else {
            if dentro {
                let o = (iy as usize * wi + (cp - pl)) * ch;
                d[..ch].copy_from_slice(&e[o..o + ch]);
            } else {
                d[..ch].fill(relleno);
            }
            d[ch..].fill(0);
        }
    }
}

/// Etapas de [`dw_anillo_etapas`] (máscara de bits), para medir en la placa cada parte del kernel por separado
/// ([`super::perfil_dw`]). Solo [`etapas::TODO`] y [`etapas::TODO_V3`] calculan la salida.
pub mod etapas {
    /// Copia de filas al anillo.
    pub const FILAS: u8 = 1;
    /// MAC de las tomas en QACC y volcado.
    pub const MAC: u8 = 2;
    /// Desempaquetado de los 16 carriles de 20 bits en la tesela.
    pub const DESEMP: u8 = 4;
    /// Recuantización de la tesela (v4, salidas intercaladas).
    pub const RECUANT: u8 = 8;
    /// Recuantización de la tesela de la v3 (sin intercalar), solo para comparar.
    pub const RECUANT_V3: u8 = 16;
    pub const TODO: u8 = FILAS | MAC | DESEMP | RECUANT;
    pub const TODO_V3: u8 = FILAS | MAC | DESEMP | RECUANT_V3;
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
    let mut v = Volcado::default();
    let mut tesela = [[0i32; 16]; TESELA];
    let mut dirs = [0usize; KH_MAX];
    let mut cargadas = 0usize; // filas rellenas [0, cargadas) ya pasaron por el anillo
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
        // v3: por bloque de 16 canales, teselas de hasta TESELA píxeles; la recuantización recorre la tesela canal a
        // canal (parámetros en registros).
        for b in 0..bloques {
            let wb = &p.pesos[b * kh * kw * 16..(b + 1) * kh * kw * 16];
            let n_real = (ch - 16 * b).min(16);
            let mut ox0 = 0;
            while ox0 < wo {
                let np = (wo - ox0).min(TESELA);
                for t in 0..np {
                    if E & etapas::MAC != 0 {
                        c.bloque(an, &dirs, kh, (ox0 + t) * sw * c16 + 16 * b, c16, kw, wb, &mut v);
                    }
                    if E & etapas::DESEMP != 0 {
                        desempaquetar_palabras(&v, &mut tesela[t]);
                    }
                }
                let (pr, ini) = (&p.params[16 * b..16 * b + n_real], (oy * wo + ox0) * ch + 16 * b);
                if E & etapas::RECUANT != 0 {
                    recuantizar_tesela(&tesela[..np], pr, p.act, s, ini, ch);
                }
                if E & etapas::RECUANT_V3 != 0 {
                    recuantizar_tesela_v3(&tesela[..np], pr, p.act, s, ini, ch);
                }
                if E & (etapas::RECUANT | etapas::RECUANT_V3) == 0 {
                    // Al medir sin recuantizar, que el compilador no quite el desempaquetado.
                    core::hint::black_box(&mut tesela);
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
