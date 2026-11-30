#![no_std]
#![no_main]

use esp_backtrace as _;
use esp_hal::{clock::CpuClock, main};
use esp_println::println;

// Descriptor requerido por espflash para la imagen de aplicación.
esp_bootloader_esp_idf::esp_app_desc!();

#[path = "../vision_smoke.rs"]
mod vision_smoke;

#[main]
fn main() -> ! {
    let config = esp_hal::Config::default().with_cpu_clock(CpuClock::max());
    let _peripherals = esp_hal::init(config);
    let mut all = true;
    for i in 0..vision_smoke::INPUTS.len() {
        let (actual, expected, pass) = vision_smoke::run(i);
        println!("sample={},actual={:?},reference_int8={:?},pass={}", i, actual, expected, pass);
        all &= pass;
    }
    println!("SMOKE_TEST={}", if all { "PASS" } else { "FAIL" });
    loop {
        core::hint::spin_loop();
    }
}
