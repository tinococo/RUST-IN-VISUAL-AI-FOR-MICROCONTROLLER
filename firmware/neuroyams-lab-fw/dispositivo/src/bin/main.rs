//! Firmware experimental de NEUROYAMS LAB para ESP32-S3 N16R8.
//!
//! Habla el protocolo USB v1 (`docs/lab/protocolo-usb.md`) por el USB-Serial-JTAG nativo.
//! Bucle principal: lectura no bloqueante -> decodificador -> despacho -> escritura.
#![no_std]
#![no_main]

extern crate alloc;

use esp_backtrace as _;
use esp_hal::{clock::CpuClock, main, psram::Psram, usb::usb_serial_jtag::UsbSerialJtag};

#[path = "../hw.rs"]
mod hw;

use neuroyams_lab_nucleo::{Sesion, motor::motores_diagnostico};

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
    let plataforma = hw::PlataformaEspHal { enlace: hw::Enlace { rx, tx }, psram_bytes: Some(psram_bytes) };

    // Única línea de texto; desde aquí todo aviso va como mensaje LOG del protocolo.
    esp_println::println!("neuroyams-lab-fw {} {} listo", env!("CARGO_PKG_VERSION"), env!("NEUROYAMS_COMMIT"));

    // Este firmware solo tiene los motores de diagnóstico; TFLM + ESP-NN está en `idf/`.
    let mut sesion = Sesion::new(plataforma, motores_diagnostico());
    let mut buf = [0u8; 256];
    loop {
        sesion.paso(&mut buf);
    }
}
