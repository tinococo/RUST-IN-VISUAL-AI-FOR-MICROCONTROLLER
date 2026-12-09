//! CONV_2D con carriles = 16 canales de salida (O3, O6 y O7).
//!
//! Para cada posición de salida y cada bloque de 16 canales de salida, los carriles acumulan
//! `sum_t w[oc][t] * x[t]` sobre los términos `t = (ky, kx, ic)`: la entrada se difunde (`ee.vldbc.8`) y los
//! pesos del bloque son un vector de 16 canales por término (relleno con ceros hasta 16).
//!
//! **Equivalencia con `referencia::conv2d`.** (1) *Sesgo plegado y relleno virtual:* el generador calcula
//! `b'[oc] = b[oc] + o_x * sum_t w[oc][t]` sobre **todos** los términos, y este kernel lee las tomas fuera de la
//! imagen (relleno espacial o PAD fusionado) con el valor `-o_x`. Una toma fuera aporta
//! `w*(-o_x) + w*o_x = 0`, que es lo que hace la referencia al omitirla, y una toma dentro aporta
//! `w*x + w*o_x = w*(x + o_x)`. Exige `-o_x ∈ [-128, 127]`, cierto para todo `zp ∈ [-128, 127]`.
//! (2) *Orden y anchura:* por el Lema A (§2.3) el orden de suma es libre; cada tramo de a lo sumo `tramo`
//! términos cumple `128 * sum_{t ∈ tramo} |w[oc][t]| <= 2^19 - 1` (lo verifica el generador por canal y por
//! ventana de `tramo` términos), así que ninguna suma parcial de un carril sale de 20 bits; entre tramos se
//! vuelca QACC y se suma en i32. (3) *Recuantización:* [`super::aritmetica::recuantizar`].
//! Con PAD fusionado, el valor de relleno del PAD debe ser `-o_x` (precondición del manifiesto).

use super::aritmetica::recuantizar;
use super::carriles::{Carriles, Volcado, desempaquetar};
use crate::Forma;

/// Parámetros de la CONV optimizada. Tuplas `(alto, ancho)`; `pad = (arriba, izquierda)`.
#[derive(Clone, Copy, Debug)]
pub struct ConvOpt<'a> {
    pub kernel: (u8, u8),
    pub stride: (u8, u8),
    pub pad: (u8, u8),
    pub off_entrada: i32,
    pub off_salida: i32,
    pub act: (i8, i8),
    pub mult: &'a [i32],
    /// `-shift` por canal, en `[1, 31]`.
    pub rs: &'a [u8],
    /// Sesgo plegado por canal de salida.
    pub sesgo: &'a [i32],
    /// Pesos `[bloque][término][16]` con `término = (ky * kw + kx) * C_in + ic`; alineados a 16.
    pub pesos: &'a [i8],
    /// Términos máximos acumulados en QACC antes de volcar.
    pub tramo: u16,
}

fn geometria(p: &ConvOpt, fe: Forma, fs: Forma) -> (usize, bool) {
    let (kh, kw) = (p.kernel.0 as usize, p.kernel.1 as usize);
    let (sh, sw) = (p.stride.0 as usize, p.stride.1 as usize);
    let ancho_rel = (fs.w as usize - 1) * sw + kw; // columnas de entrada (con relleno) que se leen
    let alto_rel = (fs.h as usize - 1) * sh + kh;
    let copia = p.pad != (0, 0) || ancho_rel > fe.w as usize || alto_rel > fe.h as usize;
    (ancho_rel, copia)
}

/// Bytes de scratch que necesita [`conv`] (0 si lee las filas de la entrada directamente).
pub fn bytes_scratch(p: &ConvOpt, fe: Forma, fs: Forma) -> usize {
    let (ancho_rel, copia) = geometria(p, fe, fs);
    if copia { p.kernel.0 as usize * ancho_rel * fe.c as usize } else { 0 }
}

/// CONV_2D optimizada (batch 1, dilatación 1). Escribe todos los elementos de `s`.
pub fn conv<C: Carriles>(c: &mut C, p: &ConvOpt, fe: Forma, e: &[i8], fs: Forma, s: &mut [i8], scratch: &mut [i8]) {
    assert!(fe.n == 1 && fs.n == 1);
    let (kh, kw) = (p.kernel.0 as usize, p.kernel.1 as usize);
    let (sh, sw) = (p.stride.0 as usize, p.stride.1 as usize);
    let (pt, pl) = (p.pad.0 as isize, p.pad.1 as isize);
    let (hi, wi, cin) = (fe.h as isize, fe.w as isize, fe.c as usize);
    let cout = fs.c as usize;
    let fila_terms = kw * cin;
    let terminos = kh * fila_terms;
    let bloques = cout.div_ceil(16);
    assert!(p.pesos.len() >= bloques * terminos * 16 && p.sesgo.len() >= cout && p.mult.len() >= cout);
    assert!(p.tramo > 0);
    let tramo = p.tramo as usize;
    let (ancho_rel, copia) = geometria(p, fe, fs);
    let ancho_fila = ancho_rel * cin;
    let relleno = (-p.off_entrada) as i8;
    debug_assert!((-128..=127).contains(&-p.off_entrada));
    if copia {
        assert!(scratch.len() >= kh * ancho_fila);
    }
    let (lo, hi_act) = (p.act.0 as i32, p.act.1 as i32);
    let mut v = Volcado::default();
    let mut carr = [0i32; 16];
    let mut acc = [0i32; 16];
    for oy in 0..fs.h as usize {
        // Filas de entrada de esta fila de salida: copiadas con relleno virtual, o directas.
        let iy0 = (oy * sh) as isize - pt;
        if copia {
            for r in 0..kh {
                let iy = iy0 + r as isize;
                let fila = &mut scratch[r * ancho_fila..(r + 1) * ancho_fila];
                if iy < 0 || iy >= hi {
                    fila.fill(relleno);
                    continue;
                }
                for j in 0..ancho_rel {
                    let ix = j as isize - pl;
                    let d = &mut fila[j * cin..(j + 1) * cin];
                    if ix < 0 || ix >= wi {
                        d.fill(relleno);
                    } else {
                        let o = ((iy * wi + ix) as usize) * cin;
                        d.copy_from_slice(&e[o..o + cin]);
                    }
                }
            }
        }
        for ox in 0..fs.w as usize {
            let base = ox * sw * cin;
            for b in 0..bloques {
                let wb = &p.pesos[b * terminos * 16..(b + 1) * terminos * 16];
                c.cero();
                let mut en_qacc = 0usize;
                let mut partido = false;
                for r in 0..kh {
                    let fila: &[i8] = if copia {
                        &scratch[r * ancho_fila..(r + 1) * ancho_fila]
                    } else {
                        let iy = iy0 as usize + r;
                        &e[iy * fe.w as usize * cin..(iy + 1) * fe.w as usize * cin]
                    };
                    let x = &fila[base..base + fila_terms];
                    let mut t0 = 0;
                    while t0 < fila_terms {
                        let n = (fila_terms - t0).min(tramo - en_qacc);
                        let tw = (r * fila_terms + t0) * 16;
                        c.mac_difusion(&x[t0..t0 + n], &wb[tw..tw + 16 * n]);
                        en_qacc += n;
                        t0 += n;
                        if en_qacc == tramo && (r + 1 < kh || t0 < fila_terms) {
                            // Tramo lleno y quedan términos: volcar, acumular en i32 y seguir.
                            c.volcar(&mut v);
                            desempaquetar(&v, &mut carr);
                            if !partido {
                                acc = carr;
                                partido = true;
                            } else {
                                for j in 0..16 {
                                    acc[j] += carr[j];
                                }
                            }
                            c.cero();
                            en_qacc = 0;
                        }
                    }
                }
                c.volcar(&mut v);
                desempaquetar(&v, &mut carr);
                if partido {
                    for j in 0..16 {
                        carr[j] += acc[j];
                    }
                }
                let n_real = (cout - b * 16).min(16);
                let so = (oy * fs.w as usize + ox) * cout + b * 16;
                for j in 0..n_real {
                    let oc = b * 16 + j;
                    s[so + j] = recuantizar(carr[j] + p.sesgo[oc], p.mult[oc], p.rs[oc] as u32, p.off_salida, lo, hi_act);
                }
            }
        }
    }
}
