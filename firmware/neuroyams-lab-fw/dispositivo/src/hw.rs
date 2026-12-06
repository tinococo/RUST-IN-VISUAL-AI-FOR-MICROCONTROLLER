//! Acceso al hardware con esp-hal: enlace USB-Serial-JTAG, relojes y memoria. Es la
//! implementación de `Plataforma` del núcleo para este firmware.
use alloc::{string::String, vec};
use esp_alloc::MemoryCapability;
use neuroyams_lab_nucleo::{InfoPlataforma, Plataforma};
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

/// Versión de esp-hal fijada en `Cargo.lock`.
const VERSION_ESP_HAL: &str = "1.2.3";

/// Plataforma esp-hal: enlace USB-Serial-JTAG con lectura no bloqueante.
pub struct PlataformaEspHal {
    pub enlace: Enlace,
    pub psram_bytes: Option<usize>,
}

impl Plataforma for PlataformaEspHal {
    fn leer(&mut self, buf: &mut [u8]) -> usize {
        self.enlace.leer(buf)
    }
    fn escribir(&mut self, datos: &[u8]) -> usize {
        self.enlace.escribir(datos)
    }
    fn vaciar(&mut self) {
        self.enlace.vaciar()
    }
    fn uptime_us(&self) -> u64 {
        uptime_us()
    }
    fn ccount(&self) -> u32 {
        ccount()
    }
    fn cpu_mhz(&self) -> u32 {
        cpu_mhz()
    }
    fn sram_libre(&self) -> usize {
        sram_libre()
    }
    fn psram_libre(&self) -> usize {
        psram_libre()
    }
    fn info(&self) -> InfoPlataforma {
        InfoPlataforma {
            firmware: "neuroyams-lab-fw",
            version: env!("CARGO_PKG_VERSION"),
            commit: env!("NEUROYAMS_COMMIT"),
            plataforma: "esp-hal",
            revision: Some(revision_chip()),
            flash_bytes: None, // esp-hal no expone el tamaño de flash: no se inventa
            psram_bytes: self.psram_bytes,
            componentes: vec![("esp-hal", String::from(VERSION_ESP_HAL))],
        }
    }
}
