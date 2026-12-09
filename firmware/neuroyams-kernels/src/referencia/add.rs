use crate::Add;
use crate::aritmetica::mbqm_menor_que_uno;

/// ADD int8 sin broadcast. Transcribe `reference_integer_ops::AddFunc` y `Add`
/// (`integer_ops/add.h:106-123` y `:136-146`).
pub fn add(p: &Add, a: &[i8], b: &[i8], s: &mut [i8]) {
    let (act_min, act_max) = (p.act.0 as i32, p.act.1 as i32);
    let factor = 1i32.wrapping_shl(p.left_shift as u32);
    for i in 0..s.len() {
        let input1_val = p.off1 + a[i] as i32;
        let input2_val = p.off2 + b[i] as i32;
        let shifted1 = input1_val.wrapping_mul(factor);
        let shifted2 = input2_val.wrapping_mul(factor);
        let scaled1 = mbqm_menor_que_uno(shifted1, p.m1, p.s1);
        let scaled2 = mbqm_menor_que_uno(shifted2, p.m2, p.s2);
        let raw_sum = scaled1.wrapping_add(scaled2);
        let raw_output =
            mbqm_menor_que_uno(raw_sum, p.mo, p.so).wrapping_add(p.off_salida);
        s[i] = raw_output.max(act_min).min(act_max) as i8;
    }
}
