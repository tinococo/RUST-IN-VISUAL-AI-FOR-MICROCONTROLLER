#![no_std]

//! Postprocesado de los dos detectores. Los tamaños y la ABI coinciden con post_detector.h.
use core::slice;

const FILAS: usize = 2268;
const MAX_TE: usize = 10;
#[repr(C)]
#[derive(Clone, Copy, Default)]
pub struct Caja {
    pub a: f32,
    pub b: f32,
    pub c: f32,
    pub d: f32,
    pub score: f32,
}

fn coord(x: i8) -> f32 {
    (((i32::from(x) + 128) as f32 * ESCALA) / 192.).min(1.)
}
const ESCALA: f32 = 1.5067476034164429;
fn swift_iou(a: Caja, b: Caja) -> f32 {
    let w = (a.a + a.c).min(b.a + b.c) - a.a.max(b.a);
    let h = (a.b + a.d).min(b.b + b.d) - a.b.max(b.b);
    let i = w.max(0.) * h.max(0.);
    let u = a.c * a.d + b.c * b.d - i;
    if u.abs() < f32::EPSILON {
        0.
    } else {
        i / u
    }
}

/// # Safety
/// filas apunta a 2268 × 6 enteros y cajas a 2268 cajas escribibles sin solapamiento.
#[no_mangle]
pub unsafe extern "C" fn ny_rust_swift_personas(filas: *const i8, cajas: *mut Caja) -> u32 {
    let filas = slice::from_raw_parts(filas, FILAS * 6);
    let mut n = 0;
    for p in filas.chunks_exact(6).rev() {
        let score = (i32::from(p[4]) + 128) as f32 * ESCALA / 100.;
        if score <= 0.25 {
            continue;
        }
        let mut j = n;
        while j > 0 && (*cajas.add(j - 1)).score < score {
            cajas.add(j).write(*cajas.add(j - 1));
            j -= 1;
        }
        cajas.add(j).write(Caja {
            a: coord(p[0]),
            b: coord(p[1]),
            c: coord(p[2]),
            d: coord(p[3]),
            score,
        });
        n += 1;
    }
    // Solo este prefijo contiene cajas inicializadas por la inserción.
    let candidatos = slice::from_raw_parts_mut(cajas, n);
    let mut vivos = 0;
    for k in 0..n {
        if candidatos[..vivos]
            .iter()
            .all(|&a| swift_iou(a, candidatos[k]) <= 0.45)
        {
            candidatos[vivos] = candidatos[k];
            vivos += 1;
        }
    }
    for k in 1..vivos {
        let c = candidatos[k];
        let mut j = k;
        while j > 0 && candidatos[j - 1].a > c.a {
            candidatos[j] = candidatos[j - 1];
            j -= 1;
        }
        candidatos[j] = c;
    }
    vivos as u32
}

// Contrato de despliegue: la exponencial se evalúa en double con la libm de la plataforma.
extern "C" {
    fn exp(x: f64) -> f64;
}
fn sigmoide(x: f32) -> f32 {
    (1. / (1. + unsafe { exp(-f64::from(x)) })) as f32
}

fn te_iou(a: Caja, b: Caja) -> f32 {
    let w = a.c.min(b.c).max(0.) - a.a.max(b.a).max(0.) + 0.001;
    let h = a.d.min(b.d).max(0.) - a.b.max(b.b).max(0.) + 0.001;
    let i = w.max(0.) * h.max(0.);
    i / ((a.c - a.a) * (a.d - a.b) + (b.c - b.a) * (b.d - b.b) - i)
}

/// # Safety
/// Los tres tensores contienen 360, 1440 y 5760 floats. cajas admite 10 cajas
/// escribibles y no se solapa con los tensores.
#[no_mangle]
pub unsafe extern "C" fn ny_rust_te_personas(
    s32: *const f32,
    s16: *const f32,
    s8: *const f32,
    cajas: *mut Caja,
) -> u32 {
    const ANCLAS: [[(f64, f64); 3]; 3] = [
        [(116., 90.), (156., 198.), (373., 326.)],
        [(30., 61.), (62., 45.), (59., 119.)],
        [(10., 13.), (16., 30.), (33., 23.)],
    ];
    let mut candidatas = [Caja::default(); MAX_TE];
    let mut n = 0;
    for (nivel, datos) in [s32, s16, s8].into_iter().enumerate() {
        let stride = 32 >> nivel;
        let w = 160 / stride;
        let h = 128 / stride;
        for (k, p) in slice::from_raw_parts(datos, h * w * 18)
            .chunks_exact(6)
            .enumerate()
        {
            if n == MAX_TE {
                break;
            }
            let score = sigmoide(p[4]) * sigmoide(p[5]);
            if score < 0.15 {
                continue;
            }
            let cx = (sigmoide(p[0]) + ((k / 3) % w) as f32) * stride as f32;
            let cy = (sigmoide(p[1]) + ((k / 3) / w) as f32) * stride as f32;
            let (aw, ah) = ANCLAS[nivel][k % 3];
            let sx = (exp(p[2].into()) * aw) as f32;
            let sy = (exp(p[3].into()) * ah) as f32;
            let a = cx - sx / 2.;
            let b = cy - sy / 2.;
            candidatas[n] = Caja {
                a,
                b,
                c: a + sx,
                d: b + sy,
                score,
            };
            n += 1;
        }
    }
    let mut vivos = 0;
    loop {
        let mut mejor = None;
        let mut max_score = 0.;
        for (i, c) in candidatas[..n].iter().enumerate() {
            if c.score > max_score {
                mejor = Some(i);
                max_score = c.score;
            }
        }
        let Some(indice) = mejor else { break };
        let actual = candidatas[indice];
        cajas.add(vivos).write(actual);
        vivos += 1;
        candidatas[indice].score = 0.;
        for c in &mut candidatas[..n] {
            if c.score > 0. && te_iou(actual, *c) > 0.45 {
                c.score = 0.;
            }
        }
    }
    vivos as u32
}
