//! Pruebas de equivalencia de los kernels v2 (`conv_accx`, `dw_anillo` y la recuantización ACCX) en el host.
//! Ejecutar en *release*: `cargo test --release --test optimizado_v2`.

use neuroyams_kernels::aritmetica::mbqm;
use neuroyams_kernels::optimizado::accx;
use neuroyams_kernels::optimizado::aritmetica::{param_accx, recuantizar_accx, recuantizar_accx_comprobado};
use neuroyams_kernels::optimizado::autoprueba::{self, Rng};
use neuroyams_kernels::optimizado::carriles::{Modelo, Volcado, desempaquetar, empaquetar};
use neuroyams_kernels::optimizado::dw_anillo::desempaquetar_palabras;

fn esperado(x: i32, m: i32, rs: u32, zp: i32, lo: i32, hi: i32) -> i8 {
    mbqm(x, m, -(rs as i32)).wrapping_add(zp).max(lo).min(hi) as i8
}

/// Lema 3 (recuantización ACCX), exhaustivo en `|x| <= 2^21` (los acumuladores de los tres modelos cumplen
/// `|x| <= 898 018 < 2^20`) para los multiplicadores extremos, todos los `rs ∈ [1, 21]` y `zp ∈ {-128, 0, 127}`.
#[test]
fn recuantizar_accx_exhaustivo_en_el_dominio_de_los_modelos() {
    for &m in &[1i32 << 30, (1 << 30) + 1, 1_518_500_250, i32::MAX - 1, i32::MAX] {
        for rs in 1..=21u32 {
            for &zp in &[-128i32, 0, 127] {
                for x in -(1i32 << 21)..=(1 << 21) {
                    // b' = x, acc = 0 y también b' = 0, acc = x (las dos formas de llegar a x).
                    let p = param_accx(x.clamp(-(1 << 29) + 1, (1 << 29) - 1), m, rs, zp);
                    assert_eq!(recuantizar_accx(0, &p, -128, 127), esperado(x, m, rs, zp, -128, 127), "m={m} rs={rs} zp={zp} x={x}");
                    let q = param_accx(0, m, rs, zp);
                    assert_eq!(recuantizar_accx(x, &q, -128, 127), esperado(x, m, rs, zp, -128, 127), "m={m} rs={rs} zp={zp} x={x}");
                }
            }
        }
    }
}

/// Lema 3, aleatorio en todo su dominio: `|acc + b'| < 2^29`, `m ∈ [2^30, 2^31)`, `rs ∈ [1, 21]`, `zp` y clamp
/// arbitrarios (10^7 casos con semilla fija). La versión comprobada no debe abortar.
#[test]
fn recuantizar_accx_aleatorio_en_todo_el_dominio() {
    let mut r = Rng(0xACC5);
    for i in 0..10_000_000u32 {
        let m = match i % 7 { 0 => 1 << 30, 1 => i32::MAX, _ => r.rango(1 << 30, i32::MAX as i64) as i32 };
        let rs = if i % 5 == 0 { r.elegir(&[1u32, 21]) } else { r.rango(1, 21) as u32 };
        let x = r.rango(-(1i64 << 29) + 1, (1 << 29) - 1) as i32;
        let b = r.rango((x as i64 - (1i64 << 29) + 1).max(-(1i64 << 29) + 1), (x as i64 + (1i64 << 29) - 1).min((1 << 29) - 1)) as i32;
        let acc = x - b;
        let zp = r.rango(-128, 127) as i32;
        let (lo, hi) = if i % 3 == 0 { (-128, 127) } else { let a = r.rango(-128, 127); (a as i32, r.rango(a, 127) as i32) };
        let p = param_accx(b, m, rs, zp);
        let e = esperado(x, m, rs, zp, lo, hi);
        assert_eq!(recuantizar_accx(acc, &p, lo, hi), e, "acc={acc} b={b} m={m} rs={rs} zp={zp}");
        assert_eq!(recuantizar_accx_comprobado(acc, &p, lo, hi), e);
    }
}

/// El desempaquetado por palabras es igual al de la v1 (por bytes) en volcados aleatorios y extremos.
#[test]
fn desempaquetar_palabras_igual_a_v1() {
    let mut r = Rng(0xD0D0);
    let mut v = Volcado::default();
    let (mut a, mut b) = ([0i32; 16], [0i32; 16]);
    for i in 0..2_000_000u32 {
        let mut c = [0i32; 16];
        for (j, x) in c.iter_mut().enumerate() {
            *x = match (i + j as u32) % 5 { 0 => -(1 << 19), 1 => (1 << 19) - 1, _ => r.rango(-(1 << 19), (1 << 19) - 1) as i32 };
        }
        empaquetar(&c, &mut v);
        desempaquetar(&v, &mut a);
        desempaquetar_palabras(&v, &mut b);
        assert_eq!(a, c);
        assert_eq!(b, c);
    }
}

/// Autoprueba v2 con los modelos portables (ACCX y carriles): `conv_accx` y `dw_anillo` frente a la referencia
/// en miles de formas y parámetros aleatorios y extremos, 0 discrepancias y 0 omitidos.
#[test]
fn autoprueba_v2_con_modelos() {
    let mut trabajo = vec![0u128; 160 * 1024 / 16];
    // SAFETY de prueba: vista en bytes alineada a 16.
    let t = unsafe { core::slice::from_raw_parts_mut(trabajo.as_mut_ptr() as *mut u8, 160 * 1024) };
    for semilla in [1u64, 2, 3, 0xC0FFEE] {
        let inf = autoprueba::ejecutar_v2(&mut accx::Modelo::default(), &mut Modelo::default(), semilla, 1500, t);
        assert_eq!((inf.casos_con_fallo, inf.omitidos), (0, 0), "{inf:?}");
        assert_eq!(inf.casos_conv + inf.casos_dw, 1500);
        println!("NY-AUTOPRUEBA-V2-HOST semilla={} conv_accx={} dw_anillo={} omitidos={} bytes={} casos_con_fallo={} huella={:08x}",
                 inf.semilla, inf.casos_conv, inf.casos_dw, inf.omitidos, inf.bytes_comparados, inf.casos_con_fallo, inf.huella);
    }
}
