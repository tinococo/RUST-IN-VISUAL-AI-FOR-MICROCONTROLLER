//! DEPTHWISE_CONV_2D (multiplicador 1) con carriles = 16 canales (O4 y O7).
//!
//! Las filas de entrada que usa una fila de salida se copian a un scratch alineado con los canales rellenos
//! hasta `C16 = 16 * ceil(C/16)` (ceros) y el relleno espacial (o el PAD fusionado) con `-o_x`. Si `C % 16 == 0`,
//! no hay relleno y la entrada está alineada a 16, se leen directamente.
//!
//! **Equivalencia con `referencia::depthwise`.** Sesgo plegado y relleno virtual como en [`super::conv`]. Los
//! carriles de relleno de canal tienen peso 0. Con `kh*kw <= 31` tomas, `|suma parcial| <= 31 * 2^14 < 2^19`
//! (la misma cota que `ESP_NN_DW_S8_KXK_MAX_TAPS`), así que no hace falta partir en tramos.

use super::aritmetica::recuantizar;
use super::carriles::{Carriles, Volcado, desempaquetar};
use crate::Forma;

/// Parámetros del DEPTHWISE optimizado. Tuplas `(alto, ancho)`; `pad = (arriba, izquierda)`.
#[derive(Clone, Copy, Debug)]
pub struct DwOpt<'a> {
    pub kernel: (u8, u8),
    pub stride: (u8, u8),
    pub pad: (u8, u8),
    pub off_entrada: i32,
    pub off_salida: i32,
    pub act: (i8, i8),
    pub mult: &'a [i32],
    pub rs: &'a [u8],
    pub sesgo: &'a [i32],
    /// Pesos `[toma][C16]`, `toma = ky * kw + kx`, relleno de canal con 0; alineados a 16.
    pub pesos: &'a [i8],
}

fn geometria(p: &DwOpt, fe: Forma, fs: Forma, e: &[i8]) -> (usize, usize, bool) {
    let (kh, kw) = (p.kernel.0 as usize, p.kernel.1 as usize);
    let (sh, sw) = (p.stride.0 as usize, p.stride.1 as usize);
    let c16 = (fe.c as usize).div_ceil(16) * 16;
    let ancho_rel = (fs.w as usize - 1) * sw + kw;
    let alto_rel = (fs.h as usize - 1) * sh + kh;
    let directo = p.pad == (0, 0)
        && ancho_rel <= fe.w as usize
        && alto_rel <= fe.h as usize
        && c16 == fe.c as usize
        && e.as_ptr() as usize % 16 == 0;
    (c16, ancho_rel, !directo)
}

/// Bytes de scratch que necesita [`dw`], con 15 de holgura para alinear.
pub fn bytes_scratch(p: &DwOpt, fe: Forma, fs: Forma) -> usize {
    let c16 = (fe.c as usize).div_ceil(16) * 16;
    let ancho_rel = (fs.w as usize - 1) * p.stride.1 as usize + p.kernel.1 as usize;
    p.kernel.0 as usize * ancho_rel * c16 + 15
}

/// DEPTHWISE optimizado (batch 1, multiplicador 1, dilatación 1, `kh*kw <= 31`).
pub fn dw<C: Carriles>(c: &mut C, p: &DwOpt, fe: Forma, e: &[i8], fs: Forma, s: &mut [i8], scratch: &mut [i8]) {
    assert!(fe.n == 1 && fs.n == 1 && fe.c == fs.c);
    let (kh, kw) = (p.kernel.0 as usize, p.kernel.1 as usize);
    assert!(kh * kw <= 31);
    let (sh, sw) = (p.stride.0 as usize, p.stride.1 as usize);
    let (pt, pl) = (p.pad.0 as isize, p.pad.1 as isize);
    let (hi, wi, ch) = (fe.h as isize, fe.w as isize, fe.c as usize);
    let (c16, ancho_rel, copia) = geometria(p, fe, fs, e);
    let bloques = c16 / 16;
    assert!(p.pesos.len() >= kh * kw * c16 && p.sesgo.len() >= ch && p.mult.len() >= ch);
    let relleno = (-p.off_entrada) as i8;
    let ancho_fila = ancho_rel * c16;
    // Scratch alineado a 16.
    let desplaz = (16 - scratch.as_ptr() as usize % 16) % 16;
    let scratch = &mut scratch[desplaz..];
    if copia {
        assert!(scratch.len() >= kh * ancho_fila);
    }
    let (lo, hi_act) = (p.act.0 as i32, p.act.1 as i32);
    let mut v = Volcado::default();
    let mut carr = [0i32; 16];
    for oy in 0..fs.h as usize {
        let iy0 = (oy * sh) as isize - pt;
        if copia {
            for r in 0..kh {
                let iy = iy0 + r as isize;
                let fila = &mut scratch[r * ancho_fila..(r + 1) * ancho_fila];
                for j in 0..ancho_rel {
                    let ix = j as isize - pl;
                    let d = &mut fila[j * c16..(j + 1) * c16];
                    if iy < 0 || iy >= hi || ix < 0 || ix >= wi {
                        d[..ch].fill(relleno);
                    } else {
                        let o = ((iy * wi + ix) as usize) * ch;
                        d[..ch].copy_from_slice(&e[o..o + ch]);
                    }
                    d[ch..].fill(0);
                }
            }
        }
        for ox in 0..fs.w as usize {
            for b in 0..bloques {
                c.cero();
                for r in 0..kh {
                    let (fila, ini): (&[i8], usize) = if copia {
                        (&scratch[r * ancho_fila..(r + 1) * ancho_fila], (ox * sw) * c16 + b * 16)
                    } else {
                        let iy = iy0 as usize + r;
                        (e, (iy * fe.w as usize + ox * sw) * c16 + b * 16)
                    };
                    c.mac_vec(&fila[ini..], c16, &p.pesos[r * kw * c16 + b * 16..], c16, kw);
                }
                c.volcar(&mut v);
                desempaquetar(&v, &mut carr);
                let n_real = (ch - b * 16).min(16);
                let so = (oy * fs.w as usize + ox) * ch + b * 16;
                for j in 0..n_real {
                    let k = b * 16 + j;
                    s[so + j] = recuantizar(carr[j] + p.sesgo[k], p.mult[k], p.rs[k] as u32, p.off_salida, lo, hi_act);
                }
            }
        }
    }
}
