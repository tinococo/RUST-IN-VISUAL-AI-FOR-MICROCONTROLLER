use std::{env, fs, path::Path};
use tract_onnx::{prelude::*, tract_core::internal::ensure};

fn leer(ruta: &Path) -> TractResult<Vec<f32>> {
    let bytes = fs::read(ruta)?;
    ensure!(bytes.len() % 4 == 0, "Longitud incompatible con FP32");
    Ok(bytes
        .chunks_exact(4)
        .map(|b| f32::from_le_bytes(b.try_into().unwrap()))
        .collect())
}

fn main() -> TractResult<()> {
    let carpeta = env::args()
        .nth(1)
        .expect("Indique el directorio de modelos y referencias");
    println!("variante,posiciones,referencia,valores,error_maximo,fuera_de_tolerancia");
    for (variante, posiciones) in [("v1", 16), ("v1-small", 16), ("v5", 336)] {
        let dir = Path::new(&carpeta).join(variante);
        let entrada = Tensor::from_shape(&[1, 3, 128, 128], &leer(&dir.join("input.f32"))?)?;
        let plan = tract_onnx::onnx()
            .model_for_path(dir.join("modelo.onnx"))?
            .into_optimized()?
            .into_runnable()?;
        let salida = plan.run(tvec![entrada.into()])?;
        ensure!(salida.len() == 1 && salida[0].shape() == [1, 24, posiciones]);
        let pred = salida[0].as_slice::<f32>()?;
        for origen in ["pytorch", "onnx"] {
            let referencia = leer(&dir.join(format!("reference_{origen}.f32")))?;
            ensure!(pred.len() == referencia.len());
            let mut fuera = 0;
            let mut maximo = 0_f32;
            for (&a, b) in pred.iter().zip(referencia) {
                let error = (a - b).abs();
                maximo = maximo.max(error);
                if !a.is_finite() || !b.is_finite() || error > 1e-4 + 1e-3 * b.abs() {
                    fuera += 1;
                }
            }
            println!(
                "{variante},{posiciones},{origen},{},{maximo:e},{fuera}",
                pred.len()
            );
            ensure!(fuera == 0, "Valores fuera de tolerancia");
        }
    }
    Ok(())
}
