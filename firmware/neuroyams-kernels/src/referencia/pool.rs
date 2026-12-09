use crate::{Forma, Pool};

/// MAX_POOL_2D int8. Transcribe `reference_integer_ops::MaxPool`
/// (`integer_ops/pooling.h:87-142`): máximo de la ventana recortada a la imagen y
/// clamp de activación.
pub fn max_pool(p: &Pool, fe: Forma, e: &[i8], fs: Forma, s: &mut [i8]) {
    let (win_h, win_w) = (p.ventana.0 as i32, p.ventana.1 as i32);
    let (stride_h, stride_w) = (p.stride.0 as i32, p.stride.1 as i32);
    let (pad_h, pad_w) = (p.pad.0 as i32, p.pad.1 as i32);
    let (in_h, in_w) = (fe.h as i32, fe.w as i32);
    for batch in 0..fs.n as usize {
        for out_y in 0..fs.h as usize {
            for out_x in 0..fs.w as usize {
                for channel in 0..fs.c as usize {
                    let in_x_origin = (out_x as i32) * stride_w - pad_w;
                    let in_y_origin = (out_y as i32) * stride_h - pad_h;
                    // Región del filtro recortada para que quepa en la entrada.
                    let filter_x_start = (-in_x_origin).max(0);
                    let filter_x_end = win_w.min(in_w - in_x_origin);
                    let filter_y_start = (-in_y_origin).max(0);
                    let filter_y_end = win_h.min(in_h - in_y_origin);
                    let mut max = i8::MIN;
                    for filter_y in filter_y_start..filter_y_end {
                        for filter_x in filter_x_start..filter_x_end {
                            let in_x = (in_x_origin + filter_x) as usize;
                            let in_y = (in_y_origin + filter_y) as usize;
                            max = max.max(e[fe.idx(batch, in_y, in_x, channel)]);
                        }
                    }
                    max = max.max(p.act.0);
                    max = max.min(p.act.1);
                    s[fs.idx(batch, out_y, out_x, channel)] = max;
                }
            }
        }
    }
}
