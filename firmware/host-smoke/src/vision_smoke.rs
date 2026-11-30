use microflow::{buffer::Buffer2D, model};

include!("../generated/fixtures.rs");

#[model("generated/model.tflite")]
struct Classifier;

// Ejecuta el mismo modelo para cualquier entrada INT8 ya preprocesada.
pub fn predict(input: &[i8; 2352]) -> [f32; 8] {
    let input = Buffer2D::<i8, 1, 2352>::from_row_slice(input);
    let output = Classifier::predict_quantized(input);
    core::array::from_fn(|i| output[i])
}

// Comparación de logits dequantizados con referencia INT8 de TFLite.
pub fn run(index: usize) -> ([f32; 8], [i8; 8], bool) {
    let actual = predict(&INPUTS[index]);
    let expected = EXPECTED[index];
    let mut ok = true;
    for i in 0..8 {
        let ref_float = OUTPUT_SCALE * (i32::from(expected[i]) - OUTPUT_ZERO) as f32;
        ok &= actual[i].is_finite() && (actual[i] - ref_float).abs() <= 2.0001 * OUTPUT_SCALE;
    }
    let mut a = 0;
    let mut b = 0;
    for i in 1..8 {
        if actual[i] > actual[a] { a = i; }
        if expected[i] > expected[b] { b = i; }
    }
    (actual, expected, ok && a == b)
}
