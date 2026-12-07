//! Kernels de NEUROYAMS para la Fase II (`no_std`, sin `alloc`).
//!
//! - [`aritmetica`]: SRDHM, RDBPOT y MBQM transcritos de TFLM.
//! - [`referencia`]: los 9 kernels equivalentes a los de referencia de TFLM/TFLite.
//!
//! Convención de las tuplas de dos elementos: `(alto, ancho)`, igual que `(arriba, izquierda)`.
#![no_std]
#![forbid(unsafe_code)]

pub mod aritmetica;
pub mod referencia;
mod tipos;

pub use tipos::{Add, Conv, Fc, Forma, Mean, Pool, Softmax};
