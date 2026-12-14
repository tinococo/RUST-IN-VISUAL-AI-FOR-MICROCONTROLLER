//! Autoprueba de los kernels con carriles ([`super::conv`] y [`super::dw`]) frente a la referencia, en formas y
//! parámetros aleatorios y extremos. Es genérica en los carriles: en el host se ejecuta con
//! [`super::carriles::Modelo`] (pruebas de `cargo test`) y en la placa con [`super::carriles::Pie`]
//! (condición previa de la Fase III, PT3.4). No usa memoria dinámica: trabaja sobre un búfer del llamador.
//!
//! Incluye también la disposición de pesos y el plegado de sesgos que replica el generador
//! (`scripts/fase2/generar_aot.py --variante optimizada`).

use super::carriles::Carriles;
use super::conv::{self, ConvOpt};
use super::dw::{self, DwOpt};
use crate::{Conv, Forma, referencia};

/// Generador SplitMix64 (determinista, sin dependencias).
pub struct Rng(pub u64);

impl Rng {
    pub fn sig(&mut self) -> u64 {
        self.0 = self.0.wrapping_add(0x9E37_79B9_7F4A_7C15);
        let mut z = self.0;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
        z ^ (z >> 31)
    }
    /// Entero en `[0, n)` con `n <= 2^32` por multiplicación alta (sin división de 64 bits en la placa).
    pub fn bajo(&mut self, n: u64) -> u64 {
        debug_assert!(n >= 1 && n <= 1 << 32);
        ((self.sig() >> 32) * n) >> 32
    }
    /// Entero en `[lo, hi]` (`hi - lo < 2^32`).
    pub fn rango(&mut self, lo: i64, hi: i64) -> i64 {
        lo + self.bajo((hi - lo + 1) as u64) as i64
    }
    pub fn elegir<T: Copy>(&mut self, v: &[T]) -> T {
        v[self.bajo(v.len() as u64) as usize]
    }
}

/// Pesos OHWI `(cout, términos)` → `[bloque][término][16]` con ceros en los canales de relleno.
pub fn empaquetar_conv(w: &[i8], cout: usize, terminos: usize, out: &mut [i8]) {
    let bloques = cout.div_ceil(16);
    out[..bloques * terminos * 16].fill(0);
    for oc in 0..cout {
        for t in 0..terminos {
            out[(oc / 16) * terminos * 16 + t * 16 + oc % 16] = w[oc * terminos + t];
        }
    }
}

/// Pesos 1HWC `(tomas, C)` → `[toma][C16]` con ceros en los canales de relleno.
pub fn empaquetar_dw(w: &[i8], tomas: usize, c: usize, out: &mut [i8]) {
    let c16 = c.div_ceil(16) * 16;
    out[..tomas * c16].fill(0);
    for t in 0..tomas {
        for k in 0..c {
            out[t * c16 + k] = w[t * c + k];
        }
    }
}

/// Sesgo plegado `b[k] + o_x * sum_t w(k, t)`, con `w(k, t) = w[k * paso_k + t * paso_t]`. `None` si no cabe en i32.
pub fn plegar_sesgo(b: &[i32], w: &[i8], o_x: i32, n: usize, terminos: usize, paso_k: usize, paso_t: usize, out: &mut [i32]) -> Option<()> {
    for k in 0..n {
        let mut s = 0i64;
        for t in 0..terminos {
            s += w[k * paso_k + t * paso_t] as i64;
        }
        let v = b[k] as i64 + o_x as i64 * s;
        if v < i32::MIN as i64 || v > i32::MAX as i64 {
            return None;
        }
        out[k] = v as i32;
    }
    Some(())
}

/// Mayor `L <= terminos` tal que, para todo canal y toda ventana de `L` términos consecutivos,
/// `128 * sum |w| <= 2^19 - 1` (Lema A por carril). 0 si ni un término cabe (imposible con int8: 128*128 < 2^19).
pub fn tramo_maximo(w: &[i8], cout: usize, terminos: usize) -> usize {
    const COTA: i64 = (1 << 19) - 1;
    let cabe = |l: usize| -> bool {
        for oc in 0..cout {
            let fila = &w[oc * terminos..(oc + 1) * terminos];
            let mut s: i64 = fila[..l].iter().map(|&x| (x as i64).abs()).sum();
            if 128 * s > COTA {
                return false;
            }
            for t in l..terminos {
                s += (fila[t] as i64).abs() - (fila[t - l] as i64).abs();
                if 128 * s > COTA {
                    return false;
                }
            }
        }
        true
    };
    let (mut lo, mut hi) = (0usize, terminos);
    while lo < hi {
        let m = (lo + hi + 1) / 2;
        if cabe(m) { lo = m } else { hi = m - 1 }
    }
    lo
}

/// Reparte un búfer de bytes en tramos alineados (sin memoria dinámica).
pub(crate) struct Tomador<'a> {
    pub(crate) resto: &'a mut [u8],
}

impl<'a> Tomador<'a> {
    pub(crate) fn bytes(&mut self, n: usize, alin: usize) -> Option<&'a mut [u8]> {
        let r = core::mem::take(&mut self.resto);
        let pad = (alin - r.as_ptr() as usize % alin) % alin;
        if r.len() < pad + n {
            self.resto = r;
            return None;
        }
        let (_, r) = r.split_at_mut(pad);
        let (a, b) = r.split_at_mut(n);
        self.resto = b;
        Some(a)
    }
    pub(crate) fn i8s(&mut self, n: usize, alin: usize) -> Option<&'a mut [i8]> {
        let b = self.bytes(n, alin)?;
        // SAFETY: i8 y u8 tienen la misma disposición.
        Some(unsafe { core::slice::from_raw_parts_mut(b.as_mut_ptr() as *mut i8, n) })
    }
    pub(crate) fn i32s(&mut self, n: usize) -> Option<&'a mut [i32]> {
        let b = self.bytes(4 * n, 4)?;
        // SAFETY: tramo alineado a 4 con 4n bytes.
        Some(unsafe { core::slice::from_raw_parts_mut(b.as_mut_ptr() as *mut i32, n) })
    }
}

/// Primer fallo encontrado.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Fallo {
    pub caso: u32,
    /// 0 = CONV, 1 = DEPTHWISE (v1); 2 = `conv_accx`, 3 = `dw_anillo` (v2).
    pub kernel: u8,
    pub indice: u32,
    pub esperado: i8,
    pub obtenido: i8,
}

/// Resultado de la autoprueba.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Informe {
    pub semilla: u64,
    pub casos_conv: u32,
    pub casos_dw: u32,
    /// Casos omitidos porque no cabían en el búfer de trabajo.
    pub omitidos: u32,
    pub bytes_comparados: u64,
    pub casos_con_fallo: u32,
    pub primer_fallo: Option<Fallo>,
    /// Suma de comprobación (FNV-1a) de todas las salidas optimizadas, para comparar host y placa.
    pub huella: u32,
}

fn huella(h: &mut u32, s: &[i8]) {
    for &b in s {
        *h ^= b as u8 as u32;
        *h = h.wrapping_mul(0x0100_0193);
    }
}

pub(crate) fn rellenar(rng: &mut Rng, v: &mut [i8], modo: u8) {
    for x in v.iter_mut() {
        *x = match modo {
            0 => -128,
            1 => 127,
            2 => rng.elegir(&[-128i8, 127, -127, 0]),
            _ => rng.rango(-128, 127) as i8,
        };
    }
}

fn parametros_canal(rng: &mut Rng, n: usize, mult: &mut [i32], rs: &mut [u8], shift: &mut [i8], b: &mut [i32]) {
    for k in 0..n {
        mult[k] = match rng.bajo(8) {
            0 => 1 << 30,
            1 => i32::MAX,
            _ => rng.rango(1 << 30, i32::MAX as i64) as i32,
        };
        rs[k] = match rng.bajo(10) {
            0 => 1,
            1 => 31,
            _ => rng.rango(4, 16) as u8,
        };
        shift[k] = -(rs[k] as i8);
        b[k] = rng.rango(-(1 << 20), 1 << 20) as i32;
    }
}

fn activacion(rng: &mut Rng) -> (i8, i8) {
    if rng.bajo(3) == 0 {
        let a = rng.rango(-128, 127) as i8;
        let b = rng.rango(a as i64, 127) as i8;
        (a, b)
    } else {
        (-128, 127)
    }
}

/// Ejecuta `casos` casos (la mitad CONV, la mitad DEPTHWISE) con la semilla dada.
pub fn ejecutar<C: Carriles>(c: &mut C, semilla: u64, casos: u32, trabajo: &mut [u8]) -> Informe {
    let mut inf = Informe { semilla, huella: 0x811C_9DC5, ..Default::default() };
    let mut rng = Rng(semilla);
    for caso in 0..casos {
        let mut t = Tomador { resto: &mut *trabajo };
        let es_dw = caso % 2 == 1;
        let r = if es_dw { caso_dw(c, &mut rng, &mut t, caso, &mut inf) } else { caso_conv(c, &mut rng, &mut t, caso, &mut inf) };
        if r.is_none() {
            inf.omitidos += 1;
        }
    }
    inf
}

fn comparar(inf: &mut Informe, caso: u32, kernel: u8, esperado: &[i8], obtenido: &[i8]) {
    inf.bytes_comparados += esperado.len() as u64;
    huella(&mut inf.huella, obtenido);
    if let Some(i) = esperado.iter().zip(obtenido).position(|(a, b)| a != b) {
        inf.casos_con_fallo += 1;
        if inf.primer_fallo.is_none() {
            inf.primer_fallo = Some(Fallo { caso, kernel, indice: i as u32, esperado: esperado[i], obtenido: obtenido[i] });
        }
    }
}

fn dims(rng: &mut Rng, k: usize, s: usize) -> (usize, usize, usize, usize) {
    // (entrada, pad inicial, pad final, salida) en una dimensión, con salida >= 1.
    loop {
        let n = rng.rango(1, 14) as usize;
        let (pi, pf) = if rng.bajo(3) == 0 { (0, 0) } else { (rng.rango(0, k as i64 - 1) as usize, rng.rango(0, k as i64 - 1) as usize) };
        if n + pi + pf >= k {
            return (n, pi, pf, (n + pi + pf - k) / s + 1);
        }
    }
}

fn caso_conv<C: Carriles>(c: &mut C, rng: &mut Rng, t: &mut Tomador, caso: u32, inf: &mut Informe) -> Option<()> {
    let k = rng.elegir(&[1usize, 1, 3, 3, 5]);
    let s = rng.elegir(&[1usize, 1, 2]);
    let cin = rng.elegir(&[1usize, 2, 3, 4, 6, 8, 12, 12, 16, 24, 36, 36, 48, 96]);
    let cin = if k == 5 { cin.min(16) } else { cin };
    let cout = rng.rango(1, 40) as usize;
    let (h, pt, _, ho) = dims(rng, k, s);
    let (w, pl, _, wo) = dims(rng, k, s);
    let terminos = k * k * cin;
    let fe = Forma { n: 1, h: h as u16, w: w as u16, c: cin as u16 };
    let fs = Forma { n: 1, h: ho as u16, w: wo as u16, c: cout as u16 };
    let x = t.i8s(fe.len(), 4)?;
    let wr = t.i8s(cout * terminos, 4)?;
    let wp = t.i8s(cout.div_ceil(16) * terminos * 16, 16)?;
    let (b, bp, mult) = (t.i32s(cout)?, t.i32s(cout)?, t.i32s(cout)?);
    let rs = t.i8s(cout, 1)?;
    let shift = t.i8s(cout, 1)?;
    let (sr, so) = (t.i8s(fs.len(), 4)?, t.i8s(fs.len(), 4)?);
    let modo_x = rng.bajo(6) as u8;
    let modo_w = rng.bajo(6) as u8;
    rellenar(rng, x, modo_x);
    rellenar(rng, wr, modo_w);
    // SAFETY: u8 e i8 tienen la misma disposición.
    let rs_u8 = unsafe { core::slice::from_raw_parts_mut(rs.as_mut_ptr() as *mut u8, cout) };
    parametros_canal(rng, cout, mult, rs_u8, shift, b);
    let zp_e = rng.rango(-128, 127) as i32;
    let o_x = -zp_e;
    let zp_s = rng.rango(-128, 127) as i32;
    let act = activacion(rng);
    let pr = Conv {
        stride: (s as u8, s as u8), dilatacion: (1, 1), pad: (pt as u8, pl as u8),
        off_entrada: o_x, off_salida: zp_s, act, mult, shift,
    };
    let fw = Forma { n: cout as u16, h: k as u16, w: k as u16, c: cin as u16 };
    referencia::conv2d(&pr, fe, x, fw, wr, b, fs, sr);
    empaquetar_conv(wr, cout, terminos, wp);
    plegar_sesgo(b, wr, o_x, cout, terminos, terminos, 1, bp)?;
    let tramo = tramo_maximo(wr, cout, terminos).min(u16::MAX as usize) as u16;
    let po = ConvOpt {
        kernel: (k as u8, k as u8), stride: (s as u8, s as u8), pad: (pt as u8, pl as u8),
        off_entrada: o_x, off_salida: zp_s, act, mult, rs: rs_u8, sesgo: bp, pesos: wp, tramo,
    };
    let sc = t.i8s(conv::bytes_scratch(&po, fe, fs), 16)?;
    so.fill(0x55);
    conv::conv(c, &po, fe, x, fs, so, sc);
    inf.casos_conv += 1;
    comparar(inf, caso, 0, sr, so);
    Some(())
}

fn caso_dw<C: Carriles>(c: &mut C, rng: &mut Rng, t: &mut Tomador, caso: u32, inf: &mut Informe) -> Option<()> {
    let k = rng.elegir(&[3usize, 3, 5]);
    let s = rng.elegir(&[1usize, 1, 2]);
    let ch = rng.elegir(&[1usize, 3, 8, 12, 12, 16, 24, 24, 36, 36, 48, 64, 96, 128]);
    let (h, pt, _, ho) = dims(rng, k, s);
    let (w, pl, _, wo) = dims(rng, k, s);
    let tomas = k * k;
    let fe = Forma { n: 1, h: h as u16, w: w as u16, c: ch as u16 };
    let fs = Forma { n: 1, h: ho as u16, w: wo as u16, c: ch as u16 };
    let x = t.i8s(fe.len(), 16)?;
    let wr = t.i8s(tomas * ch, 4)?;
    let wp = t.i8s(tomas * ch.div_ceil(16) * 16, 16)?;
    let (b, bp, mult) = (t.i32s(ch)?, t.i32s(ch)?, t.i32s(ch)?);
    let rs = t.i8s(ch, 1)?;
    let shift = t.i8s(ch, 1)?;
    let (sr, so) = (t.i8s(fs.len(), 4)?, t.i8s(fs.len(), 4)?);
    let modo_x = rng.bajo(6) as u8;
    let modo_w = rng.bajo(6) as u8;
    rellenar(rng, x, modo_x);
    rellenar(rng, wr, modo_w);
    // SAFETY: u8 e i8 tienen la misma disposición.
    let rs_u8 = unsafe { core::slice::from_raw_parts_mut(rs.as_mut_ptr() as *mut u8, ch) };
    parametros_canal(rng, ch, mult, rs_u8, shift, b);
    let zp_e = rng.rango(-128, 127) as i32;
    let o_x = -zp_e;
    let zp_s = rng.rango(-128, 127) as i32;
    let act = activacion(rng);
    let pr = Conv {
        stride: (s as u8, s as u8), dilatacion: (1, 1), pad: (pt as u8, pl as u8),
        off_entrada: o_x, off_salida: zp_s, act, mult, shift,
    };
    let fw = Forma { n: 1, h: k as u16, w: k as u16, c: ch as u16 };
    referencia::depthwise(&pr, 1, fe, x, fw, wr, b, fs, sr);
    empaquetar_dw(wr, tomas, ch, wp);
    plegar_sesgo(b, wr, o_x, ch, tomas, 1, ch, bp)?;
    let po = DwOpt {
        kernel: (k as u8, k as u8), stride: (s as u8, s as u8), pad: (pt as u8, pl as u8),
        off_entrada: o_x, off_salida: zp_s, act, mult, rs: rs_u8, sesgo: bp, pesos: wp,
    };
    let sc = t.i8s(dw::bytes_scratch(&po, fe, fs), 16)?;
    so.fill(0x55);
    dw::dw(c, &po, fe, x, fs, so, sc);
    inf.casos_dw += 1;
    comparar(inf, caso, 1, sr, so);
    Some(())
}

/// Autoprueba con los carriles PIE de la placa (punto de entrada no genérico para el firmware).
#[cfg(all(feature = "pie", target_arch = "xtensa"))]
pub fn ejecutar_pie(semilla: u64, casos: u32, trabajo: &mut [u8]) -> Informe {
    ejecutar(&mut super::carriles::Pie, semilla, casos, trabajo)
}

// ------------------------------------------------------------------------------------------------
// v2: conv_accx y dw_anillo
// ------------------------------------------------------------------------------------------------

/// Parámetros por canal del dominio de la recuantización ACCX: `rs ∈ [1, 21]` (con los extremos) y sesgo en
/// `±2^20`, para que `|acc + b'| < 2^29`.
pub(crate) fn parametros_canal_v2(rng: &mut Rng, n: usize, mult: &mut [i32], shift: &mut [i8], b: &mut [i32]) {
    for k in 0..n {
        mult[k] = match rng.bajo(8) {
            0 => 1 << 30,
            1 => i32::MAX,
            _ => rng.rango(1 << 30, i32::MAX as i64) as i32,
        };
        let rs = match rng.bajo(10) {
            0 => 1,
            1 => 21,
            _ => rng.rango(2, 16),
        };
        shift[k] = -(rs as i8);
        b[k] = rng.rango(-(1 << 20), 1 << 20) as i32;
    }
}

/// Activación de los casos v2: la de [`activacion`] o, en un tercio de los casos, `lo = zp` (ReLU, la que ejercita
/// la recuantización sin corrección de signo, Lema R2) o `lo > zp`.
fn activacion_v2(rng: &mut Rng, zp: i32) -> (i8, i8) {
    match rng.bajo(3) {
        0 => {
            let lo = if rng.bajo(2) == 0 { zp } else { rng.rango(zp as i64, 127) as i32 };
            (lo as i8, rng.rango(lo as i64, 127) as i8)
        }
        _ => activacion(rng),
    }
}

/// Ejecuta `casos` casos v2 (la mitad `conv_accx`, la mitad `dw_anillo`) con la semilla dada. En el informe,
/// `casos_conv` cuenta los de `conv_accx` y `casos_dw` los de `dw_anillo`.
pub fn ejecutar_v2<A: super::accx::Accx, C: super::dw_anillo::MacAnillo>(
    a: &mut A, c: &mut C, semilla: u64, casos: u32, trabajo: &mut [u8],
) -> Informe {
    let mut inf = Informe { semilla, huella: 0x811C_9DC5, ..Default::default() };
    let mut rng = Rng(semilla ^ 0x5632_5632);
    for caso in 0..casos {
        let mut t = Tomador { resto: &mut *trabajo };
        let r = if caso % 2 == 1 {
            caso_dw_anillo(c, &mut rng, &mut t, caso, &mut inf)
        } else {
            caso_conv_accx(a, &mut rng, &mut t, caso, &mut inf)
        };
        if r.is_none() {
            inf.omitidos += 1;
        }
    }
    inf
}

fn caso_conv_accx<A: super::accx::Accx>(a: &mut A, rng: &mut Rng, t: &mut Tomador, caso: u32, inf: &mut Informe) -> Option<()> {
    use super::accx::NV_MAX;
    use super::conv_accx::{self, ConvAccx};
    // Forma con nv = kh·⌈kw·cin/16⌉ <= 6.
    let (k, cin) = loop {
        let k = rng.elegir(&[1usize, 1, 1, 3, 3, 5]);
        let cin = rng.elegir(&[1usize, 2, 3, 4, 6, 8, 12, 16, 24, 32, 36, 48, 64, 96]);
        if k * (k * cin).div_ceil(16) <= NV_MAX {
            break (k, cin);
        }
    };
    let s = rng.elegir(&[1usize, 1, 2]);
    let cout = rng.rango(1, 40) as usize;
    let (h, pt, _, ho) = dims(rng, k, s);
    let (w, pl, _, wo) = dims(rng, k, s);
    let terminos = k * k * cin;
    let fe = Forma { n: 1, h: h as u16, w: w as u16, c: cin as u16 };
    let fs = Forma { n: 1, h: ho as u16, w: wo as u16, c: cout as u16 };
    // Entrada a veces desalineada (ejercita el búfer de la pila del modo directo).
    let desal = if rng.bajo(4) == 0 { rng.rango(1, 15) as usize } else { 0 };
    let xb = t.i8s(fe.len() + desal, 16)?;
    let x = &mut xb[desal..];
    let wr = t.i8s(cout * terminos, 4)?;
    let nseg = (k * cin).div_ceil(16);
    let wp = t.i8s(cout * k * nseg * 16, 16)?;
    let (b, mult) = (t.i32s(cout)?, t.i32s(cout)?);
    let pk = t.i32s(4 * cout)?;
    let shift = t.i8s(cout, 1)?;
    let (sr, so) = (t.i8s(fs.len(), 4)?, t.i8s(fs.len(), 4)?);
    let modo_x = rng.bajo(6) as u8;
    let modo_w = rng.bajo(6) as u8;
    rellenar(rng, x, modo_x);
    rellenar(rng, wr, modo_w);
    parametros_canal_v2(rng, cout, mult, shift, b);
    let zp_e = rng.rango(-128, 127) as i32;
    let o_x = -zp_e;
    let zp_s = rng.rango(-128, 127) as i32;
    let act = activacion_v2(rng, zp_s);
    let pr = Conv {
        stride: (s as u8, s as u8), dilatacion: (1, 1), pad: (pt as u8, pl as u8),
        off_entrada: o_x, off_salida: zp_s, act, mult, shift,
    };
    let fw = Forma { n: cout as u16, h: k as u16, w: k as u16, c: cin as u16 };
    referencia::conv2d(&pr, fe, x, fw, wr, b, fs, sr);
    conv_accx::empaquetar(wr, cout, k, k, cin, wp);
    let bp = t.i32s(cout)?;
    plegar_sesgo(b, wr, o_x, cout, terminos, terminos, 1, bp)?;
    // SAFETY: vista de `pk` como `[[i32; 4]]` (misma disposición, alineación de i32).
    let params = unsafe { core::slice::from_raw_parts_mut(pk.as_mut_ptr() as *mut [i32; 4], cout) };
    for oc in 0..cout {
        params[oc] = super::aritmetica::param_accx(bp[oc], mult[oc], (-shift[oc]) as u32, zp_s);
    }
    let po = ConvAccx { kernel: (k as u8, k as u8), stride: (s as u8, s as u8), pad: (pt as u8, pl as u8),
                        off_entrada: o_x, act, params, pesos: wp };
    let sc = t.i8s(conv_accx::bytes_scratch(&po, fe, fs), 16)?;
    so.fill(0x55);
    conv_accx::conv_accx(a, &po, fe, x, fs, so, sc);
    inf.casos_conv += 1;
    comparar(inf, caso, 2, sr, so);
    Some(())
}

fn caso_dw_anillo<C: super::dw_anillo::MacAnillo>(c: &mut C, rng: &mut Rng, t: &mut Tomador, caso: u32, inf: &mut Informe) -> Option<()> {
    use super::dw_anillo::{self, DwAnillo};
    let k = rng.elegir(&[3usize, 3, 5, 5, 1, 2]);
    let s = rng.elegir(&[1usize, 1, 2]);
    let ch = rng.elegir(&[1usize, 3, 8, 12, 12, 16, 24, 24, 36, 36, 48, 64, 96, 128]);
    let (h, pt, _, ho) = dims(rng, k, s);
    let (w, pl, _, wo) = dims(rng, k, s);
    let tomas = k * k;
    let fe = Forma { n: 1, h: h as u16, w: w as u16, c: ch as u16 };
    let fs = Forma { n: 1, h: ho as u16, w: wo as u16, c: ch as u16 };
    let x = t.i8s(fe.len(), 16)?;
    let wr = t.i8s(tomas * ch, 4)?;
    let wp = t.i8s(tomas * ch.div_ceil(16) * 16, 16)?;
    let (b, bp, mult) = (t.i32s(ch)?, t.i32s(ch)?, t.i32s(ch)?);
    let pk = t.i32s(4 * ch)?;
    let shift = t.i8s(ch, 1)?;
    let (sr, so) = (t.i8s(fs.len(), 4)?, t.i8s(fs.len(), 4)?);
    let modo_x = rng.bajo(6) as u8;
    let modo_w = rng.bajo(6) as u8;
    rellenar(rng, x, modo_x);
    rellenar(rng, wr, modo_w);
    parametros_canal_v2(rng, ch, mult, shift, b);
    let zp_e = rng.rango(-128, 127) as i32;
    let o_x = -zp_e;
    let zp_s = rng.rango(-128, 127) as i32;
    let act = activacion_v2(rng, zp_s);
    let pr = Conv {
        stride: (s as u8, s as u8), dilatacion: (1, 1), pad: (pt as u8, pl as u8),
        off_entrada: o_x, off_salida: zp_s, act, mult, shift,
    };
    let fw = Forma { n: 1, h: k as u16, w: k as u16, c: ch as u16 };
    referencia::depthwise(&pr, 1, fe, x, fw, wr, b, fs, sr);
    dw_anillo::empaquetar_pesos(wr, tomas, ch, wp);
    plegar_sesgo(b, wr, o_x, ch, tomas, 1, ch, bp)?;
    // SAFETY: vista de `pk` como `[[i32; 4]]` (misma disposición, alineación de i32).
    let params = unsafe { core::slice::from_raw_parts_mut(pk.as_mut_ptr() as *mut [i32; 4], ch) };
    for k2 in 0..ch {
        params[k2] = super::aritmetica::param_accx(bp[k2], mult[k2], (-shift[k2]) as u32, zp_s);
    }
    let po = DwAnillo { kernel: (k as u8, k as u8), stride: (s as u8, s as u8), pad: (pt as u8, pl as u8),
                        off_entrada: o_x, act, params, pesos: wp };
    let sc = t.i8s(dw_anillo::bytes_scratch(&po, fe, fs), 16)?;
    so.fill(0x55);
    dw_anillo::dw_anillo(c, &po, fe, x, fs, so, sc);
    inf.casos_dw += 1;
    comparar(inf, caso, 3, sr, so);
    Some(())
}

/// Autoprueba v2 con PIE (punto de entrada no genérico para el firmware).
#[cfg(all(feature = "pie", target_arch = "xtensa"))]
pub fn ejecutar_pie_v2(semilla: u64, casos: u32, trabajo: &mut [u8]) -> Informe {
    ejecutar_v2(&mut super::accx::Pie, &mut super::carriles::Pie, semilla, casos, trabajo)
}
