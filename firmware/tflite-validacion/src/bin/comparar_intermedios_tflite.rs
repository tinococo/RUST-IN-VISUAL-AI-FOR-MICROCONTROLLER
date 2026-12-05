//! Compara capa a capa tract-tflite con el intérprete de TFLite (kernels de referencia).
//!
//! Uso: comparar_intermedios_tflite <modelo.tflite> <dir volcado> <salida.csv> [dir volcado de tract]
//! El volcado lo genera scripts/vision/volcar_intermedios.py (indice.json + <indice>.bin).
//! Cada tensor de TFLite se busca en el grafo de tract por nombre; los encontrados se
//! declaran salidas del modelo sin optimizar (para conservar la correspondencia) y se
//! comparan en unidades enteras del tipo (cuantos). No hay tolerancia: se informa
//! la diferencia máxima y el número de valores idénticos.
use anyhow::Result;
use std::fs;
use std::path::Path;
use tract_tflite::prelude::*;

fn main() -> Result<()> {
    let a: Vec<String> = std::env::args().collect();
    let (ruta, dir, salida) = (&a[1], Path::new(&a[2]), &a[3]);
    let indice: Vec<serde_json::Value> = serde_json::from_str(&fs::read_to_string(dir.join("indice.json"))?)?;
    let mut modelo = tract_tflite::tflite().model_for_path(ruta)?;
    let mut buscados = vec![];
    for t in &indice {
        let nombre = t["nombre"].as_str().unwrap();
        if let Some(n) = modelo.nodes().iter().find(|n| n.name == nombre) {
            buscados.push((t.clone(), OutletId::new(n.id, 0)));
        }
    }
    let salidas: Vec<OutletId> = buscados.iter().map(|(_, o)| *o).collect();
    modelo.select_output_outlets(&salidas)?;
    let plan = modelo.into_runnable()?;
    let entrada = &indice[0];
    let forma: Vec<usize> = entrada["forma"].as_array().unwrap().iter().map(|v| v.as_u64().unwrap() as usize).collect();
    let bytes = fs::read(dir.join(format!("{}.bin", entrada["indice"])))?;
    let dt = plan.model().input_fact(0)?.datum_type;
    let x = unsafe { Tensor::from_raw_dt(dt, &forma, &bytes)? };
    let res = plan.run(tvec!(x.into()))?;
    let mut lineas = vec!["paso,operador,tensor,forma_tflite,forma_tract,valores,iguales,dif_max".to_string()];
    for ((t, _), v) in buscados.iter().zip(res.iter()) {
        let r = fs::read(dir.join(format!("{}.bin", t["indice"])))?;
        let y = unsafe { v.as_bytes() };
        if let Some(d) = a.get(4) {
            fs::create_dir_all(d)?;
            fs::write(Path::new(d).join(format!("{}.bin", t["indice"])), y)?;
        }
        let firmado = t["dtype"].as_str() == Some("int8");
        let (mut iguales, mut maxd) = (0usize, 0i32);
        for (p, q) in y.iter().zip(&r) {
            let (p, q) = if firmado { (*p as i8 as i32, *q as i8 as i32) } else { (*p as i32, *q as i32) };
            iguales += (p == q) as usize;
            maxd = maxd.max((p - q).abs());
        }
        lineas.push(format!("{},{},\"{}\",\"{:?}\",\"{:?}\",{},{},{}", t["paso"], t["operador"].as_str().unwrap(),
            t["nombre"].as_str().unwrap(), t["forma"], v.shape(), r.len(), iguales, maxd));
    }
    println!("{} de {} tensores localizados en tract", buscados.len(), indice.len());
    fs::write(salida, lineas.join("\n") + "\n")?;
    Ok(())
}
