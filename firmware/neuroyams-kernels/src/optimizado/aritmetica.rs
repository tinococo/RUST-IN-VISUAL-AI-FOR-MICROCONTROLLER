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

// ------------------------------------------------------------------------------------------------
// v2: recuantización «ACCX» con parámetros por canal precalculados
// ------------------------------------------------------------------------------------------------

/// Parámetros por canal de la recuantización ACCX: `[b4, m, r, sh]` con `b4 = 4·b'`,
/// `r = 1 + 2^rs + zp·2^(rs+1)` y `sh = rs + 1` (`b'` es el sesgo plegado y `zp` el punto cero de salida).
pub type ParamAccx = [i32; 4];

/// Precalcula los parámetros ACCX de un canal.
///
/// Precondiciones (las verifica el generador por capa y se comprueban aquí): `1 <= rs <= 21`,
/// `m ∈ [2^30, 2^31)`, `|b'| < 2^29` y `zp ∈ [-128, 127]`.
pub fn param_accx(b_plegado: i32, m: i32, rs: u32, zp: i32) -> ParamAccx {
    assert!((1..=21).contains(&rs), "rs fuera de [1, 21]: {rs}");
    assert!(m >= 1 << 30, "multiplicador fuera de [2^30, 2^31): {m}");
    assert!((-(1 << 29)..(1 << 29)).contains(&b_plegado), "|b'| >= 2^29: {b_plegado}");
    assert!((-128..=127).contains(&zp), "zp fuera de int8: {zp}");
    [4 * b_plegado, m, 1 + (1 << rs) + (zp << (rs + 1)), rs as i32 + 1]
}

/// `MBQM(acc + b', m, -rs) + zp` con clamp a `[lo, hi]`, en la forma ACCX de ESP-NN.
///
/// **Lema 3 de la Fase I** (`docs/model-analysis/kernels-esp-nn.md`, `esp_nn_conv_s8_1x1_accx_esp32s3.c:58-68`).
/// Sean `x = acc + b'` con `|x| < 2^29`, `m ∈ [2^30, 2^31)`, `1 <= rs <= 21` y `|zp| <= 128`, y sea
/// `u = mulsh(4x, m) = ⌊x·m / 2^30⌋`. Entonces
/// `MBQM(x, m, -rs) + zp = (u + 1 + 2^rs - 2·[u < -1] + zp·2^(rs+1)) >> (rs + 1)`.
///
/// *Demostración.* Por el Lema 1, `SRDHM(x, m) = ⌊(x·m + 2^30) / 2^31⌋ = ⌊(x·m/2^30 + 1) / 2⌋`, y para todo real
/// `a`, `⌊(a + 1)/2⌋ = ⌊(⌊a⌋ + 1)/2⌋`; luego `q := SRDHM(x, m) = ⌊(u + 1)/2⌋` y `[q < 0] = [u < -1]`. Por el Lema
/// R1 (o el Lema 2), `RDBPOT(q, rs) + zp = ⌊(q + c) / 2^rs⌋` con `c = 2^(rs-1) - [q < 0] + zp·2^rs`, y para enteros
/// `⌊(⌊a/2⌋ + c) / 2^k⌋ = ⌊(a + 2c) / 2^(k+1)⌋`, que con `a = u + 1` da la fórmula. Sin desbordamiento: `|4x| < 2^31`,
/// `|u| < 2^30`, `2^rs <= 2^21` y `|zp|·2^(rs+1) <= 2^29`, así que toda suma intermedia está en `(-2^31, 2^31)`. ∎
///
/// `acc` es el acumulador **sin** sesgo; `p` viene de [`param_accx`]. Es la misma secuencia que el `asm!` de
/// [`super::accx::Pie::puntos`]: `addx4`, `mulsh`, `addi`, `srai 31`, `add`, `addx2`, `ssr` + `sra`, `max`, `min`.
#[inline(always)]
pub fn recuantizar_accx(acc: i32, p: &ParamAccx, lo: i32, hi: i32) -> i8 {
    let t = (acc << 2).wrapping_add(p[0]);
    let u = (((t as i64) * (p[1] as i64)) >> 32) as i32;
    let neg = (u + 1) >> 31;
    let y = (u + p[2] + 2 * neg) >> (p[3] as u32);
    y.max(lo).min(hi) as i8
}

/// Versión con comprobación de cada precondición y de cada operación de 32 bits (la usa el modelo portable).
pub fn recuantizar_accx_comprobado(acc: i32, p: &ParamAccx, lo: i32, hi: i32) -> i8 {
    let x4 = (acc as i64) * 4 + p[0] as i64;
    assert!((-(1i64 << 31)..(1i64 << 31)).contains(&x4) && x4 % 4 == 0, "4x fuera de int32: {x4}");
    assert!((x4 / 4).abs() < 1 << 29, "|acc + b'| >= 2^29");
    let u = (x4 * p[1] as i64) >> 32;
    let neg = (u + 1) >> 31;
    let suma = u + p[2] as i64 + 2 * neg;
    assert!((-(1i64 << 31)..(1i64 << 31)).contains(&suma), "suma de redondeo fuera de int32");
    assert!((2..=22).contains(&p[3]), "sh fuera de [2, 22]");
    let y = (suma >> p[3]) as i32;
    let r = y.max(lo).min(hi) as i8;
    debug_assert_eq!(r, recuantizar_accx(acc, p, lo, hi));
    r
}

/// `s[k] = recuantizar_accx(accs[k], &params[k], act)` para `k < s.len()`.
///
/// En la placa (`pie`) es un bucle `asm!` con la misma secuencia escalar que [`super::accx::Pie::puntos`]
/// (21 instrucciones por salida, sin comprobaciones de límites); en el host, la versión comprobada.
#[inline(always)]
pub fn recuantizar_lote(accs: &[i32], params: &[ParamAccx], act: (i8, i8), s: &mut [i8]) {
    let n = s.len();
    assert!(accs.len() >= n && params.len() >= n);
    #[cfg(all(feature = "pie", target_arch = "xtensa"))]
    {
        if n == 0 {
            return;
        }
        let (lo, hi) = (act.0 as i32, act.1 as i32);
        // SAFETY: lee `n` acumuladores y `n` parámetros y escribe `n` bytes de `s` (comprobado arriba). Solo
        // usa registros escalares y SAR, este último dentro del bloque.
        unsafe {
            core::arch::asm!(
                "2:",
                "l32i {t}, {pa}, 0",
                "l32i {b4}, {pp}, 0",
                "l32i {mu}, {pp}, 4",
                "l32i {rt}, {pp}, 8",
                "l32i {sh}, {pp}, 12",
                "addx4 {t}, {t}, {b4}",
                "mulsh {t}, {t}, {mu}",
                "addi {m}, {t}, 1",
                "srai {m}, {m}, 31",
                "add {t}, {t}, {rt}",
                "addx2 {t}, {m}, {t}",
                "ssr {sh}",
                "sra {t}, {t}",
                "max {t}, {t}, {lo}",
                "min {t}, {t}, {hi}",
                "s8i {t}, {o}, 0",
                "addi {o}, {o}, 1",
                "addi {pa}, {pa}, 4",
                "addi {pp}, {pp}, 16",
                "addi {n}, {n}, -1",
                "bnez {n}, 2b",
                pa = inout(reg) accs.as_ptr() => _,
                pp = inout(reg) params.as_ptr() => _,
                o = inout(reg) s.as_mut_ptr() => _,
                n = inout(reg) n => _,
                lo = in(reg) lo,
                hi = in(reg) hi,
                b4 = out(reg) _,
                mu = out(reg) _,
                rt = out(reg) _,
                sh = out(reg) _,
                t = out(reg) _,
                m = out(reg) _,
                options(nostack),
            )
        }
    }
    #[cfg(not(all(feature = "pie", target_arch = "xtensa")))]
    for k in 0..n {
        s[k] = recuantizar_accx_comprobado(accs[k], &params[k], act.0 as i32, act.1 as i32);
    }
}
