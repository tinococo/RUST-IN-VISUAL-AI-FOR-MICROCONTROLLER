//! ADD int8 sin broadcast por tablas (O8).
//!
//! En `referencia::add`, `scaled_i = MBQM<1((x_i + off_i) * 2^20, m_i, s_i)` depende solo del byte `x_i`: el
//! generador lo tabula (256 valores por entrada, con la transcripción literal de SRDHM y RDBPOT). La salida es
//! `MBQM<1(t1[a] + t2[b], m_o, s_o) + zp`, con clamp, en la forma rápida: SRDHM suelo (exacta porque
//! `m_o ∈ [2^30, 2^31)`) y RDBPOT por el Lema R1 (`|t1| + |t2| < 2^29`). Igualdad **exhaustiva** con la
//! referencia en los 2^16 pares `(a, b)` de cada ADD del modelo (`tests/optimizada.rs` de los modelos).

use super::aritmetica::{rdbpot_rapido, srdhm_suelo};

#[derive(Clone, Copy, Debug)]
pub struct AddOpt<'a> {
    /// `t1[x as u8]` = entrada 1 escalada.
    pub t1: &'a [i32; 256],
    pub t2: &'a [i32; 256],
    pub mo: i32,
    /// `-s_o`, en `[0, 31]`.
    pub rs_o: u8,
    pub off_salida: i32,
    pub act: (i8, i8),
}

pub fn add(p: &AddOpt, a: &[i8], b: &[i8], s: &mut [i8]) {
    let (lo, hi) = (p.act.0 as i32, p.act.1 as i32);
    let n = s.len();
    let (a, b) = (&a[..n], &b[..n]);
    for i in 0..n {
        let raw = p.t1[a[i] as u8 as usize] + p.t2[b[i] as u8 as usize];
        let y = rdbpot_rapido(srdhm_suelo(raw, p.mo), p.rs_o as u32) + p.off_salida;
        s[i] = y.max(lo).min(hi) as i8;
    }
}
