//! Ejecuta la inferencia de un ONNX en bucle, sin instrumentación, para muestreo externo de CPU.
//!
//! Uso: bucle_inferencia <modelo.onnx> <entrada.f32> <calentamientos> <iteraciones> <latencias.csv>
//!
//! La forma de la entrada se lee del propio ONNX. Las latencias se miden por fuera de
//! `model.run` con `Instant`, igual que en `benchmark.rs` del PR #42, para comprobar cuánto
//! perturba el muestreador comparando una ejecución muestreada con otra sin muestrear.
use std::{env, fs, time::Instant};
use tract_onnx::prelude::*;

fn main() -> TractResult<()> {
    let a: Vec<String> = env::args().collect();
    anyhow::ensure!(a.len() == 6, "uso: bucle_inferencia <onnx> <entrada.f32> <calent> <iter> <csv>");
    let (calent, iter): (usize, usize) = (a[3].parse()?, a[4].parse()?);
    // into_typed + into_optimized es el mismo camino que into_optimized directo sobre el InferenceModel.
    let modelo = tract_onnx::onnx().model_for_path(&a[1])?.into_typed()?;
    let forma: Vec<usize> = modelo.input_fact(0)?.shape.as_concrete()
        .ok_or_else(|| anyhow::anyhow!("la entrada del ONNX no tiene forma concreta"))?.to_vec();
    let datos: Vec<f32> = fs::read(&a[2])?.chunks_exact(4)
        .map(|b| f32::from_le_bytes([b[0], b[1], b[2], b[3]])).collect();
    let entrada = Tensor::from_shape(&forma, &datos)?;
    let modelo = modelo.into_optimized()?.into_runnable()?;
    for _ in 0..calent {
        std::hint::black_box(modelo.run(tvec!(entrada.clone().into()))?);
    }
    // Marca para el muestreador: a partir de aquí solo hay inferencias medidas.
    eprintln!("BUCLE_INICIO");
    let mut csv = String::from("iteracion,latencia_ms\n");
    let mut suma = 0.0;
    for i in 0..iter {
        let x = entrada.clone();
        let t = Instant::now();
        let salida = modelo.run(tvec!(x.into()))?;
        let ms = t.elapsed().as_secs_f64() * 1e3;
        std::hint::black_box(salida);
        suma += ms;
        csv.push_str(&format!("{},{}\n", i + 1, ms));
    }
    eprintln!("BUCLE_FIN");
    fs::write(&a[5], csv)?;
    println!("forma_entrada={forma:?} media_ms={:.6}", suma / iter as f64);
    Ok(())
}
