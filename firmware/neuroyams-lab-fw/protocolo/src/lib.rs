//! Protocolo binario de NEUROYAMS LAB, versión 1 (`docs/lab/protocolo-usb.md`).
//!
//! Implementación en Rust de `lab/neuroyams_lab/protocolo.py`. Compila en host
//! (para las pruebas) y en Xtensa (`no_std` + `alloc`). Las tramas deben coincidir
//! byte a byte con los vectores de `lab/pruebas/fixtures/tramas-v1.json`.
#![cfg_attr(not(test), no_std)]

extern crate alloc;

use alloc::vec::Vec;

pub const INICIO: [u8; 2] = *b"NY";
pub const VERSION: u8 = 1;
pub const MAX_CARGA: usize = 16384;
/// Cabecera completa, incluido `inicio` (2 B) y hasta `longitud`.
pub const TAM_CABECERA: usize = 24;
pub const TAM_CRC: usize = 4;
/// Timeout de trama incompleta, en microsegundos (250 ms).
pub const TIMEOUT_TRAMA_US: u64 = 250_000;

/// Códigos de tipo de mensaje (sección 3 del protocolo).
pub mod tipo {
    pub const HOLA: u8 = 0x01;
    pub const PING: u8 = 0x02;
    pub const CONFIGURAR: u8 = 0x03;
    pub const ACK: u8 = 0x04;
    pub const REINICIAR_SESION: u8 = 0x05;
    pub const TENSOR_INICIO: u8 = 0x10;
    pub const TENSOR_FRAGMENTO: u8 = 0x11;
    pub const TENSOR_FIN: u8 = 0x12;
    pub const INFERIR: u8 = 0x20;
    pub const TELEMETRIA_PEDIR: u8 = 0x30;
    pub const SUMIDERO: u8 = 0x31;
    pub const ECO: u8 = 0x32;
    pub const LOG: u8 = 0x40;
    pub const ERROR: u8 = 0x7F;
    pub const IDENTIDAD: u8 = 0x81;
    pub const PONG: u8 = 0x82;
    pub const TENSOR_RECIBIDO: u8 = 0x92;
    pub const RESULTADO: u8 = 0xA0;
    pub const TELEMETRIA: u8 = 0xB0;
    pub const ECO_RESPUESTA: u8 = 0xB2;
}

/// Bits del campo `banderas` (sección 2.1).
pub mod bandera {
    pub const REQUIERE_ACK: u8 = 1 << 0;
    pub const RESPUESTA: u8 = 1 << 1;
    pub const ERROR: u8 = 1 << 2;
    /// Solo el simulador la activa; el firmware real nunca.
    pub const SIMULADO: u8 = 1 << 3;
}

// ---------------------------------------------------------------- CRC-32

const fn tabla_crc() -> [u32; 256] {
    let mut t = [0u32; 256];
    let mut i = 0;
    while i < 256 {
        let mut c = i as u32;
        let mut k = 0;
        while k < 8 {
            c = if c & 1 != 0 { 0xEDB8_8320 ^ (c >> 1) } else { c >> 1 };
            k += 1;
        }
        t[i] = c;
        i += 1;
    }
    t
}

static TABLA_CRC: [u32; 256] = tabla_crc();

/// CRC-32 IEEE 802.3 (igual a `zlib.crc32`) con estado continuable:
/// `crc32_con(crc32(a), b) == crc32(a ++ b)`.
pub fn crc32_con(previo: u32, datos: &[u8]) -> u32 {
    let mut c = !previo;
    for &b in datos {
        c = TABLA_CRC[((c ^ b as u32) & 0xFF) as usize] ^ (c >> 8);
    }
    !c
}

/// CRC-32 de `datos`. `crc32(b"123456789") == 0xCBF43926`.
pub fn crc32(datos: &[u8]) -> u32 {
    crc32_con(0, datos)
}

// ---------------------------------------------------------------- Trama

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Trama {
    pub tipo: u8,
    pub carga: Vec<u8>,
    pub banderas: u8,
    pub sesion: u16,
    pub secuencia: u32,
    pub timestamp_us: u64,
    pub version: u8,
}

impl Trama {
    pub fn nueva(tipo: u8, carga: Vec<u8>, banderas: u8, sesion: u16, secuencia: u32, timestamp_us: u64) -> Self {
        Trama { tipo, carga, banderas, sesion, secuencia, timestamp_us, version: VERSION }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ErrorCodificar {
    /// La carga supera `MAX_CARGA`.
    CargaDemasiadoGrande(usize),
}

/// Cabecera de 24 B (incluye `inicio`) de una trama con `longitud` bytes de carga.
pub fn cabecera(
    version: u8, tipo: u8, banderas: u8, sesion: u16, secuencia: u32, timestamp_us: u64, longitud: u32,
) -> [u8; TAM_CABECERA] {
    let mut h = [0u8; TAM_CABECERA];
    h[0..2].copy_from_slice(&INICIO);
    h[2..6].copy_from_slice(&[version, tipo, banderas, 0]);
    h[6..8].copy_from_slice(&sesion.to_le_bytes());
    h[8..12].copy_from_slice(&secuencia.to_le_bytes());
    h[12..20].copy_from_slice(&timestamp_us.to_le_bytes());
    h[20..24].copy_from_slice(&longitud.to_le_bytes());
    h
}

/// Añade a `salida` la trama codificada con todos sus campos (para reutilizar buffers).
pub fn codificar_en(
    salida: &mut Vec<u8>, version: u8, tipo: u8, banderas: u8, sesion: u16, secuencia: u32,
    timestamp_us: u64, carga: &[u8],
) -> Result<(), ErrorCodificar> {
    if carga.len() > MAX_CARGA {
        return Err(ErrorCodificar::CargaDemasiadoGrande(carga.len()));
    }
    salida.reserve(TAM_CABECERA + carga.len() + TAM_CRC);
    let inicio = salida.len();
    salida.extend_from_slice(&cabecera(version, tipo, banderas, sesion, secuencia, timestamp_us,
                                       carga.len() as u32));
    salida.extend_from_slice(carga);
    let crc = crc32(&salida[inicio + 2..]);
    salida.extend_from_slice(&crc.to_le_bytes());
    Ok(())
}

pub fn codificar(t: &Trama) -> Result<Vec<u8>, ErrorCodificar> {
    let mut v = Vec::new();
    codificar_en(&mut v, t.version, t.tipo, t.banderas, t.sesion, t.secuencia, t.timestamp_us, &t.carga)?;
    Ok(v)
}

/// Numera las tramas de un extremo (sesión y secuencia).
#[derive(Clone, Debug)]
pub struct Emisor {
    pub sesion: u16,
    pub secuencia: u32,
    pub banderas_fijas: u8,
}

impl Emisor {
    pub fn new(sesion: u16, banderas_fijas: u8) -> Self {
        Emisor { sesion, secuencia: 0, banderas_fijas }
    }

    /// Añade una trama a `salida` y avanza la secuencia solo si se codificó.
    pub fn trama_en(
        &mut self, salida: &mut Vec<u8>, tipo: u8, carga: &[u8], banderas: u8, timestamp_us: u64,
    ) -> Result<(), ErrorCodificar> {
        codificar_en(salida, VERSION, tipo, banderas | self.banderas_fijas, self.sesion, self.secuencia,
                     timestamp_us, carga)?;
        self.secuencia = self.secuencia.wrapping_add(1);
        Ok(())
    }
}

impl Emisor {
    /// Emite una trama cuya carga es la concatenación de `partes`, sin reservar memoria:
    /// entrega a `escribir` la cabecera, cada parte y el CRC, por ese orden. Sirve para
    /// enviar tensores grandes sin copiarlos a un buffer intermedio.
    pub fn trama_partes<F: FnMut(&[u8])>(
        &mut self, tipo: u8, banderas: u8, timestamp_us: u64, partes: &[&[u8]], mut escribir: F,
    ) -> Result<(), ErrorCodificar> {
        let n: usize = partes.iter().map(|p| p.len()).sum();
        if n > MAX_CARGA {
            return Err(ErrorCodificar::CargaDemasiadoGrande(n));
        }
        let h = cabecera(VERSION, tipo, banderas | self.banderas_fijas, self.sesion, self.secuencia,
                         timestamp_us, n as u32);
        self.secuencia = self.secuencia.wrapping_add(1);
        let mut crc = crc32(&h[2..]);
        escribir(&h);
        for p in partes {
            crc = crc32_con(crc, p);
            escribir(p);
        }
        escribir(&crc.to_le_bytes());
        Ok(())
    }
}

// ---------------------------------------------------------------- Decodificador

/// Resultado del decodificador: una trama válida o bytes de consola.
#[derive(Debug)]
pub enum Evento<'a> {
    Trama(Trama),
    Consola(&'a [u8]),
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Estadisticas {
    pub tramas: u64,
    pub errores_crc: u64,
    pub cabeceras_invalidas: u64,
    pub timeouts: u64,
    pub bytes_consola: u64,
    pub perdidas: u64,
    pub ultima_secuencia: Option<u32>,
}

/// Decodificador incremental con la resincronización de la sección 2.2.
///
/// Los tiempos (`t_us`) los aporta quien llama, en µs de cualquier reloj monótono.
#[derive(Debug, Default)]
pub struct Decodificador {
    buf: Vec<u8>,
    pub stats: Estadisticas,
    desde: Option<u64>,
}

fn buscar_inicio(b: &[u8]) -> Option<usize> {
    b.windows(2).position(|w| w == INICIO)
}

impl Decodificador {
    pub fn new() -> Self {
        Self::default()
    }

    /// Decodificador con el búfer reservado de antemano, para que no se reasigne al crecer.
    /// Con `2 * (TAM_CABECERA + MAX_CARGA + TAM_CRC) + lectura` cabe la peor ráfaga posible:
    /// una trama máxima incompleta más una lectura.
    pub fn con_capacidad(capacidad: usize) -> Self {
        Self { buf: Vec::with_capacity(capacidad), ..Self::default() }
    }

    /// Bytes retenidos a la espera de completar una trama.
    pub fn pendientes(&self) -> usize {
        self.buf.len()
    }

    pub fn alimentar<F: FnMut(Evento<'_>)>(&mut self, datos: &[u8], t_us: u64, mut f: F) {
        self.buf.extend_from_slice(datos);
        self.procesar(t_us, &mut f);
    }

    /// Aplica el timeout de trama incompleta (250 ms).
    pub fn vencer<F: FnMut(Evento<'_>)>(&mut self, t_us: u64, mut f: F) {
        if let Some(d) = self.desde {
            if t_us.saturating_sub(d) >= TIMEOUT_TRAMA_US && !self.buf.is_empty() {
                self.stats.timeouts += 1;
                self.descartar_uno(&mut f);
                self.desde = None;
                self.procesar(t_us, &mut f);
            }
        }
    }

    fn descartar_uno<F: FnMut(Evento<'_>)>(&mut self, f: &mut F) {
        self.stats.bytes_consola += 1;
        f(Evento::Consola(&self.buf[..1]));
        self.buf.drain(..1);
    }

    fn procesar<F: FnMut(Evento<'_>)>(&mut self, t: u64, f: &mut F) {
        while !self.buf.is_empty() {
            let Some(i) = buscar_inicio(&self.buf) else {
                // Conservar un posible primer byte de `inicio` al final.
                let corte = if self.buf.last() == Some(&INICIO[0]) { self.buf.len() - 1 } else { self.buf.len() };
                if corte > 0 {
                    self.stats.bytes_consola += corte as u64;
                    f(Evento::Consola(&self.buf[..corte]));
                    self.buf.drain(..corte);
                }
                self.desde = if self.buf.is_empty() { None } else { Some(t) };
                return;
            };
            if i > 0 {
                self.stats.bytes_consola += i as u64;
                f(Evento::Consola(&self.buf[..i]));
                self.buf.drain(..i);
            }
            if self.buf.len() < TAM_CABECERA {
                self.desde.get_or_insert(t);
                return;
            }
            let b = &self.buf;
            let (ver, tp, band, res) = (b[2], b[3], b[4], b[5]);
            let ses = u16::from_le_bytes([b[6], b[7]]);
            let sec = u32::from_le_bytes([b[8], b[9], b[10], b[11]]);
            let ts = u64::from_le_bytes(b[12..20].try_into().unwrap());
            let n = u32::from_le_bytes([b[20], b[21], b[22], b[23]]) as usize;
            if ver != VERSION || res != 0 || n > MAX_CARGA {
                self.stats.cabeceras_invalidas += 1;
                self.descartar_uno(f);
                continue;
            }
            let total = TAM_CABECERA + n + TAM_CRC;
            if b.len() < total {
                self.desde.get_or_insert(t);
                return;
            }
            let crc = u32::from_le_bytes(b[TAM_CABECERA + n..total].try_into().unwrap());
            if crc != crc32(&b[2..TAM_CABECERA + n]) {
                self.stats.errores_crc += 1;
                self.descartar_uno(f);
                continue;
            }
            let carga = b[TAM_CABECERA..TAM_CABECERA + n].to_vec();
            self.buf.drain(..total);
            self.desde = None;
            if let Some(u) = self.stats.ultima_secuencia {
                if sec as u64 > u as u64 + 1 {
                    self.stats.perdidas += sec as u64 - u as u64 - 1;
                }
            }
            self.stats.ultima_secuencia = Some(sec);
            self.stats.tramas += 1;
            f(Evento::Trama(Trama { tipo: tp, carga, banderas: band, sesion: ses, secuencia: sec,
                                    timestamp_us: ts, version: ver }));
        }
    }
}
