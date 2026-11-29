mod vision_smoke;

fn main() {
    let mut all = true;
    for i in 0..vision_smoke::INPUTS.len() {
        let (actual, expected, pass) = vision_smoke::run(i);
        println!("sample={i},actual={actual:?},reference_int8={expected:?},pass={pass}");
        all &= pass;
    }
    println!("SMOKE_TEST={}", if all { "PASS" } else { "FAIL" });
    if !all { std::process::exit(1); }
}
