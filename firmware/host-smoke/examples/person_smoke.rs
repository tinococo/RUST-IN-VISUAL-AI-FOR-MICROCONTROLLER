use microflow::model;

#[path = "../generated/person_features.rs"]
mod features;
include!("../generated/person_reference.rs");

#[model("generated/person_detect.tflite")]
struct PersonDetect;

fn run() -> bool {
    let mut all = true;
    // Las entradas son las mismas muestras INT8 que recibe TFLite.
    for (i, (name, input)) in [("PERSON", features::PERSON), ("NO_PERSON", features::NO_PERSON)].into_iter().enumerate() {
        let t = std::time::Instant::now();
        let output = PersonDetect::predict_quantized(std::hint::black_box(input));
        let us = t.elapsed().as_micros();
        let actual = [output[0], output[1]];
        let expected = EXPECTED[i];
        let reference = expected.map(|q| (i32::from(q) + 128) as f32 / 256.0);
        let error = (actual[0]-reference[0]).abs().max((actual[1]-reference[1]).abs());
        let a = usize::from(actual[1] > actual[0]);
        let b = usize::from(expected[1] > expected[0]);
        let pass = actual.iter().all(|x| x.is_finite()) && error <= 2.0001/256.0 && a == b;
        println!("sample={},actual={:?},reference_int8={:?},max_error={},class={},reference_class={},us={},pass={}",
            name, actual, expected, error, a, b, us, pass);
        all &= pass;
    }
    all
}

fn main() {
    // Stack amplio exclusivamente para validar el host; no demuestra viabilidad en el MCU.
    let ok = std::thread::Builder::new().stack_size(32 * 1024 * 1024)
        .spawn(run).expect("No se pudo crear el hilo").join().expect("Fallo de inferencia");
    println!("PERSON_SMOKE={}", if ok { "PASS" } else { "FAIL" });
    if !ok { std::process::exit(1); }
}
