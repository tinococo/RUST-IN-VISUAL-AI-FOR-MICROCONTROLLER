use crate::Fc;
use crate::aritmetica::mbqm;

/// FULLY_CONNECTED int8 con cuantización por tensor y `filter_offset = 0`.
/// Transcribe `reference_integer_ops::FullyConnected` (`integer_ops/fully_connected.h:137-180`).
/// `w` es `[salidas][profundidad]`; el número de lotes es `e.len() / profundidad`.
pub fn fully_connected(
    p: &Fc,
    e: &[i8],
    w: &[i8],
    b: &[i32],
    s: &mut [i8],
    profundidad: usize,
    salidas: usize,
) {
    let (act_min, act_max) = (p.act.0 as i32, p.act.1 as i32);
    let lotes = e.len() / profundidad;
    for bt in 0..lotes {
        for out_c in 0..salidas {
            let mut acc: i32 = 0;
            for d in 0..profundidad {
                let input_val = e[bt * profundidad + d] as i32;
                let filter_val = w[out_c * profundidad + d] as i32;
                acc = acc.wrapping_add(filter_val * (input_val + p.off_entrada));
            }
            if !b.is_empty() {
                acc = acc.wrapping_add(b[out_c]);
            }
            let mut acc_scaled = mbqm(acc, p.mult, p.shift as i32);
            acc_scaled = acc_scaled.wrapping_add(p.off_salida);
            acc_scaled = acc_scaled.max(act_min);
            acc_scaled = acc_scaled.min(act_max);
            s[out_c + salidas * bt] = acc_scaled as i8;
        }
    }
}
