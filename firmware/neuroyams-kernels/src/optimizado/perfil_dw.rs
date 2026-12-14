//! Medición por etapas del DEPTHWISE con anillo ([`super::dw_anillo`]) en la placa (v4).
//!
//! Para tres formas de las capas DEPTHWISE de WV-Anas-Benalla (5×5, sin activación) ejecuta el kernel completo
//! (recuantización v4 intercalada y v3) y cada etapa por separado ([`super::dw_anillo::etapas`]): copia de filas,
//! MAC + volcado, desempaquetado y recuantización, más el recorrido vacío. Cada medida es el mínimo de
//! `repeticiones` ejecuciones con el reloj que da el llamador (CCOUNT en la placa). Antes de medir comprueba que la
//! salida con la v4 y con la v3 es bit a bit la de [`crate::referencia::depthwise`].
//!
//! Los datos son aleatorios (semilla fija): el tiempo de estos kernels no depende de los valores.

use super::aritmetica::param_accx;
use super::autoprueba::{Rng, Tomador, parametros_canal_v2, plegar_sesgo, rellenar};
use super::dw_anillo::{self, DwAnillo, MacAnillo, dw_anillo_etapas, etapas};
use crate::{Conv, Forma, referencia};

/// Forma de una capa DEPTHWISE cuadrada con relleno SAME.
#[derive(Clone, Copy, Debug)]
pub struct CapaDw {
    pub nombre: &'static str,
    /// Lado de la entrada.
    pub lado: usize,
    pub canales: usize,
    pub k: usize,
    pub stride: usize,
}

/// Pasos 2, 6 y 8 del grafo de WV-Anas-Benalla (índices de `por_paso.csv`).
pub const CAPAS: [CapaDw; 3] = [
    CapaDw { nombre: "anas-p2-25x25x24-s1", lado: 25, canales: 24, k: 5, stride: 1 },
    CapaDw { nombre: "anas-p6-25x25x24-s2", lado: 25, canales: 24, k: 5, stride: 2 },
    CapaDw { nombre: "anas-p8-13x13x48-s1", lado: 13, canales: 48, k: 5, stride: 1 },
];

/// Variantes medidas: nombre y máscara de [`etapas`].
pub const VARIANTES: [(&str, u8); 8] = [
    ("total-v4", etapas::TODO),
    ("total-v3", etapas::TODO_V3),
    ("vacio", 0),
    ("filas", etapas::FILAS),
    ("mac", etapas::MAC),
    ("mac+desemp", etapas::MAC | etapas::DESEMP),
    ("recuant-v4", etapas::RECUANT),
    ("recuant-v3", etapas::RECUANT_V3),
];

/// Una medida: capa, variante, ciclos (mínimo) y salidas de la capa.
#[derive(Clone, Copy, Debug)]
pub struct Medida {
    pub capa: &'static str,
    pub variante: &'static str,
    pub ciclos: u32,
    pub salidas: u32,
}

/// (entrada, pad inicial, salida) en una dimensión con SAME.
fn same(lado: usize, k: usize, s: usize) -> (usize, usize) {
    let sal = lado.div_ceil(s);
    let total = ((sal - 1) * s + k).saturating_sub(lado);
    (total / 2, sal)
}

#[allow(clippy::too_many_arguments)]
fn ejecutar<C: MacAnillo>(c: &mut C, mascara: u8, p: &DwAnillo, fe: Forma, x: &[i8], fs: Forma, s: &mut [i8],
                          sc: &mut [i8]) {
    match mascara {
        etapas::TODO => dw_anillo_etapas::<C, { etapas::TODO }>(c, p, fe, x, fs, s, sc),
        etapas::TODO_V3 => dw_anillo_etapas::<C, { etapas::TODO_V3 }>(c, p, fe, x, fs, s, sc),
        0 => dw_anillo_etapas::<C, 0>(c, p, fe, x, fs, s, sc),
        etapas::FILAS => dw_anillo_etapas::<C, { etapas::FILAS }>(c, p, fe, x, fs, s, sc),
        etapas::MAC => dw_anillo_etapas::<C, { etapas::MAC }>(c, p, fe, x, fs, s, sc),
        m if m == etapas::MAC | etapas::DESEMP => {
            dw_anillo_etapas::<C, { etapas::MAC | etapas::DESEMP }>(c, p, fe, x, fs, s, sc)
        }
        etapas::RECUANT => dw_anillo_etapas::<C, { etapas::RECUANT }>(c, p, fe, x, fs, s, sc),
        etapas::RECUANT_V3 => dw_anillo_etapas::<C, { etapas::RECUANT_V3 }>(c, p, fe, x, fs, s, sc),
        _ => unreachable!("máscara sin variante"),
    }
}

/// Mide las [`VARIANTES`] en las [`CAPAS`] y llama a `informar` con cada medida. Devuelve `Some(true)` si las
/// salidas v4 y v3 coinciden con la referencia en todas las capas, `None` si `trabajo` no alcanza.
pub fn perfilar<C: MacAnillo>(c: &mut C, reloj: fn() -> u32, trabajo: &mut [u8], repeticiones: u32,
                              mut informar: impl FnMut(Medida)) -> Option<bool> {
    let mut rng = Rng(0x0D3A_5EED);
    let mut igual = true;
    for capa in CAPAS {
        let (k, st, ch) = (capa.k, capa.stride, capa.canales);
        let (pad, sal) = same(capa.lado, k, st);
        let tomas = k * k;
        let fe = Forma { n: 1, h: capa.lado as u16, w: capa.lado as u16, c: ch as u16 };
        let fs = Forma { n: 1, h: sal as u16, w: sal as u16, c: ch as u16 };
        let mut t = Tomador { resto: &mut *trabajo };
        let x = t.i8s(fe.len(), 16)?;
        let wr = t.i8s(tomas * ch, 4)?;
        let wp = t.i8s(tomas * ch.div_ceil(16) * 16, 16)?;
        let (b, bp, mult) = (t.i32s(ch)?, t.i32s(ch)?, t.i32s(ch)?);
        let pk = t.i32s(4 * ch)?;
        let shift = t.i8s(ch, 1)?;
        let (sr, so) = (t.i8s(fs.len(), 4)?, t.i8s(fs.len(), 4)?);
        rellenar(&mut rng, x, 3);
        rellenar(&mut rng, wr, 3);
        parametros_canal_v2(&mut rng, ch, mult, shift, b);
        let o_x = -(rng.rango(-128, 127) as i32);
        // Sin activación, como las DEPTHWISE del modelo: lo = −128 < zp, la recuantización lleva la corrección.
        let zp_s = rng.rango(-127, 127) as i32;
        let act = (-128i8, 127i8);
        let pr = Conv {
            stride: (st as u8, st as u8), dilatacion: (1, 1), pad: (pad as u8, pad as u8),
            off_entrada: o_x, off_salida: zp_s, act, mult, shift,
        };
        let fw = Forma { n: 1, h: k as u16, w: k as u16, c: ch as u16 };
        referencia::depthwise(&pr, 1, fe, x, fw, wr, b, fs, sr);
        dw_anillo::empaquetar_pesos(wr, tomas, ch, wp);
        plegar_sesgo(b, wr, o_x, ch, tomas, 1, ch, bp)?;
        // SAFETY: vista de `pk` como `[[i32; 4]]` (misma disposición, alineación de i32).
        let params = unsafe { core::slice::from_raw_parts_mut(pk.as_mut_ptr() as *mut [i32; 4], ch) };
        for k2 in 0..ch {
            params[k2] = param_accx(bp[k2], mult[k2], (-shift[k2]) as u32, zp_s);
        }
        let po = DwAnillo { kernel: (k as u8, k as u8), stride: (st as u8, st as u8), pad: (pad as u8, pad as u8),
                            off_entrada: o_x, act, params, pesos: wp };
        let sc = t.i8s(dw_anillo::bytes_scratch(&po, fe, fs), 16)?;
        for m in [etapas::TODO, etapas::TODO_V3] {
            so.fill(0x55);
            ejecutar(c, m, &po, fe, x, fs, so, sc);
            igual &= so == sr;
        }
        for (nombre, m) in VARIANTES {
            let mut min = u32::MAX;
            for _ in 0..repeticiones.max(1) {
                let t0 = reloj();
                ejecutar(c, m, &po, fe, x, fs, so, sc);
                let dt = reloj().wrapping_sub(t0);
                min = min.min(dt);
            }
            informar(Medida { capa: capa.nombre, variante: nombre, ciclos: min, salidas: fs.len() as u32 });
        }
    }
    Some(igual)
}
