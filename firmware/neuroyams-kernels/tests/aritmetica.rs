//! Prueba 1 de la §9 del diseño: aritmética frente al oráculo Python
//! (`scripts/fase2/oraculo_aritmetica.py`). Los vectores se regeneran aquí con el mismo
//! PRNG (splitmix64, semilla fija) y se compara el hash FNV-1a de 64 bits de las salidas
//! con el que calcula el oráculo (enteros de precisión arbitraria).
//!
//! Si Python o el oráculo cambian, hay que regenerar las constantes con
//! `python -I scripts/fase2/oraculo_aritmetica.py`.

use neuroyams_kernels::aritmetica::*;

const SEMILLA: u64 = 0x4E45_5552_4F59_414D;
const N_ALEATORIOS: usize = 1_000_000;
const BORDES: [i32; 13] = [
    i32::MIN,
    i32::MIN + 1,
    -(1 << 30) - 1,
    -(1 << 30),
    -(1 << 30) + 1,
    -1,
    0,
    1,
    (1 << 30) - 1,
    1 << 30,
    (1 << 30) + 1,
    i32::MAX - 1,
    i32::MAX,
];

struct SplitMix64(u64);
impl SplitMix64 {
    fn sig(&mut self) -> u64 {
        self.0 = self.0.wrapping_add(0x9E37_79B9_7F4A_7C15);
        let mut z = self.0;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
        z ^ (z >> 31)
    }
}

/// Acumulador FNV-1a de 64 bits sobre int32 little-endian y contador de casos.
struct Fnv {
    h: u64,
    casos: usize,
}
impl Fnv {
    fn nuevo() -> Self {
        Fnv { h: 0xCBF2_9CE4_8422_2325, casos: 0 }
    }
    fn anotar(&mut self, v: i32) {
        for b in v.to_le_bytes() {
            self.h = (self.h ^ b as u64).wrapping_mul(0x0000_0100_0000_01B3);
        }
        self.casos += 1;
    }
}

#[test]
fn aritmetica_frente_al_oraculo_python() {
    let (mut f_srdhm, mut f_rdbpot, mut f_mbqm) = (Fnv::nuevo(), Fnv::nuevo(), Fnv::nuevo());
    let (mut f_menor, mut f_mayor, mut f_suelo) = (Fnv::nuevo(), Fnv::nuevo(), Fnv::nuevo());

    // Bordes (mismo orden que `vectores()` del oráculo).
    for &a in &BORDES {
        for &b in &BORDES {
            f_srdhm.anotar(srdhm(a, b));
            if !(a == i32::MIN && b == i32::MIN) {
                f_suelo.anotar(srdhm_suelo(a, b));
            }
        }
    }
    for &x in &BORDES {
        for e in 0..32 {
            f_rdbpot.anotar(rdbpot(x, e));
        }
    }
    for &x in &BORDES {
        for &m in &BORDES {
            for s in -31..8 {
                f_mbqm.anotar(mbqm(x, m, s));
            }
            for s in -31..1 {
                f_menor.anotar(mbqm_menor_que_uno(x, m, s));
            }
            for s in 0..8 {
                f_mayor.anotar(mbqm_mayor_que_uno(x, m, s));
            }
        }
    }

    // Aleatorios.
    let mut rng = SplitMix64(SEMILLA);
    for _ in 0..N_ALEATORIOS {
        let r1 = rng.sig();
        let r2 = rng.sig();
        let x = (r1 & 0xFFFF_FFFF) as u32 as i32;
        let y = (r1 >> 32) as u32 as i32;
        let mult = (1i32 << 30) + (r2 & 0x3FFF_FFFF) as i32;
        let sel = r2 >> 32;
        let e = (sel % 32) as i32;
        let k = ((sel >> 8) % 39) as i32;
        let (sf, sm, sy) = (k - 31, -(((sel >> 8) % 32) as i32), ((sel >> 8) % 8) as i32);

        f_srdhm.anotar(srdhm(x, y));
        f_srdhm.anotar(srdhm(x, mult));
        if !(x == i32::MIN && y == i32::MIN) {
            f_suelo.anotar(srdhm_suelo(x, y));
        }
        f_suelo.anotar(srdhm_suelo(x, mult));
        f_rdbpot.anotar(rdbpot(x, e));
        f_mbqm.anotar(mbqm(x, mult, sf));
        f_menor.anotar(mbqm_menor_que_uno(x, mult, sm));
        f_mayor.anotar(mbqm_mayor_que_uno(x, mult, sy));
    }

    // Constantes producidas por el oráculo Python.
    let esperado: [(&str, &Fnv, usize, u64); 6] = [
        ("srdhm", &f_srdhm, 2_000_169, 0xD5C2F180909E9AA7),
        ("rdbpot", &f_rdbpot, 1_000_416, 0xC7CA92E289DC0C2F),
        ("mbqm", &f_mbqm, 1_006_591, 0x091B74CE82E7E2DF),
        ("mbqm_menor", &f_menor, 1_005_408, 0x9EFDFB4E3F393868),
        ("mbqm_mayor", &f_mayor, 1_001_352, 0xDC10111B8E2FDDF7),
        ("srdhm_suelo", &f_suelo, 2_000_168, 0x6519558E89B74483),
    ];
    for (nombre, f, casos, hash) in esperado {
        assert_eq!(f.casos, casos, "{nombre}: número de casos");
        assert_eq!(f.h, hash, "{nombre}: hash FNV-1a de las salidas (0x{:016X})", f.h);
    }
}

#[test]
fn srdhm_suelo_coincide_con_srdhm_salvo_min_min() {
    let mut rng = SplitMix64(SEMILLA ^ 1);
    for _ in 0..200_000 {
        let r = rng.sig();
        let (a, b) = (r as u32 as i32, (r >> 32) as u32 as i32);
        assert_eq!(srdhm_suelo(a, b), srdhm(a, b), "a={a} b={b}");
    }
    for &a in &BORDES {
        for &b in &BORDES {
            if !(a == i32::MIN && b == i32::MIN) {
                assert_eq!(srdhm_suelo(a, b), srdhm(a, b), "a={a} b={b}");
            }
        }
    }
    assert_eq!(srdhm(i32::MIN, i32::MIN), i32::MAX);
}

#[test]
fn valores_calculados_a_mano() {
    // 0.5 * 0.5 en Q31: 2^30 * 2^30 / 2^31 = 2^29.
    assert_eq!(srdhm(1 << 30, 1 << 30), 1 << 29);
    // Redondeo de mitades alejándose de cero.
    assert_eq!(rdbpot(5, 1), 3); // 2.5 -> 3
    assert_eq!(rdbpot(-5, 1), -3); // -2.5 -> -3
    assert_eq!(rdbpot(4, 1), 2);
    assert_eq!(rdbpot(i32::MIN, 31), -1);
    // x * 0.5 con shift = 0 y mult = 2^30: 100 * 2^30 / 2^31 = 50.
    assert_eq!(mbqm(100, 1 << 30, 0), 50);
    // shift = -2 (multiplicador 0.125): 100 * 0.125 = 12.5 -> 13.
    assert_eq!(mbqm(100, 1 << 30, -2), 13);
    assert_eq!(mbqm_menor_que_uno(100, 1 << 30, -2), 13);
    // shift = 3 (x8) con mult = 2^30 (0.5): 100 * 8 * 0.5 = 400.
    assert_eq!(mbqm(100, 1 << 30, 3), 400);
    assert_eq!(mbqm_mayor_que_uno(100, 1 << 30, 3), 400);
}
