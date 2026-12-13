//! Motor Rust de los dos detectores de personas del conteo.
//!
//! Los grafos los genera `scripts/fase2/generar_detectores.py` en la carpeta `NY_DET_AOT`
//! (fuera del repositorio). Cada grafo es una secuencia estática de kernels de
//! `neuroyams-kernels` sobre tramos de una arena planificada como en TFLM.
//!
//! Variantes: 0 = equivalente (kernels de referencia); 1 = optimizada (convoluciones 1×1
//! con un bucle específico, bit a bit igual a la referencia).
//!
//! Interfaz C (detector_usb.cc):
//! - `size_t ny_det_arena(unsigned modelo, unsigned variante)`
//! - `int ny_det_run(unsigned modelo, unsigned variante, const void* entrada, void* trabajo,
//!   size_t bytes, void* s0, void* s1, void* s2)`
//!
//! con `modelo` 0 = Swift-YOLO 192 y 1 = tinyengine detection.
#![no_std]

use neuroyams_kernels::aritmetica::mbqm;
use neuroyams_kernels::{referencia, Add, Conv, Forma, Pool};

pub mod swift;

pub use neuroyams_post_conteo::{ny_rust_swift_personas, ny_rust_te_personas, Caja};

// --- Ayudantes del código generado ----------------------------------------------------------------

/// Tramo de lectura de la arena. El generador comprueba que no se solapa con la salida del paso.
#[inline(always)]
unsafe fn leer<'a>(a: *mut u8, ini: usize, n: usize) -> &'a [i8] {
    core::slice::from_raw_parts(a.add(ini) as *const i8, n)
}

/// Tramo de escritura de la arena.
#[inline(always)]
unsafe fn escribir<'a>(a: *mut u8, ini: usize, n: usize) -> &'a mut [i8] {
    core::slice::from_raw_parts_mut(a.add(ini) as *mut i8, n)
}

fn bytes_i8(b: &'static [u8]) -> &'static [i8] {
    // SAFETY: u8 e i8 tienen el mismo tamaño y alineación.
    unsafe { core::slice::from_raw_parts(b.as_ptr() as *const i8, b.len()) }
}

/// `TfLiteRound` (std::round): redondeo a la mitad lejos de cero, exacto para |x| < 2^23.
fn redondear(x: f32) -> i32 {
    if !(x.abs() < 8_388_608.0) {
        return x as i32; // ya entero (o NaN → 0); `as` satura como el clamp posterior
    }
    let t = x as i32; // trunca hacia cero
    let f = x - t as f32; // exacto
    if f >= 0.5 {
        t + 1
    } else if f <= -0.5 {
        t - 1
    } else {
        t
    }
}

/// QUANTIZE float32 → int8 (`reference_ops::AffineQuantize`): `round(x / scale) + zp`.
fn cuantizar(e: &[i8], s: &mut [i8], escala: f32, zp: i32) {
    for (x, y) in e.chunks_exact(4).zip(s.iter_mut()) {
        let v = f32::from_le_bytes([x[0] as u8, x[1] as u8, x[2] as u8, x[3] as u8]);
        *y = redondear(v / escala).saturating_add(zp).clamp(-128, 127) as i8;
    }
}

/// QUANTIZE int8 → int8 (`reference_ops::Requantize`).
fn recuantizar(e: &[i8], s: &mut [i8], ze: i32, zs: i32, mult: i32, shift: i32) {
    for (x, y) in e.iter().zip(s.iter_mut()) {
        *y = (mbqm(i32::from(*x) - ze, mult, shift) + zs).clamp(-128, 127) as i8;
    }
}

/// DEQUANTIZE int8 → float32 (`reference_ops::Dequantize`): `float(double(scale) * (x - zp))`.
fn descuantizar(e: &[i8], s: &mut [i8], escala: f32, zp: i32) {
    for (x, y) in e.iter().zip(s.chunks_exact_mut(4)) {
        let v = (f64::from(escala) * f64::from(i32::from(*x) - zp)) as f32;
        for (d, b) in y.iter_mut().zip(v.to_le_bytes()) {
            *d = b as i8;
        }
    }
}

/// RESIZE_NEAREST_NEIGHBOR con factor entero (sin align_corners): `floor(y * in / out)`,
/// que con factor entero coincide con y sin `half_pixel_centers`.
fn ampliar(e: &[i8], s: &mut [i8], fe: Forma, fs: Forma) {
    let (fy, fx) = ((fs.h / fe.h) as usize, (fs.w / fe.w) as usize);
    let c = fe.c as usize;
    for y in 0..fs.h as usize {
        for x in 0..fs.w as usize {
            let o = ((y / fy) * fe.w as usize + x / fx) * c;
            let d = (y * fs.w as usize + x) * c;
            s[d..d + c].copy_from_slice(&e[o..o + c]);
        }
    }
}

/// CONV_2D 1×1, stride 1, sin grupos: mismo acumulado y recuantización que
/// `referencia::conv2d`, recorriendo los datos en orden de memoria.
#[allow(clippy::too_many_arguments)]
fn puntual(p: &Conv, fe: Forma, e: &[i8], fw: Forma, w: &[i8], b: &[i32], fs: Forma, s: &mut [i8]) {
    let cin = fe.c as usize;
    let cout = fs.c as usize;
    debug_assert!(fw.c as usize == cin && fw.n as usize == cout && fw.h == 1 && fw.w == 1);
    let (lo, hi) = (i32::from(p.act.0), i32::from(p.act.1));
    for (x, y) in e.chunks_exact(cin).zip(s.chunks_exact_mut(cout)) {
        for (oc, (filtro, d)) in w.chunks_exact(cin).zip(y.iter_mut()).enumerate() {
            let mut acc: i32 = 0;
            for (xi, wi) in x.iter().zip(filtro) {
                acc = acc.wrapping_add(i32::from(*wi) * (i32::from(*xi) + p.off_entrada));
            }
            if !b.is_empty() {
                acc = acc.wrapping_add(b[oc]);
            }
            acc = mbqm(acc, p.mult[oc], i32::from(p.shift[oc])).wrapping_add(p.off_salida);
            *d = acc.clamp(lo, hi) as i8;
        }
    }
}

// --- Grafos generados -----------------------------------------------------------------------------

#[allow(clippy::all, unused_unsafe)]
mod grafo_swift {
    include!(concat!(env!("NY_DET_AOT"), "/swift.rs"));
}

#[allow(clippy::all, unused_unsafe)]
mod grafo_tiny {
    include!(concat!(env!("NY_DET_AOT"), "/tiny.rs"));
}

/// Bytes de arena (alineada a 16 B) que necesita `ny_det_run`.
#[no_mangle]
pub extern "C" fn ny_det_arena(modelo: u32, variante: u32) -> usize {
    match (modelo, variante) {
        (0, 0 | 1) => grafo_swift::ARENA,
        (1, 0 | 1) => grafo_tiny::ARENA,
        _ => 0,
    }
}

/// Ejecuta un detector. Copia `entrada` (tensor de entrada del modelo) a la arena y escribe las
/// salidas en `s0..s2` con la misma disposición que los tensores de salida de TFLM.
///
/// # Safety
/// `trabajo` apunta a `bytes` bytes escribibles alineados a 16; `entrada` y las salidas tienen el
/// tamaño de los tensores del modelo y no se solapan con `trabajo`.
#[no_mangle]
#[allow(clippy::too_many_arguments)]
pub unsafe extern "C" fn ny_det_run(
    modelo: u32,
    variante: u32,
    entrada: *const u8,
    trabajo: *mut u8,
    bytes: usize,
    s0: *mut u8,
    s1: *mut u8,
    s2: *mut u8,
) -> i32 {
    let necesario = ny_det_arena(modelo, variante);
    if necesario == 0 || bytes < necesario || trabajo.is_null() || entrada.is_null() || s0.is_null()
    {
        return -1;
    }
    let opt = variante == 1;
    match modelo {
        0 => grafo_swift::ejecutar(trabajo, entrada, [s0, s1, s2], opt),
        _ => {
            if s1.is_null() || s2.is_null() {
                return -1;
            }
            grafo_tiny::ejecutar(trabajo, entrada, [s0, s1, s2], opt)
        }
    }
    0
}

#[cfg(all(not(test), target_os = "none"))]
#[panic_handler]
fn panico(_: &core::panic::PanicInfo) -> ! {
    extern "C" {
        fn abort() -> !;
    }
    // SAFETY: abort() de newlib/ESP-IDF no retorna.
    unsafe { abort() }
}
