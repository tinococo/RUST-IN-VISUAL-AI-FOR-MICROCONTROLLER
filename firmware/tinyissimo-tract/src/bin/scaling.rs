use tract_onnx::prelude::*;
use std::fs;
use std::time::Instant;

fn read_f32(path: &str) -> TractResult<Vec<f32>> {
    let bytes = fs::read(path)?;
    assert_eq!(bytes.len() % 4, 0);
    Ok(bytes.chunks_exact(4)
        .map(|b| f32::from_le_bytes([b[0], b[1], b[2], b[3]]))
        .collect())
}

fn main() -> TractResult<()> {
    for n in [96usize, 128, 192, 256] {
        println!("\n===== {}x{} =====", n, n);
        let folder = format!("scaling/{}", n);
        let x = read_f32(&format!("{}/input.f32", folder))?;
        let reference = read_f32(&format!("{}/reference.f32", folder))?;
        let tensor = Tensor::from_shape(&[1, 3, n, n], &x)?;
        let model = tract_onnx::onnx()
            .model_for_path(format!("{}/model.onnx", folder))?
            .into_optimized()?
            .into_runnable()?;
        let output = model.run(tvec!(tensor.clone().into()))?;
        let view = output[0].to_array_view::<f32>()?;
        let positions = (n/8).pow(2) + (n/16).pow(2) + (n/32).pow(2);
        assert_eq!(view.shape(), &[1,24,positions]);
        assert_eq!(view.len(), reference.len());
        let mut failures = 0;
        let mut max_error = 0.0_f32;
        for (&a, &b) in view.iter().zip(reference.iter()) {
            let error = (a-b).abs();
            max_error = max_error.max(error);
            if !a.is_finite() || !b.is_finite() || error > 1e-4 + 1e-3*b.abs() {
                failures += 1;
            }
        }
        println!("SALIDA: {:?}", view.shape());
        println!("ERROR_MAXIMO: {}", max_error);
        println!("FUERA_TOLERANCIA: {}", failures);
        assert_eq!(failures, 0);
        for _ in 0..30 {
            std::hint::black_box(model.run(tvec!(tensor.clone().into()))?);
        }
        let mut times = Vec::new();
        for _ in 0..300 {
            let input = tensor.clone();
            let start = Instant::now();
            let output = model.run(tvec!(input.into()))?;
            times.push(start.elapsed().as_secs_f64()*1000.0);
            std::hint::black_box(output);
        }
        let mut csv = String::from("latency_ms\n");
        for t in &times { csv.push_str(&format!("{}\n", t)); }
        fs::write(format!("{}/benchmark_rust.csv", folder), csv)?;
        let mean = times.iter().sum::<f64>() / times.len() as f64;
        println!("RUST_MEAN_MS: {:.6}", mean);
        println!("RUST_IPS: {:.6}", 1000.0/mean);
        println!("RUST_VALIDATION=PASS");
    }
    Ok(())
}
