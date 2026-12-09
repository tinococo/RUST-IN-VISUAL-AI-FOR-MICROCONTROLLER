use crate::aritmetica::mbqm;
use crate::{Conv, Forma};

/// DEPTHWISE_CONV_2D int8 por canal. Transcribe `DepthwiseConvPerChannel`
/// (`integer_ops/depthwise_conv.h:25-123`). Pesos en disposición 1HWC con
/// `C = fe.c * dm`; el canal de salida es `m + ic * dm`.
pub fn depthwise(
    p: &Conv,
    dm: u16,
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
    let depth_multiplier = dm as usize;
    let (in_h, in_w) = (fe.h as i32, fe.w as i32);
    for batch in 0..fs.n as usize {
        for out_y in 0..fs.h as usize {
            for out_x in 0..fs.w as usize {
                for in_channel in 0..fe.c as usize {
                    for m in 0..depth_multiplier {
                        let output_channel = m + in_channel * depth_multiplier;
                        let in_x_origin = (out_x as i32) * stride_w - pad_w;
                        let in_y_origin = (out_y as i32) * stride_h - pad_h;
                        let mut acc: i32 = 0;
                        for filter_y in 0..fw.h as usize {
                            for filter_x in 0..fw.w as usize {
                                let in_x = in_x_origin + dil_w * filter_x as i32;
                                let in_y = in_y_origin + dil_h * filter_y as i32;
                                // Relleno de ceros omitiendo la zona fuera de la imagen.
                                if in_x >= 0 && in_x < in_w && in_y >= 0 && in_y < in_h {
                                    let input_val =
                                        e[fe.idx(batch, in_y as usize, in_x as usize, in_channel)]
                                            as i32;
                                    let filter_val =
                                        w[fw.idx(0, filter_y, filter_x, output_channel)] as i32;
                                    acc = acc
                                        .wrapping_add(filter_val * (input_val + p.off_entrada));
                                }
                            }
                        }
                        if !b.is_empty() {
                            acc = acc.wrapping_add(b[output_channel]);
                        }
                        acc = mbqm(acc, p.mult[output_channel], p.shift[output_channel] as i32);
                        acc = acc.wrapping_add(p.off_salida);
                        acc = acc.max(act_min);
                        acc = acc.min(act_max);
                        s[fs.idx(batch, out_y, out_x, output_channel)] = acc as i8;
                    }
                }
            }
        }
    }
}
