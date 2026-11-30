#![no_std]
#![no_main]

use core::hint::black_box;
use esp_backtrace as _;
use esp_hal::{clock::CpuClock, main, time::Instant};
use esp_println::println;
use microflow::{buffer::Buffer2D, model};

esp_bootloader_esp_idf::esp_app_desc!();

include!("../../generated/fixtures.rs");

#[model("generated/model.tflite")]
struct Classifier;

const WARMUP: usize = 10;
const REPS: usize = 100;

fn check(actual: &[f32; 8], expected: &[i8; 8]) -> bool {
    let mut a = 0;
    let mut b = 0;
    let mut ok = true;
    for j in 0..8 {
        let reference = OUTPUT_SCALE * (i32::from(expected[j]) - OUTPUT_ZERO) as f32;
        ok &= actual[j].is_finite()
            && (actual[j] - reference).abs() <= 2.0001 * OUTPUT_SCALE;
        if actual[j] > actual[a] { a = j; }
        if expected[j] > expected[b] { b = j; }
    }
    ok && a == b
}

#[main]
fn main() -> ! {
    let _peripherals = esp_hal::init(
        esp_hal::Config::default().with_cpu_clock(CpuClock::max())
    );
    println!("BENCH_BEGIN,warmup_per_fixture={},reps_per_fixture={},cpu_clock=max_requested", WARMUP, REPS);
    let mut timer_sum = 0u64;
    for _ in 0..100 {
        let t = Instant::now();
        timer_sum += t.elapsed().as_micros();
    }
    println!("timer_empty_mean_us={}", timer_sum as f32 / 100.0);
    let mut total = 0u64;
    let mut min_all = u64::MAX;
    let mut max_all = 0u64;
    let mut passed = 0usize;
    for i in 0..INPUTS.len() {
        for _ in 0..WARMUP {
            let input = Buffer2D::<i8, 1, 2352>::from_row_slice(black_box(&INPUTS[i]));
            black_box(Classifier::predict_quantized(input));
        }
        let mut times = [0u64; REPS];
        let mut sample_pass = 0usize;
        for elapsed in &mut times {
            let input = Buffer2D::<i8, 1, 2352>::from_row_slice(black_box(&INPUTS[i]));
            let t = Instant::now();
            let output = black_box(Classifier::predict_quantized(input));
            *elapsed = t.elapsed().as_micros();
            // La comprobación y toda impresión quedan fuera de la región medida.
            let actual: [f32; 8] = core::array::from_fn(|j| output[j]);
            if check(&actual, &EXPECTED[i]) { sample_pass += 1; }
        }
        times.sort_unstable();
        let sum: u64 = times.iter().sum();
        total += sum;
        min_all = min_all.min(times[0]);
        max_all = max_all.max(times[REPS - 1]);
        passed += sample_pass;
        let median = (times[49] as f32 + times[50] as f32) / 2.0;
        println!("BENCH,sample={},n={},min_us={},mean_us={},median_us={},p95_us={},max_us={},pass={}",
            i, REPS, times[0], sum as f32 / REPS as f32, median,
            times[94], times[REPS-1], sample_pass);
    }
    let n = INPUTS.len() * REPS;
    println!("BENCH_TOTAL,n={},min_us={},mean_us={},max_us={},pass={}",
        n, min_all, total as f32 / n as f32, max_all, passed);
    println!("BENCH_TEST={}", if passed == n { "PASS" } else { "FAIL" });
    loop { core::hint::spin_loop(); }
}
