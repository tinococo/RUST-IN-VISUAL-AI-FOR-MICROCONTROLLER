//! Los 9 kernels equivalentes a los de referencia de TFLM/TFLite (diseño §3 y §7.2).
//!
//! Cada kernel escribe todos los elementos de su salida y no usa memoria dinámica.
//! Rutas de las fuentes: `upstream/tflite-micro/tensorflow/lite/micro/kernels/internal/reference/`.

mod add;
mod conv;
mod depthwise;
mod fully_connected;
mod mean;
mod pad;
mod pool;
mod requantize;
mod softmax;

pub use add::add;
pub use conv::conv2d;
pub use depthwise::depthwise;
pub use fully_connected::fully_connected;
pub use mean::mean_hw;
pub use pad::pad;
pub use pool::max_pool;
pub use requantize::{requantize_s8_u8, requantize_u8_s8};
pub use softmax::softmax;
