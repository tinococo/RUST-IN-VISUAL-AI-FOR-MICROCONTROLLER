//! SOFTMAX de 2 clases por tabla (O1), con la QUANTIZE int8 → uint8 final fusionada (O9).
//!
//! **Lema T.** En `referencia::softmax` con profundidad 2, cada salida depende solo de `diff = x_k - max`
//! (softmax.h:70-145): la suma de exponenciales usa los dos `diff` y la salida `k` usa su propio `diff`. Con
//! `d = |x_0 - x_1| ∈ [0, 255]`, los `diff` son `0` (el máximo) y `-d` (el otro). Por tanto la salida es
//! `(T[d][0], T[d][1])` si `x_0 >= x_1` y `(T[d][1], T[d][0])` en otro caso, donde `T[d]` = salida para
//! `(max, otro)`. La tabla la genera el generador; su igualdad con la referencia se prueba **exhaustivamente**
//! en los 2^16 pares `(x_0, x_1)` (`tests/optimizado.rs` y `neuroyams-modelos-aot/tests/optimizada.rs`).
//! La QUANTIZE posterior (misma escala, Δzp = 128) es `^ 0x80` [F: requantize.h:32-50]: la tabla guarda ya uint8.

/// SOFTMAX [1,2] → uint8 por tabla `[d] = (salida del máximo, salida del otro)`.
#[inline]
pub fn softmax2_u8(tabla: &[[u8; 2]; 256], e: &[i8], s: &mut [u8]) {
    let (a, b) = (e[0] as i32, e[1] as i32);
    let t = tabla[(a - b).unsigned_abs() as usize];
    if a >= b {
        s[0] = t[0];
        s[1] = t[1];
    } else {
        s[0] = t[1];
        s[1] = t[0];
    }
}
