//! Comprueba qué modelos TFLite carga, optimiza y ejecuta tract-tflite 0.21.20.
//!
//! Uso: cargar_tflite <manifiesto.csv> <dir resultados auditados> <salida.csv>
//! Para cada TFLite del manifiesto: carga, `into_optimized`, `into_runnable` y una
//! ejecución con la fixture `fixtures/entrada.bin`, comparando la salida con
//! `fixtures/salida_tflite.bin` (intérprete de TFLite con kernels de referencia).
//! No se ajusta ninguna tolerancia: se informa la diferencia máxima en unidades
//! del tipo de salida (cuantos para INT8/UINT8).
use anyhow::{anyhow, Context, Result};
use std::fs;
use std::path::Path;
use tract_tflite::prelude::*;

fn tipo(nombre: &str) -> Result<DatumType> {
    Ok(match nombre {
        "int8" => DatumType::I8,
        "uint8" => DatumType::U8,
        "float32" => DatumType::F32,
        otro => return Err(anyhow!("dtype no previsto: {otro}")),
    })
}

/// Diferencia máxima y número de valores idénticos entre dos salidas del mismo dtype.
fn comparar(dt: DatumType, a: &[u8], b: &[u8]) -> (f64, usize, usize) {
    let pares: Vec<(f64, f64)> = match dt {
        DatumType::I8 => a.iter().zip(b).map(|(x, y)| (*x as i8 as f64, *y as i8 as f64)).collect(),
        DatumType::U8 => a.iter().zip(b).map(|(x, y)| (*x as f64, *y as f64)).collect(),
        _ => a.chunks_exact(4).zip(b.chunks_exact(4))
            .map(|(x, y)| (f32::from_le_bytes(x.try_into().unwrap()) as f64, f32::from_le_bytes(y.try_into().unwrap()) as f64))
            .collect(),
    };
    let max = pares.iter().map(|(x, y)| (x - y).abs()).fold(0.0, f64::max);
    let iguales = pares.iter().filter(|(x, y)| x == y).count();
    (max, iguales, pares.len())
}

fn probar(ruta: &str, dir: &Path) -> Result<String> {
    let fmt: serde_json::Value = serde_json::from_str(&fs::read_to_string(dir.join("fixtures/formato.json"))?)?;
    let forma: Vec<usize> = fmt["entrada"]["forma"].as_array().unwrap().iter().map(|v| v.as_u64().unwrap() as usize).collect();
    let dt_in = tipo(fmt["entrada"]["dtype"].as_str().unwrap())?;
    let dt_out = tipo(fmt["salida"]["dtype"].as_str().unwrap())?;
    let modelo = tract_tflite::tflite().model_for_path(ruta).context("carga")?;
    let hechos = format!("{:?}", modelo.input_fact(0)?);
    let optimizado = modelo.into_optimized().context("optimización")?;
    let n_nodos = optimizado.nodes().len();
    let plan = optimizado.into_runnable().context("plan")?;
    // La entrada se construye con el dtype del modelo (puede ser cuantizado: QI8/QU8 con escala y zero point).
    let bytes = fs::read(dir.join("fixtures/entrada.bin"))?;
    let dt_modelo = plan.model().input_fact(0)?.datum_type;
    let t = unsafe { Tensor::from_raw_dt(dt_modelo, &forma, &bytes)? };
    let _ = dt_in;
    let salida = plan.run(tvec!(t.into()))?;
    let y = salida[0].clone().into_tensor();
    let y = y.cast_to_dt(dt_out.unquantized()).map(|c| c.into_owned()).unwrap_or(y);
    let referencia = fs::read(dir.join("fixtures/salida_tflite.bin"))?;
    let (max, iguales, total) = comparar(dt_out, unsafe { y.as_bytes() }, &referencia);
    Ok(format!("ok,{n_nodos},{max},{iguales},{total},\"{}\"", hechos.replace('"', "'")))
}

fn main() -> Result<()> {
    let args: Vec<String> = std::env::args().collect();
    let (manifiesto, base, salida) = (&args[1], Path::new(&args[2]), &args[3]);
    let mut lineas = vec!["modelo,estado,nodos_optimizados,dif_max,valores_iguales,valores,detalle".to_string()];
    for linea in fs::read_to_string(manifiesto)?.lines().skip(1) {
        // El manifiesto es CSV con comillas; solo se necesitan nombre, ruta_absoluta y formato.
        let campos = csv_campos(linea);
        let (nombre, formato) = (&campos[0], &campos[15]);
        if formato != "tflite" {
            continue;
        }
        let ruta = &campos[12];
        let r = std::panic::catch_unwind(|| probar(ruta, &base.join(nombre)));
        let fila = match r {
            Ok(Ok(s)) => format!("{nombre},{s}"),
            Ok(Err(e)) => format!("{nombre},error,,,,,\"{}\"", format!("{e:#}").replace('"', "'").replace('\n', " ")),
            Err(_) => format!("{nombre},pánico,,,,,"),
        };
        println!("{fila}");
        lineas.push(fila);
    }
    fs::write(salida, lineas.join("\n") + "\n")?;
    Ok(())
}

/// Separador mínimo de CSV con comillas dobles (el manifiesto lo escribe csv.DictWriter).
fn csv_campos(linea: &str) -> Vec<String> {
    let (mut campos, mut actual, mut comillas) = (Vec::new(), String::new(), false);
    let mut it = linea.chars().peekable();
    while let Some(c) = it.next() {
        match c {
            '"' if comillas && it.peek() == Some(&'"') => { actual.push('"'); it.next(); }
            '"' => comillas = !comillas,
            ',' if !comillas => campos.push(std::mem::take(&mut actual)),
            _ => actual.push(c),
        }
    }
    campos.push(actual);
    campos
}
