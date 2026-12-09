//! Los 16 carriles de QACC: modelo portable ([`Modelo`]) e implementación PIE ([`Pie`]).
//!
//! Semántica que se usa de PIE (ESP-NN 9f16d67, `src/common/esp_nn_qacc_esp32s3.h:12-96`, y su uso en
//! `esp_nn_depthwise_conv_s8_kxk_esp32s3.c`; anchura corroborada por `ESP_NN_DW_S8_KXK_MAX_TAPS 31`,
//! `esp_nn_conv_dispatch_esp32s3.h:405-410`, véase `docs/model-analysis/kernels-esp-nn.md`):
//!
//! - QACC tiene **16 carriles de 20 bits**: QACC_L los carriles 0-7 y QACC_H los 8-15. El elemento `j` de un
//!   vector `q` de 16 bytes se acumula en el carril `j` (`esp_nn_qacc_lane_sum_s8_esp32s3`).
//! - `ee.vmulas.s8.qacc qx, qy`: carril `j` += `qx[j] * qy[j]` (s8 × s8).
//! - `ee.vldbc.8.ip q, a, 1`: difunde el byte de `a` a los 16 elementos de `q` y avanza `a` en 1.
//! - `ee.vld.128.ip/.xp q, a, …`: carga 16 bytes de `a & ~15` (la dirección debe estar alineada a 16).
//! - Volcado (`ESP_NN_QACC_DUMP`): `ee.st.qacc_l.l.128.ip` (bits 0-127 de QACC_L en +0),
//!   `ee.st.qacc_l.h.32.ip` (bits 128-159 en +16), `ee.st.qacc_h.l.128.ip` (+32) y `ee.st.qacc_h.h.32.ip` (+48).
//!   El carril `j` de una mitad ocupa los bits `[20j, 20j + 20)` de sus 160 bits en little-endian
//!   (`ESP_NN_QACC_UNPACK_HALF`).
//!
//! **Lo que no se usa:** el comportamiento ante desbordamiento de un carril (saturación o envoltura), que no
//! consta en las fuentes leídas. Por eso los kernels acotan cada tramo acumulado sin volcar para que toda suma
//! parcial quepa en `[-2^19, 2^19 - 1]` (Lema A por carril, verificado por el generador), y el [`Modelo`]
//! **aborta** si una suma parcial sale de ese rango: así el host detecta cualquier violación.

/// Volcado de QACC: 64 bytes alineados a 16 (se escriben los bytes 0-19 y 32-51).
#[repr(C, align(16))]
#[derive(Clone, Copy)]
pub struct Volcado(pub [u8; 64]);

impl Default for Volcado {
    fn default() -> Self {
        Volcado([0; 64])
    }
}

/// Extiende el signo de los 20 bits bajos.
#[inline(always)]
fn ext20(v: u32) -> i32 {
    ((v << 12) as i32) >> 12
}

/// Desempaqueta los 16 carriles de 20 bits de un volcado (equivalente a `ESP_NN_QACC_UNPACK`).
#[inline(always)]
pub fn desempaquetar(v: &Volcado, out: &mut [i32; 16]) {
    for mitad in 0..2 {
        let b = &v.0[mitad * 32..mitad * 32 + 20];
        let w = |i: usize| u32::from_le_bytes([b[4 * i], b[4 * i + 1], b[4 * i + 2], b[4 * i + 3]]);
        let (w0, w1, w2, w3, w4) = (w(0), w(1), w(2), w(3), w(4));
        let o = &mut out[mitad * 8..mitad * 8 + 8];
        o[0] = ext20(w0);
        o[1] = ext20((w0 >> 20) | (w1 << 12));
        o[2] = ext20(w1 >> 8);
        o[3] = ext20((w1 >> 28) | (w2 << 4));
        o[4] = ext20((w2 >> 16) | (w3 << 16));
        o[5] = ext20(w3 >> 4);
        o[6] = ext20((w3 >> 24) | (w4 << 8));
        o[7] = ext20(w4 >> 12);
    }
}

/// Empaqueta 16 carriles (cada uno en `[-2^19, 2^19)`) con la disposición del volcado de PIE.
pub fn empaquetar(carriles: &[i32; 16], v: &mut Volcado) {
    v.0 = [0; 64];
    for mitad in 0..2 {
        // 160 bits por mitad: los 128 bajos en `bajo` y los 32 altos en `alto` (little-endian).
        let (mut bajo, mut alto) = (0u128, 0u32);
        for k in 0..8 {
            let c = carriles[mitad * 8 + k];
            assert!((-(1 << 19)..(1 << 19)).contains(&c), "carril {} fuera de 20 bits: {c}", mitad * 8 + k);
            let u = (c as u32) & 0xF_FFFF;
            let bit = 20 * k;
            if bit + 20 <= 128 {
                bajo |= (u as u128) << bit;
            } else if bit >= 128 {
                alto |= u << (bit - 128);
            } else {
                bajo |= (u as u128) << bit; // los bits que pasan de 128 se pierden aquí...
                alto |= u >> (128 - bit); // ...y se escriben en la parte alta
            }
        }
        v.0[mitad * 32..mitad * 32 + 16].copy_from_slice(&bajo.to_le_bytes());
        v.0[mitad * 32 + 16..mitad * 32 + 20].copy_from_slice(&alto.to_le_bytes());
    }
}

/// Operaciones de carriles que usan los kernels. `n` términos por llamada; los carriles se acumulan entre
/// llamadas hasta `cero` o `volcar`.
pub trait Carriles {
    /// `ee.zero.qacc`.
    fn cero(&mut self);
    /// Para `t < x.len()`: carril `j` += `x[t] * w[16 t + j]`. `w` alineado a 16 y con `16 * x.len()` bytes.
    fn mac_difusion(&mut self, x: &[i8], w: &[i8]);
    /// Para `t < n`: carril `j` += `x[t*paso_x + j] * w[t*paso_w + j]`. Cada vector, alineado a 16.
    fn mac_vec(&mut self, x: &[i8], paso_x: usize, w: &[i8], paso_w: usize, n: usize);
    /// Vuelca QACC en `v` (no lo pone a cero).
    fn volcar(&mut self, v: &mut Volcado);
}

/// Modelo portable de los carriles: suma exacta en i32 con comprobación de rango de 20 bits y de alineación.
#[derive(Default, Clone)]
pub struct Modelo {
    pub carriles: [i32; 16],
}

impl Modelo {
    #[inline(always)]
    fn sumar(&mut self, j: usize, v: i32) {
        let s = self.carriles[j] + v;
        assert!((-(1 << 19)..(1 << 19)).contains(&s), "suma parcial fuera de 20 bits en el carril {j}: {s}");
        self.carriles[j] = s;
    }
}

fn alineado16(p: *const i8) -> bool {
    p as usize % 16 == 0
}

impl Carriles for Modelo {
    fn cero(&mut self) {
        self.carriles = [0; 16];
    }
    fn mac_difusion(&mut self, x: &[i8], w: &[i8]) {
        assert!(alineado16(w.as_ptr()), "pesos no alineados a 16");
        assert!(w.len() >= 16 * x.len());
        for (t, &xv) in x.iter().enumerate() {
            for j in 0..16 {
                self.sumar(j, xv as i32 * w[16 * t + j] as i32);
            }
        }
    }
    fn mac_vec(&mut self, x: &[i8], paso_x: usize, w: &[i8], paso_w: usize, n: usize) {
        for t in 0..n {
            let (xi, wi) = (t * paso_x, t * paso_w);
            assert!(alineado16(x[xi..].as_ptr()) && alineado16(w[wi..].as_ptr()), "vector no alineado a 16");
            for j in 0..16 {
                self.sumar(j, x[xi + j] as i32 * w[wi + j] as i32);
            }
        }
    }
    fn volcar(&mut self, v: &mut Volcado) {
        empaquetar(&self.carriles, v);
    }
}

/// Carriles PIE del ESP32-S3 (`asm!` con las instrucciones `ee.*`). QACC es estado del coprocesador: el
/// compilador no lo usa, y los bloques `asm!` (volátiles) no se reordenan entre sí.
#[cfg(all(feature = "pie", target_arch = "xtensa"))]
#[derive(Default, Clone, Copy)]
pub struct Pie;

#[cfg(all(feature = "pie", target_arch = "xtensa"))]
impl Carriles for Pie {
    #[inline(always)]
    fn cero(&mut self) {
        // SAFETY: solo modifica QACC.
        unsafe { core::arch::asm!("ee.zero.qacc", options(nomem, nostack)) }
    }

    #[inline(always)]
    fn mac_difusion(&mut self, x: &[i8], w: &[i8]) {
        let n = x.len();
        assert!(w.len() >= 16 * n);
        debug_assert!(alineado16(w.as_ptr()));
        if n == 0 {
            return;
        }
        // SAFETY: lee `x[0..n]` (bytes) y `w[0..16n]` (vectores alineados, comprobado arriba en depuración y por
        // el generador); solo escribe q0, q1 y QACC, que el compilador no usa.
        unsafe {
            core::arch::asm!(
                "2:",
                "ee.vldbc.8.ip q0, {x}, 1",
                "ee.vld.128.ip q1, {w}, 16",
                "ee.vmulas.s8.qacc q0, q1",
                "addi {n}, {n}, -1",
                "bnez {n}, 2b",
                x = inout(reg) x.as_ptr() => _,
                w = inout(reg) w.as_ptr() => _,
                n = inout(reg) n => _,
                options(nostack, readonly),
            )
        }
    }

    #[inline(always)]
    fn mac_vec(&mut self, x: &[i8], paso_x: usize, w: &[i8], paso_w: usize, n: usize) {
        if n == 0 {
            return;
        }
        assert!(x.len() >= (n - 1) * paso_x + 16 && w.len() >= (n - 1) * paso_w + 16);
        debug_assert!(alineado16(x.as_ptr()) && alineado16(w.as_ptr()) && paso_x % 16 == 0 && paso_w % 16 == 0);
        // SAFETY: lee n vectores de 16 bytes dentro de `x` y de `w` (comprobado arriba); solo escribe q0, q1 y QACC.
        unsafe {
            core::arch::asm!(
                "2:",
                "ee.vld.128.xp q0, {x}, {px}",
                "ee.vld.128.xp q1, {w}, {pw}",
                "ee.vmulas.s8.qacc q0, q1",
                "addi {n}, {n}, -1",
                "bnez {n}, 2b",
                x = inout(reg) x.as_ptr() => _,
                w = inout(reg) w.as_ptr() => _,
                n = inout(reg) n => _,
                px = in(reg) paso_x,
                pw = in(reg) paso_w,
                options(nostack, readonly),
            )
        }
    }

    #[inline(always)]
    fn volcar(&mut self, v: &mut Volcado) {
        // SAFETY: escribe los bytes 0-19 y 32-51 de `v`, alineado a 16 por `repr(align(16))`.
        unsafe {
            core::arch::asm!(
                "ee.st.qacc_l.l.128.ip {p}, 16",
                "ee.st.qacc_l.h.32.ip {p}, 16",
                "ee.st.qacc_h.l.128.ip {p}, 16",
                "ee.st.qacc_h.h.32.ip {p}, 0",
                p = inout(reg) v.0.as_mut_ptr() => _,
                options(nostack),
            )
        }
    }
}
