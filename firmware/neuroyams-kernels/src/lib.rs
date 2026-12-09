//! Kernels de NEUROYAMS para la Fase II (`no_std`, sin `alloc`).
//!
//! - [`aritmetica`]: SRDHM, RDBPOT y MBQM transcritos de TFLM.
//! - [`referencia`]: los 9 kernels equivalentes a los de referencia de TFLM/TFLite.
//! - [`optimizado`]: kernels de la variante optimizada (PT3); con la característica `pie` y destino Xtensa,
//!   los carriles usan las instrucciones PIE del ESP32-S3 (`asm!`).
//!
//! Convención de las tuplas de dos elementos: `(alto, ancho)`, igual que `(arriba, izquierda)`.
#![no_std]
// `unsafe` solo se permite en `optimizado` (lecturas alineadas de palabras y `asm!` de PIE).
#![deny(unsafe_code)]
#![cfg_attr(all(feature = "pie", target_arch = "xtensa"), feature(asm_experimental_arch))]

pub mod aritmetica;
pub mod optimizado;
pub mod referencia;
mod tipos;

pub use tipos::{Add, Conv, Fc, Forma, Mean, Pool, Softmax};
