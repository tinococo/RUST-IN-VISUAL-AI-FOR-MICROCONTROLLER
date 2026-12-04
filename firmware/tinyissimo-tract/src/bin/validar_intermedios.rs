//! Verifica tensores FP32 etiquetados sin alterar el plan optimizado.
use std::{env, fs, path::Path};
use tract_onnx::{prelude::*, tract_core::{internal::ensure, plan::eval}};

fn leer(ruta: &Path) -> TractResult<Vec<f32>> {
    let bytes = fs::read(ruta)?;
    ensure!(bytes.len() % 4 == 0);
    Ok(bytes.chunks_exact(4).map(|b| f32::from_le_bytes(b.try_into().unwrap())).collect())
}

fn main() -> TractResult<()> {
    let args: Vec<_> = env::args().collect();
    ensure!(args.len() == 3, "Uso: validar_intermedios modelo.onnx carpeta_fixture");
    let dir = Path::new(&args[2]);
    let plan = tract_onnx::onnx().model_for_path(&args[1])?.into_optimized()?.into_runnable()?;
    let modelo = plan.model();
    let forma = modelo.input_fact(0)?.shape.as_concrete().unwrap();
    let entrada = Tensor::from_shape(forma, &leer(&dir.join("input.f32"))?)?;
    let archivo = fs::read_to_string(dir.join("etiquetas.tsv"))?;
    let mut referencias = std::collections::HashMap::new();
    for linea in archivo.lines() {
        let campos: Vec<_> = linea.split('\t').collect();
        ensure!(campos.len() == 3);
        let dims = campos[2].split(',').map(str::parse::<usize>).collect::<Result<Vec<_>, _>>()?;
        referencias.insert(campos[0], (leer(&dir.join(campos[1]))?, dims));
    }
    let mut vistos = std::collections::HashSet::new();
    let mut fallos = 0usize;
    let mut estado = SimpleState::new(&plan)?;
    println!("etiqueta,elementos,error_maximo,fuera_tolerancia");
    estado.run_plan_with_eval(tvec![entrada.into()], |s, st, n, v| -> TractResult<_> {
        let valores = eval(s, st, n, v)?;
        for (slot, valor) in valores.iter().enumerate() {
            let etiqueta = modelo.outlet_label(OutletId::new(n.id, slot)).unwrap_or("");
            if let Some((esperado, dims)) = referencias.get(etiqueta) {
                ensure!(valor.shape() == dims && vistos.insert(etiqueta));
                let mut maximo = 0.0f32;
                let mut fuera = 0usize;
                for (&a, &b) in valor.as_slice::<f32>()?.iter().zip(esperado) {
                    let e = (a - b).abs();
                    maximo = maximo.max(e);
                    fuera += usize::from(!a.is_finite() || !b.is_finite() || e > 1e-4 + 1e-3 * b.abs());
                }
                println!("{etiqueta},{},{maximo:e},{fuera}", esperado.len());
                fallos += fuera;
            }
        }
        Ok(valores)
    })?;
    ensure!(vistos.len() == referencias.len() && fallos == 0, "Discrepancia o etiqueta sin evaluar");
    Ok(())
}
