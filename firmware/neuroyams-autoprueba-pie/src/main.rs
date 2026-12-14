//! Autoprueba en la placa de los kernels PIE de la variante optimizada (PT3.4, diseño §10).
//!
//! **v2** (`docs/fase2/optimizada-v2.md`): además de los kernels de la v1 (`conv` y `dw`, líneas
//! `NY-AUTOPRUEBA-PIE`, con las mismas huellas que en la placa el 2026-12-09), ejecuta los kernels nuevos
//! `conv_accx` (ACCX, ventanas no alineadas `ee.ld.128.usar.ip` + `ee.src.q`, `rur.accx_0`) y `dw_anillo`
//! (`ee.vmulas.s8.qacc.ld.xp`), líneas `NY-AUTOPRUEBA-PIE-V2`. Huellas esperadas del host en
//! `results/fases/fase2/v2/autoprueba-esperado-host.json`.
//!
//! Ejecuta `neuroyams_kernels::optimizado::autoprueba` con los carriles PIE (`asm!` con `ee.*`) y, como control,
//! con el modelo portable de carriles en la misma placa. Para cada semilla imprime una línea
//! `NY-AUTOPRUEBA-PIE ...` con los casos, los bytes comparados, los casos con fallo y la huella FNV-1a de todas
//! las salidas optimizadas. Criterio: 0 casos con fallo con PIE, y la huella de PIE igual a la del modelo en la
//! placa y a la del host (`results/fases/fase2/optimizada/autoprueba-placa/esperado-host.json`).
//!
//! **v4:** antes de la autoprueba mide por etapas el DEPTHWISE con anillo en tres formas de WV-Anas-Benalla
//! ([`neuroyams_kernels::optimizado::perfil_dw`], CCOUNT, mínimo de [`REPETICIONES`] ejecuciones) y lo imprime en
//! líneas `NY-PERFIL-DW`, con `igual=1` si las salidas v4 y v3 son bit a bit las de la referencia.
//!
//! El coprocesador PIE es el CP3 (`cop_ai`) [F: ESP-IDF v5.5.4,
//! components/xtensa/esp32s3/include/xtensa/config/tie.h:35-50]; en bare-metal CPENABLE arranca a 0, así que se
//! habilita su bit antes de la primera instrucción `ee.*`.
#![no_std]
#![no_main]
#![feature(asm_experimental_arch)]

use esp_backtrace as _;
use esp_hal::clock::CpuClock;
use esp_hal::main;
use esp_println::println;
use neuroyams_kernels::optimizado::accx;
use neuroyams_kernels::optimizado::autoprueba::{self, Informe};
use neuroyams_kernels::optimizado::carriles::{Modelo, Pie};
use neuroyams_kernels::optimizado::perfil_dw::{self, Medida};

esp_bootloader_esp_idf::esp_app_desc!();

/// Semillas y casos: los mismos que el registro esperado del host.
const SEMILLAS: [u64; 4] = [1, 2, 3, 0xC0FFEE];
const CASOS: u32 = 1500;
const BYTES_TRABAJO: usize = 160 * 1024;

#[repr(C, align(16))]
struct Trabajo([u8; BYTES_TRABAJO]);

/// Ejecuciones por medida del perfil (se toma el mínimo).
const REPETICIONES: u32 = 20;
/// Medidas del perfil: capas × variantes.
const MEDIDAS: usize = perfil_dw::CAPAS.len() * perfil_dw::VARIANTES.len();

static mut TRABAJO: Trabajo = Trabajo([0; BYTES_TRABAJO]);

/// Habilita el coprocesador 3 (PIE) en CPENABLE.
fn habilitar_pie() -> u32 {
    let antes: u32;
    // SAFETY: solo modifica CPENABLE (activa el bit 3); `rsync` espera a que la escritura surta efecto.
    unsafe {
        core::arch::asm!(
            "rsr.cpenable {a}",
            "movi {t}, 8",
            "or {t}, {t}, {a}",
            "wsr.cpenable {t}",
            "rsync",
            a = out(reg) antes,
            t = out(reg) _,
            options(nostack),
        );
    }
    antes
}

/// Contador de ciclos de la CPU (CCOUNT).
fn ccount() -> u32 {
    let c: u32;
    // SAFETY: solo lee el registro especial CCOUNT.
    unsafe { core::arch::asm!("rsr.ccount {c}", c = out(reg) c, options(nostack, nomem)) };
    c
}

fn imprimir_perfil(m: &Medida, igual: Option<bool>) {
    let ig = match igual { Some(true) => 1, Some(false) => 0, None => -1 };
    println!("NY-PERFIL-DW capa={} variante={} ciclos={} salidas={} igual={}", m.capa, m.variante, m.ciclos,
             m.salidas, ig);
}

fn imprimir(motor: &str, inf: &Informe) {
    imprimir_con("NY-AUTOPRUEBA-PIE", "conv", "dw", motor, inf)
}

fn imprimir_v2(motor: &str, inf: &Informe) {
    imprimir_con("NY-AUTOPRUEBA-PIE-V2", "conv_accx", "dw_anillo", motor, inf)
}

fn imprimir_con(etiqueta: &str, k0: &str, k1: &str, motor: &str, inf: &Informe) {
    let (caso, kernel, indice, esperado, obtenido) = match inf.primer_fallo {
        Some(f) => (f.caso as i64, f.kernel as i64, f.indice as i64, f.esperado as i64, f.obtenido as i64),
        None => (-1, -1, -1, 0, 0),
    };
    println!(
        "{} motor={} semilla={} {}={} {}={} omitidos={} bytes={} casos_con_fallo={} huella={:08x} \
         primer_fallo=caso:{},kernel:{},indice:{},esperado:{},obtenido:{}",
        etiqueta, motor, inf.semilla, k0, inf.casos_conv, k1, inf.casos_dw, inf.omitidos, inf.bytes_comparados,
        inf.casos_con_fallo, inf.huella, caso, kernel, indice, esperado, obtenido
    );
}

#[main]
fn main() -> ! {
    let _p = esp_hal::init(esp_hal::Config::default().with_cpu_clock(CpuClock::max()));
    let retardo = esp_hal::delay::Delay::new();
    // Margen para abrir la captura serie después del reinicio.
    retardo.delay_millis(3000);
    let cpenable_antes = habilitar_pie();
    println!("NY-AUTOPRUEBA-PIE inicio version={} kernels={} cpenable_antes={:#x} casos={} trabajo={}",
             env!("CARGO_PKG_VERSION"), neuroyams_kernels::optimizado::VERSION, cpenable_antes, CASOS, BYTES_TRABAJO);
    // SAFETY: único acceso al búfer estático, desde la única tarea del programa.
    let trabajo: &mut [u8] = unsafe { &mut (*core::ptr::addr_of_mut!(TRABAJO)).0 };
    // v4: perfil por etapas del DEPTHWISE.
    let mut medidas = [Medida { capa: "", variante: "", ciclos: 0, salidas: 0 }; MEDIDAS];
    let mut n_med = 0;
    let igual = perfil_dw::perfilar(&mut Pie, ccount, trabajo, REPETICIONES, |m| {
        if n_med < MEDIDAS {
            medidas[n_med] = m;
            n_med += 1;
        }
    });
    for m in &medidas[..n_med] {
        imprimir_perfil(m, igual);
    }
    let mut ok = igual == Some(true);
    let mut informes = [(Informe::default(), Informe::default()); SEMILLAS.len()];
    for (i, &s) in SEMILLAS.iter().enumerate() {
        let pie = autoprueba::ejecutar_pie(s, CASOS, trabajo);
        imprimir("pie", &pie);
        let modelo = autoprueba::ejecutar(&mut Modelo::default(), s, CASOS, trabajo);
        imprimir("modelo", &modelo);
        ok &= pie.casos_con_fallo == 0 && modelo.casos_con_fallo == 0 && pie.huella == modelo.huella
            && pie.omitidos == 0;
        informes[i] = (pie, modelo);
    }
    // v2: conv_accx y dw_anillo.
    let mut informes_v2 = [(Informe::default(), Informe::default()); SEMILLAS.len()];
    for (i, &s) in SEMILLAS.iter().enumerate() {
        let pie = autoprueba::ejecutar_pie_v2(s, CASOS, trabajo);
        imprimir_v2("pie", &pie);
        let modelo = autoprueba::ejecutar_v2(&mut accx::Modelo::default(), &mut Modelo::default(), s, CASOS, trabajo);
        imprimir_v2("modelo", &modelo);
        ok &= pie.casos_con_fallo == 0 && modelo.casos_con_fallo == 0 && pie.huella == modelo.huella
            && pie.omitidos == 0;
        informes_v2[i] = (pie, modelo);
    }
    println!("NY-AUTOPRUEBA-PIE resultado={}", if ok { "OK" } else { "FALLO" });
    // Repite el resumen para que una captura abierta tarde lo vea entero.
    let mut vuelta = 0u32;
    loop {
        retardo.delay_millis(2000);
        vuelta += 1;
        println!("NY-AUTOPRUEBA-PIE repeticion={}", vuelta);
        for m in &medidas[..n_med] {
            imprimir_perfil(m, igual);
        }
        for (pie, modelo) in informes.iter() {
            imprimir("pie", pie);
            imprimir("modelo", modelo);
        }
        for (pie, modelo) in informes_v2.iter() {
            imprimir_v2("pie", pie);
            imprimir_v2("modelo", modelo);
        }
        println!("NY-AUTOPRUEBA-PIE resultado={}", if ok { "OK" } else { "FALLO" });
    }
}
