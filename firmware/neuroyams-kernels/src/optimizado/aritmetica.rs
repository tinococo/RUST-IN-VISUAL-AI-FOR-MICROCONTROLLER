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

/// Punto cero de salida de un canal, recuperado de sus parámetros ACCX: `zp = (r − 1 − 2^rs) / 2^(rs+1)`
/// (división exacta, porque `r = 1 + 2^rs + zp·2^(rs+1)`).
#[inline(always)]
pub fn zp_de(p: &ParamAccx) -> i32 {
    let rs = p[3] - 1;
    (p[2] - 1 - (1 << rs)) >> (rs + 1)
}

/// ¿Se puede omitir la corrección de signo en este canal? Sí cuando el límite inferior del clamp no está por debajo
/// del punto cero (`lo >= zp`): es el caso de ReLU y ReLU6 (Lema R2).
#[inline(always)]
pub fn sin_correccion(p: &ParamAccx, lo: i32) -> bool {
    lo >= zp_de(p)
}

/// Recuantización ACCX **sin** la corrección de signo: `clamp((u + r) >> sh)`.
///
/// **Lema R2.** Con las precondiciones del Lema 3 y `lo >= zp`, `recuantizar_accx_relu(acc, p, lo, hi) ==
/// recuantizar_accx(acc, p, lo, hi)`.
///
/// *Demostración.* Sea `u` como en el Lema 3. Si `u >= −1`, el término `2·[u < −1]` vale 0 y las dos fórmulas son
/// la misma. Si `u <= −2`: (i) `q = ⌊(u + 1)/2⌋ <= −1`, así que la exacta es `RDBPOT(q, rs) + zp <= zp`, porque
/// RDBPOT de un negativo es `<= 0`; (ii) la omitida es `⌊(u + 1 + 2^rs)/2^(rs+1)⌋ + zp`, con
/// `u + 1 + 2^rs <= 2^rs − 1 < 2^(rs+1)`, así que también es `<= zp`. Las dos son `<= zp <= lo` y el clamp
/// (`max(lo)` y luego `min(hi)`, con `lo <= hi`) devuelve `lo` en ambas. Sin desbordamiento: la suma omite un
/// término, y las cotas del Lema 3 siguen valiendo. ∎ (Prueba exhaustiva en `tests/optimizado_v3.rs`.)
#[inline(always)]
pub fn recuantizar_accx_relu(acc: i32, p: &ParamAccx, lo: i32, hi: i32) -> i8 {
    let t = (acc << 2).wrapping_add(p[0]);
    let u = (((t as i64) * (p[1] as i64)) >> 32) as i32;
    let y = (u + p[2]) >> (p[3] as u32);
    y.max(lo).min(hi) as i8
}

/// La versión que elige la placa según el canal: sin corrección si `lo >= zp` (Lema R2), exacta si no. En el host
/// comprueba además que coincide con [`recuantizar_accx_comprobado`].
#[inline(always)]
pub fn recuantizar_accx_canal(acc: i32, p: &ParamAccx, lo: i32, hi: i32) -> i8 {
    let r = recuantizar_accx_comprobado(acc, p, lo, hi);
    if sin_correccion(p, lo) {
        assert_eq!(recuantizar_accx_relu(acc, p, lo, hi), r, "Lema R2");
    }
    r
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

// ------------------------------------------------------------------------------------------------
// v3: recuantización por canal sobre una tesela de píxeles (parámetros en registros)
// ------------------------------------------------------------------------------------------------

/// Píxeles por tesela de [`recuantizar_tesela`] y [`recuantizar_tesela_v3`].
pub const TESELA: usize = 8;

/// **v4.** Para cada canal `j < params.len()` y píxel `t < accs.len()`:
/// `s[ini + t·paso + j] = recuantizar_accx(accs[t][j], &params[j], act)`.
///
/// Igual que [`recuantizar_tesela_v3`] (canal a canal, parámetros y SAR en registros, Lema R2 con `lo >= zp`), pero
/// el bucle de píxeles procesa **dos salidas intercaladas** por vuelta: las dos cadenas (carga, `addx4`, `mulsh`,
/// suma, desplazamiento, recorte) son independientes, así que cada instrucción no espera al resultado de la
/// anterior (latencia de carga y de `mulsh`). Un píxel suelto al final va por la cadena simple. En el host, la
/// versión comprobada.
#[inline(always)]
pub fn recuantizar_tesela(accs: &[[i32; 16]], params: &[ParamAccx], act: (i8, i8), s: &mut [i8], ini: usize, paso: usize) {
    let (np, n) = (accs.len(), params.len());
    if np == 0 || n == 0 {
        return;
    }
    assert!(n <= 16 && paso >= n && ini + (np - 1) * paso + n <= s.len(), "tesela fuera de la salida");
    let (lo, hi) = (act.0 as i32, act.1 as i32);
    #[cfg(all(feature = "pie", target_arch = "xtensa"))]
    for (j, p) in params.iter().enumerate() {
        // SAFETY: lee `np` acumuladores de la columna `j` de `accs` (paso de 64 bytes) y escribe `np` bytes de `s`
        // con paso `paso`, todos dentro de los tramos (comprobado arriba). Solo usa registros escalares y SAR.
        unsafe {
            let pa = (accs.as_ptr() as *const i32).add(j);
            let o = s.as_mut_ptr().add(ini + j);
            if sin_correccion(p, lo) {
                core::arch::asm!(
                    "ssr {m}",
                    "addi {n}, {n}, -2",
                    "bltz {n}, 3f",
                    "2:",
                    "l32i {t}, {pa}, 0",
                    "l32i {u}, {pa}, 64",
                    "addx4 {t}, {t}, {b4}",
                    "addx4 {u}, {u}, {b4}",
                    "mulsh {t}, {t}, {mu}",
                    "mulsh {u}, {u}, {mu}",
                    "addi {pa}, {pa}, 128",
                    "add {t}, {t}, {rt}",
                    "add {u}, {u}, {rt}",
                    "sra {t}, {t}",
                    "sra {u}, {u}",
                    "max {t}, {t}, {lo}",
                    "max {u}, {u}, {lo}",
                    "min {t}, {t}, {hi}",
                    "min {u}, {u}, {hi}",
                    "s8i {t}, {o}, 0",
                    "add {o}, {o}, {paso}",
                    "s8i {u}, {o}, 0",
                    "add {o}, {o}, {paso}",
                    "addi {n}, {n}, -2",
                    "bgez {n}, 2b",
                    "3:",
                    // n = −1 si queda un píxel suelto, −2 si no.
                    "bbci {n}, 0, 4f",
                    "l32i {t}, {pa}, 0",
                    "addx4 {t}, {t}, {b4}",
                    "mulsh {t}, {t}, {mu}",
                    "add {t}, {t}, {rt}",
                    "sra {t}, {t}",
                    "max {t}, {t}, {lo}",
                    "min {t}, {t}, {hi}",
                    "s8i {t}, {o}, 0",
                    "4:",
                    m = inout(reg) p[3] => _,
                    b4 = in(reg) p[0],
                    mu = in(reg) p[1],
                    rt = in(reg) p[2],
                    lo = in(reg) lo,
                    hi = in(reg) hi,
                    paso = in(reg) paso,
                    pa = inout(reg) pa => _,
                    o = inout(reg) o => _,
                    n = inout(reg) np => _,
                    t = out(reg) _,
                    u = out(reg) _,
                    options(nostack),
                )
            } else {
                core::arch::asm!(
                    "ssr {m}",
                    "addi {n}, {n}, -2",
                    "bltz {n}, 3f",
                    "2:",
                    "l32i {t}, {pa}, 0",
                    "l32i {u}, {pa}, 64",
                    "addx4 {t}, {t}, {b4}",
                    "addx4 {u}, {u}, {b4}",
                    "mulsh {t}, {t}, {mu}",
                    "mulsh {u}, {u}, {mu}",
                    "addi {pa}, {pa}, 128",
                    "addi {m}, {t}, 1",
                    "srai {m}, {m}, 31",
                    "add {t}, {t}, {rt}",
                    "addx2 {t}, {m}, {t}",
                    "addi {m}, {u}, 1",
                    "srai {m}, {m}, 31",
                    "add {u}, {u}, {rt}",
                    "addx2 {u}, {m}, {u}",
                    "sra {t}, {t}",
                    "sra {u}, {u}",
                    "max {t}, {t}, {lo}",
                    "max {u}, {u}, {lo}",
                    "min {t}, {t}, {hi}",
                    "min {u}, {u}, {hi}",
                    "s8i {t}, {o}, 0",
                    "add {o}, {o}, {paso}",
                    "s8i {u}, {o}, 0",
                    "add {o}, {o}, {paso}",
                    "addi {n}, {n}, -2",
                    "bgez {n}, 2b",
                    "3:",
                    // n = −1 si queda un píxel suelto, −2 si no.
                    "bbci {n}, 0, 4f",
                    "l32i {t}, {pa}, 0",
                    "addx4 {t}, {t}, {b4}",
                    "mulsh {t}, {t}, {mu}",
                    "addi {m}, {t}, 1",
                    "srai {m}, {m}, 31",
                    "add {t}, {t}, {rt}",
                    "addx2 {t}, {m}, {t}",
                    "sra {t}, {t}",
                    "max {t}, {t}, {lo}",
                    "min {t}, {t}, {hi}",
                    "s8i {t}, {o}, 0",
                    "4:",
                    m = inout(reg) p[3] => _,
                    b4 = in(reg) p[0],
                    mu = in(reg) p[1],
                    rt = in(reg) p[2],
                    lo = in(reg) lo,
                    hi = in(reg) hi,
                    paso = in(reg) paso,
                    pa = inout(reg) pa => _,
                    o = inout(reg) o => _,
                    n = inout(reg) np => _,
                    t = out(reg) _,
                    u = out(reg) _,
                    options(nostack),
                )
            }
        }
    }
    #[cfg(not(all(feature = "pie", target_arch = "xtensa")))]
    for (j, p) in params.iter().enumerate() {
        for t in 0..np {
            s[ini + t * paso + j] = recuantizar_accx_canal(accs[t][j], p, lo, hi);
        }
    }
}

/// **v3** (se conserva para medirla frente a [`recuantizar_tesela`]). Para cada canal `j < params.len()` y píxel
/// `t < accs.len()`:
/// `s[ini + t·paso + j] = recuantizar_accx(accs[t][j], &params[j], act)`.
///
/// Recorre la tesela **canal a canal**: los cuatro parámetros del canal y SAR se cargan una vez por canal y no una
/// vez por salida, como en [`recuantizar_lote`]. En los canales con `lo >= zp` omite la corrección de signo
/// (Lema R2). En la placa (`pie`) el bucle de píxeles es un `asm!` de 10 instrucciones por salida (12 con la
/// corrección), más el control del bucle; en el host, la versión comprobada.
#[inline(always)]
pub fn recuantizar_tesela_v3(accs: &[[i32; 16]], params: &[ParamAccx], act: (i8, i8), s: &mut [i8], ini: usize, paso: usize) {
    let (np, n) = (accs.len(), params.len());
    if np == 0 || n == 0 {
        return;
    }
    assert!(n <= 16 && paso >= n && ini + (np - 1) * paso + n <= s.len(), "tesela fuera de la salida");
    let (lo, hi) = (act.0 as i32, act.1 as i32);
    #[cfg(all(feature = "pie", target_arch = "xtensa"))]
    for (j, p) in params.iter().enumerate() {
        // SAFETY: lee `np` acumuladores de la columna `j` de `accs` (paso de 64 bytes) y escribe `np` bytes de `s`
        // con paso `paso`, todos dentro de los tramos (comprobado arriba). Solo usa registros escalares y SAR.
        unsafe {
            let pa = (accs.as_ptr() as *const i32).add(j);
            let o = s.as_mut_ptr().add(ini + j);
            if sin_correccion(p, lo) {
                core::arch::asm!(
                    "ssr {sh}",
                    "2:",
                    "l32i {t}, {pa}, 0",
                    "addx4 {t}, {t}, {b4}",
                    "mulsh {t}, {t}, {mu}",
                    "addi {pa}, {pa}, 64",
                    "add {t}, {t}, {rt}",
                    "sra {t}, {t}",
                    "max {t}, {t}, {lo}",
                    "min {t}, {t}, {hi}",
                    "s8i {t}, {o}, 0",
                    "add {o}, {o}, {paso}",
                    "addi {n}, {n}, -1",
                    "bnez {n}, 2b",
                    sh = in(reg) p[3],
                    b4 = in(reg) p[0],
                    mu = in(reg) p[1],
                    rt = in(reg) p[2],
                    lo = in(reg) lo,
                    hi = in(reg) hi,
                    paso = in(reg) paso,
                    pa = inout(reg) pa => _,
                    o = inout(reg) o => _,
                    n = inout(reg) np => _,
                    t = out(reg) _,
                    options(nostack),
                )
            } else {
                core::arch::asm!(
                    "ssr {sh}",
                    "2:",
                    "l32i {t}, {pa}, 0",
                    "addx4 {t}, {t}, {b4}",
                    "mulsh {t}, {t}, {mu}",
                    "addi {pa}, {pa}, 64",
                    "addi {m}, {t}, 1",
                    "srai {m}, {m}, 31",
                    "add {t}, {t}, {rt}",
                    "addx2 {t}, {m}, {t}",
                    "sra {t}, {t}",
                    "max {t}, {t}, {lo}",
                    "min {t}, {t}, {hi}",
                    "s8i {t}, {o}, 0",
                    "add {o}, {o}, {paso}",
                    "addi {n}, {n}, -1",
                    "bnez {n}, 2b",
                    sh = in(reg) p[3],
                    b4 = in(reg) p[0],
                    mu = in(reg) p[1],
                    rt = in(reg) p[2],
                    lo = in(reg) lo,
                    hi = in(reg) hi,
                    paso = in(reg) paso,
                    pa = inout(reg) pa => _,
                    o = inout(reg) o => _,
                    n = inout(reg) np => _,
                    t = out(reg) _,
                    m = out(reg) _,
                    options(nostack),
                )
            }
        }
    }
    #[cfg(not(all(feature = "pie", target_arch = "xtensa")))]
    for (j, p) in params.iter().enumerate() {
        for t in 0..np {
            s[ini + t * paso + j] = recuantizar_accx_canal(accs[t][j], p, lo, hi);
        }
    }
}

// ------------------------------------------------------------------------------------------------
// v5: tesela traspuesta (canal × píxel) y todos los canales en un solo `asm!`
// ------------------------------------------------------------------------------------------------

/// Píxeles por tesela traspuesta de [`recuantizar_tesela_t`].
pub const TESELA_T: usize = 16;

/// Tesela traspuesta: `tt[j][t]` es el acumulador del canal `j` en el píxel `t`.
pub type TeselaT = [[i32; TESELA_T]; 16];

/// Estado de [`recuantizar_tesela_t`] que el `asm!` lee y avanza en memoria (no caben más registros).
#[repr(C)]
#[cfg_attr(not(all(feature = "pie", target_arch = "xtensa")), allow(dead_code))]
struct Marco {
    acc: *const i32,
    out: *mut i8,
    np: i32,
    fin: *const ParamAccx,
}

/// **v5.** Para cada canal `j < params.len()` y píxel `t < np`:
/// `s[ini + t·paso + j] = recuantizar_accx(tt[j][t], &params[j], act)`.
///
/// La tesela está traspuesta, así que los píxeles de un canal son contiguos. Sin activación, con `act = (−128, 127)`
/// (las DEPTHWISE de WV-Anas-Benalla), **todos los canales van en un solo `asm!`**: los parámetros del canal se cargan
/// de `params` con desplazamientos fijos, los punteros de columna se avanzan en un pequeño marco en memoria y el
/// recorte es `clamps 7`. Cada vuelta del bucle de píxeles hace dos salidas intercaladas, con la corrección de
/// signo completa (siempre válida). En la v4 el compilador recargaba de la pila unas 45 instrucciones por canal.
/// Con otra activación, el bucle por canal de la v4 sobre la tesela traspuesta. En el host, la versión comprobada.
#[inline(always)]
pub fn recuantizar_tesela_t(tt: &TeselaT, np: usize, params: &[ParamAccx], act: (i8, i8), s: &mut [i8], ini: usize,
                            paso: usize) {
    let n = params.len();
    if np == 0 || n == 0 {
        return;
    }
    assert!(np <= TESELA_T && n <= 16 && paso >= n && ini + (np - 1) * paso + n <= s.len(), "tesela fuera de la salida");
    let (lo, hi) = (act.0 as i32, act.1 as i32);
    #[cfg(all(feature = "pie", target_arch = "xtensa"))]
    if (lo, hi) == (-128, 127) {
        let mut marco = Marco {
            acc: tt.as_ptr() as *const i32,
            // SAFETY: `ini` está dentro de `s` (comprobado arriba).
            out: unsafe { s.as_mut_ptr().add(ini) },
            np: np as i32,
            // SAFETY: un elemento más allá del final de `params`, solo para comparar.
            fin: unsafe { params.as_ptr().add(n) },
        };
        // SAFETY: lee `n` parámetros de `params` y `np` acumuladores de cada una de las `n` primeras filas de `tt`
        // (paso de fila TESELA_T·4 = 64 bytes); escribe `np` bytes de `s` por canal con paso `paso`, dentro del
        // tramo comprobado arriba; lee y escribe `marco`. Solo usa registros escalares y SAR.
        unsafe {
            core::arch::asm!(
                "1:",
                "l32i {b4}, {pp}, 0",
                "l32i {mu}, {pp}, 4",
                "l32i {rt}, {pp}, 8",
                "l32i {m}, {pp}, 12",
                "ssr {m}",
                "addi {pp}, {pp}, 16",
                "l32i {q}, {cfg}, 0",
                "addi {t}, {q}, 64",
                "s32i {t}, {cfg}, 0",
                "l32i {ob}, {cfg}, 4",
                "addi {t}, {ob}, 1",
                "s32i {t}, {cfg}, 4",
                "l32i {n}, {cfg}, 8",
                "addi {n}, {n}, -2",
                "bltz {n}, 3f",
                "2:",
                "l32i {t}, {q}, 0",
                "l32i {u}, {q}, 4",
                "addx4 {t}, {t}, {b4}",
                "addx4 {u}, {u}, {b4}",
                "mulsh {t}, {t}, {mu}",
                "mulsh {u}, {u}, {mu}",
                "addi {q}, {q}, 8",
                "addi {m}, {t}, 1",
                "srai {m}, {m}, 31",
                "add {t}, {t}, {rt}",
                "addx2 {t}, {m}, {t}",
                "addi {m}, {u}, 1",
                "srai {m}, {m}, 31",
                "add {u}, {u}, {rt}",
                "addx2 {u}, {m}, {u}",
                "sra {t}, {t}",
                "sra {u}, {u}",
                "clamps {t}, {t}, 7",
                "clamps {u}, {u}, 7",
                "s8i {t}, {ob}, 0",
                "add {ob}, {ob}, {paso}",
                "s8i {u}, {ob}, 0",
                "add {ob}, {ob}, {paso}",
                "addi {n}, {n}, -2",
                "bgez {n}, 2b",
                "3:",
                // n = −1 si queda un píxel suelto, −2 si no.
                "bbci {n}, 0, 4f",
                "l32i {t}, {q}, 0",
                "addx4 {t}, {t}, {b4}",
                "mulsh {t}, {t}, {mu}",
                "addi {m}, {t}, 1",
                "srai {m}, {m}, 31",
                "add {t}, {t}, {rt}",
                "addx2 {t}, {m}, {t}",
                "sra {t}, {t}",
                "clamps {t}, {t}, 7",
                "s8i {t}, {ob}, 0",
                "4:",
                "l32i {t}, {cfg}, 12",
                // El cuerpo pasa de 128 bytes: `bne` no llega a 1b; `j` sí.
                "beq {pp}, {t}, 5f",
                "j 1b",
                "5:",
                cfg = in(reg) &mut marco as *mut Marco,
                pp = inout(reg) params.as_ptr() => _,
                paso = in(reg) paso,
                b4 = out(reg) _,
                mu = out(reg) _,
                rt = out(reg) _,
                m = out(reg) _,
                q = out(reg) _,
                ob = out(reg) _,
                n = out(reg) _,
                t = out(reg) _,
                u = out(reg) _,
                options(nostack),
            );
        }
        return;
    }
    #[cfg(all(feature = "pie", target_arch = "xtensa"))]
    for (j, p) in params.iter().enumerate() {
        // SAFETY: lee `np` acumuladores de la fila `j` de `tt` (contiguos) y escribe `np` bytes de `s`
        // con paso `paso`, todos dentro de los tramos (comprobado arriba). Solo usa registros escalares y SAR.
        unsafe {
            let pa = tt[j].as_ptr();
            let o = s.as_mut_ptr().add(ini + j);
            if sin_correccion(p, lo) {
                core::arch::asm!(
                    "ssr {m}",
                    "addi {n}, {n}, -2",
                    "bltz {n}, 3f",
                    "2:",
                    "l32i {t}, {pa}, 0",
                    "l32i {u}, {pa}, 4",
                    "addx4 {t}, {t}, {b4}",
                    "addx4 {u}, {u}, {b4}",
                    "mulsh {t}, {t}, {mu}",
                    "mulsh {u}, {u}, {mu}",
                    "addi {pa}, {pa}, 8",
                    "add {t}, {t}, {rt}",
                    "add {u}, {u}, {rt}",
                    "sra {t}, {t}",
                    "sra {u}, {u}",
                    "max {t}, {t}, {lo}",
                    "max {u}, {u}, {lo}",
                    "min {t}, {t}, {hi}",
                    "min {u}, {u}, {hi}",
                    "s8i {t}, {o}, 0",
                    "add {o}, {o}, {paso}",
                    "s8i {u}, {o}, 0",
                    "add {o}, {o}, {paso}",
                    "addi {n}, {n}, -2",
                    "bgez {n}, 2b",
                    "3:",
                    // n = −1 si queda un píxel suelto, −2 si no.
                    "bbci {n}, 0, 4f",
                    "l32i {t}, {pa}, 0",
                    "addx4 {t}, {t}, {b4}",
                    "mulsh {t}, {t}, {mu}",
                    "add {t}, {t}, {rt}",
                    "sra {t}, {t}",
                    "max {t}, {t}, {lo}",
                    "min {t}, {t}, {hi}",
                    "s8i {t}, {o}, 0",
                    "4:",
                    m = inout(reg) p[3] => _,
                    b4 = in(reg) p[0],
                    mu = in(reg) p[1],
                    rt = in(reg) p[2],
                    lo = in(reg) lo,
                    hi = in(reg) hi,
                    paso = in(reg) paso,
                    pa = inout(reg) pa => _,
                    o = inout(reg) o => _,
                    n = inout(reg) np => _,
                    t = out(reg) _,
                    u = out(reg) _,
                    options(nostack),
                )
            } else {
                core::arch::asm!(
                    "ssr {m}",
                    "addi {n}, {n}, -2",
                    "bltz {n}, 3f",
                    "2:",
                    "l32i {t}, {pa}, 0",
                    "l32i {u}, {pa}, 4",
                    "addx4 {t}, {t}, {b4}",
                    "addx4 {u}, {u}, {b4}",
                    "mulsh {t}, {t}, {mu}",
                    "mulsh {u}, {u}, {mu}",
                    "addi {pa}, {pa}, 8",
                    "addi {m}, {t}, 1",
                    "srai {m}, {m}, 31",
                    "add {t}, {t}, {rt}",
                    "addx2 {t}, {m}, {t}",
                    "addi {m}, {u}, 1",
                    "srai {m}, {m}, 31",
                    "add {u}, {u}, {rt}",
                    "addx2 {u}, {m}, {u}",
                    "sra {t}, {t}",
                    "sra {u}, {u}",
                    "max {t}, {t}, {lo}",
                    "max {u}, {u}, {lo}",
                    "min {t}, {t}, {hi}",
                    "min {u}, {u}, {hi}",
                    "s8i {t}, {o}, 0",
                    "add {o}, {o}, {paso}",
                    "s8i {u}, {o}, 0",
                    "add {o}, {o}, {paso}",
                    "addi {n}, {n}, -2",
                    "bgez {n}, 2b",
                    "3:",
                    // n = −1 si queda un píxel suelto, −2 si no.
                    "bbci {n}, 0, 4f",
                    "l32i {t}, {pa}, 0",
                    "addx4 {t}, {t}, {b4}",
                    "mulsh {t}, {t}, {mu}",
                    "addi {m}, {t}, 1",
                    "srai {m}, {m}, 31",
                    "add {t}, {t}, {rt}",
                    "addx2 {t}, {m}, {t}",
                    "sra {t}, {t}",
                    "max {t}, {t}, {lo}",
                    "min {t}, {t}, {hi}",
                    "s8i {t}, {o}, 0",
                    "4:",
                    m = inout(reg) p[3] => _,
                    b4 = in(reg) p[0],
                    mu = in(reg) p[1],
                    rt = in(reg) p[2],
                    lo = in(reg) lo,
                    hi = in(reg) hi,
                    paso = in(reg) paso,
                    pa = inout(reg) pa => _,
                    o = inout(reg) o => _,
                    n = inout(reg) np => _,
                    t = out(reg) _,
                    u = out(reg) _,
                    options(nostack),
                )
            }
        }
    }
        #[cfg(not(all(feature = "pie", target_arch = "xtensa")))]
    for (j, p) in params.iter().enumerate() {
        for t in 0..np {
            s[ini + t * paso + j] = recuantizar_accx_canal(tt[j][t], p, lo, hi);
        }
    }
}
