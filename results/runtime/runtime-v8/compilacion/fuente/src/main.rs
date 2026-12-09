use tract_onnx::prelude::*;
use std::fs;
use std::time::Instant;

const ATOL: f32 = 1e-4;
const RTOL: f32 = 1e-3;

// Lectura de valores float32 little-endian.
fn read_f32(path: &str) -> TractResult<Vec<f32>> {
    let bytes = fs::read(path)?;

    assert_eq!(bytes.len() % 4, 0);

    Ok(bytes
        .chunks_exact(4)
        .map(|b| {
            f32::from_le_bytes([b[0], b[1], b[2], b[3]])
        })
        .collect())
}

// Validacion numerica de las salidas.
fn compare(name: &str, actual: &[f32], reference: &[f32]) -> bool {
    assert_eq!(actual.len(), reference.len());

    let mut max_error = 0.0_f32;
    let mut sum_error = 0.0_f64;
    let mut failures = 0;

    for (&a, &b) in actual.iter().zip(reference.iter()) {
        let error = (a - b).abs();

        max_error = max_error.max(error);
        sum_error += error as f64;

        if !a.is_finite()
            || !b.is_finite()
            || error > ATOL + RTOL * b.abs()
        {
            failures += 1;
        }
    }

    println!("\n===== {} =====", name);
    println!("VALORES: {}", actual.len());
    println!("ERROR_MAXIMO: {:.10e}", max_error);
    println!(
        "ERROR_MEDIO: {:.10e}",
        sum_error / actual.len() as f64
    );
    println!("VALORES_FUERA_TOLERANCIA: {}", failures);

    failures == 0
}

fn main() -> TractResult<()> {
    let input = read_f32("fixtures/input.f32")?;

    let reference_onnx =
        read_f32("fixtures/reference_onnx.f32")?;

    let reference_pytorch =
        read_f32("fixtures/reference_pytorch.f32")?;

    assert_eq!(input.len(), 49152);
    assert_eq!(reference_onnx.len(), 8064);
    assert_eq!(reference_pytorch.len(), 8064);

    println!("Cargando TinyissimoYOLO V8...");

    let load_start = Instant::now();

    let model = tract_onnx::onnx()
        .model_for_path("models/tinyissimo-v8.onnx")?
        .into_optimized()?
        .into_runnable()?;

    println!(
        "CARGA_Y_OPTIMIZACION_MS: {:.4}",
        load_start.elapsed().as_secs_f64() * 1000.0
    );

    let tensor = Tensor::from_shape(
        &[1, 3, 128, 128],
        &input
    )?;

    println!("Ejecutando inferencia en Rust...");

    let start = Instant::now();

    let output = model.run(tvec!(tensor.into()))?;

    let elapsed = start.elapsed();

    assert_eq!(output.len(), 1);

    let view = output[0].to_array_view::<f32>()?;

    println!("SALIDA: {:?}", view.shape());

    assert_eq!(view.shape(), &[1, 24, 336]);

    let actual: Vec<f32> =
        view.iter().copied().collect();

    println!(
        "PRIMERA_INFERENCIA_MS: {:.4}",
        elapsed.as_secs_f64() * 1000.0
    );

    let a = compare(
        "RUST VS ONNX RUNTIME",
        &actual,
        &reference_onnx
    );

    let b = compare(
        "RUST VS PYTORCH",
        &actual,
        &reference_pytorch
    );

    let bytes: Vec<u8> = actual
        .iter()
        .flat_map(|v| v.to_le_bytes())
        .collect();

    fs::write("fixtures/output_rust.f32", bytes)?;

    println!(
        "\nRUST_VALIDATION={}",
        if a && b { "PASS" } else { "FAIL" }
    );

    if !(a && b) {
        std::process::exit(1);
    }

    Ok(())
}
