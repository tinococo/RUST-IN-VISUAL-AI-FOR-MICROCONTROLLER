//! Pruebas unitarias pequeñas por kernel, con casos calculados a mano.
//! La comparación por modelo frente a TFLite la hace el PT1.4.

use neuroyams_kernels::referencia::*;
use neuroyams_kernels::*;

/// Multiplicador y shift de una escala efectiva de 1,0 (0,5 * 2^1).
const M1: i32 = 1 << 30;
const S1: i8 = 1;

fn f(n: u16, h: u16, w: u16, c: u16) -> Forma {
    Forma { n, h, w, c }
}

fn conv_base<'a>(mult: &'a [i32], shift: &'a [i8]) -> Conv<'a> {
    Conv {
        stride: (1, 1),
        dilatacion: (1, 1),
        pad: (0, 0),
        off_entrada: 0,
        off_salida: 0,
        act: (-128, 127),
        mult,
        shift,
    }
}

#[test]
fn conv_1x1_identidad() {
    let (m, s) = ([M1], [S1]);
    let p = conv_base(&m, &s);
    let e = [5i8, -7, 100, -128];
    let mut sal = [0i8; 4];
    conv2d(&p, f(1, 2, 2, 1), &e, f(1, 1, 1, 1), &[1], &[0], f(1, 2, 2, 1), &mut sal);
    assert_eq!(sal, e);
}

#[test]
fn conv_3x3_same_con_padding_suma_la_ventana() {
    // Entrada 3x3 de unos, pesos 3x3 de unos, pad 1: esquinas 4, bordes 6, centro 9.
    let (m, s) = ([M1], [S1]);
    let mut p = conv_base(&m, &s);
    p.pad = (1, 1);
    let e = [1i8; 9];
    let w = [1i8; 9];
    let mut sal = [0i8; 9];
    conv2d(&p, f(1, 3, 3, 1), &e, f(1, 3, 3, 1), &w, &[0], f(1, 3, 3, 1), &mut sal);
    assert_eq!(sal, [4, 6, 4, 6, 9, 6, 4, 6, 4]);
}

#[test]
fn conv_offset_sesgo_activacion_y_saturacion() {
    let (m, s) = ([M1], [S1]);
    let mut p = conv_base(&m, &s);
    // off_entrada = 128 (zp de entrada -128): x=-128 -> 0, x=-127 -> 1.
    p.off_entrada = 128;
    p.off_salida = -10;
    let e = [-128i8, -127, 127];
    let mut sal = [0i8; 3];
    // Peso 2, sesgo 5: acc = 2*(x+128)+5 = 5, 7, 515; salida = acc - 10 = -5, -3, 505.
    p.act = (-128, 127);
    conv2d(&p, f(1, 1, 3, 1), &e, f(1, 1, 1, 1), &[2], &[5], f(1, 1, 3, 1), &mut sal);
    assert_eq!(sal, [-5, -3, 127]); // el tercero satura a 127
    // RELU (0, 127): los negativos suben a 0.
    p.act = (0, 127);
    conv2d(&p, f(1, 1, 3, 1), &e, f(1, 1, 1, 1), &[2], &[5], f(1, 1, 3, 1), &mut sal);
    assert_eq!(sal, [0, 0, 127]);
}

#[test]
fn conv_stride_2_y_canales_de_salida() {
    // Dos canales de salida con pesos 1 y -1 sobre una entrada 1x4x4x1, stride 2, ventana 1x1.
    let (m, s) = ([M1, M1], [S1, S1]);
    let mut p = conv_base(&m, &s);
    p.stride = (2, 2);
    let e: [i8; 16] = core::array::from_fn(|i| i as i8);
    let w = [1i8, -1];
    let mut sal = [0i8; 8];
    conv2d(&p, f(1, 4, 4, 1), &e, f(2, 1, 1, 1), &w, &[0, 0], f(1, 2, 2, 2), &mut sal);
    // Posiciones muestreadas: 0, 2, 8, 10.
    assert_eq!(sal, [0, 0, 2, -2, 8, -8, 10, -10]);
}

#[test]
fn depthwise_multiplicador_de_profundidad_2() {
    // 1 canal de entrada, dm = 2, filtro 1x1 con pesos [3, -2]: salida canal0 = 3x, canal1 = -2x.
    let (m, s) = ([M1, M1], [S1, S1]);
    let p = conv_base(&m, &s);
    let e = [4i8, -5];
    let mut sal = [0i8; 4];
    depthwise(&p, 2, f(1, 1, 2, 1), &e, f(1, 1, 1, 2), &[3, -2], &[0, 0], f(1, 1, 2, 2), &mut sal);
    assert_eq!(sal, [12, -8, -15, 10]);
}

#[test]
fn depthwise_3x3_same_en_dos_canales() {
    let (m, s) = ([M1, M1], [S1, S1]);
    let mut p = conv_base(&m, &s);
    p.pad = (1, 1);
    // Entrada 2x2x2: canal 0 = unos, canal 1 = doses. Pesos 3x3 todos 1.
    let e = [1i8, 2, 1, 2, 1, 2, 1, 2];
    let w = [1i8; 18];
    let mut sal = [0i8; 8];
    depthwise(&p, 1, f(1, 2, 2, 2), &e, f(1, 3, 3, 2), &w, &[0, 0], f(1, 2, 2, 2), &mut sal);
    // Cada salida ve las 4 posiciones de la imagen 2x2.
    assert_eq!(sal, [4, 8, 4, 8, 4, 8, 4, 8]);
}

#[test]
fn fully_connected_producto_punto_y_activacion() {
    let p = Fc { off_entrada: 0, off_salida: 0, act: (0, 127), mult: M1, shift: S1 };
    let e = [1i8, 2, 3];
    let w = [1i8, 1, 1, -1, -1, -1];
    let mut sal = [0i8; 2];
    fully_connected(&p, &e, &w, &[10, 0], &mut sal, 3, 2);
    assert_eq!(sal, [16, 0]); // 6+10; -6 -> RELU -> 0
}

#[test]
fn max_pool_2x2_stride_2() {
    let p = Pool { ventana: (2, 2), stride: (2, 2), pad: (0, 0), act: (-128, 127) };
    // 4x4x1
    let e: [i8; 16] = [1, 2, 5, 6, 3, 4, 7, 8, -1, -2, 0, 0, -3, -4, 0, 9];
    let mut sal = [0i8; 4];
    max_pool(&p, f(1, 4, 4, 1), &e, f(1, 2, 2, 1), &mut sal);
    assert_eq!(sal, [4, 8, -1, 9]);
    // Activación (0, 127): el máximo negativo sube a 0.
    let p2 = Pool { act: (0, 127), ..p };
    max_pool(&p2, f(1, 4, 4, 1), &e, f(1, 2, 2, 1), &mut sal);
    assert_eq!(sal, [4, 8, 0, 9]);
}

#[test]
fn max_pool_con_padding_recorta_la_ventana() {
    // Ventana 2x2, stride 2, pad 1 sobre 1x1: la única salida ve solo el elemento real.
    let p = Pool { ventana: (2, 2), stride: (2, 2), pad: (1, 1), act: (-128, 127) };
    let mut sal = [0i8; 1];
    max_pool(&p, f(1, 1, 1, 1), &[-100], f(1, 1, 1, 1), &mut sal);
    assert_eq!(sal, [-100]);
}

#[test]
fn mean_hw_redondea_la_media() {
    // 2x2x1 con [1,2,3,4], escala efectiva 1,0: media 2,5 -> 3.
    let p = Mean { zp_entrada: 0, zp_salida: 0, mult: M1, shift: S1 as i32 };
    let mut sal = [0i8; 1];
    mean_hw(&p, f(1, 2, 2, 1), &[1, 2, 3, 4], &mut sal);
    assert_eq!(sal, [3]);
    // Con zp_entrada = -128: [-127,-126,-125,-124] equivale a [1,2,3,4] + (-128).
    let p = Mean { zp_entrada: -128, zp_salida: -128, mult: M1, shift: S1 as i32 };
    mean_hw(&p, f(1, 2, 2, 1), &[-127, -126, -125, -124], &mut sal);
    assert_eq!(sal, [-125]); // 3 + (-128)
}

#[test]
fn mean_hw_dos_canales_y_lotes() {
    let p = Mean { zp_entrada: 0, zp_salida: 0, mult: M1, shift: S1 as i32 };
    // n = 2 lotes, 1x2x2 canales; media por canal.
    let e = [10i8, 20, 30, 40, -10, -20, -30, -40]; // lote0: ch0 {10,30}, ch1 {20,40}
    let mut sal = [0i8; 4];
    mean_hw(&p, f(2, 1, 2, 2), &e, &mut sal);
    assert_eq!(sal, [20, 30, -20, -30]);
}

#[test]
fn add_misma_escala_suma_y_satura() {
    // s1 = s2 = s_out: m1 = m2 = 2^30 con shift 0 (x 0,5); salida m = 2^30, shift -18.
    let p = Add {
        off1: 0, off2: 0, off_salida: 0, left_shift: 20,
        m1: M1, s1: 0, m2: M1, s2: 0, mo: M1, so: -18, act: (-128, 127),
    };
    let mut sal = [0i8; 4];
    add(&p, &[3, 100, -100, 0], &[4, 100, -100, 0], &mut sal);
    assert_eq!(sal, [7, 127, -128, 0]);
    // RELU: negativos a 0.
    let p2 = Add { act: (0, 127), ..p };
    add(&p2, &[3, 100, -100, 0], &[4, 100, -100, 0], &mut sal);
    assert_eq!(sal, [7, 127, 0, 0]);
}

#[test]
fn pad_rellena_con_el_valor() {
    let e = [1i8, 2, 3, 4]; // 1x2x2x1
    let mut sal = [0i8; 16]; // 1x4x4x1 con pad (1,1) en ambos ejes
    pad(f(1, 2, 2, 1), &e, [(1, 1), (1, 1)], f(1, 4, 4, 1), &mut sal, -128);
    assert_eq!(
        sal,
        [-128, -128, -128, -128, -128, 1, 2, -128, -128, 3, 4, -128, -128, -128, -128, -128]
    );
    // Relleno asimétrico (arriba 0, abajo 1, izquierda 2, derecha 0).
    let mut sal2 = [0i8; 12]; // 1x3x4x1
    pad(f(1, 2, 2, 1), &e, [(0, 1), (2, 0)], f(1, 3, 4, 1), &mut sal2, 9);
    assert_eq!(sal2, [9, 9, 1, 2, 9, 9, 3, 4, 9, 9, 9, 9]);
}

#[test]
fn requantize_xor_y_camino_general() {
    let mut s8 = [0i8; 4];
    requantize_u8_s8(&[0, 1, 128, 255], &mut s8, M1, 1, 0, -128);
    assert_eq!(s8, [-128, -127, 0, 127]);
    let mut u8s = [0u8; 4];
    requantize_s8_u8(&[-128, -127, 0, 127], &mut u8s, M1, 1, -128, 0);
    assert_eq!(u8s, [0, 1, 128, 255]);
    // Camino general: escala 0,5 (mult 2^30, shift 0), zp 0 -> 10: 100*0,5+10 = 60; 255 -> 137 satura a 127.
    requantize_u8_s8(&[100, 255, 0, 1], &mut s8, M1, 0, 0, 10);
    assert_eq!(s8, [60, 127, 10, 11]); // 1*0,5 = 0,5 -> 1 (redondeo hacia afuera)
    // int8 -> uint8 con saturación inferior en 0.
    requantize_s8_u8(&[-100, 100], &mut u8s[..2], M1, 0, 0, 0);
    assert_eq!(&u8s[..2], &[0, 50]);
}

#[test]
fn softmax_dos_clases() {
    // Escala de entrada 1/16: real = 2^26 / 16 = 2^22 = 0,5 * 2^23 -> mult 2^30, left_shift 23.
    let p = Softmax { mult_entrada: M1, left_shift_entrada: 23, diff_min: -255 };
    let mut sal = [0i8; 2];
    softmax(&p, 1, 2, &[10, 10], &mut sal);
    assert_eq!(sal, [0, 0]); // 0,5 * 256 - 128
    // Diferencia grande: la clase dominante tiende a 127 y la otra a -128.
    softmax(&p, 1, 2, &[100, -100], &mut sal);
    assert_eq!(sal, [127, -128]);
    // Simetría y monotonía: softmax([a,b]) coincide con la logística de (a-b)/16.
    softmax(&p, 1, 2, &[16, 0], &mut sal); // d = 16 -> exp(1): p = 0,731 -> 187,1 - 128
    assert!((sal[0] as i32 - 59).abs() <= 1, "{sal:?}");
    assert!((sal[1] as i32 - (-59 - 1)).abs() <= 2, "{sal:?}");
    // Varias filas.
    let mut s4 = [0i8; 4];
    softmax(&p, 2, 2, &[10, 10, 0, 100], &mut s4);
    assert_eq!(&s4[..2], &[0, 0]);
    assert_eq!(&s4[2..], &[-128, 127]);
}
