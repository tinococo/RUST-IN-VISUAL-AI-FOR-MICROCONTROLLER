#![no_std]
#![no_main]
#![deny(
    clippy::mem_forget,
    reason = "mem::forget is generally not safe to do with esp_hal types, especially those \
    holding buffers for the duration of a data transfer."
)]
#![deny(clippy::large_stack_frames)]

use esp_backtrace as _;
use esp_hal::clock::CpuClock;
use esp_hal::main;
use esp_hal::time::{Duration, Instant};
use log::info;


extern crate alloc;

// This creates a default app-descriptor required by the esp-idf bootloader.
// For more information see: <https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-reference/system/app_image_format.html#application-description>
esp_bootloader_esp_idf::esp_app_desc!();

#[allow(
    clippy::large_stack_frames,
    reason = "it's not unusual to allocate larger buffers etc. in main"
)]
#[main]
fn main() -> ! {
    // generator version: 2.0.0
    // generator parameters: -o esp32s3 -o esp32s3-wroom-1-octal-psram -o alloc -o stack-smashing-protection -o vscode -o esp -o unstable-hal -o log -o esp-backtrace -o ci -o agents

    esp_println::logger::init_logger_from_env();

    let config = esp_hal::Config::default().with_cpu_clock(CpuClock::max());
    let peripherals = esp_hal::init(config);

    // The following pins are used to bootstrap the chip. They are available
    // for use, but check the datasheet of the module for more information on them.
    // - GPIO0
    // - GPIO3
    // - GPIO45
    // - GPIO46
    // These GPIO pins are in use by some feature of the module and should not be used.
    let _gpio27 = peripherals.GPIO27;
    let _gpio28 = peripherals.GPIO28;
    let _gpio29 = peripherals.GPIO29;
    let _gpio30 = peripherals.GPIO30;
    let _gpio31 = peripherals.GPIO31;
    let _gpio32 = peripherals.GPIO32;
    let _gpio33 = peripherals.GPIO33;
    let _gpio34 = peripherals.GPIO34;
    let _gpio35 = peripherals.GPIO35;
    let _gpio36 = peripherals.GPIO36;
    let _gpio37 = peripherals.GPIO37;

    esp_alloc::heap_allocator!(#[esp_hal::ram(reclaimed)] size: 73744);
    info!("Internal heap: {} bytes", esp_alloc::HEAP.free());

    esp_alloc::psram_allocator!(
        peripherals.PSRAM,
        esp_hal::psram
    );

    info!("Total free heap: {} bytes", esp_alloc::HEAP.free());
    info!("{}", esp_alloc::HEAP.stats());

    let size = 1024 * 1024;

    let mut buffer = alloc::vec::Vec::<u8>::new();

    if buffer.try_reserve_exact(size).is_ok() {
        buffer.resize(size, 0);

        for (i, value) in buffer.iter_mut().enumerate() {
            *value = (i % 251) as u8;
        }

        core::hint::black_box(&mut buffer);

        let valid = buffer.iter().enumerate()
            .all(|(i, &value)| value == (i % 251) as u8);

        info!("Memory test: {}", if valid { "PASS" } else { "FAIL" });
        info!("Tested bytes: {}", buffer.len());
    } else {
        info!("Memory allocation FAILED");
    }

    drop(buffer);

        loop {
            info!("Hello world!");
            let delay_start = Instant::now();
            while delay_start.elapsed() < Duration::from_millis(500) {}
    }

    // for inspiration have a look at the examples at https://github.com/esp-rs/esp-hal/tree/esp-hal-v1.2.2/examples
}
