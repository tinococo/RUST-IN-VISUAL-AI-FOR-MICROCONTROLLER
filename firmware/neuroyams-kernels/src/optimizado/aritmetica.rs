//! Recuantización rápida de la variante optimizada.
//!
//! **Lema R1 (RDBPOT por suma de media unidad).** Sean `1 <= e <= 31` y `x` con `x + 2^(e-1)` representable en
//! int32. Entonces `RoundingDivideByPOT(x, e) == (x + 2^(e-1) - [x < 0]) >> e` (desplazamiento aritmético).
//!
//! *Demostración.* Sea `x = q*2^e + r` con `0 <= r < 2^e`, de modo que `q = x >> e`. RDBPOT devuelve
//! `q + [r > (2^(e-1) - 1) + [x<0]]` (fixedpoint.h:355-367, véase [`crate::aritmetica::rdbpot`]).
//! Si `x >= 0`: `floor((x + 2^(e-1)) / 2^e) = q + floor((r + 2^(e-1)) / 2^e) = q + [r >= 2^(e-1)]`, que es
//! `q + [r > 2^(e-1) - 1]`. Si `x < 0`: `floor((x + 2^(e-1) - 1) / 2^e) = q + [r + 2^(e-1) - 1 >= 2^e]
//! = q + [r > 2^(e-1)]`. En ambos casos coincide con RDBPOT. ∎ (Prueba exhaustiva en `tests/optimizado.rs`.)
//!
//! **Recuantización por canal.** `recuantizar` = `MBQM(acc, m, -rs) + zp`, con clamp, para `ls = 0`,
//! `1 <= rs <= 31`, `m ∈ [2^30, 2^31)` y `|acc| < 2^30`: SRDHM en forma suelo (Lema 1 de
//! `docs/model-analysis/kernels-esp-nn.md`, exacta salvo `a = b = INT32_MIN`, imposible con `m >= 2^30`) y
//! RDBPOT por el Lema R1 (`|SRDHM| <= |acc| + 1 < 2^30`, así que la suma no desborda).
//! El generador verifica las cuatro condiciones por capa y las escribe en el manifiesto.

/// SRDHM en forma suelo: `(a*b + 2^30) >> 31`. Precondición: `!(a == b == i32::MIN)`.
#[inline(always)]
pub fn srdhm_suelo(a: i32, b: i32) -> i32 {
    (((a as i64) * (b as i64) + (1i64 << 30)) >> 31) as i32
}

/// RDBPOT por el Lema R1. Precondiciones: `1 <= e <= 31` y `x + 2^(e-1)` sin desbordamiento.
#[inline(always)]
pub fn rdbpot_suma(x: i32, e: u32) -> i32 {
    debug_assert!((1..=31).contains(&e));
    (x + (1i32 << (e - 1)) - ((x < 0) as i32)) >> e
}

/// RDBPOT para `0 <= e <= 31` (con `e = 0` es la identidad, como la referencia).
#[inline(always)]
pub fn rdbpot_rapido(x: i32, e: u32) -> i32 {
    if e == 0 { x } else { rdbpot_suma(x, e) }
}

/// `MBQM(acc, m, -rs) + zp` con clamp a `[lo, hi]`, en la forma rápida (precondiciones en el módulo).
#[inline(always)]
pub fn recuantizar(acc: i32, m: i32, rs: u32, zp: i32, lo: i32, hi: i32) -> i8 {
    let y = rdbpot_suma(srdhm_suelo(acc, m), rs) + zp;
    y.max(lo).min(hi) as i8
}
