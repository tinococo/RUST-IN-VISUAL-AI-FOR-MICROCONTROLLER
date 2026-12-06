//! Motores de inferencia del firmware, detrás del trait `Motor`.
//!
//! En v1 solo hay motores de diagnóstico (`identidad`, `estadisticas`), que no son redes
//! neuronales. Reproducen `motor_estadisticas` y la identidad de `simulador.py`.
//!
//! # Cómo se incorporará un motor neuronal validado por 1chan
//!
//! Un motor neuronal (por ejemplo TFLM + ESP-NN, enlazado mediante FFI con C/C++) será
//! otro tipo que implemente `Motor`, con `tipo() == "neuronal"` y la lista de sus
//! `modelos()`. Su `inferir` copiará `entrada` al tensor de entrada del intérprete,
//! invocará el `Invoke` del runtime por FFI y devolverá la salida como `Tensor`. Se
//! registrará en `Sesion::new` junto a los demás; el protocolo no cambia, porque
//! `IDENTIDAD.motores` se construye recorriendo esa lista y `CONFIGURAR` elige por nombre.
//! La arena y el scratch del runtime deberán reservarse en PSRAM o SRAM según la
//! validación de 1chan, y el motor podrá exponer sus bytes reales para rellenar
//! `memoria.arena_bytes`/`scratch_bytes`/`persistente_bytes` (hoy `null`). Este archivo
//! no implementa ningún motor neuronal ni un intérprete INT8.
use alloc::{string::String, vec::Vec};
use esp_alloc::ExternalMemory;

/// Memoria de tensores: siempre en PSRAM.
pub type Datos = Vec<u8, ExternalMemory>;

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Modo {
    Observacion,
    Inspeccion,
    Benchmark,
}

impl Modo {
    pub fn desde_nombre(s: &str) -> Option<Self> {
        match s {
            "observacion" => Some(Self::Observacion),
            "inspeccion" => Some(Self::Inspeccion),
            "benchmark" => Some(Self::Benchmark),
            _ => None,
        }
    }
    pub fn nombre(self) -> &'static str {
        match self {
            Self::Observacion => "observacion",
            Self::Inspeccion => "inspeccion",
            Self::Benchmark => "benchmark",
        }
    }
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Dtype {
    Uint8,
    Int8,
    Int16,
    Int32,
    Float32,
}

impl Dtype {
    pub fn desde_nombre(s: &str) -> Option<Self> {
        match s {
            "uint8" => Some(Self::Uint8),
            "int8" => Some(Self::Int8),
            "int16" => Some(Self::Int16),
            "int32" => Some(Self::Int32),
            "float32" => Some(Self::Float32),
            _ => None,
        }
    }
    pub fn nombre(self) -> &'static str {
        match self {
            Self::Uint8 => "uint8",
            Self::Int8 => "int8",
            Self::Int16 => "int16",
            Self::Int32 => "int32",
            Self::Float32 => "float32",
        }
    }
    pub fn bytes(self) -> usize {
        match self {
            Self::Uint8 | Self::Int8 => 1,
            Self::Int16 => 2,
            Self::Int32 | Self::Float32 => 4,
        }
    }
}

/// Tensor con sus metadatos de cuantización; los datos viven en PSRAM.
pub struct Tensor {
    pub dtype: Dtype,
    pub forma: Vec<usize>,
    pub escala: Option<f64>,
    pub punto_cero: Option<i64>,
    pub datos: Datos,
}

/// Salida de un motor, con el nombre que se anuncia en `TENSOR_INICIO`.
pub struct Salida {
    pub nombre: &'static str,
    pub tensor: Tensor,
}

pub enum ErrorMotor {
    /// El motor no admite ese dtype: `ERROR dtype_no_admitido`.
    DtypeNoAdmitido(&'static str),
    /// Entrada incoherente: `ERROR peticion_invalida`.
    PeticionInvalida(String),
    /// No hay memoria para la salida: `ERROR memoria_insuficiente`.
    Memoria,
}

pub trait Motor {
    fn nombre(&self) -> &'static str;
    /// `"diagnostico"` o `"neuronal"` (campo `tipo` de `IDENTIDAD.motores`).
    fn tipo(&self) -> &'static str;
    /// Modelos que el motor puede ejecutar (vacío en los motores de diagnóstico).
    fn modelos(&self) -> &[&'static str] {
        &[]
    }
    fn inferir(&mut self, entrada: &Tensor, modo: Modo) -> Result<Salida, ErrorMotor>;
}

fn datos_vacios(n: usize) -> Result<Datos, ErrorMotor> {
    let mut v = Vec::new_in(ExternalMemory);
    v.try_reserve_exact(n).map_err(|_| ErrorMotor::Memoria)?;
    Ok(v)
}

/// Copia la entrada a la salida (comprueba el transporte de ida y vuelta).
pub struct Identidad;

impl Motor for Identidad {
    fn nombre(&self) -> &'static str {
        "identidad"
    }
    fn tipo(&self) -> &'static str {
        "diagnostico"
    }
    fn inferir(&mut self, x: &Tensor, _modo: Modo) -> Result<Salida, ErrorMotor> {
        let mut datos = datos_vacios(x.datos.len())?;
        datos.extend_from_slice(&x.datos);
        Ok(Salida {
            nombre: "salida_identidad",
            tensor: Tensor { dtype: x.dtype, forma: x.forma.clone(), escala: x.escala,
                             punto_cero: x.punto_cero, datos },
        })
    }
}

/// Por canal (último eje): mínimo, máximo, suma y saturaciones, como `int32` `[C, 4]`.
///
/// Igual que `motor_estadisticas` del simulador: la suma se acumula en `i64` y se
/// trunca a `i32` con wrapping, como `astype(np.int32)` de numpy sobre `int64`.
/// Las saturaciones cuentan los elementos iguales a 0 o 255 (`uint8`) y a -128 o 127 (`int8`).
pub struct Estadisticas;

impl Motor for Estadisticas {
    fn nombre(&self) -> &'static str {
        "estadisticas"
    }
    fn tipo(&self) -> &'static str {
        "diagnostico"
    }
    fn inferir(&mut self, x: &Tensor, _modo: Modo) -> Result<Salida, ErrorMotor> {
        let (lo, hi) = match x.dtype {
            Dtype::Uint8 => (0i64, 255i64),
            Dtype::Int8 => (-128, 127),
            otro => return Err(ErrorMotor::DtypeNoAdmitido(otro.nombre())),
        };
        let c = *x.forma.last().ok_or_else(|| ErrorMotor::PeticionInvalida("forma sin ejes".into()))?;
        if c == 0 || x.datos.len() < c {
            return Err(ErrorMotor::PeticionInvalida("tensor vacío o canal de tamaño 0".into()));
        }
        // [min, max, suma, saturaciones] por canal.
        let mut acc: Vec<[i64; 4]> = Vec::new();
        acc.try_reserve_exact(c).map_err(|_| ErrorMotor::Memoria)?;
        acc.resize(c, [i64::MAX, i64::MIN, 0, 0]);
        for fila in x.datos.chunks_exact(c) {
            for (a, &b) in acc.iter_mut().zip(fila) {
                let v = if x.dtype == Dtype::Int8 { b as i8 as i64 } else { b as i64 };
                a[0] = a[0].min(v);
                a[1] = a[1].max(v);
                a[2] += v;
                a[3] += (v == lo || v == hi) as i64;
            }
        }
        let mut datos = datos_vacios(c * 16)?;
        for a in &acc {
            for v in a {
                datos.extend_from_slice(&(*v as i32).to_le_bytes()); // wrapping documentado
            }
        }
        Ok(Salida {
            nombre: "estadisticas",
            tensor: Tensor { dtype: Dtype::Int32, forma: alloc::vec![c, 4], escala: None,
                             punto_cero: None, datos },
        })
    }
}
