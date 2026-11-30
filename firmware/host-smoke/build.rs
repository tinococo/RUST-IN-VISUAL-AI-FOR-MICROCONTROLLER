fn main() {
    // La procedural macro lee el modelo; declarar esa dependencia para evitar binarios obsoletos.
    println!("cargo:rerun-if-changed=generated/model.tflite");
    println!("cargo:rerun-if-changed=generated/fixtures.rs");
}
