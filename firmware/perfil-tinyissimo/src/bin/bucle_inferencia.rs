//! Ejecuta la inferencia de un ONNX en bucle, sin instrumentación, para muestreo externo de CPU.
//!
//! Uso: bucle_inferencia <modelo.onnx> <entrada.f32> <calentamientos> <iteraciones> <latencias.csv>
//!
//! La forma de la entrada se lee del propio ONNX. Las latencias se miden por fuera de
//! `model.run` con `Instant`, igual que en `benchmark.rs` del PR #42, para comprobar cuánto
//! perturba el muestreador comparando una ejecución muestreada con otra sin muestrear.
use std::{env, fs, time::Instant};
use tract_onnx::prelude::*;

#[cfg(feature = "mimalloc")]
#[global_allocator]
static ASIGNADOR: mimalloc::MiMalloc = mimalloc::MiMalloc;

/// Fallos de página acumulados del proceso (blandos y duros) según Windows.
fn fallos_de_pagina() -> u32 {
    use windows_sys::Win32::System::ProcessStatus::{GetProcessMemoryInfo, PROCESS_MEMORY_COUNTERS};
    use windows_sys::Win32::System::Threading::GetCurrentProcess;
    unsafe {
        let mut c: PROCESS_MEMORY_COUNTERS = std::mem::zeroed();
        c.cb = size_of::<PROCESS_MEMORY_COUNTERS>() as u32;
        GetProcessMemoryInfo(GetCurrentProcess(), &mut c, c.cb);
        c.PageFaultCount
    }
}

/// Afinidad opcional (NEUROYAMS_AFINIDAD, máscara hexadecimal de procesadores lógicos). En la
/// i7-13650HX híbrida, 0xFFF limita la ejecución a los núcleos P: sin ella Windows puede mover
/// el hilo a núcleos E y la latencia cambia por completo (registrado el 2026-12-05).
fn fijar_afinidad() -> Option<usize> {
    use windows_sys::Win32::System::Threading::{GetCurrentProcess, SetProcessAffinityMask};
    let v = env::var("NEUROYAMS_AFINIDAD").ok()?;
    let mascara = usize::from_str_radix(v.trim_start_matches("0x"), 16).ok()?;
    let ok = unsafe { SetProcessAffinityMask(GetCurrentProcess(), mascara) };
    (ok != 0).then_some(mascara)
}

fn main() -> TractResult<()> {
    let afinidad = fijar_afinidad();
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
    // Pausas de 100 ms: dejan huecos sin muestras que delimitan las inferencias medidas en
    // una traza ETW (los eventos del kernel no ven las marcas de stderr).
    std::thread::sleep(std::time::Duration::from_millis(100));
    let fallos0 = fallos_de_pagina();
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
    let fallos = fallos_de_pagina() - fallos0;
    std::thread::sleep(std::time::Duration::from_millis(100));
    eprintln!("BUCLE_FIN");
    fs::write(&a[5], csv)?;
    let asignador = if cfg!(feature = "mimalloc") { "mimalloc" } else { "sistema" };
    println!("forma_entrada={forma:?} media_ms={:.6} fallos_pagina_por_inferencia={:.1} asignador={asignador} afinidad={}",
             suma / iter as f64, fallos as f64 / iter as f64,
             afinidad.map(|m| format!("{m:#x}")).unwrap_or_else(|| "sistema".into()));
    Ok(())
}
