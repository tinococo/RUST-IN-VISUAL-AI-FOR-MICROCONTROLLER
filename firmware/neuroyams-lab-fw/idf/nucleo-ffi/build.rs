//! Procedencia de los motores Rust: versión de `rustc` y del generador AOT, para `IDENTIDAD.componentes`.
//! Solo trabaja con la característica `equivalente` (necesita `NY_AOT_DIR`).
use std::{env, fs, process::Command};

fn main() {
    println!("cargo:rerun-if-env-changed=NY_AOT_DIR");
    if env::var_os("CARGO_FEATURE_EQUIVALENTE").is_none() {
        return;
    }
    let rustc = env::var("RUSTC").unwrap_or_else(|_| "rustc".into());
    let v = Command::new(rustc).arg("-vV").output().expect("no se pudo ejecutar rustc -vV");
    let v = String::from_utf8_lossy(&v.stdout);
    let rel = v.lines().find_map(|l| l.strip_prefix("release: ")).unwrap_or("desconocido");
    let hash = v.lines().find_map(|l| l.strip_prefix("commit-hash: ")).unwrap_or("");
    println!("cargo:rustc-env=NY_RUSTC_VERSION=rustc {rel} ({})", hash.get(..9).unwrap_or(hash));

    let dir = env::var("NY_AOT_DIR").expect("defina NY_AOT_DIR (salida de scripts/fase2/generar_aot.py)");
    let ruta = format!("{dir}/colabnas-k2-c3/manifiesto-equivalente.json");
    println!("cargo:rerun-if-changed={ruta}");
    let m = fs::read_to_string(&ruta).unwrap_or_else(|e| panic!("{ruta}: {e}"));
    // El manifiesto lo escribe generar_aot.py con json.dump: se busca dentro del objeto "generador".
    let g = &m[m.find("\"generador\"").expect("manifiesto sin generador")..];
    let campo = |k: &str| -> String {
        let i = g.find(&format!("\"{k}\": \"")).map(|i| i + k.len() + 5);
        i.map(|i| g[i..].split('"').next().unwrap_or("").to_string()).unwrap_or_default()
    };
    let version = campo("version");
    let sha = campo("sha256_script");
    println!("cargo:rustc-env=NY_GENERADOR_AOT=generar_aot.py {version} (sha256 del script {})", sha.get(..16).unwrap_or(&sha));
}
