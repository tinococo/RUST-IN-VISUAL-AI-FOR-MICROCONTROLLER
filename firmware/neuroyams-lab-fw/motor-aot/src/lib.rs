//! `MotorAot`: motor neuronal del firmware de NEUROYAMS LAB que ejecuta los modelos generados AOT
//! (`neuroyams-modelos-aot`) sobre la arena compartida con TFLM (diseño de la Fase II, §7.2-§7.6).
//!
//! Un mismo tipo sirve para las dos variantes: `rust-equivalente` (kernels de referencia, bit a bit
//! igual a `BUILTIN_REF`) y `rust-optimizado`; solo cambian el nombre y la tabla de modelos. Este crate
//! no contiene kernels ni intérprete: llama a `EntradaModelo::invocar` / `invocar_perfil`.
//!
//! Ventana de ciclos (§7.4), la misma que TFLM: la entrada se copia a la arena **fuera** de la ventana;
//! `ciclos_motor = ccount(después) - ccount(antes)` solo envuelve la invocación; la salida se copia fuera.
#![no_std]
#![cfg_attr(target_arch = "xtensa", feature(asm_experimental_arch))]

extern crate alloc;

use alloc::{boxed::Box, format, string::String, vec::Vec};
use neuroyams_lab_nucleo::motor::{
    InfoModelo, InfoTensor, MemoriaMotor, OpPerfil, Preparado, datos_vacios,
};
use neuroyams_lab_nucleo::{Dtype, ErrorMotor, Modo, Motor, Salida, Tensor};
use neuroyams_modelos_aot::{EntradaModelo, Perfil};

/// Origen de la arena compartida (§7.3). En el firmware ESP-IDF libera el intérprete de TFLM y
/// devuelve `g_arena`; en las pruebas del host devuelve un bloque simulado.
pub trait FuenteArena {
    /// Cede la arena. Debe ser seguro llamarla varias veces; el motor activo es el único que la usa.
    fn tomar(&mut self) -> Option<&'static mut [u8]>;
}

/// Contador de ciclos CCOUNT (`rsr.ccount`, el mismo registro que `esp_cpu_get_cycle_count`).
#[cfg(target_arch = "xtensa")]
#[inline(always)]
pub fn ccount() -> u32 {
    let c: u32;
    // SAFETY: lectura de un registro especial sin efectos laterales.
    unsafe { core::arch::asm!("rsr.ccount {0}", out(reg) c, options(nomem, nostack, preserves_flags)) };
    c
}

/// Sustituto SOLO para pruebas en el host: un contador determinista que avanza 1000 por lectura.
/// No mide nada: sus "ciclos" no se pueden citar como medición.
#[cfg(not(target_arch = "xtensa"))]
pub fn ccount() -> u32 {
    use core::sync::atomic::{AtomicU32, Ordering};
    static FALSO: AtomicU32 = AtomicU32::new(0);
    FALSO.fetch_add(1000, Ordering::Relaxed)
}

/// Perfilador por paso: acumula los ciclos de cada paso del modelo (modo `inspeccion`).
struct PerfilCcount<'a> {
    t0: u32,
    ciclos: &'a mut [u64],
}

impl Perfil for PerfilCcount<'_> {
    fn inicio(&mut self, _paso: u16) {
        self.t0 = ccount();
    }
    fn fin(&mut self, paso: u16) {
        let t1 = ccount();
        if let Some(c) = self.ciclos.get_mut(paso as usize) {
            *c = t1.wrapping_sub(self.t0) as u64;
        }
    }
}

struct Activo {
    idx: usize,
    perfil: bool,
}

/// Motor Rust sobre los modelos AOT.
pub struct MotorAot<A: FuenteArena> {
    nombre: &'static str,
    modelos: &'static [EntradaModelo],
    fuente: A,
    /// Arena cedida por `tomar` en `configurar`: solo se convierte en `&mut` dentro de `inferir`.
    arena: Option<(*mut u8, usize)>,
    activo: Option<Activo>,
    /// Un modelo se anuncia con SHA solo si el del `.tflite` generado coincide con el del blob embebido
    /// que calculó el firmware (§7.6) y, si se verificaron, con el de los pesos.
    sha_coincide: Vec<bool>,
    bytes_blob: Vec<usize>,
    sha_pesos_dispositivo: Vec<(&'static str, [u8; 32])>,
    ciclos_por_paso: Vec<u64>,
    pendientes: Vec<String>,
}

impl<A: FuenteArena> MotorAot<A> {
    /// `sha_blob(nombre)` devuelve el tamaño y el SHA-256 que el firmware calculó sobre el blob `.tflite`
    /// embebido con ese nombre (desviación respecto al diseño: añade el tamaño para el campo `bytes`).
    pub fn new(
        nombre: &'static str,
        modelos: &'static [EntradaModelo],
        fuente: A,
        sha_blob: fn(&str) -> Option<(usize, [u8; 32])>,
    ) -> Self {
        let mut sha_coincide = Vec::with_capacity(modelos.len());
        let mut bytes_blob = Vec::with_capacity(modelos.len());
        let mut pendientes = Vec::new();
        for m in modelos {
            let blob = sha_blob(m.info.nombre);
            let ok = blob.is_some_and(|(_, s)| s == m.info.sha256_tflite);
            if !ok {
                pendientes.push(format!(
                    "el SHA-256 del .tflite generado para {} no coincide con el del blob embebido: se anuncia sin sha256",
                    m.info.nombre));
            }
            sha_coincide.push(ok);
            bytes_blob.push(blob.map_or(0, |(b, _)| b));
        }
        Self { nombre, modelos, fuente, arena: None, activo: None, sha_coincide, bytes_blob,
               sha_pesos_dispositivo: Vec::new(), ciclos_por_paso: Vec::new(), pendientes }
    }

    /// Calcula en el dispositivo el SHA-256 de los pesos estáticos de cada modelo (uno por entrada de
    /// `pesos`, en el orden de la tabla) y lo compara con el del generador. Los que no coinciden se
    /// anuncian sin `sha256` y con un mensaje de LOG. Devuelve `(nombre_componente, sha)` para `IDENTIDAD`.
    pub fn verificar_pesos(
        &mut self,
        pesos: &'static [&'static [u8]],
        nombres_componente: &'static [&'static str],
        sha256: impl Fn(&[u8]) -> Option<[u8; 32]>,
    ) -> &[(&'static str, [u8; 32])] {
        self.sha_pesos_dispositivo.clear();
        for (i, m) in self.modelos.iter().enumerate() {
            let Some(w) = pesos.get(i) else { continue };
            if let Some(s) = sha256(w) {
                if s != m.info.sha256_pesos {
                    self.sha_coincide[i] = false;
                    self.pendientes.push(format!(
                        "el SHA-256 de los pesos de {} calculado en el dispositivo no coincide con el del generador",
                        m.info.nombre));
                }
                if let Some(n) = nombres_componente.get(i) {
                    self.sha_pesos_dispositivo.push((n, s));
                }
            }
        }
        &self.sha_pesos_dispositivo
    }

    fn info_tensor(dtype: Dtype, forma: &[usize], escala: f64, zp: i64) -> InfoTensor {
        InfoTensor {
            dtype: Some(dtype),
            forma: forma.to_vec(),
            escala: Some(escala),
            punto_cero: Some(zp),
            bytes: forma.iter().product::<usize>() * dtype.bytes(),
        }
    }
}

impl<A: FuenteArena> Motor for MotorAot<A> {
    fn nombre(&self) -> &'static str {
        self.nombre
    }
    fn tipo(&self) -> &'static str {
        "neuronal"
    }

    fn modelos(&self) -> Vec<InfoModelo> {
        self.modelos.iter().enumerate().map(|(i, m)| InfoModelo {
            nombre: String::from(m.info.nombre),
            bytes: self.bytes_blob[i],
            sha256: self.sha_coincide[i].then(|| hex(&m.info.sha256_tflite)),
        }).collect()
    }

    fn configurar(&mut self, modelo: Option<&str>, modo: Modo) -> Result<Option<Preparado>, ErrorMotor> {
        let nombre = modelo.ok_or_else(|| ErrorMotor::ModeloDesconocido("falta el campo modelo".into()))?;
        let idx = self.modelos.iter().position(|m| m.info.nombre == nombre)
            .ok_or_else(|| ErrorMotor::ModeloDesconocido(nombre.into()))?;
        let info = self.modelos[idx].info;
        self.activo = None;
        // Cede la arena (libera TFLM) y comprueba las precondiciones de `invocar`.
        let a = self.fuente.tomar().ok_or_else(|| ErrorMotor::Runtime("no hay arena compartida".into()))?;
        if a.len() < (info.arena_bytes + info.scratch_bytes) as usize {
            return Err(ErrorMotor::Memoria);
        }
        if a.as_ptr() as usize % 16 != 0 {
            return Err(ErrorMotor::Runtime("la arena no está alineada a 16 B".into()));
        }
        self.arena = Some((a.as_mut_ptr(), a.len()));
        let perfil = modo == Modo::Inspeccion;
        if perfil {
            self.ciclos_por_paso = alloc::vec![0u64; info.operadores.len()];
        }
        self.activo = Some(Activo { idx, perfil });
        Ok(Some(Preparado {
            entrada: Self::info_tensor(Dtype::Uint8, info.forma_entrada, info.escala_entrada, info.zp_entrada),
            salida: Self::info_tensor(Dtype::Uint8, info.forma_salida, info.escala_salida, info.zp_salida),
            operadores: info.operadores.len() as u32,
            perfil_por_operador: perfil,
        }))
    }

    fn inferir(&mut self, x: &Tensor, _modo: Modo) -> Result<Salida, ErrorMotor> {
        let a = self.activo.as_ref().ok_or(ErrorMotor::ModeloNoPreparado)?;
        let (ptr, len) = self.arena.ok_or(ErrorMotor::ModeloNoPreparado)?;
        let m = &self.modelos[a.idx];
        let info = m.info;
        if x.dtype != Dtype::Uint8 || x.forma != info.forma_entrada || x.datos.len() != info.entrada.len as usize {
            return Err(ErrorMotor::EntradaIncompatible(format!(
                "{} espera uint8 {:?} ({} B); llegó {} {:?} ({} B)", info.nombre, info.forma_entrada,
                info.entrada.len, x.dtype.nombre(), x.forma, x.datos.len())));
        }
        // SAFETY: `ptr`/`len` son los de la arena cedida en `configurar`; este motor es el activo y
        // ningún otro motor la usa mientras dura la llamada (la sesión es de un solo hilo).
        let arena = unsafe { core::slice::from_raw_parts_mut(ptr, len) };
        // Entrada: copia fuera de la ventana de ciclos.
        let e = info.entrada;
        arena[e.ini as usize..(e.ini + e.len) as usize].copy_from_slice(&x.datos);
        let c0 = ccount();
        if a.perfil {
            let mut p = PerfilCcount { t0: 0, ciclos: &mut self.ciclos_por_paso };
            (m.invocar_perfil)(arena, &mut p);
        } else {
            (m.invocar)(arena);
        }
        let c1 = ccount();
        // Salida: copia fuera de la ventana.
        let s = info.salida;
        let mut datos = datos_vacios(s.len as usize)?;
        datos.extend_from_slice(&arena[s.ini as usize..(s.ini + s.len) as usize]);
        Ok(Salida {
            nombre: "salida",
            tensor: Tensor {
                dtype: Dtype::Uint8,
                forma: info.forma_salida.to_vec(),
                escala: Some(info.escala_salida),
                punto_cero: Some(info.zp_salida),
                datos,
            },
            ciclos_motor: Some(c1.wrapping_sub(c0) as u64),
        })
    }

    fn memoria(&self) -> MemoriaMotor {
        match (&self.activo, self.arena) {
            (Some(a), Some((_, len))) => {
                let i = self.modelos[a.idx].info;
                MemoriaMotor {
                    arena_total: Some(len as u64),
                    arena_bytes: Some(i.arena_bytes as u64),
                    scratch_bytes: Some(i.scratch_bytes as u64),
                    // Los multiplicadores y los pesos viven en la flash (.rodata): nada persistente en la arena.
                    persistente_bytes: Some(0),
                }
            }
            _ => MemoriaMotor::default(),
        }
    }

    fn por_operador(&self) -> Option<Vec<OpPerfil>> {
        let a = self.activo.as_ref().filter(|a| a.perfil)?;
        let ops = self.modelos[a.idx].info.operadores;
        Some(ops.iter().zip(&self.ciclos_por_paso).enumerate().map(|(k, (op, c))| OpPerfil {
            indice: k as u32,
            operador: String::from(*op),
            ciclos: *c,
        }).collect())
    }

    fn mensajes(&mut self) -> Vec<String> {
        core::mem::take(&mut self.pendientes)
    }
}

fn hex(b: &[u8]) -> String {
    use core::fmt::Write;
    let mut s = String::with_capacity(b.len() * 2);
    for x in b {
        let _ = write!(s, "{x:02x}");
    }
    s
}

/// Conveniencia para registrar el motor como `Box<dyn Motor>`.
pub fn caja<A: FuenteArena + 'static>(m: MotorAot<A>) -> Box<dyn Motor> {
    Box::new(m)
}
