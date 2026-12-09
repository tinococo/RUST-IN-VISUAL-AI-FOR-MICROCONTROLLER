//! Pruebas de equivalencia de los kernels optimizados (PT3) frente a la referencia, en el host.
//! Exhaustivas donde el dominio lo permite; ejecutar en *release*: `cargo test --release --test optimizado`.

use neuroyams_kernels::aritmetica::{mbqm, mbqm_menor_que_uno, rdbpot};
use neuroyams_kernels::optimizado::add::{AddOpt, add};
use neuroyams_kernels::optimizado::aritmetica::{rdbpot_suma, recuantizar};
use neuroyams_kernels::optimizado::autoprueba::{self, Rng, tramo_maximo};
use neuroyams_kernels::optimizado::carriles::{Carriles, Modelo, Volcado, desempaquetar, empaquetar};
use neuroyams_kernels::optimizado::fc::{FcOpt, fc};
use neuroyams_kernels::optimizado::pool::{max_pool_2x2, max_s8x4};
use neuroyams_kernels::optimizado::quantize::xor80;
use neuroyams_kernels::optimizado::softmax::softmax2_u8;
use neuroyams_kernels::referencia;
use neuroyams_kernels::{Add, Fc, Forma, Pool, Softmax};

/// Lema R1, exhaustivo en `|x| <= 2^22` (el dominio de los modelos es `|x| < 2^21`) para todo `e` en [1, 31],
/// y aleatorio en todo el dominio permitido.
#[test]
fn rdbpot_suma_igual_a_rdbpot() {
    for e in 1..=31u32 {
        for x in -(1i32 << 22)..=(1 << 22) {
            assert_eq!(rdbpot_suma(x, e), rdbpot(x, e as i32), "x={x} e={e}");
        }
    }
    let mut r = Rng(7);
    for _ in 0..2_000_000 {
        let e = r.rango(1, 31) as u32;
        let lim = i32::MAX as i64 - (1i64 << (e - 1));
        let x = r.rango(i32::MIN as i64, lim) as i32;
        assert_eq!(rdbpot_suma(x, e), rdbpot(x, e as i32), "x={x} e={e}");
    }
}

#[test]
fn recuantizar_igual_a_mbqm_con_clamp() {
    let mut r = Rng(11);
    for i in 0..3_000_000u32 {
        let m = match i % 7 { 0 => 1 << 30, 1 => i32::MAX, _ => r.rango(1 << 30, i32::MAX as i64) as i32 };
        let rs = if i % 5 == 0 { r.elegir(&[1u32, 31]) } else { r.rango(1, 31) as u32 };
        let acc = r.rango(-(1i64 << 30) + 1, (1 << 30) - 1) as i32;
        let zp = r.rango(-128, 127) as i32;
        let (lo, hi) = if i % 3 == 0 { (-128, 127) } else { let a = r.rango(-128, 127); (a as i32, r.rango(a, 127) as i32) };
        let esperado = mbqm(acc, m, -(rs as i32)).wrapping_add(zp).max(lo).min(hi) as i8;
        assert_eq!(recuantizar(acc, m, rs, zp, lo, hi), esperado, "acc={acc} m={m} rs={rs}");
    }
}

/// Volcado de QACC: desempaquetar(empaquetar(c)) = c, exhaustivo en los 2^20 valores de cada uno de los 16
/// carriles con los vecinos en los extremos.
#[test]
fn volcado_qacc_exhaustivo_por_carril() {
    let extremos = [-(1 << 19), (1 << 19) - 1, 0, -1];
    let mut v = Volcado::default();
    let mut d = [0i32; 16];
    for j in 0..16 {
        for (k, &vec) in extremos.iter().enumerate() {
            let mut c = [vec; 16];
            for x in -(1i32 << 19)..(1 << 19) {
                c[j] = x;
                if k == 3 {
                    c[(j + 1) % 16] = !x & 0x7FFFF; // vecino complementario
                }
                empaquetar(&c, &mut v);
                desempaquetar(&v, &mut d);
                assert_eq!(d, c, "carril {j}");
            }
        }
    }
}

/// El modelo de carriles detecta sumas parciales fuera de 20 bits.
#[test]
#[should_panic(expected = "fuera de 20 bits")]
fn modelo_detecta_desbordamiento_de_carril() {
    #[repr(align(16))]
    struct A([i8; 16 * 40]);
    let w = A([-128; 16 * 40]);
    let x = [-128i8; 40];
    let mut m = Modelo::default();
    m.cero();
    m.mac_difusion(&x, &w.0); // 40 * 2^14 > 2^19
}

#[test]
fn tramo_maximo_respeta_la_cota() {
    let w = vec![-128i8; 3 * 100];
    assert_eq!(tramo_maximo(&w, 3, 100), 31); // 31 * 2^14 <= 2^19 - 1 < 32 * 2^14
    let w = vec![1i8; 2 * 50];
    assert_eq!(tramo_maximo(&w, 2, 50), 50);
}

/// Lema S, exhaustivo por carril: los 2^16 pares de cada carril con 16 combinaciones de vecinos extremos.
#[test]
fn max_s8x4_exhaustivo_por_carril() {
    let ext = [0x00u8, 0x7F, 0x80, 0xFF];
    for carril in 0..4 {
        for &va in &ext {
            for &vb in &ext {
                for a in 0..=255u8 {
                    for b in 0..=255u8 {
                        let mut wa = [va; 4];
                        let mut wb = [vb; 4];
                        wa[carril] = a;
                        wb[carril] = b;
                        let m = max_s8x4(u32::from_le_bytes(wa), u32::from_le_bytes(wb)).to_le_bytes();
                        for k in 0..4 {
                            assert_eq!(m[k] as i8, (wa[k] as i8).max(wb[k] as i8));
                        }
                    }
                }
            }
        }
    }
    let mut r = Rng(3);
    for _ in 0..1_000_000 {
        let (a, b) = (r.sig() as u32, r.sig() as u32);
        let m = max_s8x4(a, b).to_le_bytes();
        for k in 0..4 {
            assert_eq!(m[k] as i8, (a.to_le_bytes()[k] as i8).max(b.to_le_bytes()[k] as i8));
        }
    }
}

#[test]
fn max_pool_swar_igual_a_referencia() {
    let mut r = Rng(5);
    let p = Pool { ventana: (2, 2), stride: (2, 2), pad: (0, 0), act: (-128, 127) };
    for &(h, w, c) in &[(50usize, 50usize, 2usize), (25, 25, 4), (12, 12, 6), (7, 6, 8), (3, 2, 2), (5, 5, 4), (9, 4, 6)] {
        if (w * c) % 4 != 0 {
            continue;
        }
        for _ in 0..20 {
            let n = h * w * c;
            let mut ev = vec![0u32; n.div_ceil(4)];
            // SAFETY de prueba: vista en bytes alineada a 4.
            let eb = unsafe { core::slice::from_raw_parts_mut(ev.as_mut_ptr() as *mut i8, n) };
            for x in eb.iter_mut() { *x = r.rango(-128, 127) as i8; }
            let fe = Forma { n: 1, h: h as u16, w: w as u16, c: c as u16 };
            let fs = Forma { n: 1, h: (h / 2) as u16, w: (w / 2) as u16, c: c as u16 };
            let mut sr = vec![0i8; fs.len()];
            let mut so = vec![0x55i8; fs.len()];
            referencia::max_pool(&p, fe, eb, fs, &mut sr);
            max_pool_2x2(fe, eb, fs, &mut so);
            assert_eq!(sr, so, "{h}x{w}x{c}");
        }
    }
}

/// Lema T, exhaustivo: los 2^16 pares de entrada con los parámetros de SOFTMAX de colabnas-k2-c3 y
/// wv-anas-benalla (de sus manifiestos) y otros extremos.
#[test]
fn softmax2_tabla_exhaustiva() {
    let params = [
        Softmax { mult_entrada: 1222471296, left_shift_entrada: 21, diff_min: -992 },
        Softmax { mult_entrada: 1697325440, left_shift_entrada: 21, diff_min: -992 },
        Softmax { mult_entrada: 1 << 30, left_shift_entrada: 26, diff_min: -31 },
        Softmax { mult_entrada: i32::MAX, left_shift_entrada: 20, diff_min: -2000 },
    ];
    for p in &params {
        let mut tabla = [[0u8; 2]; 256];
        for d in 0..256i32 {
            let mut s = [0i8; 2];
            referencia::softmax(p, 1, 2, &[127, (127 - d) as i8], &mut s);
            tabla[d as usize] = [(s[0] as u8) ^ 0x80, (s[1] as u8) ^ 0x80];
        }
        for a in -128..=127i32 {
            for b in -128..=127i32 {
                let mut s = [0i8; 2];
                referencia::softmax(p, 1, 2, &[a as i8, b as i8], &mut s);
                let mut o = [0u8; 2];
                softmax2_u8(&tabla, &[a as i8, b as i8], &mut o);
                assert_eq!(o, [(s[0] as u8) ^ 0x80, (s[1] as u8) ^ 0x80], "a={a} b={b}");
            }
        }
    }
}

#[test]
fn xor80_igual_a_requantize() {
    let mut r = Rng(9);
    let mut base = vec![0u32; 1100];
    let mut sal = vec![0u32; 1100];
    for _ in 0..200 {
        let n = r.rango(0, 4000) as usize;
        let (de, ds) = (r.rango(0, 3) as usize, r.rango(0, 3) as usize);
        // SAFETY de prueba: vistas en bytes de búferes de u32.
        let e = unsafe { core::slice::from_raw_parts_mut((base.as_mut_ptr() as *mut i8).add(de), n) };
        let s = unsafe { core::slice::from_raw_parts_mut((sal.as_mut_ptr() as *mut i8).add(ds), n) };
        for x in e.iter_mut() { *x = r.rango(-128, 127) as i8; }
        let eu: Vec<u8> = e.iter().map(|&x| x as u8).collect();
        let mut esperado = vec![0i8; n];
        referencia::requantize_u8_s8(&eu, &mut esperado, 1 << 30, 1, 0, -128);
        xor80(e, s);
        assert_eq!(&s[..], &esperado[..]);
    }
}

/// ADD por tablas, exhaustivo en los 2^16 pares con los parámetros de los 3 ADD de wv-benx13.
#[test]
fn add_tablas_exhaustivo() {
    let capas = [
        (18, 8, -18, (1073741824, 0), (1309184830, -1), (1073741824, -18)),
        (-15, -3, 15, (1073741824, 0), (2029162940, -1), (1073741824, -18)),
        (1, -5, -1, (1073741824, 0), (1709430083, -1), (1073741824, -18)),
    ];
    for &(o1, o2, os, m1, m2, mo) in &capas {
        let p = Add { off1: o1, off2: o2, off_salida: os, left_shift: 20, m1: m1.0, s1: m1.1, m2: m2.0, s2: m2.1,
                      mo: mo.0, so: mo.1, act: (-128, 127) };
        let mut t1 = [0i32; 256];
        let mut t2 = [0i32; 256];
        for i in 0..256usize {
            let x = i as u8 as i8 as i32;
            t1[i] = mbqm_menor_que_uno((x + o1) << 20, m1.0, m1.1);
            t2[i] = mbqm_menor_que_uno((x + o2) << 20, m2.0, m2.1);
        }
        let po = AddOpt { t1: &t1, t2: &t2, mo: mo.0, rs_o: (-mo.1) as u8, off_salida: os, act: (-128, 127) };
        let mut a = vec![0i8; 65536];
        let mut b = vec![0i8; 65536];
        for i in 0..65536usize {
            a[i] = (i & 0xFF) as u8 as i8;
            b[i] = (i >> 8) as u8 as i8;
        }
        let mut sr = vec![0i8; 65536];
        let mut so = vec![0i8; 65536];
        referencia::add(&p, &a, &b, &mut sr);
        add(&po, &a, &b, &mut so);
        assert_eq!(sr, so);
    }
}

#[test]
fn fc_plegado_igual_a_referencia() {
    let mut r = Rng(13);
    for caso in 0..2000 {
        let prof = r.rango(1, 128) as usize;
        let sal = r.rango(1, 16) as usize;
        let w: Vec<i8> = (0..prof * sal).map(|_| r.rango(-128, 127) as i8).collect();
        let e: Vec<i8> = (0..prof).map(|_| r.rango(-128, 127) as i8).collect();
        let b: Vec<i32> = (0..sal).map(|_| r.rango(-(1 << 16), 1 << 16) as i32).collect();
        let o_x = r.rango(-127, 128) as i32;
        let mult = r.rango(1 << 30, i32::MAX as i64) as i32;
        let rs = r.rango(1, 14) as u8;
        let zp = r.rango(-128, 127) as i32;
        let pr = Fc { off_entrada: o_x, off_salida: zp, act: (-128, 127), mult, shift: -(rs as i8) };
        let mut sr = vec![0i8; sal];
        referencia::fully_connected(&pr, &e, &w, &b, &mut sr, prof, sal);
        let bp: Vec<i32> = (0..sal).map(|k| b[k] + o_x * w[k * prof..(k + 1) * prof].iter().map(|&x| x as i32).sum::<i32>()).collect();
        let xor = caso % 2 == 0;
        let po = FcOpt { mult, rs, off_salida: zp, act: (-128, 127), sesgo: &bp, xor_salida: xor };
        let mut so = vec![0i8; sal];
        fc(&po, &e, &w, &mut so, prof, sal);
        let esperado: Vec<i8> = sr.iter().map(|&v| if xor { v ^ (0x80u8 as i8) } else { v }).collect();
        assert_eq!(so, esperado);
    }
}

/// Autoprueba con el modelo de carriles: miles de CONV y DEPTHWISE aleatorios y extremos, 0 discrepancias.
#[test]
fn autoprueba_con_modelo_de_carriles() {
    let mut trabajo = vec![0u8; 256 * 1024];
    let mut total = 0;
    for semilla in [1u64, 2, 3, 0xC0FFEE] {
        let mut m = Modelo::default();
        let inf = autoprueba::ejecutar(&mut m, semilla, 1500, &mut trabajo);
        assert_eq!(inf.casos_con_fallo, 0, "{inf:?}");
        assert_eq!(inf.omitidos, 0, "{inf:?}");
        println!("semilla {semilla}: {inf:?}");
        total += inf.casos_conv + inf.casos_dw;
    }
    assert_eq!(total, 6000);
}

/// Huellas esperadas de la autoprueba de la placa (`firmware/neuroyams-autoprueba-pie`): mismas semillas, casos y
/// búfer de 160 KiB. La placa debe imprimir las mismas huellas con PIE y con el modelo.
#[test]
fn autoprueba_huellas_esperadas_en_la_placa() {
    let mut trabajo = vec![0u128; 160 * 1024 / 16];
    // SAFETY de prueba: vista en bytes alineada a 16.
    let t = unsafe { core::slice::from_raw_parts_mut(trabajo.as_mut_ptr() as *mut u8, 160 * 1024) };
    for semilla in [1u64, 2, 3, 0xC0FFEE] {
        let inf = autoprueba::ejecutar(&mut Modelo::default(), semilla, 1500, t);
        assert_eq!((inf.casos_con_fallo, inf.omitidos), (0, 0), "{inf:?}");
        println!("NY-AUTOPRUEBA-HOST semilla={} conv={} dw={} omitidos={} bytes={} casos_con_fallo={} huella={:08x}",
                 inf.semilla, inf.casos_conv, inf.casos_dw, inf.omitidos, inf.bytes_comparados, inf.casos_con_fallo, inf.huella);
    }
}
