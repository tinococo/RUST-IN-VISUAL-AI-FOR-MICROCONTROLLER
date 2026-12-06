//! Sesión del dispositivo: decodificador, despacho de mensajes y emisión de respuestas.
//!
//! Replica el comportamiento de `DispositivoSimulado` (`lab/neuroyams_lab/simulador.py`)
//! con las diferencias documentadas en el README del firmware.
use alloc::{boxed::Box, collections::BTreeMap, format, string::{String, ToString}, vec::Vec};
use core::fmt::Display;
use esp_alloc::ExternalMemory;
use neuroyams_lab_protocolo::{
    Decodificador, Emisor, Evento, MAX_CARGA, TAM_CABECERA, TAM_CRC, Trama, bandera, crc32, tipo,
};
use serde::{Deserialize, Serialize};

use crate::hw::{self, CiclosTotales, Enlace};
use crate::motor::{Datos, Dtype, ErrorMotor, Estadisticas, Identidad, Modo, Motor, Salida, Tensor};

pub const VERSION_FW: &str = env!("CARGO_PKG_VERSION");
pub const COMMIT: &str = env!("NEUROYAMS_COMMIT");
pub const MAX_TENSOR_BYTES: usize = 4 * 1024 * 1024;
/// Datos por `TENSOR_FRAGMENTO`: `MAX_CARGA` menos `id_tensor` y `desplazamiento`.
const FRAGMENTO: usize = MAX_CARGA - 8;
/// Límite de repeticiones por `INFERIR`: `ciclos` y `tiempo_us` deben caber en una carga
/// JSON de `MAX_CARGA` bytes. (Divergencia respecto al simulador, que no limita.)
const MAX_REPETICIONES: i64 = 512;
const ID_SALIDA_INICIAL: u32 = 0x8000_0000;

type Fallo = (&'static str, String);
type Res = Result<(), Fallo>;

fn invalida(e: impl Display) -> Fallo {
    ("peticion_invalida", e.to_string())
}

// ---- cargas JSON recibidas ----

#[derive(Deserialize)]
struct CargaConfigurar {
    modo: String,
    motor: String,
    modelo: Option<String>,
}

#[derive(Deserialize)]
struct CargaTensorInicio {
    id_tensor: u32,
    #[serde(default)]
    #[allow(dead_code)]
    nombre: String,
    dtype: String,
    forma: Vec<usize>,
    escala: Option<f64>,
    punto_cero: Option<i64>,
    bytes: usize,
    crc32: u32,
}

#[derive(Deserialize)]
struct CargaInferir {
    id_tensor: u32,
    repeticiones: Option<i64>,
}

// ---- cargas JSON emitidas ----

#[derive(Serialize)]
struct JAck {
    secuencia_ref: u32,
}

#[derive(Serialize)]
struct JError<'a> {
    secuencia_ref: u32,
    codigo: &'a str,
    mensaje: &'a str,
}

#[derive(Serialize)]
struct JMotor<'a> {
    nombre: &'a str,
    tipo: &'a str,
    modelos: &'a [&'static str],
}

#[derive(Serialize)]
struct JIdentidad<'a> {
    protocolo: u8,
    origen: &'a str,
    firmware: &'a str,
    version: &'a str,
    commit: Option<&'a str>,
    chip: &'a str,
    revision: Option<String>,
    flash_bytes: Option<u64>,
    psram_bytes: Option<usize>,
    cpu_mhz: u32,
    max_carga: usize,
    max_tensor_bytes: usize,
    motores: Vec<JMotor<'a>>,
    secuencia_ref: u32,
}

#[derive(Serialize)]
struct JTensorInicio<'a> {
    id_tensor: u32,
    nombre: &'a str,
    dtype: &'a str,
    forma: &'a [usize],
    escala: Option<f64>,
    punto_cero: Option<i64>,
    bytes: usize,
    crc32: u32,
    destino: &'a str,
}

#[derive(Serialize)]
struct JTensorRecibido {
    secuencia_ref: u32,
    id_tensor: u32,
    bytes: usize,
    crc32: u32,
    correcto: bool,
}

#[derive(Serialize)]
struct JMemoria {
    sram_libre: usize,
    psram_libre: usize,
    // El motor de diagnóstico no mide estos tres: van a null (nunca estimados).
    arena_bytes: Option<u64>,
    scratch_bytes: Option<u64>,
    persistente_bytes: Option<u64>,
}

#[derive(Serialize)]
struct JResultado<'a> {
    secuencia_ref: u32,
    id_tensor_entrada: u32,
    id_tensor_salida: Option<u32>,
    motor: &'a str,
    modelo: Option<&'a str>,
    modo: &'a str,
    origen: &'a str,
    sintetico: bool,
    repeticiones: u32,
    ciclos: &'a [u64],
    tiempo_us: &'a [u64],
    /// Siempre `null`: el motor de diagnóstico no mide por operador.
    por_operador: Option<u8>,
    memoria: JMemoria,
}

#[derive(Serialize)]
struct JTelemetria<'a> {
    origen: &'a str,
    sintetico: bool,
    uptime_us: u64,
    ciclos: u64,
    cpu_mhz: u32,
    sram_libre: usize,
    sram_minima: usize,
    psram_libre: usize,
    tramas_rx: u64,
    tramas_tx: u32,
    errores_crc: u64,
    tramas_perdidas: u64,
    // Diagnóstico del decodificador del dispositivo (sección 2.2 del protocolo).
    cabeceras_invalidas: u64,
    timeouts: u64,
    bytes_consola: u64,
    bytes_rx: u64,
    bytes_tx: u64,
    secuencia_ref: u32,
}

fn json<T: Serialize>(v: &T) -> Result<Vec<u8>, Fallo> {
    serde_json::to_vec(v).map_err(invalida)
}

fn parsear<'a, T: Deserialize<'a>>(carga: &'a [u8]) -> Result<T, Fallo> {
    serde_json::from_slice(carga).map_err(invalida)
}

/// Tensor recibido del host con su CRC esperado.
struct TensorRx {
    tensor: Tensor,
    /// `false` si el `dtype` anunciado por el host no existe.
    dtype_valido: bool,
    crc_esperado: u32,
    correcto: bool,
}

pub struct Sesion {
    enlace: Enlace,
    emisor: Emisor,
    dec: Decodificador,
    tensores: BTreeMap<u32, TensorRx>,
    motores: Vec<Box<dyn Motor>>,
    motor_actual: usize,
    modo: Modo,
    modelo: Option<String>,
    siguiente_id: u32,
    ciclos: CiclosTotales,
    psram_bytes: Option<usize>,
    revision: String,
    bytes_rx: u64,
    bytes_tx: u64,
    sumidero_bytes: u64,
    sram_minima: usize,
    crc_avisados: u64,
}

impl Sesion {
    pub fn new(enlace: Enlace, psram_bytes: Option<usize>) -> Self {
        // Registro de motores: aquí se añadirán los neuronales (véase `motor.rs`).
        let motores: Vec<Box<dyn Motor>> = alloc::vec![Box::new(Identidad), Box::new(Estadisticas)];
        let mut s = Sesion {
            enlace,
            emisor: Emisor::new(0, 0), // el firmware nunca activa SIMULADO
            // Capacidad fija: sin reasignaciones del búfer de recepción (ver diario 2026-12-06).
            dec: Decodificador::con_capacidad(2 * (TAM_CABECERA + MAX_CARGA + TAM_CRC) + 256),
            tensores: BTreeMap::new(),
            motores,
            motor_actual: 0,
            modo: Modo::Observacion,
            modelo: None,
            siguiente_id: ID_SALIDA_INICIAL,
            ciclos: CiclosTotales::new(),
            psram_bytes,
            revision: hw::revision_chip(),
            bytes_rx: 0,
            bytes_tx: 0,
            sumidero_bytes: 0,
            sram_minima: usize::MAX,
            crc_avisados: 0,
        };
        s.muestrear_memoria();
        s
    }

    /// Lectura no bloqueante del enlace.
    pub fn enlace_leer(&mut self, buf: &mut [u8]) -> usize {
        self.enlace.leer(buf)
    }

    fn reiniciar(&mut self) {
        self.tensores.clear();
        self.modo = Modo::Observacion;
        self.motor_actual = 0;
        self.modelo = None;
        self.siguiente_id = ID_SALIDA_INICIAL;
    }

    /// Actualiza el mínimo observado de SRAM libre (solo en los puntos de muestreo).
    pub fn muestrear_memoria(&mut self) {
        self.sram_minima = self.sram_minima.min(hw::sram_libre());
    }

    // ---- entrada ----

    /// Procesa bytes recibidos del host.
    pub fn recibir(&mut self, datos: &[u8]) {
        self.bytes_rx += datos.len() as u64;
        let mut tramas = Vec::new();
        // El texto que no forma trama se cuenta en `Estadisticas::bytes_consola`.
        self.dec.alimentar(datos, hw::uptime_us(), |e| {
            if let Evento::Trama(t) = e {
                tramas.push(t);
            }
        });
        self.atender_todas(tramas);
    }

    /// Aplica el timeout de trama incompleta (250 ms).
    pub fn vencer(&mut self) {
        let mut tramas = Vec::new();
        self.dec.vencer(hw::uptime_us(), |e| {
            if let Evento::Trama(t) = e {
                tramas.push(t);
            }
        });
        self.atender_todas(tramas);
    }

    fn atender_todas(&mut self, tramas: Vec<Trama>) {
        for t in tramas {
            if let Err((codigo, mensaje)) = self.despachar(&t) {
                self.error(t.secuencia, codigo, &mensaje);
            }
            self.muestrear_memoria();
        }
        // Aviso de CRC erróneos; en benchmark no se emite ningún LOG.
        let n = self.dec.stats.errores_crc;
        if n > self.crc_avisados {
            self.crc_avisados = n;
            self.log(&format!("aviso: {n} errores CRC acumulados en recepción"));
        }
    }

    // ---- salida ----

    fn enviar(&mut self, tp: u8, banderas: u8, partes: &[&[u8]]) {
        let ts = hw::uptime_us();
        let enlace = &mut self.enlace;
        let bytes_tx = &mut self.bytes_tx;
        // La carga ya se validó contra MAX_CARGA al construirla; si no cupiera, se omite.
        let _ = self.emisor.trama_partes(tp, banderas, ts, partes, |b| {
            *bytes_tx += enlace.escribir(b) as u64;
        });
        self.enlace.vaciar();
    }

    fn resp(&mut self, tp: u8, carga: &[u8]) {
        self.enviar(tp, bandera::RESPUESTA, &[carga]);
    }

    fn ack(&mut self, ref_: u32) {
        if let Ok(c) = json(&JAck { secuencia_ref: ref_ }) {
            self.resp(tipo::ACK, &c);
        }
    }

    fn ack_si_pide(&mut self, t: &Trama) {
        if t.banderas & bandera::REQUIERE_ACK != 0 {
            self.ack(t.secuencia);
        }
    }

    fn error(&mut self, ref_: u32, codigo: &str, mensaje: &str) {
        if let Ok(c) = json(&JError { secuencia_ref: ref_, codigo, mensaje }) {
            self.enviar(tipo::ERROR, bandera::RESPUESTA | bandera::ERROR, &[&c]);
        }
    }

    /// Mensaje `LOG` del protocolo. Suprimido en modo `benchmark`.
    fn log(&mut self, texto: &str) {
        if self.modo != Modo::Benchmark {
            self.enviar(tipo::LOG, 0, &[texto.as_bytes()]);
        }
    }

    // ---- despacho ----

    fn despachar(&mut self, t: &Trama) -> Res {
        let ref_ = t.secuencia;
        match t.tipo {
            tipo::HOLA => {
                self.emisor.sesion = t.sesion;
                self.reiniciar();
                let c = json(&self.identidad(ref_))?;
                self.resp(tipo::IDENTIDAD, &c);
            }
            tipo::PING => self.resp(tipo::PONG, &t.carga),
            tipo::ECO => self.resp(tipo::ECO_RESPUESTA, &t.carga),
            tipo::SUMIDERO => {
                self.sumidero_bytes += t.carga.len() as u64;
                self.ack_si_pide(t);
            }
            tipo::REINICIAR_SESION => {
                self.reiniciar();
                self.ack(ref_);
            }
            tipo::CONFIGURAR => self.configurar(t)?,
            tipo::TENSOR_INICIO => self.tensor_inicio(t)?,
            tipo::TENSOR_FRAGMENTO => self.tensor_fragmento(t)?,
            tipo::TENSOR_FIN => self.tensor_fin(t)?,
            tipo::INFERIR => self.inferir(t)?,
            tipo::TELEMETRIA_PEDIR => {
                let c = json(&self.telemetria(ref_))?;
                self.resp(tipo::TELEMETRIA, &c);
            }
            otro => return Err(("tipo_desconocido", format!("0x{otro:02X}"))),
        }
        Ok(())
    }

    fn configurar(&mut self, t: &Trama) -> Res {
        let c: CargaConfigurar = parsear(&t.carga)?;
        let Some(modo) = Modo::desde_nombre(&c.modo) else {
            return Err(("modo_desconocido", c.modo));
        };
        let Some(idx) = self.motores.iter().position(|m| m.nombre() == c.motor) else {
            return Err(("motor_desconocido", c.motor));
        };
        self.modo = modo;
        self.motor_actual = idx;
        self.modelo = c.modelo;
        self.ack(t.secuencia);
        Ok(())
    }

    fn tensor_inicio(&mut self, t: &Trama) -> Res {
        let d: CargaTensorInicio = parsear(&t.carga)?;
        if d.bytes > MAX_TENSOR_BYTES {
            return Err(("tensor_demasiado_grande", d.bytes.to_string()));
        }
        // Si el id ya existe se sustituye; se libera antes para no duplicar PSRAM.
        self.tensores.remove(&d.id_tensor);
        let mut datos: Datos = Vec::new_in(ExternalMemory);
        if datos.try_reserve_exact(d.bytes).is_err() {
            return Err(("memoria_insuficiente", format!("{} B de PSRAM", d.bytes)));
        }
        datos.resize(d.bytes, 0);
        // Un `dtype` desconocido no se rechaza aquí sino en INFERIR, como el simulador.
        let dtype = Dtype::desde_nombre(&d.dtype);
        self.tensores.insert(d.id_tensor, TensorRx {
            tensor: Tensor { dtype: dtype.unwrap_or(Dtype::Uint8), forma: d.forma, escala: d.escala,
                             punto_cero: d.punto_cero, datos },
            dtype_valido: dtype.is_some(),
            crc_esperado: d.crc32,
            correcto: false,
        });
        self.ack_si_pide(t);
        Ok(())
    }

    fn tensor_fragmento(&mut self, t: &Trama) -> Res {
        if t.carga.len() < 8 {
            return Err(invalida("fragmento de menos de 8 bytes"));
        }
        let id = u32::from_le_bytes(t.carga[0..4].try_into().unwrap());
        let desp = u32::from_le_bytes(t.carga[4..8].try_into().unwrap()) as u64;
        let datos = &t.carga[8..];
        let Some(d) = self.tensores.get_mut(&id) else {
            return Err(("tensor_desconocido", id.to_string()));
        };
        let total = d.tensor.datos.len() as u64;
        if desp + datos.len() as u64 > total {
            return Err(("fragmento_fuera_de_rango", format!("{desp}+{}", datos.len())));
        }
        let desp = desp as usize;
        d.tensor.datos[desp..desp + datos.len()].copy_from_slice(datos);
        self.ack_si_pide(t);
        Ok(())
    }

    fn tensor_fin(&mut self, t: &Trama) -> Res {
        if t.carga.len() < 4 {
            return Err(invalida("TENSOR_FIN de menos de 4 bytes"));
        }
        let id = u32::from_le_bytes(t.carga[0..4].try_into().unwrap());
        let Some(d) = self.tensores.get_mut(&id) else {
            return Err(("tensor_desconocido", id.to_string()));
        };
        let c = crc32(&d.tensor.datos);
        d.correcto = c == d.crc_esperado;
        let r = JTensorRecibido { secuencia_ref: t.secuencia, id_tensor: id, bytes: d.tensor.datos.len(),
                                  crc32: c, correcto: d.correcto };
        let carga = json(&r)?;
        self.resp(tipo::TENSOR_RECIBIDO, &carga);
        Ok(())
    }

    fn inferir(&mut self, t: &Trama) -> Res {
        let ref_ = t.secuencia;
        let p: CargaInferir = parsear(&t.carga)?;
        let rep = p.repeticiones.unwrap_or(1).max(1);
        if rep > MAX_REPETICIONES {
            return Err(("repeticiones_excesivas", format!("{rep} > {MAX_REPETICIONES}")));
        }
        let rep = rep as usize;
        let entrada = match self.tensores.get(&p.id_tensor) {
            Some(d) if d.correcto => {
                if !d.dtype_valido {
                    return Err(invalida("dtype desconocido"));
                }
                &d.tensor
            }
            _ => return Err(("tensor_no_valido", p.id_tensor.to_string())),
        };
        // El tensor debe ser coherente: forma × tamaño del dtype == bytes recibidos.
        let elementos = entrada.forma.iter().try_fold(1usize, |a, &n| a.checked_mul(n));
        if elementos.and_then(|e| e.checked_mul(entrada.dtype.bytes())) != Some(entrada.datos.len())
            || entrada.forma.is_empty()
        {
            return Err(invalida("forma incompatible con los bytes o con el dtype del tensor"));
        }

        // ---- medición: sin ningún LOG ni envío mientras dura ----
        let motor = &mut self.motores[self.motor_actual];
        let (mut ciclos, mut tiempos) = (Vec::with_capacity(rep), Vec::with_capacity(rep));
        let mut ultima: Option<Salida> = None;
        for _ in 0..rep {
            let t0 = hw::uptime_us();
            let c0 = hw::ccount();
            let r = motor.inferir(entrada, self.modo);
            let c1 = hw::ccount();
            let t1 = hw::uptime_us();
            let s = match r {
                Ok(s) => s,
                Err(ErrorMotor::DtypeNoAdmitido(d)) => return Err(("dtype_no_admitido", d.to_string())),
                Err(ErrorMotor::PeticionInvalida(m)) => return Err(invalida(m)),
                Err(ErrorMotor::Memoria) => return Err(("memoria_insuficiente", "salida del motor".to_string())),
            };
            // Los ciclos son la diferencia de CCOUNT de 32 bits (válida por debajo de ~17 s).
            ciclos.push(c1.wrapping_sub(c0) as u64);
            tiempos.push(t1 - t0);
            ultima = Some(s); // la salida anterior se libera aquí, fuera de lo medido
        }
        let salida = ultima.expect("rep >= 1");
        self.ciclos.leer(); // mantiene al día el contador de 64 bits
        self.muestrear_memoria();

        let id_sal = self.siguiente_id;
        self.siguiente_id = self.siguiente_id.wrapping_add(1);
        let datos = &salida.tensor.datos;
        let resultado = json(&JResultado {
            secuencia_ref: ref_,
            id_tensor_entrada: p.id_tensor,
            id_tensor_salida: Some(id_sal),
            motor: self.motores[self.motor_actual].nombre(),
            modelo: self.modelo.as_deref(),
            modo: self.modo.nombre(),
            origen: "esp32s3",
            sintetico: false,
            repeticiones: rep as u32,
            ciclos: &ciclos,
            tiempo_us: &tiempos,
            por_operador: None,
            memoria: JMemoria { sram_libre: hw::sram_libre(), psram_libre: hw::psram_libre(),
                                arena_bytes: None, scratch_bytes: None, persistente_bytes: None },
        })?;
        if resultado.len() > MAX_CARGA {
            return Err(("carga_demasiado_grande", format!("RESULTADO de {} B", resultado.len())));
        }

        // ---- envío: TENSOR_INICIO, TENSOR_FRAGMENTO..., TENSOR_FIN, RESULTADO ----
        let inicio = json(&JTensorInicio {
            id_tensor: id_sal,
            nombre: salida.nombre,
            dtype: salida.tensor.dtype.nombre(),
            forma: &salida.tensor.forma,
            escala: salida.tensor.escala,
            punto_cero: salida.tensor.punto_cero,
            bytes: datos.len(),
            crc32: crc32(datos),
            destino: "psram",
        })?;
        self.enviar(tipo::TENSOR_INICIO, 0, &[&inicio]);
        let id = id_sal.to_le_bytes();
        for (k, trozo) in datos.chunks(FRAGMENTO).enumerate() {
            let desp = ((k * FRAGMENTO) as u32).to_le_bytes();
            self.enviar(tipo::TENSOR_FRAGMENTO, 0, &[&id, &desp, trozo]);
        }
        self.enviar(tipo::TENSOR_FIN, 0, &[&id]);
        self.resp(tipo::RESULTADO, &resultado);
        Ok(())
    }

    // ---- cargas de identidad y telemetría ----

    fn identidad(&self, ref_: u32) -> JIdentidad<'_> {
        JIdentidad {
            protocolo: 1,
            origen: "esp32s3",
            firmware: "neuroyams-lab-fw",
            version: VERSION_FW,
            commit: if COMMIT.is_empty() { None } else { Some(COMMIT) },
            chip: "esp32s3",
            revision: Some(self.revision.clone()),
            flash_bytes: None, // esp-hal no expone el tamaño de flash: no se inventa
            psram_bytes: self.psram_bytes,
            cpu_mhz: hw::cpu_mhz(),
            max_carga: MAX_CARGA,
            max_tensor_bytes: MAX_TENSOR_BYTES,
            motores: self.motores.iter()
                .map(|m| JMotor { nombre: m.nombre(), tipo: m.tipo(), modelos: m.modelos() })
                .collect(),
            secuencia_ref: ref_,
        }
    }

    fn telemetria(&mut self, ref_: u32) -> JTelemetria<'static> {
        self.muestrear_memoria();
        JTelemetria {
            origen: "esp32s3",
            sintetico: false,
            uptime_us: hw::uptime_us(),
            ciclos: self.ciclos.leer(),
            cpu_mhz: hw::cpu_mhz(),
            sram_libre: hw::sram_libre(),
            sram_minima: self.sram_minima,
            psram_libre: hw::psram_libre(),
            tramas_rx: self.dec.stats.tramas,
            tramas_tx: self.emisor.secuencia,
            errores_crc: self.dec.stats.errores_crc,
            tramas_perdidas: self.dec.stats.perdidas,
            cabeceras_invalidas: self.dec.stats.cabeceras_invalidas,
            timeouts: self.dec.stats.timeouts,
            bytes_consola: self.dec.stats.bytes_consola,
            bytes_rx: self.bytes_rx,
            bytes_tx: self.bytes_tx,
            secuencia_ref: ref_,
        }
    }
}
