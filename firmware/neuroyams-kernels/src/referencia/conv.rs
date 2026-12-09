use crate::aritmetica::mbqm;
use crate::{Conv, Forma};

/// CONV_2D int8 por canal. Transcribe `reference_integer_ops::ConvPerChannel`
/// (`integer_ops/conv.h:27-137`). Pesos en disposición OHWI; `b` es el sesgo por canal
/// de salida (si está vacío, no se suma). Los taps fuera de la imagen se omiten
/// (`conv.h:81-92`, `is_point_inside_image`).
pub fn conv2d(
    p: &Conv,
    fe: Forma,
    e: &[i8],
    fw: Forma,
    w: &[i8],
    b: &[i32],
    fs: Forma,
    s: &mut [i8],
) {
    let (stride_h, stride_w) = (p.stride.0 as i32, p.stride.1 as i32);
    let (dil_h, dil_w) = (p.dilatacion.0 as i32, p.dilatacion.1 as i32);
    let (pad_h, pad_w) = (p.pad.0 as i32, p.pad.1 as i32);
    let (act_min, act_max) = (p.act.0 as i32, p.act.1 as i32);
    let input_depth = fe.c as usize;
    let output_depth = fs.c as usize;
    let filter_input_depth = fw.c as usize;
    let groups = input_depth / filter_input_depth; // conv.h:61
    let filters_per_group = output_depth / groups; // conv.h:64
    let (in_h, in_w) = (fe.h as i32, fe.w as i32);
    for batch in 0..fs.n as usize {
        for out_y in 0..fs.h as usize {
            let in_y_origin = (out_y as i32) * stride_h - pad_h;
            for out_x in 0..fs.w as usize {
                let in_x_origin = (out_x as i32) * stride_w - pad_w;
                for out_channel in 0..output_depth {
                    let group = out_channel / filters_per_group;
                    let mut acc: i32 = 0;
                    for filter_y in 0..fw.h as usize {
                        let in_y = in_y_origin + dil_h * filter_y as i32;
                        for filter_x in 0..fw.w as usize {
                            let in_x = in_x_origin + dil_w * filter_x as i32;
                            // Relleno de ceros omitiendo la zona fuera de la imagen.
                            if in_x < 0 || in_x >= in_w || in_y < 0 || in_y >= in_h {
                                continue;
                            }
                            for in_channel in 0..filter_input_depth {
                                let input_val = e[fe.idx(
                                    batch,
                                    in_y as usize,
                                    in_x as usize,
                                    in_channel + group * filter_input_depth,
                                )] as i32;
                                let filter_val =
                                    w[fw.idx(out_channel, filter_y, filter_x, in_channel)] as i32;
                                acc = acc.wrapping_add(filter_val * (input_val + p.off_entrada));
                            }
                        }
                    }
                    if !b.is_empty() {
                        acc = acc.wrapping_add(b[out_channel]);
                    }
                    acc = mbqm(acc, p.mult[out_channel], p.shift[out_channel] as i32);
                    acc = acc.wrapping_add(p.off_salida);
                    acc = acc.max(act_min);
                    acc = acc.min(act_max);
                    s[fs.idx(batch, out_y, out_x, out_channel)] = acc as i8;
                }
            }
        }
    }
}
