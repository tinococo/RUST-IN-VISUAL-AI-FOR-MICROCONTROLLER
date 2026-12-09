//! FULLY_CONNECTED por tensor (pesos con zp = 0) con sesgo plegado `b + o_x * sum(w)` y recuantización rápida
//! (O7). Sin relleno, el plegado es la identidad `sum w*(x + o_x) + b = sum w*x + b'` (Lema A: sin desbordamiento).
//! Con `xor_salida`, la QUANTIZE int8 → uint8 posterior (misma escala, Δzp = 128) queda fusionada (O9).

use super::aritmetica::recuantizar;

#[derive(Clone, Copy, Debug)]
pub struct FcOpt<'a> {
    pub mult: i32,
    pub rs: u8,
    pub off_salida: i32,
    pub act: (i8, i8),
    pub sesgo: &'a [i32],
    pub xor_salida: bool,
}

pub fn fc(p: &FcOpt, e: &[i8], w: &[i8], s: &mut [i8], profundidad: usize, salidas: usize) {
    let (lo, hi) = (p.act.0 as i32, p.act.1 as i32);
    let x = &e[..profundidad];
    for oc in 0..salidas {
        let fila = &w[oc * profundidad..(oc + 1) * profundidad];
        let mut acc = 0i32;
        for d in 0..profundidad {
            acc += fila[d] as i32 * x[d] as i32;
        }
        let v = recuantizar(acc + p.sesgo[oc], p.mult, p.rs as u32, p.off_salida, lo, hi);
        s[oc] = if p.xor_salida { v ^ (0x80u8 as i8) } else { v };
    }
}
