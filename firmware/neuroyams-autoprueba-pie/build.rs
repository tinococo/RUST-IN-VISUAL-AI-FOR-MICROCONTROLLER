fn main() {
    // linkall.x debe ser el último guion del enlazador (esp-hal).
    println!("cargo:rustc-link-arg=-Tlinkall.x");
}
