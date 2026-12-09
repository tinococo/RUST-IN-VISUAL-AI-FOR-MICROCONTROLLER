//! MAX_POOL_2D 2×2, paso 2, VALID, en SWAR de 32 bits (O2).
//!
//! **Lema S (máximo con signo de 4 bytes).** Para `a, b` de 4 bytes con signo, sea `ua = a ^ H`, `ub = b ^ H`
//! con `H = 0x80808080` (lleva el orden con signo al orden sin signo en cada byte) y `L = 0x7F7F7F7F`.
//! `d = (ua | H) - (ub & L)` no tiene préstamo entre bytes, porque cada byte de `ua | H` es `>= 0x80 > ` el de
//! `ub & L`; el bit 7 de cada byte de `d` vale `[ua_i & 0x7F >= ub_i & 0x7F]`. Entonces el bit 7 de
//! `ge = (ua & !ub) | (!(ua ^ ub) & d)` vale `[ua_i >= ub_i] = [a_i >= b_i]` (si los bits altos difieren decide
//! el alto; si coinciden, el resto). `msk = (ge >> 7 & 0x01010101) * 0xFF` no tiene acarreos y vale `0xFF` en los
//! bytes con `a_i >= b_i`, así que `(a & msk) | (b & !msk)` es el máximo por byte. ∎ Prueba exhaustiva por
//! carril (2^16 pares en cada uno de los 4 carriles, con vecinos extremos) en `tests/optimizado.rs`.
//!
//! El máximo es exacto en cualquier orden, como en `referencia::max_pool` con la ventana dentro de la imagen
//! (VALID). Precondiciones (las verifica el generador): ventana y paso 2×2, VALID, rango de activación
//! completo `[-128, 127]`, `2C % 4 == 0`, `(W*C) % 4 == 0`, `C <= 8` y la entrada alineada a 4.

use super::leer_u32;
use crate::Forma;

/// Máximo con signo por byte de dos palabras (Lema S).
#[inline(always)]
pub fn max_s8x4(a: u32, b: u32) -> u32 {
    const H: u32 = 0x8080_8080;
    const L: u32 = 0x7F7F_7F7F;
    let (ua, ub) = (a ^ H, b ^ H);
    let d = (ua | H).wrapping_sub(ub & L);
    let ge = ((ua & !ub) | (!(ua ^ ub) & d)) & H;
    let msk = (ge >> 7).wrapping_mul(0xFF);
    (a & msk) | (b & !msk)
}

/// MAX_POOL 2×2/2 VALID en SWAR. Escribe todos los elementos de `s`.
pub fn max_pool_2x2(fe: Forma, e: &[i8], fs: Forma, s: &mut [i8]) {
    let (c, w) = (fe.c as usize, fe.w as usize);
    assert!(fe.n == 1 && fs.n == 1 && fs.c == fe.c);
    assert!(c <= 8 && (2 * c) % 4 == 0 && (w * c) % 4 == 0 && e.as_ptr() as usize % 4 == 0);
    assert!(2 * fs.h as usize <= fe.h as usize && 2 * fs.w as usize <= w);
    let palabras = 2 * c / 4;
    let mut v = [0u8; 20];
    for oy in 0..fs.h as usize {
        for ox in 0..fs.w as usize {
            let o0 = (2 * oy * w + 2 * ox) * c;
            let o1 = o0 + w * c;
            // Máximo vertical de los dos píxeles de cada fila (2C bytes).
            for k in 0..palabras {
                let m = max_s8x4(leer_u32(e, o0 + 4 * k), leer_u32(e, o1 + 4 * k));
                v[4 * k..4 * k + 4].copy_from_slice(&m.to_le_bytes());
            }
            // Máximo horizontal: bytes [0, C) frente a [C, 2C).
            let so = (oy * fs.w as usize + ox) * c;
            let mut i = 0;
            while i < c {
                let a = u32::from_le_bytes([v[i], v[i + 1], v[i + 2], v[i + 3]]);
                let b = u32::from_le_bytes([v[c + i], v[c + i + 1], v[c + i + 2], v[c + i + 3]]);
                let m = max_s8x4(a, b).to_le_bytes();
                let n = (c - i).min(4);
                for k in 0..n {
                    s[so + i + k] = m[k] as i8;
                }
                i += 4;
            }
        }
    }
}
