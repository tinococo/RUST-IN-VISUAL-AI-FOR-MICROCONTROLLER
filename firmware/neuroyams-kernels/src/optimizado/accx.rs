//! v2: producto escalar en el acumulador ACCX de PIE con recuantización ACCX en el mismo bloque `asm!`.
//!
//! Semántica de PIE que se usa (ESP-NN 9f16d67):
//!
//! - **Ventana no alineada de 16 bytes** (`esp_nn_copy16_to_aligned`, `esp_nn_conv_esp32s3.c:483-492`):
//!   `ee.ld.128.usar.ip qa, a, 16` carga el bloque alineado `[⌊a/16⌋·16, +16)` y fija `SAR_BYTE = a mod 16`;
//!   `ee.ld.128.usar.ip qb, a+16, 0` carga el bloque alineado siguiente; `ee.src.q qa, qa, qb` deja en `qa` los 16
//!   bytes `[a, a + 16)`. Lee los 32 bytes `[⌊a/16⌋·16, ⌊a/16⌋·16 + 32)`.
//! - **ACCX** (`esp_nn_conv_s8_1x1_accx_esp32s3.c:10-13,71-83`; `esp_nn_dot_s8_esp32s3.S:37-64`):
//!   `ee.zero.accx`; `ee.vmulas.s8.accx qx, qy` suma los 16 productos `qx[j]·qy[j]` (s8 × s8) en el acumulador
//!   escalar ACCX de 40 bits; la forma `.ld.ip qu, a, 16, qx, qy` además carga `[a, a+16)` en `qu` y avanza `a`
//!   (lee `qx` y `qy` antes de escribir `qu`); `rur.accx_0` lee los 32 bits bajos.
//! - Entre el último `ee.vmulas` y `rur.accx_0` hay cuatro cargas escalares: ESP-NN pone dos `nop` en
//!   `esp_nn_accx_read_s3` para cubrir la latencia MAC → lectura.
//!
//! Con `|Σ| <= 6·16·128·128 < 2^31`, los 32 bits bajos de ACCX son el entero exacto. El [`Modelo`] lo comprueba.
//! **Lo no demostrado en el host:** que el hardware cumpla esa semántica. Lo comprueba la autoprueba en la placa.

use super::aritmetica::{ParamAccx, recuantizar_accx_comprobado, recuantizar_accx_relu, sin_correccion};

/// Máximo de vectores de 16 bytes en los registros q0-q5.
pub const NV_MAX: usize = 6;

/// Operaciones ACCX que usa [`super::conv_accx`].
pub trait Accx {
    /// Carga la ventana: el vector `i < nv` son los 16 bytes de `fuente` que empiezan en `ini + offs[i]`.
    ///
    /// Precondición de memoria (la del patrón de dos cargas alineadas): para cada `i`, los 32 bytes
    /// `[⌊d/16⌋·16, ⌊d/16⌋·16 + 32)`, con `d` la dirección del vector, están dentro de `fuente`.
    fn cargar(&mut self, fuente: &[i8], ini: usize, offs: &[usize; NV_MAX], nv: usize);
    /// Para cada `k < s.len()`: `s[k] = recuantizar_accx(Σ_{i<nv} Σ_j x_i[j]·w[(k·nv + i)·16 + j], params[k])`.
    /// `w` alineado a 16 con al menos `16·nv·s.len()` bytes. Con `relu` (todos los canales con `lo >= zp`), la
    /// recuantización omite la corrección de signo (Lema R2).
    fn puntos(&mut self, nv: usize, w: &[i8], params: &[ParamAccx], act: (i8, i8), relu: bool, s: &mut [i8]);
}

/// Modelo portable: copia la ventana y calcula el producto escalar exacto, comprobando cada precondición.
#[derive(Default, Clone)]
pub struct Modelo {
    pub x: [[i8; 16]; NV_MAX],
}

fn ventana_dentro(fuente: &[i8], d: usize) -> bool {
    let ini = fuente.as_ptr() as usize;
    let lo = d & !15;
    lo >= ini && lo + 32 <= ini + fuente.len()
}

impl Accx for Modelo {
    fn cargar(&mut self, fuente: &[i8], ini: usize, offs: &[usize; NV_MAX], nv: usize) {
        assert!((1..=NV_MAX).contains(&nv), "nv fuera de [1, 6]: {nv}");
        for i in 0..nv {
            let o = ini + offs[i];
            let d = fuente.as_ptr() as usize + o;
            assert!(ventana_dentro(fuente, d), "ventana {i} fuera de la fuente (desplazamiento {o})");
            self.x[i].copy_from_slice(&fuente[o..o + 16]);
        }
    }

    fn puntos(&mut self, nv: usize, w: &[i8], params: &[ParamAccx], act: (i8, i8), relu: bool, s: &mut [i8]) {
        assert!((1..=NV_MAX).contains(&nv));
        assert!(w.as_ptr() as usize % 16 == 0, "pesos no alineados a 16");
        assert!(w.len() >= 16 * nv * s.len() && params.len() >= s.len());
        for (k, sk) in s.iter_mut().enumerate() {
            let mut acc = 0i64;
            for i in 0..nv {
                let wv = &w[(k * nv + i) * 16..(k * nv + i + 1) * 16];
                for j in 0..16 {
                    acc += self.x[i][j] as i64 * wv[j] as i64;
                }
            }
            assert!((i32::MIN as i64..=i32::MAX as i64).contains(&acc), "ACCX fuera de int32");
            let (lo, hi) = (act.0 as i32, act.1 as i32);
            *sk = recuantizar_accx_comprobado(acc as i32, &params[k], lo, hi);
            if relu {
                assert!(sin_correccion(&params[k], lo), "relu sin lo >= zp");
                assert_eq!(recuantizar_accx_relu(acc as i32, &params[k], lo, hi), *sk, "Lema R2");
            }
        }
    }
}

/// ACCX de PIE (`asm!`). Usa q0-q5 para la ventana, q6 y q7 para los pesos, ACCX y SAR.
#[cfg(all(feature = "pie", target_arch = "xtensa"))]
#[derive(Default, Clone, Copy)]
pub struct Pie;

/// Una ventana no alineada en `q$q` desde la dirección del operando `$p` (q7 como temporal).
#[cfg(all(feature = "pie", target_arch = "xtensa"))]
macro_rules! ventana {
    ($q:literal, $p:literal) => {
        concat!(
            "ee.ld.128.usar.ip q", $q, ", {", $p, "}, 16\n",
            "ee.ld.128.usar.ip q7, {", $p, "}, 0\n",
            "ee.src.q q", $q, ", q", $q, ", q7\n"
        )
    };
}

/// Bucle de canales: MAC de `nv` vectores (cuerpo `$macs`), recuantización ACCX y `s8i`.
#[cfg(all(feature = "pie", target_arch = "xtensa"))]
macro_rules! bucle_puntos {
    ($w:ident, $pp:ident, $o:ident, $n:ident, $lo:ident, $hi:ident, $relu:ident, $macs:expr) => {
        if $relu {
            bucle_puntos!(@ $w, $pp, $o, $n, $lo, $hi, $macs, "add {t}, {t}, {rt}\n# {m}: sin uso con ReLU (Lema R2)")
        } else {
            bucle_puntos!(@ $w, $pp, $o, $n, $lo, $hi, $macs, concat!(
                "addi {m}, {t}, 1\n", "srai {m}, {m}, 31\n", "add {t}, {t}, {rt}\n", "addx2 {t}, {m}, {t}"))
        }
    };
    (@ $w:ident, $pp:ident, $o:ident, $n:ident, $lo:ident, $hi:ident, $macs:expr, $redondeo:expr) => {
        core::arch::asm!(
            "2:",
            "ee.zero.accx",
            "ee.vld.128.ip q6, {w}, 16",
            $macs,
            "l32i {b4}, {pp}, 0",
            "l32i {mu}, {pp}, 4",
            "l32i {rt}, {pp}, 8",
            "l32i {sh}, {pp}, 12",
            "rur.accx_0 {t}",
            "addx4 {t}, {t}, {b4}",
            "mulsh {t}, {t}, {mu}",
            $redondeo,
            "ssr {sh}",
            "sra {t}, {t}",
            "max {t}, {t}, {lo}",
            "min {t}, {t}, {hi}",
            "s8i {t}, {o}, 0",
            "addi {o}, {o}, 1",
            "addi {pp}, {pp}, 16",
            "addi {n}, {n}, -1",
            "bnez {n}, 2b",
            w = inout(reg) $w => _,
            pp = inout(reg) $pp => _,
            o = inout(reg) $o => _,
            n = inout(reg) $n => _,
            lo = in(reg) $lo,
            hi = in(reg) $hi,
            b4 = out(reg) _,
            mu = out(reg) _,
            rt = out(reg) _,
            sh = out(reg) _,
            t = out(reg) _,
            m = out(reg) _,
            options(nostack),
        )
    };
}

#[cfg(all(feature = "pie", target_arch = "xtensa"))]
impl Accx for Pie {
    #[inline(always)]
    fn cargar(&mut self, fuente: &[i8], ini: usize, offs: &[usize; NV_MAX], nv: usize) {
        let b = fuente.as_ptr();
        // Las ventanas están dentro de `fuente`: lo garantiza el llamador (precondición del trait, que el
        // modelo comprueba en el host con las mismas formas); en depuración se comprueba también aquí.
        debug_assert!((0..nv).all(|i| ventana_dentro(fuente, b as usize + ini + offs[i])));
        // SAFETY: lee 32 bytes alrededor de cada vector, dentro de `fuente` (precondición); solo escribe
        // q0-q5, q7 y SAR_BYTE, que el compilador no usa.
        unsafe {
            let p = |i: usize| b.add(ini + offs[i]);
            match nv {
                1 => core::arch::asm!(ventana!("0", "p0"), p0 = inout(reg) p(0) => _, options(nostack, readonly)),
                2 => core::arch::asm!(ventana!("0", "p0"), ventana!("1", "p1"),
                                      p0 = inout(reg) p(0) => _, p1 = inout(reg) p(1) => _, options(nostack, readonly)),
                3 => core::arch::asm!(ventana!("0", "p0"), ventana!("1", "p1"), ventana!("2", "p2"),
                                      p0 = inout(reg) p(0) => _, p1 = inout(reg) p(1) => _, p2 = inout(reg) p(2) => _,
                                      options(nostack, readonly)),
                4 => core::arch::asm!(ventana!("0", "p0"), ventana!("1", "p1"), ventana!("2", "p2"), ventana!("3", "p3"),
                                      p0 = inout(reg) p(0) => _, p1 = inout(reg) p(1) => _, p2 = inout(reg) p(2) => _,
                                      p3 = inout(reg) p(3) => _, options(nostack, readonly)),
                5 => core::arch::asm!(ventana!("0", "p0"), ventana!("1", "p1"), ventana!("2", "p2"), ventana!("3", "p3"),
                                      ventana!("4", "p4"),
                                      p0 = inout(reg) p(0) => _, p1 = inout(reg) p(1) => _, p2 = inout(reg) p(2) => _,
                                      p3 = inout(reg) p(3) => _, p4 = inout(reg) p(4) => _, options(nostack, readonly)),
                6 => core::arch::asm!(ventana!("0", "p0"), ventana!("1", "p1"), ventana!("2", "p2"), ventana!("3", "p3"),
                                      ventana!("4", "p4"), ventana!("5", "p5"),
                                      p0 = inout(reg) p(0) => _, p1 = inout(reg) p(1) => _, p2 = inout(reg) p(2) => _,
                                      p3 = inout(reg) p(3) => _, p4 = inout(reg) p(4) => _, p5 = inout(reg) p(5) => _,
                                      options(nostack, readonly)),
                _ => panic!("nv fuera de [1, 6]"),
            }
        }
    }

    #[inline(always)]
    fn puntos(&mut self, nv: usize, w: &[i8], params: &[ParamAccx], act: (i8, i8), relu: bool, s: &mut [i8]) {
        let n = s.len();
        if n == 0 {
            return;
        }
        assert!(w.len() >= 16 * nv * n && params.len() >= n);
        debug_assert!(w.as_ptr() as usize % 16 == 0);
        let (wp, pp, op) = (w.as_ptr(), params.as_ptr(), s.as_mut_ptr());
        let (lo, hi) = (act.0 as i32, act.1 as i32);
        // SAFETY: lee `16·nv·n` bytes alineados de `w` y `n` parámetros (comprobado arriba) y escribe `n` bytes
        // de `s`; usa q6, q7 (y lee q0-q5), ACCX y SAR, que el compilador no usa (SAR solo dentro de este bloque).
        unsafe {
            match nv {
                1 => bucle_puntos!(wp, pp, op, n, lo, hi, relu, "ee.vmulas.s8.accx q0, q6"),
                2 => bucle_puntos!(wp, pp, op, n, lo, hi, relu, concat!(
                    "ee.vmulas.s8.accx.ld.ip q7, {w}, 16, q0, q6\n",
                    "ee.vmulas.s8.accx q1, q7")),
                3 => bucle_puntos!(wp, pp, op, n, lo, hi, relu, concat!(
                    "ee.vmulas.s8.accx.ld.ip q7, {w}, 16, q0, q6\n",
                    "ee.vmulas.s8.accx.ld.ip q6, {w}, 16, q1, q7\n",
                    "ee.vmulas.s8.accx q2, q6")),
                4 => bucle_puntos!(wp, pp, op, n, lo, hi, relu, concat!(
                    "ee.vmulas.s8.accx.ld.ip q7, {w}, 16, q0, q6\n",
                    "ee.vmulas.s8.accx.ld.ip q6, {w}, 16, q1, q7\n",
                    "ee.vmulas.s8.accx.ld.ip q7, {w}, 16, q2, q6\n",
                    "ee.vmulas.s8.accx q3, q7")),
                5 => bucle_puntos!(wp, pp, op, n, lo, hi, relu, concat!(
                    "ee.vmulas.s8.accx.ld.ip q7, {w}, 16, q0, q6\n",
                    "ee.vmulas.s8.accx.ld.ip q6, {w}, 16, q1, q7\n",
                    "ee.vmulas.s8.accx.ld.ip q7, {w}, 16, q2, q6\n",
                    "ee.vmulas.s8.accx.ld.ip q6, {w}, 16, q3, q7\n",
                    "ee.vmulas.s8.accx q4, q6")),
                6 => bucle_puntos!(wp, pp, op, n, lo, hi, relu, concat!(
                    "ee.vmulas.s8.accx.ld.ip q7, {w}, 16, q0, q6\n",
                    "ee.vmulas.s8.accx.ld.ip q6, {w}, 16, q1, q7\n",
                    "ee.vmulas.s8.accx.ld.ip q7, {w}, 16, q2, q6\n",
                    "ee.vmulas.s8.accx.ld.ip q6, {w}, 16, q3, q7\n",
                    "ee.vmulas.s8.accx.ld.ip q7, {w}, 16, q4, q6\n",
                    "ee.vmulas.s8.accx q5, q7")),
                _ => panic!("nv fuera de [1, 6]"),
            }
        }
    }
}
