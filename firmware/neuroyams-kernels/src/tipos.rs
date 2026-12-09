//! Tipos de parámetros de los kernels (diseño §7.2).

/// Forma NHWC de un tensor de 4 dimensiones.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Forma {
    pub n: u16,
    pub h: u16,
    pub w: u16,
    pub c: u16,
}

impl Forma {
    /// Número total de elementos.
    pub const fn len(&self) -> usize {
        self.n as usize * self.h as usize * self.w as usize * self.c as usize
    }

    pub const fn es_vacia(&self) -> bool {
        self.len() == 0
    }

    /// Desplazamiento lineal de `(n, y, x, c)`, como `Offset()` de TFLM.
    #[inline(always)]
    pub(crate) const fn idx(&self, n: usize, y: usize, x: usize, c: usize) -> usize {
        ((n * self.h as usize + y) * self.w as usize + x) * self.c as usize + c
    }
}

/// Parámetros de CONV_2D y DEPTHWISE_CONV_2D por canal.
/// Las tuplas son `(alto, ancho)`; `pad` es `(arriba, izquierda)`.
#[derive(Clone, Copy, Debug)]
pub struct Conv<'a> {
    pub stride: (u8, u8),
    pub dilatacion: (u8, u8),
    pub pad: (u8, u8),
    pub off_entrada: i32,
    pub off_salida: i32,
    pub act: (i8, i8),
    pub mult: &'a [i32],
    pub shift: &'a [i8],
}

/// Parámetros de FULLY_CONNECTED por tensor (con zp de pesos = 0).
#[derive(Clone, Copy, Debug)]
pub struct Fc {
    pub off_entrada: i32,
    pub off_salida: i32,
    pub act: (i8, i8),
    pub mult: i32,
    pub shift: i8,
}

/// Parámetros de MAX_POOL_2D. Las tuplas son `(alto, ancho)`.
#[derive(Clone, Copy, Debug)]
pub struct Pool {
    pub ventana: (u8, u8),
    pub stride: (u8, u8),
    pub pad: (u8, u8),
    pub act: (i8, i8),
}

/// Parámetros de MEAN en los ejes [1,2]. `mult` y `shift` no están reescalados por n.
#[derive(Clone, Copy, Debug)]
pub struct Mean {
    pub zp_entrada: i32,
    pub zp_salida: i32,
    pub mult: i32,
    pub shift: i32,
}

/// Parámetros de ADD sin broadcast.
#[derive(Clone, Copy, Debug)]
pub struct Add {
    pub off1: i32,
    pub off2: i32,
    pub off_salida: i32,
    pub left_shift: u8,
    pub m1: i32,
    pub s1: i32,
    pub m2: i32,
    pub s2: i32,
    pub mo: i32,
    pub so: i32,
    pub act: (i8, i8),
}

/// Parámetros de SOFTMAX int8 (β ya plegado en el multiplicador de entrada).
#[derive(Clone, Copy, Debug)]
pub struct Softmax {
    pub mult_entrada: i32,
    pub left_shift_entrada: i32,
    pub diff_min: i32,
}
