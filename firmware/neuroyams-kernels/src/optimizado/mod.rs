//! Kernels de la variante **optimizada** (PT3, diseño §5). Cada kernel es bit a bit idéntico al de
//! [`crate::referencia`] bajo las precondiciones que verifica el generador y registra en el manifiesto.
//!
//! - [`aritmetica`]: recuantización rápida (SRDHM suelo y RDBPOT por suma de media unidad), con su demostración.
//! - [`carriles`]: modelo portable de los 16 carriles de 20 bits de QACC y su implementación PIE (`asm!`).
//! - [`conv`] y [`dw`]: CONV_2D y DEPTHWISE_CONV_2D con carriles = canales (O3, O4, O6 y O7).
//! - [`pool`]: MAX_POOL_2D en SWAR de 32 bits (O2).
//! - [`softmax`]: SOFTMAX de 2 clases por tabla de `d = max - min` (O1), con la QUANTIZE final fusionada (O9).
//! - [`add`]: ADD por tablas de 256 entradas y una recuantización (O8).
//! - [`quantize`]: QUANTIZE ±128 como `xor 0x80` en palabras de 32 bits (O9).
//! - [`fc`]: FULLY_CONNECTED con sesgo plegado y recuantización rápida (O7).
//! - [`autoprueba`]: comparación de los kernels con carriles frente a la referencia en formas y parámetros
//!   aleatorios y extremos. En el host se ejecuta con el modelo; en la placa, con PIE.
//!
//! **v2** (segunda iteración, `docs/fase2/optimizada-v2.md`):
//! - [`accx`]: producto escalar en ACCX con ventanas no alineadas y recuantización ACCX en el mismo `asm!`.
//! - [`conv_accx`]: CONV_2D con carriles = términos (sustituye a [`conv`] cuando `nv <= 6`).
//! - [`dw_anillo`]: DEPTHWISE con anillo de filas, cargas fusionadas y epílogo por palabras (sustituye a [`dw`]).
//!
//! **v4:** recuantización de la tesela con dos salidas intercaladas ([`aritmetica::recuantizar_tesela`]) y
//! [`perfil_dw`], medición por etapas del DEPTHWISE en la placa.
//!
//! **v5:** DEPTHWISE con copia de filas en `asm!`, recuantización desde los volcados de QACC y MAC sin esperas
//! ([`dw_anillo`]); CONV 1×1 por canal de salida ([`conv1x1`]).
#![allow(unsafe_code)]

pub mod accx;
pub mod add;
pub mod aritmetica;
pub mod autoprueba;
pub mod carriles;
pub mod conv;
pub mod conv1x1;
pub mod conv_accx;
pub mod dw;
pub mod dw_anillo;
pub mod fc;
pub mod perfil_dw;
pub mod pool;
pub mod quantize;
pub mod softmax;

/// Implementación de los carriles que usa el código generado: PIE en la placa con la característica `pie`,
/// el modelo portable en cualquier otro caso (host).
#[cfg(all(feature = "pie", target_arch = "xtensa"))]
pub type CarrilesPorDefecto = carriles::Pie;
#[cfg(not(all(feature = "pie", target_arch = "xtensa")))]
pub type CarrilesPorDefecto = carriles::Modelo;

/// Construye la implementación por defecto de los carriles.
#[inline(always)]
pub fn carriles_por_defecto() -> CarrilesPorDefecto {
    CarrilesPorDefecto::default()
}

/// Versión de la variante optimizada de estos kernels (v2: `conv_accx` y `dw_anillo`).
pub const VERSION: &str = "2.0.0";

/// Implementación ACCX que usa el código generado: PIE en la placa con `pie`, el modelo portable en el host.
#[cfg(all(feature = "pie", target_arch = "xtensa"))]
pub type AccxPorDefecto = accx::Pie;
#[cfg(not(all(feature = "pie", target_arch = "xtensa")))]
pub type AccxPorDefecto = accx::Modelo;

/// Construye la implementación ACCX por defecto.
#[inline(always)]
pub fn accx_por_defecto() -> AccxPorDefecto {
    AccxPorDefecto::default()
}

/// Lectura de una palabra de 32 bits alineada de un tramo de bytes.
#[inline(always)]
pub(crate) fn leer_u32(s: &[i8], i: usize) -> u32 {
    let p = s[i..i + 4].as_ptr();
    debug_assert!(p as usize % 4 == 0);
    // SAFETY: los 4 bytes están dentro de `s` (comprobado por el índice) y la dirección está alineada a 4
    // (precondición de los llamadores, comprobada en depuración y por el generador).
    unsafe { core::ptr::read(p as *const u32) }
}

/// Escritura de una palabra de 32 bits alineada.
#[inline(always)]
pub(crate) fn escribir_u32(s: &mut [i8], i: usize, v: u32) {
    let p = s[i..i + 4].as_mut_ptr();
    debug_assert!(p as usize % 4 == 0);
    // SAFETY: igual que `leer_u32`.
    unsafe { core::ptr::write(p as *mut u32, v) }
}
