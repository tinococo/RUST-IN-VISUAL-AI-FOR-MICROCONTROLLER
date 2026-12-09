//! QUANTIZE uint8 ↔ int8 con misma escala y Δzp = ±128 (O9): `out = in ^ 0x80` [F: requantize.h:32-50],
//! aplicado a palabras de 32 bits (`^ 0x80808080` es el mismo xor en cada byte, sin interacción entre bytes).

use super::{escribir_u32, leer_u32};

/// `s[i] = e[i] ^ 0x80` para todo `i`. Usa palabras si ambos tramos están alineados a 4.
pub fn xor80(e: &[i8], s: &mut [i8]) {
    let n = s.len();
    assert!(e.len() >= n);
    let mut i = 0;
    if e.as_ptr() as usize % 4 == 0 && s.as_ptr() as usize % 4 == 0 {
        while i + 4 <= n {
            escribir_u32(s, i, leer_u32(e, i) ^ 0x8080_8080);
            i += 4;
        }
    }
    while i < n {
        s[i] = e[i] ^ (0x80u8 as i8);
        i += 1;
    }
}
