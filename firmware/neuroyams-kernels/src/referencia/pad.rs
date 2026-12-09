use crate::Forma;

/// PAD espacial (alto y ancho) de un tensor int8 con un valor constante
/// (en TFLM, `output_zero_point` si no hay `constant_values`: `micro/kernels/pad.cc:61-65`).
/// `pad_hw = [(arriba, abajo), (izquierda, derecha)]`. La salida `fs` debe medir
/// `fe.h + arriba + abajo` por `fe.w + izquierda + derecha`, con igual `n` y `c`.
pub fn pad(fe: Forma, e: &[i8], pad_hw: [(u8, u8); 2], fs: Forma, s: &mut [i8], valor: i8) {
    let top = pad_hw[0].0 as usize;
    let left = pad_hw[1].0 as usize;
    let (in_h, in_w) = (fe.h as usize, fe.w as usize);
    for n in 0..fs.n as usize {
        for y in 0..fs.h as usize {
            let dentro_y = y >= top && y - top < in_h;
            for x in 0..fs.w as usize {
                let dentro = dentro_y && x >= left && x - left < in_w;
                for c in 0..fs.c as usize {
                    s[fs.idx(n, y, x, c)] = if dentro {
                        e[fe.idx(n, y - top, x - left, c)]
                    } else {
                        valor
                    };
                }
            }
        }
    }
}
