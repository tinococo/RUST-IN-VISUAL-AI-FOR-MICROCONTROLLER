//! SOFTMAX int8 -> int8 (`internal/reference/softmax.h:70-145`) y la aritmética
//! `FixedPoint<int32_t, k>` de `internal/fixedpoint.h` que usa.
//!
//! Los valores se manejan como enteros crudos (`raw`); el número de bits enteros
//! se indica en el nombre de cada función (F0, F2, F5...).

use crate::Softmax;
use crate::aritmetica::{mbqm_mayor_que_uno, rdbpot, srdhm};

/// `SaturatingRoundingMultiplyByPOT<exponente>` (fixedpoint.h:376-418):
/// exponente > 0: desplazamiento a la izquierda saturante (:384-407);
/// exponente < 0: `RoundingDivideByPOT(x, -exponente)` (:409-413).
fn srmbpot(x: i32, exponente: i32) -> i32 {
    if exponente > 0 {
        let threshold = (1i32 << (31 - exponente)) - 1; // fixedpoint.h:395
        if x > threshold {
            i32::MAX
        } else if x < -threshold {
            i32::MIN
        } else {
            x.wrapping_shl(exponente as u32)
        }
    } else if exponente < 0 {
        rdbpot(x, -exponente)
    } else {
        x
    }
}

/// `RoundingHalfSum` int32 (fixedpoint.h:234-241).
fn rounding_half_sum(a: i32, b: i32) -> i32 {
    let sum = a as i64 + b as i64;
    let sign: i64 = if sum >= 0 { 1 } else { -1 };
    ((sum + sign) / 2) as i32
}

/// `exp_on_interval_between_negative_one_quarter_and_0_excl` (fixedpoint.h:709-733), F0 -> F0.
fn exp_intervalo(a: i32) -> i32 {
    const CONSTANT_TERM: i32 = 1895147668; // exp(-1/8)
    const CONSTANT_1_OVER_3: i32 = 715827883;
    // 1/8 en F0 es 1 << 28 (:722).
    let x = a.wrapping_add(1 << 28);
    let x2 = srdhm(x, x);
    let x3 = srdhm(x2, x);
    let x4 = srdhm(x2, x2);
    let x4_over_4 = srmbpot(x4, -2);
    let x4_over_24_plus_x3_over_6_plus_x2_over_2 = srmbpot(
        srdhm(x4_over_4.wrapping_add(x3), CONSTANT_1_OVER_3).wrapping_add(x2),
        -1,
    );
    CONSTANT_TERM.wrapping_add(srdhm(
        CONSTANT_TERM,
        x.wrapping_add(x4_over_24_plus_x3_over_6_plus_x2_over_2),
    ))
}

/// `exp_on_negative_values` (fixedpoint.h:735-782) con entrada F5 y salida F0.
fn exp_negativos_f5(a: i32) -> i32 {
    // kFractionalBits = 26, kOneQuarter = 1 << 24 (:741-745).
    let one_quarter: i32 = 1 << 24;
    let mask = one_quarter - 1;
    let a_mod_quarter_minus_one_quarter = (a & mask).wrapping_sub(one_quarter);
    let mut result = exp_intervalo(srmbpot(a_mod_quarter_minus_one_quarter, 5)); // Rescale<0>
    let remainder = a_mod_quarter_minus_one_quarter.wrapping_sub(a);
    // Barrel shifter (:749-767); con kIntegerBits = 5 se aplican los siete.
    const BARREL: [(i32, i32); 7] = [
        (-2, 1672461947),
        (-1, 1302514674),
        (0, 790015084),
        (1, 290630308),
        (2, 39332535),
        (3, 720401),
        (4, 242),
    ];
    for &(exponente, multiplicador) in BARREL.iter() {
        if remainder & (1 << (26 + exponente)) != 0 {
            result = srdhm(result, multiplicador);
        }
    }
    // kIntegerBits > 5 es falso: no hay recorte inferior (:770-777).
    if a == 0 {
        result = i32::MAX; // F0::One() (:780)
    }
    result
}

/// `one_over_one_plus_x_for_x_in_0_1` (fixedpoint.h:831-853), F0 -> F0.
fn uno_entre_uno_mas_x(a: i32) -> i32 {
    const UNO_F2: i32 = 1 << 29; // F2::One()
    let half_denominator = rounding_half_sum(a, i32::MAX); // F0::One() = i32::MAX
    let mut x = 1515870810i32.wrapping_add(srdhm(half_denominator, -1010580540));
    for _ in 0..3 {
        let half_denominator_times_x = srdhm(half_denominator, x);
        let one_minus_half_denominator_times_x = UNO_F2.wrapping_sub(half_denominator_times_x);
        x = x.wrapping_add(srmbpot(srdhm(x, one_minus_half_denominator_times_x), 2)); // Rescale<2>
    }
    srmbpot(x, 1) // Rescale<0>(ExactMulByPot<-1>(x))
}

/// `GetReciprocal(x, x_integer_digits = 12, &num_bits_over_unit)` (common.h:968-982).
fn reciproco(x: i32) -> (i32, i32) {
    let headroom_plus_one = (x as u32).leading_zeros();
    let num_bits_over_unit = 12 - headroom_plus_one as i32;
    let shifted_sum_minus_one = (x as u32)
        .wrapping_shl(headroom_plus_one)
        .wrapping_sub(1u32 << 31) as i32;
    (uno_entre_uno_mas_x(shifted_sum_minus_one), num_bits_over_unit)
}

/// SOFTMAX int8 con salida int8 sobre la última dimensión.
/// `e` y `s` miden `filas * profundidad`. Transcribe `reference_ops::Softmax`
/// (`softmax.h:70-145`) con `kScaledDiffIntegerBits = 5` y `kAccumulationIntegerBits = 12`.
pub fn softmax(p: &Softmax, filas: usize, profundidad: usize, e: &[i8], s: &mut [i8]) {
    for i in 0..filas {
        let fila = &e[i * profundidad..(i + 1) * profundidad];
        let mut max_in_row = i8::MIN;
        for &v in fila {
            max_in_row = max_in_row.max(v);
        }

        let mut sum_of_exps: i32 = 0; // FixedPointAccum::Zero()
        for &v in fila {
            let input_diff = v as i32 - max_in_row as i32;
            if input_diff >= p.diff_min {
                let input_diff_rescaled =
                    mbqm_mayor_que_uno(input_diff, p.mult_entrada, p.left_shift_entrada);
                // Rescale<12>(exp F0) = RDBPOT(x, 12)
                sum_of_exps = sum_of_exps
                    .wrapping_add(srmbpot(exp_negativos_f5(input_diff_rescaled), -12));
            }
        }

        let (shifted_scale, num_bits_over_unit) = reciproco(sum_of_exps);
        let exponent = num_bits_over_unit + 31 - 8; // sizeof(int8_t) * 8
        debug_assert!((0..=31).contains(&exponent)); // TFLITE_CHECK (softmax.h:116)

        let destino = &mut s[i * profundidad..(i + 1) * profundidad];
        for (k, &v) in fila.iter().enumerate() {
            let input_diff = v as i32 - max_in_row as i32;
            destino[k] = if input_diff >= p.diff_min {
                let input_diff_rescaled =
                    mbqm_mayor_que_uno(input_diff, p.mult_entrada, p.left_shift_entrada);
                let exp_in_0 = exp_negativos_f5(input_diff_rescaled);
                let unsat_output = rdbpot(srdhm(shifted_scale, exp_in_0), exponent);
                let shifted_output = unsat_output.wrapping_add(i8::MIN as i32);
                shifted_output.min(i8::MAX as i32).max(i8::MIN as i32) as i8
            } else {
                i8::MIN
            };
        }
    }
}
