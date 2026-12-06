//! Empaquetado de operandos de baja precisión en una sola multiplicación entera ancha.
//!
//! Reproduce la idea de SLBC (MCU-MixQ, paper #17): el producto de dos polinomios en 2^S es la convolución
//! lineal de sus coeficientes. Si s = (s_0..s_{Ns-1}) y k = (k_0..k_{Nk-1}) se empaquetan como
//! R1 = Σ s_i·2^{iS} y R2 = Σ k_j·2^{jS}, entonces R1·R2 = Σ_n y_n·2^{nS} con y_n = Σ_{i+j=n} s_i·k_j.
//! Cada carril de S bits contiene un término de la convolución siempre que ningún y_n desborde su carril y el
//! producto completo quepa en el ancho W del multiplicador. La técnica es publicada; aquí solo se formalizan y
//! se prueban sus condiciones de exactitud. Experimento aislado: no forma parte de ningún runtime.

/// Configuración de un empaquetado: bits de activación (a) y de peso (b), elementos por operando,
/// anchura del carril S y anchura W del producto que devuelve el hardware.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Config {
    pub bits_a: u32,
    pub bits_w: u32,
    pub ns: usize,
    pub nk: usize,
    pub carril: u32,
    pub ancho: u32,
    pub con_signo: bool,
    /// Productos empaquetados que se suman antes de extraer los carriles (T ≥ 1, «SLBC reordenado»).
    pub acumulaciones: u32,
}

impl Config {
    /// Número de carriles del producto: Ns + Nk − 1.
    pub fn carriles(&self) -> usize {
        self.ns + self.nk - 1
    }

    /// MAC útiles por multiplicación: Ns·Nk.
    pub fn mac_por_mult(&self) -> usize {
        self.ns * self.nk
    }

    /// Cota del peor caso de |y_n| (número máximo de términos por carril × mayor producto en valor absoluto).
    pub fn cota_y(&self) -> u128 {
        // Cada carril suma como mucho min(Ns, Nk) productos por multiplicación y T multiplicaciones.
        let m = self.ns.min(self.nk) as u128 * self.acumulaciones.max(1) as u128;
        if self.con_signo {
            // El mayor producto en valor absoluto es (−2^{a−1})·(−2^{b−1}) = 2^{a+b−2}.
            m << (self.bits_a + self.bits_w - 2)
        } else {
            m * ((1u128 << self.bits_a) - 1) * ((1u128 << self.bits_w) - 1)
        }
    }

    /// Condición suficiente de exactitud, que el peor caso alcanza (ver `peor_caso`):
    /// - sin signo: cota_y < 2^S;
    /// - con signo: cota_y ≤ 2^{S−1} − 1 (rango de complemento a dos de S bits);
    /// - (Ns + Nk − 1)·S ≤ W, para que todos los carriles quepan en el producto;
    /// - y cada operando empaquetado cabe en un registro de `ANCHO_OPERANDO` bits, porque el multiplicador es
    ///   32×32 → 64 (revisión de 1chan en el PR #58).
    pub fn admisible(&self) -> bool {
        let lim = if self.con_signo {
            1u128 << (self.carril - 1)
        } else {
            1u128 << self.carril
        };
        self.carril <= 64
            && self.cota_y() < lim
            && (self.carriles() as u32) * self.carril <= self.ancho
            && self.operandos_caben()
    }

    /// Rango exacto del operando empaquetado de `n` elementos de `bits` bits (todos en el mismo extremo).
    fn rango_operando(&self, bits: u32, n: usize) -> (i128, i128) {
        let suma: i128 = (0..n).map(|i| 1i128 << (i as u32 * self.carril)).sum();
        if self.con_signo {
            (
                -(1i128 << (bits - 1)) * suma,
                ((1i128 << (bits - 1)) - 1) * suma,
            )
        } else {
            (0, ((1i128 << bits) - 1) * suma)
        }
    }

    /// ¿Caben R1 y R2 en registros de 32 bits (con signo o sin signo, según la configuración)?
    /// Solo se evalúa después de comprobar (Ns + Nk − 1)·S ≤ W ≤ 64, así que los desplazamientos no desbordan.
    pub fn operandos_caben(&self) -> bool {
        let cabe = |(lo, hi): (i128, i128)| {
            if self.con_signo {
                lo >= -(1i128 << (ANCHO_OPERANDO - 1)) && hi < (1i128 << (ANCHO_OPERANDO - 1))
            } else {
                hi < (1i128 << ANCHO_OPERANDO)
            }
        };
        cabe(self.rango_operando(self.bits_a, self.ns))
            && cabe(self.rango_operando(self.bits_w, self.nk))
    }
}

/// Anchura de los registros que alimentan el multiplicador: UMULL/SMULL (Cortex-M7) y MULL + MULUH/MULSH (Xtensa)
/// multiplican dos operandos de 32 bits.
pub const ANCHO_OPERANDO: u32 = 32;

fn mascara(bits: u32) -> u128 {
    if bits >= 128 {
        u128::MAX
    } else {
        (1u128 << bits) - 1
    }
}

fn extender_signo(v: u128, bits: u32) -> i128 {
    let v = v & mascara(bits);
    if bits < 128 && (v >> (bits - 1)) & 1 == 1 {
        v as i128 - (1i128 << bits)
    } else {
        v as i128
    }
}

/// Convolución lineal de referencia.
pub fn convolucion(s: &[i64], k: &[i64]) -> Vec<i64> {
    let mut y = vec![0i64; s.len() + k.len() - 1];
    for (i, &a) in s.iter().enumerate() {
        for (j, &b) in k.iter().enumerate() {
            y[i + j] += a * b;
        }
    }
    y
}

/// Convolución con una sola multiplicación de W bits sobre operandos empaquetados.
/// El producto se trunca a W bits como lo haría el hardware (UMULL de 64 bits en Cortex-M7, o MULL + MULUH en
/// Xtensa para obtener 64 bits); la extracción con signo es secuencial: se lee el carril con extensión de signo,
/// se resta y se desplaza.
pub fn convolucion_empaquetada(c: &Config, s: &[i64], k: &[i64]) -> Vec<i64> {
    acumulada_empaquetada(c, &[(s.to_vec(), k.to_vec())])
}

/// Suma de T convoluciones con T multiplicaciones empaquetadas acumuladas en W bits (aritmética modular, como un
/// acumulador de hardware) y una sola extracción final de carriles.
pub fn acumulada_empaquetada(c: &Config, pares: &[(Vec<i64>, Vec<i64>)]) -> Vec<i64> {
    let empaquetar = |v: &[i64]| {
        v.iter().enumerate().fold(0i128, |acc, (i, &x)| {
            acc + ((x as i128) << (i as u32 * c.carril))
        })
    };
    let mut p = 0u128;
    for (s, k) in pares {
        assert_eq!((s.len(), k.len()), (c.ns, c.nk));
        p = p.wrapping_add(empaquetar(s).wrapping_mul(empaquetar(k)) as u128) & mascara(c.ancho);
    }
    let mut y = Vec::with_capacity(c.carriles());
    if c.con_signo {
        let mut resto = extender_signo(p, c.ancho);
        for _ in 0..c.carriles() {
            let carril = extender_signo(resto as u128, c.carril);
            y.push(carril as i64);
            resto = (resto - carril) >> c.carril;
        }
    } else {
        for n in 0..c.carriles() {
            y.push(((p >> (n as u32 * c.carril)) & mascara(c.carril)) as i64);
        }
    }
    y
}

/// Peor caso negativo con signo: s en su mínimo y k en su máximo dan el carril más negativo.
pub fn peor_caso_negativo(c: &Config) -> (Vec<i64>, Vec<i64>) {
    (
        vec![-(1i64 << (c.bits_a - 1)); c.ns],
        vec![(1i64 << (c.bits_w - 1)) - 1; c.nk],
    )
}

/// Entradas del peor caso: todas en el extremo que maximiza |y_n| en el carril central.
pub fn peor_caso(c: &Config) -> (Vec<i64>, Vec<i64>) {
    if c.con_signo {
        (
            vec![-(1i64 << (c.bits_a - 1)); c.ns],
            vec![-(1i64 << (c.bits_w - 1)); c.nk],
        )
    } else {
        (
            vec![(1i64 << c.bits_a) - 1; c.ns],
            vec![(1i64 << c.bits_w) - 1; c.nk],
        )
    }
}

/// Carril mínimo admisible para (a, b, Ns, Nk) y la configuración que maximiza los MAC por multiplicación
/// con producto de `ancho` bits (a igualdad, la de menos carriles).
pub fn mejor(
    bits_a: u32,
    bits_w: u32,
    ancho: u32,
    con_signo: bool,
    acumulaciones: u32,
) -> Option<Config> {
    let mut mejor: Option<Config> = None;
    for ns in 1..=ancho as usize {
        for nk in 1..=ns {
            // Carril mínimo que contiene la cota del peor caso; luego se exige que todos los carriles quepan en W.
            let base = Config {
                bits_a,
                bits_w,
                ns,
                nk,
                carril: 0,
                ancho,
                con_signo,
                acumulaciones,
            };
            let Some(carril) = (1..=64u32).find(|&s| {
                base.cota_y()
                    < if con_signo {
                        1u128 << (s - 1)
                    } else {
                        1u128 << s
                    }
            }) else {
                continue;
            };
            let c = Config { carril, ..base };
            if c.admisible() && mejor.map_or(true, |m| c.mac_por_mult() > m.mac_por_mult()) {
                mejor = Some(c);
            }
        }
    }
    mejor
}

#[cfg(test)]
mod pruebas {
    use super::*;

    /// Generador congruencial determinista (sin dependencias).
    struct Lcg(u64);
    impl Lcg {
        fn siguiente(&mut self) -> u64 {
            self.0 = self
                .0
                .wrapping_mul(6364136223846793005)
                .wrapping_add(1442695040888963407);
            self.0 >> 33
        }
        fn valor(&mut self, bits: u32, con_signo: bool) -> i64 {
            let v = (self.siguiente() & ((1 << bits) - 1)) as i64;
            if con_signo {
                v - (1 << (bits - 1))
            } else {
                v
            }
        }
    }

    fn todos(bits: u32, n: usize, con_signo: bool) -> Vec<Vec<i64>> {
        let base: Vec<i64> = if con_signo {
            (-(1 << (bits - 1))..(1 << (bits - 1))).collect()
        } else {
            (0..(1 << bits)).collect()
        };
        let mut r = vec![vec![]];
        for _ in 0..n {
            r = r
                .into_iter()
                .flat_map(|v| {
                    base.iter().map(move |&x| {
                        let mut w = v.clone();
                        w.push(x);
                        w
                    })
                })
                .collect();
        }
        r
    }

    fn exhaustiva(c: Config) -> usize {
        assert!(c.admisible(), "{c:?}");
        let (ss, ks) = (
            todos(c.bits_a, c.ns, c.con_signo),
            todos(c.bits_w, c.nk, c.con_signo),
        );
        for s in &ss {
            for k in &ks {
                assert_eq!(
                    convolucion_empaquetada(&c, s, k),
                    convolucion(s, k),
                    "{c:?} s={s:?} k={k:?}"
                );
            }
        }
        ss.len() * ks.len()
    }

    #[test]
    fn exhaustiva_sin_signo_2x2_bits() {
        let c = mejor(2, 2, 32, false, 1).unwrap();
        assert!(
            exhaustiva(Config {
                ns: c.ns.min(3),
                nk: c.nk.min(3),
                ..c
            }) > 0
        );
    }

    #[test]
    fn exhaustiva_con_signo() {
        for (a, b) in [(2, 2), (3, 2), (4, 4)] {
            let c = mejor(a, b, 32, true, 1).unwrap();
            exhaustiva(Config {
                ns: c.ns.min(3),
                nk: c.nk.min(2),
                ..c
            });
        }
    }

    #[test]
    fn aleatoria_en_la_mejor_configuracion() {
        let mut g = Lcg(0x5EED);
        let mut probadas = 0;
        for ancho in [32, 64] {
            for con_signo in [false, true] {
                for a in 1..=8 {
                    for b in 1..=8 {
                        if con_signo && (a == 1 || b == 1) {
                            continue;
                        }
                        let Some(c) = mejor(a, b, ancho, con_signo, 1) else {
                            continue;
                        };
                        for _ in 0..2000 {
                            let s: Vec<i64> = (0..c.ns).map(|_| g.valor(a, con_signo)).collect();
                            let k: Vec<i64> = (0..c.nk).map(|_| g.valor(b, con_signo)).collect();
                            assert_eq!(
                                convolucion_empaquetada(&c, &s, &k),
                                convolucion(&s, &k),
                                "{c:?}"
                            );
                        }
                        let (s, k) = peor_caso(&c);
                        assert_eq!(
                            convolucion_empaquetada(&c, &s, &k),
                            convolucion(&s, &k),
                            "peor caso {c:?}"
                        );
                        probadas += 1;
                    }
                }
            }
        }
        assert_eq!(probadas, 2 * (64 + 49), "configuraciones probadas");
    }

    /// Acumulación empaquetada de T productos: exacta con los bits de guarda de log2(T).
    #[test]
    fn acumulacion_empaquetada() {
        let mut g = Lcg(0xACC);
        let mut probadas = 0;
        for t in [2u32, 4, 16, 64] {
            for con_signo in [false, true] {
                for a in 2..=8 {
                    let Some(c) = mejor(a, a, 64, con_signo, t) else {
                        continue;
                    };
                    for _ in 0..200 {
                        let pares: Vec<(Vec<i64>, Vec<i64>)> = (0..t)
                            .map(|_| {
                                (
                                    (0..c.ns).map(|_| g.valor(a, con_signo)).collect(),
                                    (0..c.nk).map(|_| g.valor(a, con_signo)).collect(),
                                )
                            })
                            .collect();
                        let mut esperado = vec![0i64; c.carriles()];
                        for (s, k) in &pares {
                            for (e, v) in esperado.iter_mut().zip(convolucion(s, k)) {
                                *e += v;
                            }
                        }
                        assert_eq!(acumulada_empaquetada(&c, &pares), esperado, "{c:?}");
                    }
                    let (s, k) = peor_caso(&c);
                    let pares = vec![(s.clone(), k.clone()); t as usize];
                    let esperado: Vec<i64> =
                        convolucion(&s, &k).iter().map(|v| v * t as i64).collect();
                    assert_eq!(
                        acumulada_empaquetada(&c, &pares),
                        esperado,
                        "peor caso {c:?}"
                    );
                    probadas += 1;
                }
            }
        }
        assert!(probadas >= 40, "{probadas}");
    }

    /// Todas las configuraciones óptimas usan operandos de 32 bits y recuperan también el peor caso negativo.
    #[test]
    fn operandos_de_32_bits_y_peor_caso_negativo() {
        let mut probadas = 0;
        for t in [1u32, 4, 16, 64] {
            for ancho in [32, 64] {
                for con_signo in [false, true] {
                    for a in 2..=8 {
                        for b in 2..=a {
                            let c = mejor(a, b, ancho, con_signo, t).unwrap();
                            assert!(c.operandos_caben(), "{c:?}");
                            if con_signo {
                                let (s, k) = peor_caso_negativo(&c);
                                let pares = vec![(s.clone(), k.clone()); t as usize];
                                let esperado: Vec<i64> =
                                    convolucion(&s, &k).iter().map(|v| v * t as i64).collect();
                                assert_eq!(acumulada_empaquetada(&c, &pares), esperado, "{c:?}");
                            }
                            probadas += 1;
                        }
                    }
                }
            }
        }
        assert_eq!(probadas, 4 * 2 * 2 * 28);
    }

    /// La cota es ajustada para la convención implementada: con un bit menos de carril, el peor caso ya no se
    /// recupera (con a ≠ b y con T = 4 incluidos).
    #[test]
    fn un_bit_menos_falla_en_el_peor_caso() {
        let mut probadas = 0;
        for ancho in [32, 64] {
            for con_signo in [false, true] {
                for a in 2..=8 {
                    for b in 2..=a {
                        for t in [1u32, 4] {
                            let c = mejor(a, b, ancho, con_signo, t)
                                .expect("siempre cabe al menos Ns = Nk = 1");
                            if c.carriles() == 1 {
                                continue;
                            }
                            probadas += 1;
                            let corto = Config {
                                carril: c.carril - 1,
                                ..c
                            };
                            let (s, k) = peor_caso(&corto);
                            let pares = vec![(s.clone(), k.clone()); t as usize];
                            let esperado: Vec<i64> =
                                convolucion(&s, &k).iter().map(|v| v * t as i64).collect();
                            assert_ne!(
                                acumulada_empaquetada(&corto, &pares),
                                esperado,
                                "{corto:?}"
                            );
                        }
                    }
                }
            }
        }
        assert!(
            probadas >= 8,
            "solo {probadas} configuraciones con más de un carril"
        );
    }
}
