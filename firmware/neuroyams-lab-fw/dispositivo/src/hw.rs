//! Acceso al hardware: enlace USB-Serial-JTAG, relojes y memoria. Aquí está todo lo que
//! depende de esp-hal; el resto del firmware solo usa estas funciones.
use alloc::string::String;
use esp_alloc::MemoryCapability;
use esp_hal::{
    Blocking,
    time::{Duration, Instant},
    usb::usb_serial_jtag::{UsbSerialJtagRx, UsbSerialJtagTx},
};

/// Sin progreso de escritura durante este plazo, se abandona el envío (host ausente
/// o que no lee). El decodificador del host resincroniza la trama truncada.
const PLAZO_ESCRITURA: Duration = Duration::from_millis(100);

/// Enlace con el host por el USB-Serial-JTAG nativo del ESP32-S3.
pub struct Enlace {
    pub rx: UsbSerialJtagRx<'static, Blocking>,
    pub tx: UsbSerialJtagTx<'static, Blocking>,
}

impl Enlace {
    /// Lectura no bloqueante: vacía el FIFO de recepción en `buf` y devuelve los bytes leídos.
    pub fn leer(&mut self, buf: &mut [u8]) -> usize {
        self.rx.drain_rx_fifo(buf)
    }

    /// Escribe `datos`; devuelve los bytes aceptados (menos que `datos.len()` si venció el plazo).
    pub fn escribir(&mut self, datos: &[u8]) -> usize {
        let mut ultimo_avance = Instant::now();
        for (i, &b) in datos.iter().enumerate() {
            loop {
                if self.tx.write_byte_nb(b).is_ok() {
                    ultimo_avance = Instant::now();
                    break;
                }
                if ultimo_avance.elapsed() > PLAZO_ESCRITURA {
                    let _ = self.tx.flush_tx_nb();
                    return i;
                }
            }
        }
        datos.len()
    }

    /// Ordena el envío de lo que quede en el FIFO (el hardware lo envía solo cada 64 B).
    pub fn vaciar(&mut self) {
        let _ = self.tx.flush_tx_nb();
    }
}

/// Microsegundos desde el arranque (temporizador del sistema).
pub fn uptime_us() -> u64 {
    Instant::now().duration_since_epoch().as_micros()
}

/// Contador de ciclos CCOUNT de Xtensa (32 bits, vuelve a 0 cada ~17,9 s a 240 MHz).
#[inline(always)]
pub fn ccount() -> u32 {
    xtensa_lx::timer::get_cycle_count()
}

/// Extiende CCOUNT a 64 bits acumulando diferencias; hay que muestrearlo al menos
/// una vez cada ~17 s para no perder una vuelta.
pub struct CiclosTotales {
    ultimo: u32,
    total: u64,
}

impl CiclosTotales {
    pub fn new() -> Self {
        Self { ultimo: ccount(), total: ccount() as u64 }
    }
    pub fn leer(&mut self) -> u64 {
        let ahora = ccount();
        self.total += ahora.wrapping_sub(self.ultimo) as u64;
        self.ultimo = ahora;
        self.total
    }
}

pub fn cpu_mhz() -> u32 {
    (esp_hal::clock::cpu_clock().as_hz() / 1_000_000) as u32
}

/// Revisión del silicio leída de los eFuse, p. ej. `v0.2`.
pub fn revision_chip() -> String {
    let r = esp_hal::efuse::chip_revision();
    alloc::format!("v{}.{}", r.major, r.minor)
}

pub fn sram_libre() -> usize {
    esp_alloc::HEAP.free_caps(MemoryCapability::Internal.into())
}

pub fn psram_libre() -> usize {
    esp_alloc::HEAP.free_caps(MemoryCapability::External.into())
}
