use crate::aritmetica::mbqm;
use crate::{Forma, Mean};

/// `(mult << shift) / n` truncando hacia cero, calculado sin división de 64 bits
/// (en Xtensa, `i64 / i64` llamaría a `__divdi3`). Equivale a
/// `static_cast<int32_t>((int64_t)mult << shift) / n)` de `reduce.h:442-444` para
/// `shift <= 32` y `n < 2^31`; el cociente se trunca a 32 bits como en C.
/// División binaria larga bit a bit sobre la magnitud, con el signo aplicado al final.
fn mult_entre_n(mult: i32, shift: u32, n: u32) -> i32 {
    debug_assert!(shift <= 32 && n >= 1 && n < (1 << 31));
    let magnitud = mult.unsigned_abs();
    let mut resto: u32 = 0;
    let mut cociente: u32 = 0;
    // Bits del numerador, del más al menos significativo: los 32 de `magnitud` y
    // `shift` ceros. El resto siempre es < n < 2^31, así que `resto << 1 | bit` cabe en u32.
    for i in 0..(32 + shift) {
        let bit = if i < 32 { (magnitud >> (31 - i)) & 1 } else { 0 };
        resto = (resto << 1) | bit;
        cociente <<= 1;
        if resto >= n {
            resto -= n;
            cociente |= 1;
        }
    }
    let q = cociente as i32;
    if mult < 0 { q.wrapping_neg() } else { q }
}

/// MEAN int8 sobre los ejes [1, 2] (alto y ancho), con `keep_dims = 0`: la salida
/// es `[n, c]`. Transcribe `QuantizedMeanOrSum` (`internal/reference/reduce.h:368-461`)
/// con acumulador int32:
/// - `shift' = min(63 - clz(n), 32, 31 + shift)` y `mult' = (mult << shift') / n` (:431-445);
/// - `shifted_sum = suma - zp_entrada * n`, `MBQM(shifted_sum, mult', shift - shift') + zp_salida`,
///   con clamp a int8 (:447-457).
pub fn mean_hw(p: &Mean, fe: Forma, e: &[i8], s: &mut [i8]) {
    let n_elem = fe.h as u32 * fe.w as u32;
    let mut shift_n = n_elem.ilog2() as i32; // 63 - clz(n)
    shift_n = shift_n.min(32);
    shift_n = shift_n.min(31 + p.shift);
    debug_assert!(shift_n >= 0);
    let mult = mult_entre_n(p.mult, shift_n as u32, n_elem);
    let shift = p.shift - shift_n;
    let zp_por_n = p.zp_entrada.wrapping_mul(n_elem as i32);
    for batch in 0..fe.n as usize {
        for c in 0..fe.c as usize {
            let mut suma: i32 = 0;
            for y in 0..fe.h as usize {
                for x in 0..fe.w as usize {
                    suma = suma.wrapping_add(e[fe.idx(batch, y, x, c)] as i32);
                }
            }
            let shifted_sum = suma.wrapping_sub(zp_por_n);
            let salida = mbqm(shifted_sum, mult, shift).wrapping_add(p.zp_salida);
            s[batch * fe.c as usize + c] =
                salida.min(i8::MAX as i32).max(i8::MIN as i32) as i8;
        }
    }
}

#[cfg(test)]
mod pruebas {
    use super::mult_entre_n;

    #[test]
    fn division_sin_i64_coincide_con_i64() {
        for &mult in &[0, 1, 1 << 30, (1 << 30) + 12345, i32::MAX, -(1 << 30), i32::MIN] {
            for shift in 0..=32u32 {
                for &n in &[1u32, 2, 3, 7, 9, 36, 64, 100, 2304, 2500, 65535, (1 << 31) - 1] {
                    let esperado = (((mult as i64) << shift) / n as i64) as i32;
                    // `(mult as i64) << 32` con mult negativo grande no desborda i64.
                    assert_eq!(mult_entre_n(mult, shift, n), esperado, "{mult} {shift} {n}");
                }
            }
        }
    }
}
