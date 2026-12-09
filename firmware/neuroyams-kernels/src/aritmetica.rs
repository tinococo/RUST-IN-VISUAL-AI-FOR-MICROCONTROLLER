//! Aritmética de punto fijo de TFLM, transcrita literalmente.
//!
//! Fuentes (clon `upstream/tflite-micro`, commit `c30ea54c`; rutas bajo
//! `tensorflow/lite/micro/kernels/internal/`). La rama `esp-tflite-micro@131773e6`
//! del firmware del LAB no contiene estas fuentes en `upstream/`: aquí se leen del clon
//! de `tflite-micro`, que define las mismas funciones de referencia.

/// `SaturatingRoundingDoublingHighMul` (fixedpoint.h:327-337), especialización int32.
///
/// Transcripción literal: producto en i64, *nudge* de 2^30 o `1 - 2^30` y división
/// entre 2^31 truncando hacia cero. Satura solo si `a == b == i32::MIN`.
#[inline]
pub fn srdhm(a: i32, b: i32) -> i32 {
    let overflow = a == b && a == i32::MIN; // fixedpoint.h:330
    let ab_64 = (a as i64) * (b as i64); // :333
    let nudge: i32 = if ab_64 >= 0 { 1 << 30 } else { 1 - (1 << 30) }; // :334
    let ab_x2_high32 = ((ab_64 + nudge as i64) / (1i64 << 31)) as i32; // :335-336
    if overflow { i32::MAX } else { ab_x2_high32 } // :337
}

/// `RoundingDivideByPOT` (fixedpoint.h:355-367): división redondeada entre 2^exponente.
/// Exige `0 <= exponente <= 31`.
#[inline]
pub fn rdbpot(x: i32, exponente: i32) -> i32 {
    debug_assert!((0..=31).contains(&exponente)); // fixedpoint.h:357-358
    let mask: i32 = ((1i64 << exponente) - 1) as i32; // :359
    let remainder = x & mask; // :362
    // MaskIfLessThan(x, 0) & 1 == 1 si x < 0                           // :363-364
    let threshold = (mask >> 1) + ((x < 0) as i32);
    // MaskIfGreaterThan(remainder, threshold) & 1                      // :365-366
    (x >> exponente) + ((remainder > threshold) as i32)
}

/// `MultiplyByQuantizedMultiplier` de doble redondeo, variante int32
/// (common.cc:79-87, la de la compilación sin `TFLITE_SINGLE_ROUNDING`).
/// `shift` en [-31, 7]; `x * 2^ls` envuelve en 32 bits como en C.
#[inline]
pub fn mbqm(x: i32, mult: i32, shift: i32) -> i32 {
    let left_shift = if shift > 0 { shift } else { 0 }; // :82
    let right_shift = if shift > 0 { 0 } else { -shift }; // :83
    rdbpot(
        srdhm(x.wrapping_mul(1i32.wrapping_shl(left_shift as u32)), mult), // :84-85
        right_shift,                                                       // :86
    )
}

/// `MultiplyByQuantizedMultiplierSmallerThanOneExp` (common.h:390-394, rama sin
/// `TFLITE_SINGLE_ROUNDING`): `RDBPOT(SRDHM(x, m), -shift)`, con `shift <= 0`.
#[inline]
pub fn mbqm_menor_que_uno(x: i32, mult: i32, shift: i32) -> i32 {
    rdbpot(srdhm(x, mult), -shift)
}

/// `MultiplyByQuantizedMultiplierGreaterThanOne` (common.h:396-400):
/// `SRDHM(x * 2^left_shift, m)` con `left_shift >= 0`; el producto envuelve en 32 bits.
#[inline]
pub fn mbqm_mayor_que_uno(x: i32, mult: i32, shift: i32) -> i32 {
    srdhm(x.wrapping_mul(1i32.wrapping_shl(shift as u32)), mult)
}

/// Forma «suelo» de SRDHM (Lema 1 de `docs/model-analysis/kernels-esp-nn.md`):
/// `(a*b + 2^30) >> 31`. Es idéntica a [`srdhm`] salvo en `a == b == i32::MIN`,
/// caso que se excluye por precondición (no se comprueba en tiempo de ejecución).
///
/// Para `ab >= 0` coincide con la división truncada con nudge `2^30`; para `ab < 0`,
/// `ceil((ab + 1 - 2^30) / 2^31) == floor((ab + 2^30) / 2^31)`.
#[inline]
pub fn srdhm_suelo(a: i32, b: i32) -> i32 {
    debug_assert!(!(a == i32::MIN && b == i32::MIN));
    (((a as i64) * (b as i64) + (1i64 << 30)) >> 31) as i32
}
