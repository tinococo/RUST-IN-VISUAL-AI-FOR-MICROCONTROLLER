//! Mide una visita por panel diferido con los valores producidos por el plan.
use std::{env, fs, hint::black_box, path::Path, time::Instant};
use tract_onnx::{
    prelude::*,
    tract_core::{internal::{ensure, Opaque}, plan::eval, tract_linalg::mmm::MMMInputValue},
};

fn main() -> TractResult<()> {
    let args: Vec<_> = env::args().collect();
    ensure!(args.len() == 2, "Uso: medir_paneles laboratorio");
    let lab = Path::new(&args[1]);
    let bytes = fs::read(lab.join("fixtures/input.f32"))?;
    let muestra: Vec<_> = bytes.chunks_exact(4).map(|b| f32::from_le_bytes(b.try_into().unwrap())).collect();
    let plan = tract_onnx::onnx().model_for_path(lab.join("models/tinyissimo-v8.onnx"))?
        .into_optimized()?.into_runnable()?;
    let x = Tensor::from_shape(&[1, 3, 128, 128], &muestra)?;
    let mut estado = SimpleState::new(&plan)?;
    let mut nodos = 0;
    println!("id,nombre,repeticion,paneles,bytes_scratch_panel,ns");
    estado.run_plan_with_eval(tvec![x.into()], |sesion, st, nodo, inputs| -> TractResult<_> {
        let valores = eval(sesion, st, nodo, inputs)?;
        if nodo.op().name() == "LazyIm2col" && ["/model.4/", "/model.6/"].iter().any(|p| nodo.name.starts_with(p)) {
            let opaco = valores[0].to_scalar::<Opaque>()?;
            let empaquetador = opaco.downcast_ref::<Box<dyn MMMInputValue>>().unwrap();
            let layout = empaquetador.scratch_panel_buffer_layout().unwrap();
            let mut scratch = Blob::from_bytes_alignment(&vec![0; layout.size()], layout.align())?;
            let paneles = empaquetador.panels_count();
            let mut muestras = Vec::new();
            for i in 0..60 {
                let inicio = Instant::now();
                for p in 0..paneles {
                    black_box(empaquetador.panel_bytes(p, Some(scratch.as_mut_ptr()))?);
                }
                let ns = inicio.elapsed().as_nanos();
                if i >= 30 { muestras.push(ns); }
            }
            for (i, ns) in muestras.into_iter().enumerate() {
                println!("{},{},{i},{paneles},{},{ns}", nodo.id, nodo.name, layout.size());
            }
            nodos += 1;
        }
        Ok(valores)
    })?;
    ensure!(nodos == 8);
    Ok(())
}
