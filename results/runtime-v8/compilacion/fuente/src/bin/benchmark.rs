use tract_onnx::prelude::*;
use std::fs;
use std::time::Instant;

fn main() -> TractResult<()> {
    let bytes = fs::read("fixtures/input.f32")?;

    let input: Vec<f32> = bytes
        .chunks_exact(4)
        .map(|b| f32::from_le_bytes(
            [b[0], b[1], b[2], b[3]]
        ))
        .collect();

    let tensor = Tensor::from_shape(
        &[1, 3, 128, 128], &input
    )?;

    let model = tract_onnx::onnx()
        .model_for_path("models/tinyissimo-v8.onnx")?
        .into_optimized()?
        .into_runnable()?;

    // Calentamiento
    for _ in 0..30 {
        let output = model.run(
            tvec!(tensor.clone().into())
        )?;
        std::hint::black_box(output);
    }

    // Mediciones
    let mut times = Vec::new();

    for _ in 0..300 {
        let x = tensor.clone();

        let start = Instant::now();
        let output = model.run(tvec!(x.into()))?;
        let ms = start.elapsed().as_secs_f64() * 1000.0;

        std::hint::black_box(output);
        times.push(ms);
    }

    let mut csv = String::from("iteration,latency_ms\n");

    for (i, t) in times.iter().enumerate() {
        csv.push_str(&format!("{},{}\n", i + 1, t));
    }

    fs::write("benchmark_rust.csv", csv)?;

    let mean = times.iter().sum::<f64>() / times.len() as f64;

    println!("RUST_MEAN_MS: {:.6}", mean);
    println!("RUST_INFERENCES_PER_SECOND: {:.3}", 1000.0 / mean);
    println!("BENCHMARK_RUST=PASS");

    Ok(())
}
