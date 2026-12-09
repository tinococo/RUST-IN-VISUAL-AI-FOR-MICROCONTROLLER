//! Lo que el núcleo necesita del hardware. Cada firmware lo implementa una vez.
use alloc::{string::String, vec::Vec};

/// Enlace, relojes y memoria de la plataforma.
pub trait Plataforma {
    /// Lee del enlace lo disponible en `buf` y devuelve los bytes leídos (0 si no hay nada).
    /// Puede esperar como mucho unos milisegundos.
    fn leer(&mut self, buf: &mut [u8]) -> usize;
    /// Escribe `datos`; devuelve los bytes aceptados (menos si venció el plazo de escritura).
    fn escribir(&mut self, datos: &[u8]) -> usize;
    /// Ordena el envío de lo pendiente al terminar cada trama.
    fn vaciar(&mut self) {}
    /// Microsegundos desde el arranque.
    fn uptime_us(&self) -> u64;
    /// Contador de ciclos CCOUNT de Xtensa (32 bits).
    fn ccount(&self) -> u32;
    fn cpu_mhz(&self) -> u32;
    fn sram_libre(&self) -> usize;
    fn psram_libre(&self) -> usize;
    /// Pinta con un patrón la pila libre de la tarea actual y devuelve el puntero de pila (SP) de
    /// referencia. Se llama antes de medir, fuera de la ventana de CCOUNT. `None` si la plataforma no
    /// lo ofrece (valor por defecto): entonces `memoria.pila_bytes` sale a `null`.
    fn pila_marcar(&mut self) -> Option<usize> {
        None
    }
    /// Bytes de pila usados por debajo de `sp_ref` desde el último `pila_marcar`.
    fn pila_pico(&self, _sp_ref: usize) -> Option<usize> {
        None
    }
    /// Datos fijos del firmware y del chip (se leen una vez al crear la sesión).
    fn info(&self) -> InfoPlataforma;
}

/// Identidad del firmware y del chip. Lo que la plataforma no puede leer va a `None`.
pub struct InfoPlataforma {
    /// Nombre del firmware, p. ej. `neuroyams-lab-fw` o `neuroyams-lab-fw-idf`.
    pub firmware: &'static str,
    pub version: &'static str,
    /// Hash de Git inyectado al compilar (vacío si no hay Git).
    pub commit: &'static str,
    /// `esp-hal`, `esp-idf` o `host-pruebas`.
    pub plataforma: &'static str,
    pub revision: Option<String>,
    pub flash_bytes: Option<u64>,
    pub psram_bytes: Option<usize>,
    /// Versiones de los componentes externos (ESP-IDF, TFLM, ESP-NN, compilador…).
    pub componentes: Vec<(&'static str, String)>,
}

/// Extiende CCOUNT a 64 bits acumulando diferencias; hay que muestrearlo al menos una vez
/// cada ~17 s (a 240 MHz) para no perder una vuelta.
pub struct CiclosTotales {
    ultimo: u32,
    total: u64,
}

impl CiclosTotales {
    pub fn new(ccount: u32) -> Self {
        Self { ultimo: ccount, total: ccount as u64 }
    }
    pub fn actualizar(&mut self, ccount: u32) -> u64 {
        self.total += ccount.wrapping_sub(self.ultimo) as u64;
        self.ultimo = ccount;
        self.total
    }
}
