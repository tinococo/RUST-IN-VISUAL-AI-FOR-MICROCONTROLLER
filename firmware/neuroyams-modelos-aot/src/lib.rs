//! Modelos de Wake Vision de la Fase II generados AOT por `scripts/fase2/generar_aot.py`.
//!
//! El código de cada modelo (`<NY_AOT_DIR>/<modelo>/equivalente.rs`) vive fuera del repositorio: hay que
//! definir la variable de entorno `NY_AOT_DIR` al compilar (véase `docs/fase2/diseno-rust.md`, §8).
//! Este crate define los tipos comunes de la §7.2 y la tabla `MODELOS_EQUIVALENTE`.
//!
//! Precondiciones de `invocar`: `arena.len() >= arena_bytes + scratch_bytes` y arena alineada a 16 B.
#![no_std]

/// Tramo de la arena: `ini` y `len` en bytes.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Rango {
    pub ini: u32,
    pub len: u32,
}

/// Datos estáticos de un modelo generado.
pub struct InfoModelo {
    /// `nombre_dispositivo` del contrato del LAB.
    pub nombre: &'static str,
    /// `"equivalente"` o `"optimizada"`.
    pub variante: &'static str,
    pub sha256_tflite: [u8; 32],
    pub sha256_pesos: [u8; 32],
    pub arena_bytes: u32,
    pub scratch_bytes: u32,
    pub entrada: Rango,
    pub salida: Rango,
    pub forma_entrada: &'static [usize],
    pub forma_salida: &'static [usize],
    pub escala_entrada: f64,
    pub zp_entrada: i64,
    pub escala_salida: f64,
    pub zp_salida: i64,
    /// Nombres de los pasos ejecutados, en orden (con fusiones, en la variante optimizada).
    pub operadores: &'static [&'static str],
}

/// Receptor de los tiempos por paso (`invocar_perfil`).
pub trait Perfil {
    fn inicio(&mut self, paso: u16);
    fn fin(&mut self, paso: u16);
}

/// Una entrada de la tabla de modelos.
pub struct EntradaModelo {
    pub info: &'static InfoModelo,
    /// Sin perfil: es lo que se cronometra.
    pub invocar: fn(arena: &mut [u8]),
    pub invocar_perfil: fn(arena: &mut [u8], p: &mut dyn Perfil),
}

/// Envoltorio que alinea su contenido a 16 B (los pesos se incluyen con `include_bytes!`).
#[repr(C, align(16))]
pub struct Alineado16<T>(pub T);

// --- Ayudantes para el código generado -------------------------------------------------------------

fn comprobar_tramo(arena_len: usize, r: Rango) {
    assert!(r.ini as usize + r.len as usize <= arena_len, "tramo fuera de la arena");
}

fn disjuntos(a: Rango, b: Rango) -> bool {
    a.ini + a.len <= b.ini || b.ini + b.len <= a.ini
}

/// Entrada (solo lectura) y salida (escritura) de un paso como tramos de la arena. Verifica que no se solapan.
pub(crate) fn tramos2(arena: &mut [u8], e: Rango, s: Rango) -> (&[u8], &mut [u8]) {
    comprobar_tramo(arena.len(), e);
    comprobar_tramo(arena.len(), s);
    assert!(disjuntos(e, s), "entrada y salida se solapan en la arena");
    let p = arena.as_mut_ptr();
    // SAFETY: ambos tramos están dentro de `arena` y son disjuntos (comprobado arriba); el préstamo
    // exclusivo de `arena` cubre la vida de los dos.
    unsafe {
        (
            core::slice::from_raw_parts(p.add(e.ini as usize) as *const u8, e.len as usize),
            core::slice::from_raw_parts_mut(p.add(s.ini as usize), s.len as usize),
        )
    }
}

/// Dos entradas (solo lectura) y una salida; cada entrada debe ser disjunta de la salida.
pub(crate) fn tramos3(arena: &mut [u8], a: Rango, b: Rango, s: Rango) -> (&[u8], &[u8], &mut [u8]) {
    comprobar_tramo(arena.len(), a);
    comprobar_tramo(arena.len(), b);
    comprobar_tramo(arena.len(), s);
    assert!(disjuntos(a, s) && disjuntos(b, s), "entrada y salida se solapan en la arena");
    let p = arena.as_mut_ptr();
    // SAFETY: igual que `tramos2`; las dos entradas solo se leen, así que pueden coincidir.
    unsafe {
        (
            core::slice::from_raw_parts(p.add(a.ini as usize) as *const u8, a.len as usize),
            core::slice::from_raw_parts(p.add(b.ini as usize) as *const u8, b.len as usize),
            core::slice::from_raw_parts_mut(p.add(s.ini as usize), s.len as usize),
        )
    }
}

/// u8 -> i8 (misma disposición en memoria).
pub(crate) fn como_i8(x: &[u8]) -> &[i8] {
    // SAFETY: u8 e i8 tienen el mismo tamaño y alineación.
    unsafe { core::slice::from_raw_parts(x.as_ptr() as *const i8, x.len()) }
}

pub(crate) fn como_i8_mut(x: &mut [u8]) -> &mut [i8] {
    // SAFETY: igual que `como_i8`.
    unsafe { core::slice::from_raw_parts_mut(x.as_mut_ptr() as *mut i8, x.len()) }
}

/// Sesgos int32 little-endian del blob de pesos (el tramo empieza en múltiplo de 16 B dentro de `Alineado16`).
pub(crate) fn como_i32(x: &[u8]) -> &[i32] {
    assert!(x.as_ptr() as usize % 4 == 0 && x.len() % 4 == 0, "tramo de sesgos mal alineado");
    // SAFETY: alineación y longitud comprobadas; los pesos se generan en little-endian, igual que Xtensa y x86.
    unsafe { core::slice::from_raw_parts(x.as_ptr() as *const i32, x.len() / 4) }
}

// --- Modelos generados ----------------------------------------------------------------------------

/// colabnas-k2-c3.
pub mod colabnas_k2_c3 {
    include!(concat!(env!("NY_AOT_DIR"), "/colabnas-k2-c3/equivalente.rs"));
}
/// wv-anas-benalla.
pub mod wv_anas_benalla {
    include!(concat!(env!("NY_AOT_DIR"), "/wv-anas-benalla/equivalente.rs"));
}
/// wv-benx13.
pub mod wv_benx13 {
    include!(concat!(env!("NY_AOT_DIR"), "/wv-benx13/equivalente.rs"));
}

/// Variante equivalente: colabnas-k2-c3, wv-anas-benalla y wv-benx13, en ese orden.
pub static MODELOS_EQUIVALENTE: [EntradaModelo; 3] = [
    EntradaModelo { info: &colabnas_k2_c3::INFO, invocar: colabnas_k2_c3::invocar, invocar_perfil: colabnas_k2_c3::invocar_perfil },
    EntradaModelo { info: &wv_anas_benalla::INFO, invocar: wv_anas_benalla::invocar, invocar_perfil: wv_anas_benalla::invocar_perfil },
    EntradaModelo { info: &wv_benx13::INFO, invocar: wv_benx13::invocar, invocar_perfil: wv_benx13::invocar_perfil },
];

/// Pesos estáticos de cada modelo de la variante equivalente (mismo orden que `MODELOS_EQUIVALENTE`), para que
/// el firmware calcule su SHA-256 en el dispositivo al arrancar (diseño §7.6).
pub static PESOS_EQUIVALENTE: [&[u8]; 3] =
    [&colabnas_k2_c3::PESOS.0, &wv_anas_benalla::PESOS.0, &wv_benx13::PESOS.0];

// --- Variante optimizada (PT3) ---------------------------------------------------------------------

/// Entrada, salida y scratch de un paso; los tres deben ser disjuntos (variante optimizada).
#[cfg(feature = "optimizado")]
pub(crate) fn tramos2s(arena: &mut [u8], e: Rango, s: Rango, sc: Rango) -> (&[u8], &mut [u8], &mut [u8]) {
    comprobar_tramo(arena.len(), e);
    comprobar_tramo(arena.len(), s);
    comprobar_tramo(arena.len(), sc);
    assert!(disjuntos(e, s) && disjuntos(e, sc) && disjuntos(s, sc), "entrada, salida y scratch se solapan");
    let p = arena.as_mut_ptr();
    // SAFETY: los tres tramos están dentro de `arena` y son disjuntos (comprobado arriba).
    unsafe {
        (
            core::slice::from_raw_parts(p.add(e.ini as usize) as *const u8, e.len as usize),
            core::slice::from_raw_parts_mut(p.add(s.ini as usize), s.len as usize),
            core::slice::from_raw_parts_mut(p.add(sc.ini as usize), sc.len as usize),
        )
    }
}

/// colabnas-k2-c3, variante optimizada.
#[cfg(feature = "optimizado")]
pub mod colabnas_k2_c3_opt {
    include!(concat!(env!("NY_AOT_DIR"), "/colabnas-k2-c3/optimizada.rs"));
}
/// wv-anas-benalla, variante optimizada.
#[cfg(feature = "optimizado")]
pub mod wv_anas_benalla_opt {
    include!(concat!(env!("NY_AOT_DIR"), "/wv-anas-benalla/optimizada.rs"));
}
/// wv-benx13, variante optimizada.
#[cfg(feature = "optimizado")]
pub mod wv_benx13_opt {
    include!(concat!(env!("NY_AOT_DIR"), "/wv-benx13/optimizada.rs"));
}

/// Variante optimizada: colabnas-k2-c3, wv-anas-benalla y wv-benx13, en ese orden.
#[cfg(feature = "optimizado")]
pub static MODELOS_OPTIMIZADO: [EntradaModelo; 3] = [
    EntradaModelo { info: &colabnas_k2_c3_opt::INFO, invocar: colabnas_k2_c3_opt::invocar, invocar_perfil: colabnas_k2_c3_opt::invocar_perfil },
    EntradaModelo { info: &wv_anas_benalla_opt::INFO, invocar: wv_anas_benalla_opt::invocar, invocar_perfil: wv_anas_benalla_opt::invocar_perfil },
    EntradaModelo { info: &wv_benx13_opt::INFO, invocar: wv_benx13_opt::invocar, invocar_perfil: wv_benx13_opt::invocar_perfil },
];

/// Versión de la variante optimizada generada (v2: rutas `accx_conv` y `dw_anillo`), para `IDENTIDAD`.
#[cfg(feature = "optimizado")]
pub const VERSION_OPTIMIZADO: &str = colabnas_k2_c3_opt::VERSION_OPTIMIZADA;

/// Pesos estáticos de la variante optimizada (mismo orden que `MODELOS_OPTIMIZADO`), para el SHA-256 en el dispositivo.
#[cfg(feature = "optimizado")]
pub static PESOS_OPTIMIZADO: [&[u8]; 3] =
    [&colabnas_k2_c3_opt::PESOS.0, &wv_anas_benalla_opt::PESOS.0, &wv_benx13_opt::PESOS.0];
