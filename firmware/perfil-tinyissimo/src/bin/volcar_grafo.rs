//! Escribe el grafo optimizado de Tract de un ONNX con las columnas de `grafo.csv` del PR #45:
//! id, nombre, operador, entradas_id_slot, salidas_tipo_forma, etiquetas, implementacion.
//!
//! Uso: volcar_grafo <modelo.onnx> <grafo.csv>
//!
//! Sirve para cuantificar el trabajo por operador de cualquier variante sin el binario
//! instrumentado. No ejecuta la inferencia.
use std::{env, fmt::Write as _, fs};
use tract_onnx::prelude::*;

fn csv(s: &str) -> String {
    format!("\"{}\"", s.replace('"', "\"\""))
}

fn main() -> TractResult<()> {
    let a: Vec<String> = env::args().collect();
    anyhow::ensure!(a.len() == 3, "uso: volcar_grafo <onnx> <grafo.csv>");
    let modelo = tract_onnx::onnx().model_for_path(&a[1])?.into_typed()?.into_optimized()?;
    let mut s = String::from("id,nombre,operador,entradas_id_slot,salidas_tipo_forma,etiquetas,implementacion\n");
    for n in modelo.nodes() {
        let entradas: Vec<String> = n.inputs.iter().map(|o| format!("{}.{}", o.node, o.slot)).collect();
        let salidas: Vec<String> = n
            .outputs
            .iter()
            .map(|o| {
                let dims: Vec<String> = o.fact.shape.iter().map(|d| d.to_string()).collect();
                format!("{:?}:{}", o.fact.datum_type, dims.join(","))
            })
            .collect();
        let info = n.op.info().unwrap_or_default().join(" / ");
        writeln!(
            s,
            "{},{},{},{},{},{},{}",
            n.id,
            csv(&n.name),
            csv(&n.op.name()),
            csv(&entradas.join("|")),
            csv(&salidas.join("|")),
            csv(""),
            csv(&info)
        )?;
    }
    fs::write(&a[2], s)?;
    println!("nodos={}", modelo.nodes().len());
    Ok(())
}
