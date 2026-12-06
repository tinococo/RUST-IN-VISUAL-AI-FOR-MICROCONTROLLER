//! Firmware experimental de NEUROYAMS LAB para ESP32-S3 N16R8.
//!
//! Habla el protocolo USB v1 (`docs/lab/protocolo-usb.md`) por el USB-Serial-JTAG nativo.
//! Bucle principal: lectura no bloqueante -> decodificador -> despacho -> escritura.
#![no_std]
#![no_main]
#![feature(allocator_api)]

extern crate alloc;

use esp_backtrace as _;
use esp_hal::{clock::CpuClock, main, psram::Psram, usb::usb_serial_jtag::UsbSerialJtag};

#[path = "../hw.rs"]
mod hw;
#[path = "../motor.rs"]
mod motor;
#[path = "../sesion.rs"]
mod sesion;

// Descriptor de aplicación exigido por el bootloader de ESP-IDF.
esp_bootloader_esp_idf::esp_app_desc!();

#[main]
fn main() -> ! {
    let config = esp_hal::Config::default().with_cpu_clock(CpuClock::max());
    let peripherals = esp_hal::init(config);

    // Heap interno (mismo tamaño que NEUROYAM) y heap externo en PSRAM.
    esp_alloc::heap_allocator!(#[esp_hal::ram(reclaimed)] size: 73744);
    // Configuración por defecto (detección automática del modo de PSRAM), la misma que
    // NEUROYAM validó en esta placa N16R8 (PSRAM octal).
    let psram = Psram::new(peripherals.PSRAM, Default::default());
    esp_alloc::psram_allocator!(&psram);
    let (_, psram_bytes) = psram.raw_parts();

    let (rx, tx) = UsbSerialJtag::new(peripherals.USB_DEVICE).split();
    let enlace = hw::Enlace { rx, tx };

    // Única línea de texto; desde aquí todo aviso va como mensaje LOG del protocolo.
    esp_println::println!("neuroyams-lab-fw {} {} listo", sesion::VERSION_FW, sesion::COMMIT);

    let mut sesion = sesion::Sesion::new(enlace, Some(psram_bytes));
    let mut buf = [0u8; 256];
    loop {
        let n = sesion.enlace_leer(&mut buf);
        if n > 0 {
            sesion.recibir(&buf[..n]);
        } else {
            sesion.vencer();
            sesion.muestrear_memoria();
        }
    }
}
