//! Motores de inferencia del firmware, detrás del trait `Motor`.
//!
//! Hay dos clases:
//!
//! - **diagnóstico** (`identidad`, `estadisticas`): no son redes neuronales; reproducen la
//!   identidad y `motor_estadisticas` de `simulador.py`;
//! - **neuronal**: un runtime externo ejecuta un modelo. El firmware ESP-IDF (`idf/`)
//!   implementa `tflm-esp-nn` con TFLite Micro + ESP-NN detrás de una interfaz C. Este
//!   crate no contiene ningún intérprete INT8.
//!
//! Un motor neuronal se prepara con `configurar` (carga del modelo y `AllocateTensors`),
//! devuelve sus tensores de entrada y salida, y puede informar de la memoria de su arena y
//! de los ciclos por operador. Lo que no mide se devuelve como `None`: nunca se estima.
use alloc::{string::String, vec::Vec};

/// Memoria de tensores. En el firmware esp-hal va siempre a PSRAM (`ExternalMemory`); en
/// el firmware ESP-IDF, el asignador global de la plataforma la coloca en PSRAM a partir de
/// 4 KiB (ver `idf/main/plataforma.c`).
#[cfg(feature = "psram-esp-alloc")]
pub type Datos = Vec<u8, esp_alloc::ExternalMemory>;
#[cfg(not(feature = "psram-esp-alloc"))]
pub type Datos = Vec<u8>;

/// Reserva `n` bytes de tensor (vacío, con capacidad `n`) sin abortar si no hay memoria.
pub fn datos_vacios(n: usize) -> Result<Datos, ErrorMotor> {
    #[cfg(feature = "psram-esp-alloc")]
    let mut v = Vec::new_in(esp_alloc::ExternalMemory);
    #[cfg(not(feature = "psram-esp-alloc"))]
    let mut v = Vec::new();
    v.try_reserve_exact(n).map_err(|_| ErrorMotor::Memoria)?;
    Ok(v)
}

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
    /// Ciclos que el propio motor midió solo para el runtime (p. ej. `Invoke()` de TFLM),
    /// sin las copias de entrada y salida. `None` si el motor no los mide.
    pub ciclos_motor: Option<u64>,
}

pub enum ErrorMotor {
    /// El motor no admite ese dtype: `ERROR dtype_no_admitido`.
    DtypeNoAdmitido(&'static str),
    /// Entrada incoherente: `ERROR peticion_invalida`.
    PeticionInvalida(String),
    /// No hay memoria para la salida: `ERROR memoria_insuficiente`.
    Memoria,
    /// El motor no tiene ese modelo: `ERROR modelo_desconocido`.
    ModeloDesconocido(String),
    /// Motor neuronal sin modelo preparado: `ERROR modelo_no_preparado`.
    ModeloNoPreparado,
    /// La entrada no coincide con el tensor de entrada del modelo: `ERROR entrada_incompatible`.
    EntradaIncompatible(String),
    /// Fallo del runtime (p. ej. `AllocateTensors` o `Invoke`): `ERROR error_runtime`.
    Runtime(String),
}

impl ErrorMotor {
    /// Código y mensaje del mensaje `ERROR` del protocolo.
    pub fn codigo(self) -> (&'static str, String) {
        match self {
            Self::DtypeNoAdmitido(d) => ("dtype_no_admitido", d.into()),
            Self::PeticionInvalida(m) => ("peticion_invalida", m),
            Self::Memoria => ("memoria_insuficiente", "memoria del motor".into()),
            Self::ModeloDesconocido(m) => ("modelo_desconocido", m),
            Self::ModeloNoPreparado => ("modelo_no_preparado", "envía CONFIGURAR con un modelo".into()),
            Self::EntradaIncompatible(m) => ("entrada_incompatible", m),
            Self::Runtime(m) => ("error_runtime", m),
        }
    }
}

/// Modelo disponible en el dispositivo, con el SHA-256 calculado en el propio dispositivo.
pub struct InfoModelo {
    pub nombre: String,
    pub bytes: usize,
    /// Hexadecimal en minúsculas; `None` si el motor no lo calcula.
    pub sha256: Option<String>,
}

/// Metadatos de un tensor del modelo (sin datos).
pub struct InfoTensor {
    pub dtype: Option<Dtype>,
    pub forma: Vec<usize>,
    pub escala: Option<f64>,
    pub punto_cero: Option<i64>,
    pub bytes: usize,
}

/// Resultado de preparar un modelo (`CONFIGURAR`).
pub struct Preparado {
    pub entrada: InfoTensor,
    pub salida: InfoTensor,
    pub operadores: u32,
    /// `true` si el motor mide los ciclos por operador en este modo.
    pub perfil_por_operador: bool,
}

/// Memoria del motor medida por el runtime; `None` lo que no mide.
#[derive(Default)]
pub struct MemoriaMotor {
    /// Tamaño reservado para la arena.
    pub arena_total: Option<u64>,
    /// `arena_used_bytes()` del intérprete tras `AllocateTensors`.
    pub arena_bytes: Option<u64>,
    pub scratch_bytes: Option<u64>,
    pub persistente_bytes: Option<u64>,
}

/// Ciclos de un operador en la última inferencia.
pub struct OpPerfil {
    pub indice: u32,
    pub operador: String,
    pub ciclos: u64,
}

pub trait Motor {
    fn nombre(&self) -> &'static str;
    /// `"diagnostico"` o `"neuronal"` (campo `tipo` de `IDENTIDAD.motores`).
    fn tipo(&self) -> &'static str;
    /// Modelos que el motor puede ejecutar (vacío en los motores de diagnóstico).
    fn modelos(&self) -> Vec<InfoModelo> {
        Vec::new()
    }
    /// Prepara el motor para `modelo` en `modo` (`CONFIGURAR`). Los motores de diagnóstico
    /// ignoran el modelo y devuelven `None`.
    fn configurar(&mut self, _modelo: Option<&str>, _modo: Modo) -> Result<Option<Preparado>, ErrorMotor> {
        Ok(None)
    }
    fn inferir(&mut self, entrada: &Tensor, modo: Modo) -> Result<Salida, ErrorMotor>;
    fn memoria(&self) -> MemoriaMotor {
        MemoriaMotor::default()
    }
    /// Ciclos por operador de la última inferencia, si el motor los midió.
    fn por_operador(&self) -> Option<Vec<OpPerfil>> {
        None
    }
    /// Mensajes de texto pendientes del runtime (p. ej. errores de TFLM), que la sesión
    /// reenvía como `LOG` fuera de la medición.
    fn mensajes(&mut self) -> Vec<String> {
        Vec::new()
    }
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
            ciclos_motor: None,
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
            ciclos_motor: None,
        })
    }
}

/// Motores de diagnóstico, comunes a todos los firmwares.
pub fn motores_diagnostico() -> Vec<alloc::boxed::Box<dyn Motor>> {
    alloc::vec![alloc::boxed::Box::new(Identidad), alloc::boxed::Box::new(Estadisticas)]
}
