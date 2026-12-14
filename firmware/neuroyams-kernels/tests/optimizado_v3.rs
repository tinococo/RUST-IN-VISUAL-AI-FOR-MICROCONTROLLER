//! Pruebas de la recuantización v3: Lema R2 (sin corrección de signo con `lo >= zp`) y la tesela canal a canal.
//! Ejecutar en *release*: `cargo test --release --test optimizado_v3`.

use neuroyams_kernels::aritmetica::mbqm;
use neuroyams_kernels::optimizado::aritmetica::{
    ParamAccx, TESELA, param_accx, recuantizar_accx, recuantizar_accx_relu, recuantizar_tesela, sin_correccion, zp_de,
};
use neuroyams_kernels::optimizado::autoprueba::Rng;

fn esperado(x: i32, m: i32, rs: u32, zp: i32, lo: i32, hi: i32) -> i8 {
    mbqm(x, m, -(rs as i32)).wrapping_add(zp).max(lo).min(hi) as i8
}

/// `zp_de` recupera el punto cero de los parámetros en todo el dominio.
#[test]
fn zp_de_recupera_el_punto_cero() {
    for rs in 1..=21u32 {
        for zp in -128..=127 {
            assert_eq!(zp_de(&param_accx(12345, 1 << 30, rs, zp)), zp, "rs={rs} zp={zp}");
        }
    }
}

/// Lema R2, exhaustivo en `|x| <= 2^20` para multiplicadores extremos, todos los `rs ∈ [1, 21]`, varios `zp` y
/// todos los `lo` con `lo >= zp` en una rejilla que incluye `lo = zp` y `lo = zp + 1`.
#[test]
fn lema_r2_exhaustivo() {
    for &m in &[1i32 << 30, (1 << 30) + 1, 1_518_500_250, i32::MAX] {
        for rs in 1..=21u32 {
            for &zp in &[-128i32, -37, 0, 5, 127] {
                let p = param_accx(0, m, rs, zp);
                let los: Vec<i32> = [zp, zp + 1, zp + 7, 127].into_iter().filter(|&l| (zp..=127).contains(&l)).collect();
                for &lo in &los {
                    assert!(sin_correccion(&p, lo));
                    for &hi in &[lo, 127] {
                        for x in -(1i32 << 20)..=(1 << 20) {
                            let r = recuantizar_accx_relu(x, &p, lo, hi);
                            assert_eq!(r, esperado(x, m, rs, zp, lo, hi), "m={m} rs={rs} zp={zp} lo={lo} hi={hi} x={x}");
                        }
                    }
                }
                if zp > -128 {
                    assert!(!sin_correccion(&p, zp - 1), "lo < zp no debe omitir la corrección");
                }
            }
        }
    }
}

/// La corrección sí hace falta con `lo < zp`: hay casos en que omitirla cambia el resultado (la condición del
/// Lema R2 no sobra).
#[test]
fn sin_la_condicion_la_correccion_es_necesaria() {
    let p = param_accx(0, 1 << 30, 1, 0);
    let distintos = (-1000..0).filter(|&x| recuantizar_accx_relu(x, &p, -128, 127) != recuantizar_accx(x, &p, -128, 127)).count();
    assert!(distintos > 0);
}

/// `recuantizar_tesela` escribe exactamente lo mismo que la recuantización por salida, en el sitio esperado y sin
/// tocar nada más, con y sin ReLU, con teselas parciales y canales parciales.
#[test]
fn tesela_igual_que_por_salida() {
    let mut rng = Rng(77);
    for caso in 0..4000 {
        let n = rng.rango(1, 16) as usize;
        let np = rng.rango(1, TESELA as i64) as usize;
        let paso = n + rng.rango(0, 40) as usize;
        let ini = rng.rango(0, 20) as usize;
        let zp = rng.rango(-128, 127) as i32;
        let (lo, hi) = match rng.bajo(3) {
            0 => (zp, rng.rango(zp as i64, 127) as i32),
            1 => (-128, 127),
            _ => {
                let a = rng.rango(-128, 127);
                (a as i32, rng.rango(a, 127) as i32)
            }
        };
        let params: Vec<ParamAccx> = (0..n)
            .map(|_| {
                let m = rng.rango(1 << 30, i32::MAX as i64) as i32;
                let rs = rng.rango(1, 21) as u32;
                param_accx(rng.rango(-(1 << 20), 1 << 20) as i32, m, rs, zp)
            })
            .collect();
        let mut accs = [[0i32; 16]; TESELA];
        for t in accs.iter_mut() {
            for v in t.iter_mut() {
                *v = rng.rango(-(1 << 22), 1 << 22) as i32;
            }
        }
        let len = ini + (np - 1) * paso + n + 5;
        let mut s = vec![0x55i8; len];
        recuantizar_tesela(&accs[..np], &params, (lo as i8, hi as i8), &mut s, ini, paso);
        let mut e = vec![0x55i8; len];
        for t in 0..np {
            for j in 0..n {
                e[ini + t * paso + j] = recuantizar_accx(accs[t][j], &params[j], lo, hi);
            }
        }
        assert_eq!(s, e, "caso {caso}");
    }
}
