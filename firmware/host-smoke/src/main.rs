mod vision_smoke;

// Modo host: recibe imágenes INT8 consecutivas y devuelve logits f32 little-endian.
// No incluye lectura de disco ni impresión en el firmware del ESP32-S3.
fn validation(path: &std::ffi::OsStr) -> std::io::Result<()> {
    use std::io::{self, Write};
    let data = std::fs::read(path)?;
    if data.is_empty() || data.len() % 2352 != 0 {
        return Err(io::Error::new(io::ErrorKind::InvalidData, "Se requieren filas INT8 de 2352 bytes"));
    }
    let mut out = io::BufWriter::new(io::stdout().lock());
    for row in data.chunks_exact(2352) {
        let input: [i8; 2352] = core::array::from_fn(|i| row[i] as i8);
        for logit in vision_smoke::predict(&input) {
            out.write_all(&logit.to_le_bytes())?;
        }
    }
    out.flush()
}

fn main() {
    let args: Vec<_> = std::env::args_os().skip(1).collect();
    if args.len() == 2 && args[0] == "--validation" {
        if let Err(e) = validation(&args[1]) {
            eprintln!("Validación: {e}");
            std::process::exit(1);
        }
        return;
    }
    if !args.is_empty() {
        eprintln!("Uso: neuroyams-host-smoke [--validation INPUT.bin]");
        std::process::exit(2);
    }
    let mut all = true;
    for i in 0..vision_smoke::INPUTS.len() {
        let (actual, expected, pass) = vision_smoke::run(i);
        println!("sample={i},actual={actual:?},reference_int8={expected:?},pass={pass}");
        all &= pass;
    }
    println!("SMOKE_TEST={}", if all { "PASS" } else { "FAIL" });
    if !all { std::process::exit(1); }
}
