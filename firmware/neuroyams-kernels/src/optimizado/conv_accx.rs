//! v2: CONV_2D con carriles = términos de la ventana y acumulador ACCX (diseño v2 §2.2).
//!
//! Por píxel de salida se cargan en q0..q(nv−1) los `nv = kh·nseg` vectores de la ventana: cada fila del núcleo
//! son `kw·cin` bytes contiguos (disposición NHWC) partidos en `nseg = ⌈kw·cin/16⌉` vectores de 16. Por canal
//! de salida, [`Accx::puntos`] suma `nv` productos de 16 carriles en ACCX y recuantiza.
//!
//! **Equivalencia con `referencia::conv2d`.**
//!
//! 1. *Pesos:* `w'[oc][r][sg][j] = w[oc][r][kx][ic]` si `k = 16·sg + j < kw·cin`, con `kx = k / cin` e
//!    `ic = k mod cin`; si no, 0. Los bytes de la ventana con peso 0 no aportan nada, sea cual sea su valor.
//! 2. *Sesgo plegado y relleno virtual,* como en la v1: `b' = b + o_x·Σ_t w[oc][t]` sobre todos los términos.
//!    Las tomas fuera de la imagen leen `−o_x`, que aporta `w·(−o_x) + w·o_x = 0`, igual que la referencia al
//!    omitirlas. Las de dentro aportan `w·(x + o_x)`.
//! 3. *Orden:* ACCX suma exactamente en 40 bits (`|Σ| <= 96·128·128 < 2^31`), así que el orden de suma es libre
//!    (Lema A).
//! 4. *Recuantización:* [`recuantizar_accx`](super::aritmetica::recuantizar_accx) (Lema 3), con las
//!    precondiciones que verifica el generador.
//!
//! **Modos.**
//!
//! - *Filas* (relleno o núcleo k×k): por fila de salida se copian las `kh` filas de entrada a un scratch, con
//!   `−o_x` en las columnas y filas de relleno y una holgura de ceros que cubre las lecturas de las ventanas no
//!   alineadas.
//! - *Directo* (1×1 sin relleno): se lee la entrada en su sitio. Si la ventana de un píxel saldría de la entrada,
//!   ese píxel se copia antes a un búfer alineado de la pila.

use super::accx::{Accx, NV_MAX};
use super::conv1x1;
use super::aritmetica::{ParamAccx, sin_correccion};
use crate::Forma;

/// Parámetros de la CONV ACCX. Tuplas `(alto, ancho)`; `pad = (arriba, izquierda)`.
#[derive(Clone, Copy, Debug)]
pub struct ConvAccx<'a> {
    pub kernel: (u8, u8),
    pub stride: (u8, u8),
    pub pad: (u8, u8),
    pub off_entrada: i32,
    pub act: (i8, i8),
    /// Parámetros ACCX por canal de salida ([`super::aritmetica::param_accx`]).
    pub params: &'a [ParamAccx],
    /// Pesos `[oc][fila][segmento][16]`, alineados a 16.
    pub pesos: &'a [i8],
}

/// Geometría derivada de una CONV ACCX.
#[derive(Clone, Copy, Debug)]
pub struct Geometria {
    pub nseg: usize,
    pub nv: usize,
    /// Modo filas (true) o directo (false).
    pub filas: bool,
    /// Columnas de entrada (con relleno) que se leen.
    pub ancho_rel: usize,
    /// Bytes por fila del scratch (múltiplo de 16).
    pub l_fila: usize,
}

pub fn geometria(p: &ConvAccx, fe: Forma, fs: Forma) -> Geometria {
    let (kh, kw) = (p.kernel.0 as usize, p.kernel.1 as usize);
    let sw = p.stride.1 as usize;
    let cin = fe.c as usize;
    let nseg = (kw * cin).div_ceil(16);
    let filas = p.pad != (0, 0) || (kh, kw) != (1, 1);
    let ancho_rel = (fs.w as usize - 1) * sw + kw;
    // La última ventana de una fila empieza en (W_out−1)·sw·cin + 16·(nseg−1) y lee hasta su bloque alineado
    // + 32: basta con (W_out−1)·sw·cin + 16·nseg + 16 bytes por fila.
    let l_fila = ((fs.w as usize - 1) * sw * cin + 16 * nseg + 16).div_ceil(16) * 16;
    Geometria { nseg, nv: kh * nseg, filas, ancho_rel, l_fila }
}

/// Bytes de scratch que necesita [`conv_accx`] (con 15 de holgura para alinear; 0 en modo directo).
pub fn bytes_scratch(p: &ConvAccx, fe: Forma, fs: Forma) -> usize {
    let g = geometria(p, fe, fs);
    if g.filas { p.kernel.0 as usize * g.l_fila + 15 } else { 0 }
}

/// Posiciones mínimas para usar [`conv1x1::conv1x1_pares`].
const PAREJAS_MIN: usize = 32;

/// Búfer alineado de la pila para los píxeles del modo directo cuyas ventanas saldrían de la entrada.
#[repr(C, align(16))]
struct Aux([i8; 16 * NV_MAX + 32]);

/// Copia la fila `iy` de la entrada (o relleno si está fuera) a `fila`, con el relleno de columnas y la holgura.
#[allow(clippy::too_many_arguments)]
fn copiar_fila(fila: &mut [i8], e: &[i8], iy: isize, fe: Forma, pl: usize, ancho_rel: usize, relleno: i8) {
    let cin = fe.c as usize;
    let (hi, wi) = (fe.h as isize, fe.w as usize);
    let util = ancho_rel * cin;
    if iy < 0 || iy >= hi {
        fila[..util].fill(relleno);
    } else {
        // Columnas con relleno [0, pl), datos [pl, pl + n) y relleno [pl + n, ancho_rel).
        let izq = pl.min(ancho_rel);
        let n = wi.min(ancho_rel - izq);
        fila[..izq * cin].fill(relleno);
        let o = iy as usize * wi * cin;
        fila[izq * cin..(izq + n) * cin].copy_from_slice(&e[o..o + n * cin]);
        fila[(izq + n) * cin..util].fill(relleno);
    }
    fila[util..].fill(0);
}

/// CONV_2D ACCX (batch 1, dilatación 1, `nv <= 6`). Escribe todos los elementos de `s`.
pub fn conv_accx<A: Accx>(a: &mut A, p: &ConvAccx, fe: Forma, e: &[i8], fs: Forma, s: &mut [i8], scratch: &mut [i8]) {
    assert!(fe.n == 1 && fs.n == 1);
    let kh = p.kernel.0 as usize;
    let (sh, sw) = (p.stride.0 as usize, p.stride.1 as usize);
    let (pt, pl) = (p.pad.0 as usize, p.pad.1 as usize);
    let cin = fe.c as usize;
    let (ho, wo, cout) = (fs.h as usize, fs.w as usize, fs.c as usize);
    let g = geometria(p, fe, fs);
    assert!(g.nv >= 1 && g.nv <= NV_MAX, "nv = {} fuera de [1, 6]", g.nv);
    assert!(p.params.len() >= cout && p.pesos.len() >= cout * g.nv * 16);
    assert!(e.len() >= fe.len() && s.len() >= fs.len());
    assert!(p.pesos.as_ptr() as usize % 16 == 0, "pesos no alineados a 16");
    let relleno = (-p.off_entrada) as i8;
    debug_assert!((-128..=127).contains(&-p.off_entrada));
    // v3: sin la corrección de signo si todos los canales tienen `lo >= zp` (Lema R2); se decide una vez por capa.
    let relu = p.params[..cout].iter().all(|q| sin_correccion(q, p.act.0 as i32));
    let mut offs = [0usize; NV_MAX];
    if g.filas {
        // Scratch alineado a 16: kh filas de l_fila bytes.
        let desplaz = (16 - scratch.as_ptr() as usize % 16) % 16;
        let sc = &mut scratch[desplaz..];
        assert!(sc.len() >= kh * g.l_fila, "scratch insuficiente");
        let sc = &mut sc[..kh * g.l_fila];
        for r in 0..kh {
            for sg in 0..g.nseg {
                offs[r * g.nseg + sg] = r * g.l_fila + 16 * sg;
            }
        }
        for oy in 0..ho {
            let iy0 = (oy * sh) as isize - pt as isize;
            for r in 0..kh {
                copiar_fila(&mut sc[r * g.l_fila..(r + 1) * g.l_fila], e, iy0 + r as isize, fe, pl, g.ancho_rel, relleno);
            }
            let fuente: &[i8] = sc;
            for ox in 0..wo {
                a.cargar(fuente, ox * sw * cin, &offs, g.nv);
                let so = (oy * wo + ox) * cout;
                a.puntos(g.nv, p.pesos, p.params, p.act, relu, &mut s[so..so + cout]);
            }
        }
    } else {
        for sg in 0..g.nseg {
            offs[sg] = 16 * sg;
        }
        let ini_e = e.as_ptr() as usize;
        let fin_e = ini_e + e.len();
        let mut aux = Aux([0; 16 * NV_MAX + 32]);
        // v5: con paso 1 las posiciones son contiguas; las que se pueden leer sin salir de la entrada van por canal de
        // salida ([`super::conv1x1`]), y el resto (bordes) por el recorrido de siempre.
        let npos = ho * wo;
        let (k0, k1) = if (sh, sw) == (1, 1) && conv1x1::admite(g.nv, relu, p.act) {
            let dentro = |k: usize| {
                let d0 = ini_e + k * cin;
                d0 & !15 >= ini_e && ((d0 + 16 * (g.nv - 1)) & !15) + 32 <= fin_e
            };
            let k0 = (0..npos).find(|&k| dentro(k)).unwrap_or(npos);
            let mut k1 = npos;
            while k1 > k0 && !dentro(k1 - 1) {
                k1 -= 1;
            }
            (k0, k1)
        } else {
            (0, 0)
        };
        if k0 < k1 {
            // Con cin = 16·m + 8 (m = 1, 2), parejas de posiciones con cargas alineadas ([`conv1x1::conv1x1_pares`])
            // desde la primera posición alineada a 16; lo que quede a los lados, por la ventana no alineada.
            let (mut a0, mut a1) = (k0, k0);
            // Con pocas posiciones no compensa preparar los pesos desplazados de cada canal (medido en la placa:
            // las 1×1 de 4×4 y 2×2 de WV-Anas-Benalla iban más lentas por parejas).
            if cin % 16 == 8 && (16 + 8..=32 + 8).contains(&cin) && k1 - k0 >= PAREJAS_MIN {
                if let Some(k) = (k0..k1.min(k0 + 16)).find(|&k| (ini_e + k * cin) % 16 == 0) {
                    // La última pareja lee 16 bytes más allá de su segunda posición.
                    let mut np = (k1 - k) / 2;
                    while np > 0 && ini_e + (k + 2 * np) * cin + 16 > fin_e {
                        np -= 1;
                    }
                    (a0, a1) = (k, k + 2 * np);
                }
            }
            #[cfg(all(feature = "pie", target_arch = "xtensa"))]
            // SAFETY: las posiciones `k0 .. k1` cumplen `dentro`: sus bloques alineados (y el siguiente) están dentro de
            // `e`; las parejas `a0 .. a1` empiezan alineadas y su última lectura cabe en `e` (comprobado arriba);
            // `pesos` tiene `cout·nv·16` bytes alineados a 16 y `s`, `npos·cout` (comprobado arriba).
            unsafe {
                if a1 > a0 {
                    conv1x1::conv1x1_pares(e.as_ptr().add(a0 * cin), (a1 - a0) / 2, cin, p.pesos.as_ptr(), p.params,
                                           p.act, relu, s.as_mut_ptr().add(a0 * cout), cout);
                }
                for (b0, b1) in [(k0, a0), (a1, k1)] {
                    if b1 <= b0 {
                        continue;
                    }
                    let e0 = e.as_ptr().add(b0 * cin);
                    if cin == 16 * g.nv && e0 as usize % 16 == 0 {
                        // Entrada alineada: flujo continuo de vectores (la última posición lee 16 bytes más, que
                        // `dentro` también cubre).
                        conv1x1::conv1x1_canales_alineado(e0, b1 - b0, g.nv, p.pesos.as_ptr(), p.params, p.act, relu,
                                                          s.as_mut_ptr().add(b0 * cout), cout)
                    } else {
                        conv1x1::conv1x1_canales(e0, b1 - b0, cin, g.nv, p.pesos.as_ptr(), p.params, p.act, relu,
                                                 s.as_mut_ptr().add(b0 * cout), cout)
                    }
                }
            }
            #[cfg(not(all(feature = "pie", target_arch = "xtensa")))]
            for (b0, b1) in [(k0, a0), (a0, a1), (a1, k1)] {
                if b1 > b0 {
                    conv1x1::conv1x1_canales_modelo(&e[b0 * cin..], b1 - b0, cin, g.nv, p.pesos, p.params, p.act,
                                                    &mut s[b0 * cout..], cout);
                }
            }
        }
        for oy in 0..ho {
            for ox in 0..wo {
                if (k0..k1).contains(&(oy * wo + ox)) {
                    continue;
                }
                let o = ((oy * sh) * fe.w as usize + ox * sw) * cin;
                let d0 = ini_e + o;
                let d_ult = d0 + 16 * (g.nseg - 1);
                if d0 & !15 >= ini_e && (d_ult & !15) + 32 <= fin_e {
                    a.cargar(e, o, &offs, g.nv);
                } else {
                    aux.0[..cin].copy_from_slice(&e[o..o + cin]);
                    a.cargar(&aux.0, 0, &offs, g.nv);
                }
                let so = (oy * wo + ox) * cout;
                a.puntos(g.nv, p.pesos, p.params, p.act, relu, &mut s[so..so + cout]);
            }
        }
    }
}

/// Pesos OHWI `(cout, kh, kw, cin)` → `[oc][fila][segmento][16]` con ceros fuera de `kw·cin` (lo mismo que
/// el generador). `out` debe tener `cout·kh·nseg·16` bytes.
pub fn empaquetar(w: &[i8], cout: usize, kh: usize, kw: usize, cin: usize, out: &mut [i8]) {
    let fila = kw * cin;
    let nseg = fila.div_ceil(16);
    out[..cout * kh * nseg * 16].fill(0);
    for oc in 0..cout {
        for r in 0..kh {
            let src = &w[(oc * kh + r) * fila..(oc * kh + r + 1) * fila];
            let dst = (oc * kh + r) * nseg * 16;
            out[dst..dst + fila].copy_from_slice(src);
        }
    }
}
