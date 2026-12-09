use crate::aritmetica::mbqm;

/// `same_scale` de `Requantize` (`internal/reference/requantize.h:34-35`).
#[inline]
fn misma_escala(mult: i32, shift: i32) -> bool {
    mult == 1 << 30 && shift == 1
}

/// QUANTIZE uint8 -> int8. Transcribe `reference_ops::Requantize`
/// (`internal/reference/requantize.h:28-63`): con misma escala y `zp_e - zp_s == 128` basta
/// `x ^ 0x80` (:44-50); en otro caso, `MBQM(x - zp_e) + zp_s` con clamp (:55-62).
pub fn requantize_u8_s8(e: &[u8], s: &mut [i8], mult: i32, shift: i32, zp_e: i32, zp_s: i32) {
    if misma_escala(mult, shift) && zp_e - zp_s == 128 {
        for i in 0..s.len() {
            s[i] = (e[i] ^ 0x80) as i8;
        }
        return;
    }
    for i in 0..s.len() {
        let entrada = e[i] as i32 - zp_e;
        let salida = mbqm(entrada, mult, shift).wrapping_add(zp_s);
        s[i] = salida.min(i8::MAX as i32).max(i8::MIN as i32) as i8;
    }
}

/// QUANTIZE int8 -> uint8 (misma función de referencia, camino rápido con `zp_e - zp_s == -128`).
pub fn requantize_s8_u8(e: &[i8], s: &mut [u8], mult: i32, shift: i32, zp_e: i32, zp_s: i32) {
    if misma_escala(mult, shift) && zp_e - zp_s == -128 {
        for i in 0..s.len() {
            s[i] = (e[i] as u8) ^ 0x80;
        }
        return;
    }
    for i in 0..s.len() {
        let entrada = e[i] as i32 - zp_e;
        let salida = mbqm(entrada, mult, shift).wrapping_add(zp_s);
        s[i] = salida.min(u8::MAX as i32).max(0) as u8;
    }
}
