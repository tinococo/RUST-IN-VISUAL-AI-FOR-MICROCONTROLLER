//! Núcleo Rust de NEUROYAMS LAB para el firmware ESP-IDF.
//!
//! Esta biblioteca estática exporta `ny_nucleo_ejecutar`, que recibe la tabla de funciones
//! C de `idf/main/ny_plataforma.h` y ejecuta la sesión del protocolo v1 del núcleo con:
//!
//! - `PlataformaIdf`: el enlace USB-Serial-JTAG, los relojes y la memoria de ESP-IDF;
//! - `MotorTflm`: el motor neuronal `tflm-esp-nn` (TFLite Micro + ESP-NN en C++), además de
//!   los motores de diagnóstico.
//!
//! Toda la memoria dinámica de Rust se pide a ESP-IDF (`reservar`/`liberar`): las reservas
//! de 4 KiB o más van a PSRAM. Rust no contiene ningún kernel ni intérprete.
#![no_std]

#[cfg(all(feature = "sin-tflm", feature = "equivalente"))]
compile_error!("los motores Rust comparten la arena y la comprobación de SHA con TFLM: `sin-tflm` no se combina con `equivalente`");

extern crate alloc;

#[allow(unused_imports)] // en B0 (`sin-tflm`) no se registra ningún motor en caja
use alloc::boxed::Box;
use alloc::{format, string::String, vec, vec::Vec};
use core::alloc::{GlobalAlloc, Layout};
use core::ffi::{CStr, c_char};
use core::fmt::Write;
use core::ptr;
use core::sync::atomic::{AtomicPtr, Ordering};

use neuroyams_lab_nucleo::motor::{
    InfoModelo, InfoTensor, MemoriaMotor, OpPerfil, Preparado, datos_vacios, motores_diagnostico,
};
use neuroyams_lab_nucleo::{
    Dtype, ErrorMotor, InfoPlataforma, Modo, Motor, Plataforma, Salida, Sesion, Tensor,
};

// ---- espejo #[repr(C)] de ny_plataforma.h (cambiar los dos a la vez) ----

const NY_MAX_DIMS: usize = 6;

#[repr(C)]
#[derive(Clone, Copy)]
pub struct NyTensorC {
    tipo: i32,
    ndims: i32,
    dims: [i32; NY_MAX_DIMS],
    escala: f32,
    punto_cero: i32,
    cuantizado: i32,
    bytes: u32,
}

#[repr(C)]
pub struct NyModeloC {
    nombre: *const c_char,
    bytes: u32,
    sha256: [u8; 32],
}

#[repr(C)]
pub struct NyPreparadoC {
    entrada: NyTensorC,
    salida: NyTensorC,
    operadores: u32,
    arena_usada: u32,
    arena_total: u32,
    perfil: i32,
}

#[repr(C)]
pub struct NyPlataformaC {
    leer: unsafe extern "C" fn(*mut u8, usize, u32) -> usize,
    escribir: unsafe extern "C" fn(*const u8, usize) -> usize,
    uptime_us: unsafe extern "C" fn() -> u64,
    ccount: unsafe extern "C" fn() -> u32,
    sram_libre: unsafe extern "C" fn() -> usize,
    psram_libre: unsafe extern "C" fn() -> usize,
    reservar: unsafe extern "C" fn(usize, usize) -> *mut u8,
    liberar: unsafe extern "C" fn(*mut u8),
    abortar: unsafe extern "C" fn(*const u8, usize),
    cpu_mhz: u32,
    flash_bytes: u32,
    psram_bytes: u32,
    version: *const c_char,
    commit: *const c_char,
    revision: *const c_char,
    idf: *const c_char,
    compilador: *const c_char,
    tflm_commit: *const c_char,
    esp_nn_commit: *const c_char,
    opciones: *const c_char,
    tflm_num_modelos: unsafe extern "C" fn() -> i32,
    tflm_modelo: unsafe extern "C" fn(i32, *mut NyModeloC) -> i32,
    tflm_preparar: unsafe extern "C" fn(i32, i32, *mut NyPreparadoC) -> i32,
    tflm_invocar: unsafe extern "C" fn(*const u8, usize, *mut u32) -> i32,
    tflm_salida: unsafe extern "C" fn(*mut usize) -> *const u8,
    tflm_perfil_n: unsafe extern "C" fn() -> i32,
    tflm_perfil_op: unsafe extern "C" fn(i32, *mut *const c_char, *mut u32) -> i32,
    tflm_mensajes: unsafe extern "C" fn(*mut u8, usize) -> usize,
    // Añadidos para los motores Rust (diseño §7.3). `Option<fn>` tiene la misma
    // representación que un puntero C que puede ser NULL: NULL equivale a `None`.
    arena_compartida: Option<unsafe extern "C" fn(*mut usize) -> *mut u8>,
    sha256: Option<unsafe extern "C" fn(*const u8, usize, *mut u8)>,
    pila_marcar: Option<unsafe extern "C" fn() -> usize>,
    pila_pico: Option<unsafe extern "C" fn(usize) -> usize>,
}

impl NyPlataformaC {
    /// Libera TFLM y devuelve la arena compartida (puntero y bytes); `None` si no hay.
    pub fn arena_compartida(&self) -> Option<(*mut u8, usize)> {
        let f = self.arena_compartida?;
        let mut n = 0usize;
        // SAFETY: f es el puntero que fijó plataforma.c; n es un destino válido.
        let p = unsafe { f(&mut n) };
        (!p.is_null() && n > 0).then_some((p, n))
    }

    /// SHA-256 de `datos`; `None` si la plataforma no lo ofrece.
    pub fn sha256(&self, datos: &[u8]) -> Option<[u8; 32]> {
        let f = self.sha256?;
        let mut out = [0u8; 32];
        // SAFETY: datos y out son válidos para la longitud indicada (out mide 32 B).
        unsafe { f(datos.as_ptr(), datos.len(), out.as_mut_ptr()) };
        Some(out)
    }

    /// Pinta la pila libre y devuelve el SP de referencia; `None` si no está disponible.
    pub fn pila_marcar(&self) -> Option<usize> {
        let f = self.pila_marcar?;
        // SAFETY: sin argumentos; la función solo escribe en la pila libre de la tarea.
        Some(unsafe { f() })
    }

    /// Bytes de pila usados por debajo de `sp_ref`; `None` si no está disponible.
    pub fn pila_pico(&self, sp_ref: usize) -> Option<usize> {
        let f = self.pila_pico?;
        // SAFETY: solo lee la pila de la tarea actual.
        Some(unsafe { f(sp_ref) })
    }
}

// Códigos de ny_plataforma.h.
const NY_OK: i32 = 0;
const NY_E_ESQUEMA: i32 = 2;
const NY_E_ASIGNAR: i32 = 3;
const NY_E_TENSORES: i32 = 4;
const NY_E_NO_PREPARADO: i32 = 5;
const NY_E_TAMANO: i32 = 6;

static PLAT: AtomicPtr<NyPlataformaC> = AtomicPtr::new(ptr::null_mut());

fn plat() -> &'static NyPlataformaC {
    let p = PLAT.load(Ordering::Acquire);
    assert!(!p.is_null(), "plataforma sin inicializar");
    // SAFETY: la tabla es estática en plataforma.c y se fija antes de cualquier uso.
    unsafe { &*p }
}

/// Cadena C estática a `&'static str` (vacía si es nula o no es UTF-8).
fn texto(p: *const c_char) -> &'static str {
    if p.is_null() {
        return "";
    }
    // SAFETY: plataforma.c solo pasa literales o búferes estáticos terminados en NUL.
    unsafe { CStr::from_ptr(p) }.to_str().unwrap_or("")
}

// ---- asignador global y pánico ----

struct AsignadorIdf;

unsafe impl GlobalAlloc for AsignadorIdf {
    unsafe fn alloc(&self, l: Layout) -> *mut u8 {
        let p = PLAT.load(Ordering::Acquire);
        if p.is_null() {
            return ptr::null_mut();
        }
        unsafe { ((*p).reservar)(l.size(), l.align()) }
    }
    unsafe fn dealloc(&self, ptr: *mut u8, _l: Layout) {
        let p = PLAT.load(Ordering::Acquire);
        if !p.is_null() {
            unsafe { ((*p).liberar)(ptr) }
        }
    }
}

#[global_allocator]
static ASIGNADOR: AsignadorIdf = AsignadorIdf;

/// Búfer fijo para formatear el mensaje de pánico sin reservar memoria.
struct BufFijo {
    b: [u8; 256],
    n: usize,
}

impl Write for BufFijo {
    fn write_str(&mut self, s: &str) -> core::fmt::Result {
        let k = s.len().min(self.b.len() - self.n);
        self.b[self.n..self.n + k].copy_from_slice(&s.as_bytes()[..k]);
        self.n += k;
        Ok(())
    }
}

#[panic_handler]
fn panico(info: &core::panic::PanicInfo) -> ! {
    let mut b = BufFijo { b: [0; 256], n: 0 };
    let _ = write!(b, "pánico en Rust: {info}");
    let p = PLAT.load(Ordering::Acquire);
    if !p.is_null() {
        unsafe { ((*p).abortar)(b.b.as_ptr(), b.n) };
    }
    loop {}
}

// ---- plataforma ----

struct PlataformaIdf {
    p: &'static NyPlataformaC,
    /// Componentes calculados al arrancar (versiones de los motores Rust, SHA-256 de los pesos).
    extra: Vec<(&'static str, String)>,
}

/// Espera máxima de cada lectura: cede la CPU (vigilantes de FreeRTOS) sin retrasar el
/// timeout de trama incompleta (250 ms).
const ESPERA_LECTURA_MS: u32 = 10;

impl Plataforma for PlataformaIdf {
    fn leer(&mut self, buf: &mut [u8]) -> usize {
        unsafe { (self.p.leer)(buf.as_mut_ptr(), buf.len(), ESPERA_LECTURA_MS) }
    }
    fn escribir(&mut self, datos: &[u8]) -> usize {
        unsafe { (self.p.escribir)(datos.as_ptr(), datos.len()) }
    }
    fn uptime_us(&self) -> u64 {
        unsafe { (self.p.uptime_us)() }
    }
    fn ccount(&self) -> u32 {
        unsafe { (self.p.ccount)() }
    }
    fn cpu_mhz(&self) -> u32 {
        self.p.cpu_mhz
    }
    fn sram_libre(&self) -> usize {
        unsafe { (self.p.sram_libre)() }
    }
    fn psram_libre(&self) -> usize {
        unsafe { (self.p.psram_libre)() }
    }
    fn pila_marcar(&mut self) -> Option<usize> {
        self.p.pila_marcar()
    }
    fn pila_pico(&self, sp_ref: usize) -> Option<usize> {
        self.p.pila_pico(sp_ref)
    }
    fn info(&self) -> InfoPlataforma {
        let p = self.p;
        let rev = texto(p.revision);
        InfoPlataforma {
            firmware: "neuroyams-lab-fw-idf",
            version: texto(p.version),
            commit: texto(p.commit),
            plataforma: "esp-idf",
            revision: (!rev.is_empty()).then(|| String::from(rev)),
            flash_bytes: (p.flash_bytes > 0).then_some(p.flash_bytes as u64),
            psram_bytes: (p.psram_bytes > 0).then_some(p.psram_bytes as usize),
            componentes: {
                let mut c = vec![
                    ("esp_idf", String::from(texto(p.idf))),
                    ("compilador_c", String::from(texto(p.compilador))),
                    ("esp_tflite_micro", String::from(texto(p.tflm_commit))),
                    ("esp_nn", String::from(texto(p.esp_nn_commit))),
                    ("opciones", String::from(texto(p.opciones))),
                    ("nucleo_rust", String::from(env!("CARGO_PKG_VERSION"))),
                    ("variante_firmware", String::from(VARIANTE)),
                ];
                c.extend(self.extra.iter().cloned());
                c
            },
        }
    }
}

/// Variante de los builds diferenciales (B0-B3) con la que se compiló este núcleo.
const VARIANTE: &str = if cfg!(feature = "sin-tflm") {
    "B0:sin-tflm"
} else if cfg!(feature = "optimizado") {
    "B3:tflm+rust-equivalente+rust-optimizado"
} else if cfg!(feature = "equivalente") {
    "B2:tflm+rust-equivalente"
} else {
    "B1:tflm"
};

// ---- motor TFLM + ESP-NN ----

fn dtype_de(tipo: i32) -> Option<Dtype> {
    match tipo {
        0 => Some(Dtype::Uint8),
        1 => Some(Dtype::Int8),
        2 => Some(Dtype::Int16),
        3 => Some(Dtype::Int32),
        4 => Some(Dtype::Float32),
        _ => None,
    }
}

fn info_tensor(t: &NyTensorC) -> InfoTensor {
    let n = (t.ndims.max(0) as usize).min(NY_MAX_DIMS);
    InfoTensor {
        dtype: dtype_de(t.tipo),
        forma: t.dims[..n].iter().map(|&d| d.max(0) as usize).collect(),
        escala: (t.cuantizado != 0).then_some(t.escala as f64),
        punto_cero: (t.cuantizado != 0).then_some(t.punto_cero as i64),
        bytes: t.bytes as usize,
    }
}

fn hex(b: &[u8]) -> String {
    let mut s = String::with_capacity(b.len() * 2);
    for x in b {
        let _ = write!(s, "{x:02x}");
    }
    s
}

struct Activo {
    modelo: String,
    entrada: NyTensorC,
    salida: NyTensorC,
    arena_usada: u32,
    arena_total: u32,
    perfil: bool,
}

struct MotorTflm {
    p: &'static NyPlataformaC,
    activo: Option<Activo>,
}

impl MotorTflm {
    fn indice(&self, nombre: &str) -> Option<i32> {
        let n = unsafe { (self.p.tflm_num_modelos)() };
        (0..n).find(|&i| {
            let mut m = NyModeloC { nombre: ptr::null(), bytes: 0, sha256: [0; 32] };
            let r = unsafe { (self.p.tflm_modelo)(i, &mut m) };
            r == NY_OK && texto(m.nombre) == nombre
        })
    }
}

impl Motor for MotorTflm {
    fn nombre(&self) -> &'static str {
        "tflm-esp-nn"
    }
    fn tipo(&self) -> &'static str {
        "neuronal"
    }
    fn modelos(&self) -> Vec<InfoModelo> {
        let n = unsafe { (self.p.tflm_num_modelos)() };
        (0..n).filter_map(|i| {
            let mut m = NyModeloC { nombre: ptr::null(), bytes: 0, sha256: [0; 32] };
            (unsafe { (self.p.tflm_modelo)(i, &mut m) } == NY_OK).then(|| InfoModelo {
                nombre: String::from(texto(m.nombre)),
                bytes: m.bytes as usize,
                sha256: Some(hex(&m.sha256)),
            })
        }).collect()
    }

    fn configurar(&mut self, modelo: Option<&str>, modo: Modo) -> Result<Option<Preparado>, ErrorMotor> {
        let nombre = modelo.ok_or_else(|| ErrorMotor::ModeloDesconocido("falta el campo modelo".into()))?;
        let i = self.indice(nombre).ok_or_else(|| ErrorMotor::ModeloDesconocido(nombre.into()))?;
        // Solo inspección mide por operador; observación y benchmark usan el intérprete
        // sin perfilador.
        let perfilar = modo == Modo::Inspeccion;
        self.activo = None;
        let mut out = core::mem::MaybeUninit::<NyPreparadoC>::zeroed();
        let r = unsafe { (self.p.tflm_preparar)(i, perfilar as i32, out.as_mut_ptr()) };
        match r {
            NY_OK => {}
            NY_E_ESQUEMA => return Err(ErrorMotor::Runtime("versión de esquema del modelo no admitida".into())),
            NY_E_ASIGNAR => return Err(ErrorMotor::Runtime("AllocateTensors falló (ver LOG de TFLM)".into())),
            NY_E_TENSORES => return Err(ErrorMotor::Runtime("el modelo no tiene una sola entrada y una sola salida".into())),
            c => return Err(ErrorMotor::Runtime(format!("tflm_preparar devolvió {c}"))),
        }
        let o = unsafe { out.assume_init() };
        self.activo = Some(Activo {
            modelo: String::from(nombre),
            entrada: o.entrada,
            salida: o.salida,
            arena_usada: o.arena_usada,
            arena_total: o.arena_total,
            perfil: o.perfil != 0,
        });
        Ok(Some(Preparado {
            entrada: info_tensor(&o.entrada),
            salida: info_tensor(&o.salida),
            operadores: o.operadores,
            perfil_por_operador: o.perfil != 0,
        }))
    }

    fn inferir(&mut self, x: &Tensor, _modo: Modo) -> Result<Salida, ErrorMotor> {
        let a = self.activo.as_ref().ok_or(ErrorMotor::ModeloNoPreparado)?;
        let e = info_tensor(&a.entrada);
        if e.dtype != Some(x.dtype) || e.forma != x.forma || e.bytes != x.datos.len() {
            return Err(ErrorMotor::EntradaIncompatible(format!(
                "{} espera {} {:?} ({} B); llegó {} {:?} ({} B)",
                a.modelo, e.dtype.map(Dtype::nombre).unwrap_or("?"), e.forma, e.bytes,
                x.dtype.nombre(), x.forma, x.datos.len())));
        }
        let mut ciclos = 0u32;
        let r = unsafe { (self.p.tflm_invocar)(x.datos.as_ptr(), x.datos.len(), &mut ciclos) };
        match r {
            NY_OK => {}
            NY_E_NO_PREPARADO => return Err(ErrorMotor::ModeloNoPreparado),
            NY_E_TAMANO => return Err(ErrorMotor::EntradaIncompatible("tamaño de entrada".into())),
            c => return Err(ErrorMotor::Runtime(format!("Invoke falló (código {c})"))),
        }
        let mut n = 0usize;
        let ptr_salida = unsafe { (self.p.tflm_salida)(&mut n) };
        if ptr_salida.is_null() {
            return Err(ErrorMotor::Runtime("sin tensor de salida".into()));
        }
        let s = info_tensor(&a.salida);
        let mut datos = datos_vacios(n)?;
        datos.extend_from_slice(unsafe { core::slice::from_raw_parts(ptr_salida, n) });
        Ok(Salida {
            nombre: "salida",
            tensor: Tensor {
                dtype: s.dtype.ok_or_else(|| ErrorMotor::Runtime("dtype de salida no admitido".into()))?,
                forma: s.forma,
                escala: s.escala,
                punto_cero: s.punto_cero,
                datos,
            },
            ciclos_motor: Some(ciclos as u64),
        })
    }

    fn memoria(&self) -> MemoriaMotor {
        match &self.activo {
            Some(a) => MemoriaMotor {
                arena_total: Some(a.arena_total as u64),
                arena_bytes: Some(a.arena_usada as u64),
                // TFLM no separa scratch y persistente sin RecordingMicroInterpreter: null.
                scratch_bytes: None,
                persistente_bytes: None,
            },
            None => MemoriaMotor::default(),
        }
    }

    fn por_operador(&self) -> Option<Vec<OpPerfil>> {
        if !self.activo.as_ref().is_some_and(|a| a.perfil) {
            return None;
        }
        let n = unsafe { (self.p.tflm_perfil_n)() };
        Some((0..n).filter_map(|k| {
            let (mut op, mut c) = (ptr::null::<c_char>(), 0u32);
            (unsafe { (self.p.tflm_perfil_op)(k, &mut op, &mut c) } == NY_OK).then(|| OpPerfil {
                indice: k as u32,
                operador: String::from(texto(op)),
                ciclos: c as u64,
            })
        }).collect())
    }

    fn mensajes(&mut self) -> Vec<String> {
        let mut buf = vec![0u8; 512];
        let mut todo = Vec::new();
        loop {
            let k = unsafe { (self.p.tflm_mensajes)(buf.as_mut_ptr(), buf.len()) };
            if k == 0 {
                break;
            }
            todo.extend_from_slice(&buf[..k]);
        }
        String::from_utf8_lossy(&todo)
            .split('\n')
            .filter(|l| !l.trim().is_empty())
            .map(String::from)
            .collect()
    }
}

// ---- motores Rust AOT (Fase II) ----

/// Arena compartida con TFLM: `arena_compartida` libera el intérprete de TFLM y devuelve `g_arena`.
#[cfg(feature = "equivalente")]
struct FuenteArenaIdf;

#[cfg(feature = "equivalente")]
impl neuroyams_lab_motor_aot::FuenteArena for FuenteArenaIdf {
    fn tomar(&mut self) -> Option<&'static mut [u8]> {
        let (p, n) = plat().arena_compartida()?;
        // SAFETY: `g_arena` es estática y de `n` bytes; solo el motor activo la usa a la vez
        // (la sesión es de un solo hilo y TFLM queda liberado por `arena_compartida`).
        Some(unsafe { core::slice::from_raw_parts_mut(p, n) })
    }
}

/// Tamaño y SHA-256 que el firmware calculó al arrancar sobre el blob `.tflite` embebido con ese nombre.
#[cfg(feature = "equivalente")]
fn sha_blob(nombre: &str) -> Option<(usize, [u8; 32])> {
    let p = plat();
    let n = unsafe { (p.tflm_num_modelos)() };
    (0..n).find_map(|i| {
        let mut m = NyModeloC { nombre: ptr::null(), bytes: 0, sha256: [0; 32] };
        let r = unsafe { (p.tflm_modelo)(i, &mut m) };
        (r == NY_OK && texto(m.nombre) == nombre).then_some((m.bytes as usize, m.sha256))
    })
}

#[cfg(feature = "equivalente")]
const COMPONENTES_PESOS_EQUIVALENTE: [&str; 3] = [
    "aot_colabnas-k2-c3_pesos",
    "aot_wv-anas-benalla_pesos",
    "aot_wv-benx13_pesos",
];

#[cfg(feature = "optimizado")]
const COMPONENTES_PESOS_OPTIMIZADO: [&str; 3] = [
    "aot_colabnas-k2-c3_pesos_optimizada",
    "aot_wv-anas-benalla_pesos_optimizada",
    "aot_wv-benx13_pesos_optimizada",
];

/// Registra los motores Rust y devuelve los componentes de procedencia para `IDENTIDAD`.
#[cfg(feature = "equivalente")]
fn registrar_motores_rust(motores: &mut Vec<Box<dyn Motor>>) -> Vec<(&'static str, String)> {
    use neuroyams_lab_motor_aot::MotorAot;
    let mut extra: Vec<(&'static str, String)> = vec![
        ("rustc_esp", String::from(env!("NY_RUSTC_VERSION"))),
        ("generador_aot", String::from(env!("NY_GENERADOR_AOT"))),
    ];
    let mut eq = MotorAot::new("rust-equivalente", &neuroyams_modelos_aot::MODELOS_EQUIVALENTE, FuenteArenaIdf, sha_blob);
    // SHA-256 de los pesos estáticos calculado en el dispositivo (diseño §7.6).
    for (k, s) in eq.verificar_pesos(&neuroyams_modelos_aot::PESOS_EQUIVALENTE, &COMPONENTES_PESOS_EQUIVALENTE,
                                     |w| plat().sha256(w)) {
        extra.push((*k, hex(s)));
    }
    motores.push(Box::new(eq));
    // Motor optimizado (PT3, rama implementacion/fase2-optimizada): kernels con carriles PIE (característica
    // `pie` de neuroyams-modelos-aot, activada por `optimizado`).
    #[cfg(feature = "optimizado")]
    {
        // Versión de la variante optimizada (v2: conv_accx y dw_anillo); el nombre del motor no cambia.
        extra.push(("rust_optimizado_version", String::from(neuroyams_modelos_aot::VERSION_OPTIMIZADO)));
        let mut op = MotorAot::new("rust-optimizado", &neuroyams_modelos_aot::MODELOS_OPTIMIZADO, FuenteArenaIdf, sha_blob);
        for (k, s) in op.verificar_pesos(&neuroyams_modelos_aot::PESOS_OPTIMIZADO, &COMPONENTES_PESOS_OPTIMIZADO,
                                         |w| plat().sha256(w)) {
            extra.push((*k, hex(s)));
        }
        motores.push(Box::new(op));
    }
    extra
}

/// Punto de entrada llamado desde `app_main` (plataforma.c). No vuelve.
///
/// # Safety
/// `p` debe apuntar a una `NyPlataformaC` estática y completa.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn ny_nucleo_ejecutar(p: *const NyPlataformaC) {
    PLAT.store(p as *mut NyPlataformaC, Ordering::Release);
    let p = plat();
    let mut motores = motores_diagnostico();
    #[cfg(not(feature = "sin-tflm"))]
    motores.push(Box::new(MotorTflm { p, activo: None }));
    #[cfg(feature = "equivalente")]
    let extra = registrar_motores_rust(&mut motores);
    #[cfg(not(feature = "equivalente"))]
    let extra = Vec::new();
    let mut sesion = Sesion::new(PlataformaIdf { p, extra }, motores);
    let mut buf = vec![0u8; 4096];
    loop {
        sesion.paso(&mut buf);
    }
}
