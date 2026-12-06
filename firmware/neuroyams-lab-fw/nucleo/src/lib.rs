//! Núcleo del firmware de NEUROYAMS LAB, independiente del hardware.
//!
//! Contiene la sesión del protocolo USB v1 (`sesion`), el trait `Motor` con los motores de
//! diagnóstico (`motor`) y el trait `Plataforma` (`plataforma`), que cada firmware implementa:
//!
//! - `dispositivo/`: firmware esp-hal, sin sistema operativo y solo en Rust;
//! - `idf/`: firmware ESP-IDF que enlaza este núcleo como biblioteca estática y añade el
//!   motor TFLM + ESP-NN mediante una interfaz C aislada.
//!
//! Al no depender del hardware, la sesión se prueba en el host con una plataforma falsa
//! (`tests/sesion.rs`).
#![no_std]
#![cfg_attr(feature = "psram-esp-alloc", feature(allocator_api))]

extern crate alloc;

pub mod motor;
pub mod plataforma;
pub mod sesion;

pub use motor::{Datos, Dtype, ErrorMotor, Modo, Motor, Salida, Tensor};
pub use plataforma::{InfoPlataforma, Plataforma};
pub use sesion::Sesion;
