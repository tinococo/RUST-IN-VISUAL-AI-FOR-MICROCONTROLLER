//! Sesión del dispositivo: decodificador, despacho de mensajes y emisión de respuestas.
//!
//! Replica el comportamiento de `DispositivoSimulado` (`lab/neuroyams_lab/simulador.py`)
//! con las diferencias documentadas en el README del firmware.
use alloc::{boxed::Box, collections::BTreeMap, format, string::{String, ToString}, vec::Vec};
use core::fmt::Display;
use neuroyams_lab_protocolo::{
    Decodificador, Emisor, Evento, MAX_CARGA, TAM_CABECERA, TAM_CRC, Trama, bandera, crc32, tipo,
};
use serde::{Deserialize, Serialize};

use crate::motor::{
    Dtype, InfoTensor, MemoriaMotor, Modo, Motor, OpPerfil, Preparado, Salida, Tensor,
    datos_vacios,
};
use crate::plataforma::{CiclosTotales, InfoPlataforma, Plataforma};

pub const MAX_TENSOR_BYTES: usize = 4 * 1024 * 1024;
/// Tensores recibidos que se conservan a la vez. Al llegar uno nuevo con la sesión llena se
/// libera el más antiguo. Sin este límite, cada inferencia dejaba su entrada en la PSRAM hasta
/// el siguiente HOLA (el host usa un id nuevo por tensor): medido el 2026-12-06, la PSRAM libre
/// bajaba en el tamaño de la entrada tras cada inferencia.
pub const MAX_TENSORES_RETENIDOS: usize = 4;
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
struct JTensorInfo<'a> {
    dtype: Option<&'a str>,
    forma: &'a [usize],
    escala: Option<f64>,
    punto_cero: Option<i64>,
    bytes: usize,
}

impl<'a> JTensorInfo<'a> {
    fn de(t: &'a InfoTensor) -> Self {
        JTensorInfo { dtype: t.dtype.map(Dtype::nombre), forma: &t.forma, escala: t.escala,
                      punto_cero: t.punto_cero, bytes: t.bytes }
    }
}

/// `ACK` de `CONFIGURAR`: añade el modelo preparado por un motor neuronal.
#[derive(Serialize)]
struct JAckConfigurar<'a> {
    secuencia_ref: u32,
    motor: &'a str,
    modelo: Option<&'a str>,
    modo: &'a str,
    entrada: Option<JTensorInfo<'a>>,
    salida: Option<JTensorInfo<'a>>,
    operadores: Option<u32>,
    perfil_por_operador: bool,
    memoria: JMemoria,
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
    modelos: Vec<String>,
}

/// Modelo disponible, con el SHA-256 calculado en el dispositivo.
#[derive(Serialize)]
struct JModelo<'a> {
    motor: &'a str,
    nombre: String,
    bytes: usize,
    sha256: Option<String>,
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
    plataforma: &'a str,
    componentes: BTreeMap<&'a str, &'a str>,
    modelos: Vec<JModelo<'a>>,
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
    // Medidos por el runtime del motor; lo que no mide va a null (nunca estimado).
    arena_total: Option<u64>,
    arena_bytes: Option<u64>,
    scratch_bytes: Option<u64>,
    persistente_bytes: Option<u64>,
    /// Pila máxima usada por el motor durante la inferencia (método de pintado, igual para todos los
    /// motores); `null` en `CONFIGURAR` y si la plataforma no lo mide.
    pila_bytes: Option<u64>,
}

#[derive(Serialize)]
struct JOp<'a> {
    indice: u32,
    operador: &'a str,
    ciclos: u64,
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
    /// Ciclos de cada llamada completa al motor (copia de entrada, runtime y copia de salida).
    ciclos: &'a [u64],
    tiempo_us: &'a [u64],
    /// Ciclos medidos por el motor solo para el runtime (p. ej. `Invoke()`); null si no los mide.
    ciclos_motor: Option<&'a [u64]>,
    /// Ciclos por operador de la última repetición; null si el motor no los midió.
    por_operador: Option<Vec<JOp<'a>>>,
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
    /// Orden de llegada, para liberar el más antiguo.
    orden: u64,
}

pub struct Sesion<P: Plataforma> {
    plat: P,
    info: InfoPlataforma,
    emisor: Emisor,
    dec: Decodificador,
    tensores: BTreeMap<u32, TensorRx>,
    orden_tensores: u64,
    motores: Vec<Box<dyn Motor>>,
    motor_actual: usize,
    modo: Modo,
    modelo: Option<String>,
    siguiente_id: u32,
    ciclos: CiclosTotales,
    bytes_rx: u64,
    bytes_tx: u64,
    sumidero_bytes: u64,
    sram_minima: usize,
    crc_avisados: u64,
}

impl<P: Plataforma> Sesion<P> {
    /// Crea la sesión con los motores que registra cada firmware (el primero es el inicial).
    pub fn new(plat: P, motores: Vec<Box<dyn Motor>>) -> Self {
        assert!(!motores.is_empty(), "hace falta al menos un motor");
        let info = plat.info();
        let ccount = plat.ccount();
        let mut s = Sesion {
            plat,
            info,
            emisor: Emisor::new(0, 0), // el firmware nunca activa SIMULADO
            // Capacidad fija: sin reasignaciones del búfer de recepción (ver diario 2026-12-06).
            dec: Decodificador::con_capacidad(2 * (TAM_CABECERA + MAX_CARGA + TAM_CRC) + 256),
            tensores: BTreeMap::new(),
            orden_tensores: 0,
            motores,
            motor_actual: 0,
            modo: Modo::Observacion,
            modelo: None,
            siguiente_id: ID_SALIDA_INICIAL,
            ciclos: CiclosTotales::new(ccount),
            bytes_rx: 0,
            bytes_tx: 0,
            sumidero_bytes: 0,
            sram_minima: usize::MAX,
            crc_avisados: 0,
        };
        s.muestrear_memoria();
        s
    }

    /// Un paso del bucle principal: lee del enlace y procesa; si no llega nada, aplica el
    /// timeout de trama incompleta y muestrea la memoria.
    pub fn paso(&mut self, buf: &mut [u8]) {
        let n = self.plat.leer(buf);
        if n > 0 {
            self.recibir(&buf[..n]);
        } else {
            self.vencer();
            self.muestrear_memoria();
        }
    }

    /// Plataforma (para las pruebas en el host).
    pub fn plataforma(&mut self) -> &mut P {
        &mut self.plat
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
        self.sram_minima = self.sram_minima.min(self.plat.sram_libre());
    }

    // ---- entrada ----

    /// Procesa bytes recibidos del host.
    pub fn recibir(&mut self, datos: &[u8]) {
        self.bytes_rx += datos.len() as u64;
        let mut tramas = Vec::new();
        // El texto que no forma trama se cuenta en `Estadisticas::bytes_consola`.
        let ahora = self.plat.uptime_us();
        self.dec.alimentar(datos, ahora, |e| {
            if let Evento::Trama(t) = e {
                tramas.push(t);
            }
        });
        self.atender_todas(tramas);
    }

    /// Aplica el timeout de trama incompleta (250 ms).
    pub fn vencer(&mut self) {
        let mut tramas = Vec::new();
        let ahora = self.plat.uptime_us();
        self.dec.vencer(ahora, |e| {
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
        let ts = self.plat.uptime_us();
        let plat = &mut self.plat;
        let bytes_tx = &mut self.bytes_tx;
        // La carga ya se validó contra MAX_CARGA al construirla; si no cupiera, se omite.
        let _ = self.emisor.trama_partes(tp, banderas, ts, partes, |b| {
            *bytes_tx += plat.escribir(b) as u64;
        });
        self.plat.vaciar();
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
        let preparado: Option<Preparado> = match self.motores[idx].configurar(c.modelo.as_deref(), modo) {
            Ok(p) => p,
            Err(e) => {
                self.reenviar_mensajes(idx); // en el modo vigente
                return Err(e.codigo());
            }
        };
        self.modo = modo;
        self.motor_actual = idx;
        self.modelo = c.modelo;
        // Después de fijar el modo: en `benchmark` los mensajes no se emiten.
        self.reenviar_mensajes(idx);
        let memoria = self.memoria(idx, None);
        let p = preparado.as_ref();
        let carga = json(&JAckConfigurar {
            secuencia_ref: t.secuencia,
            motor: self.motores[idx].nombre(),
            modelo: self.modelo.as_deref(),
            modo: modo.nombre(),
            entrada: p.map(|p| JTensorInfo::de(&p.entrada)),
            salida: p.map(|p| JTensorInfo::de(&p.salida)),
            operadores: p.map(|p| p.operadores),
            perfil_por_operador: p.is_some_and(|p| p.perfil_por_operador),
            memoria,
        })?;
        self.resp(tipo::ACK, &carga);
        Ok(())
    }

    fn tensor_inicio(&mut self, t: &Trama) -> Res {
        let d: CargaTensorInicio = parsear(&t.carga)?;
        if d.bytes > MAX_TENSOR_BYTES {
            return Err(("tensor_demasiado_grande", d.bytes.to_string()));
        }
        // Si el id ya existe se sustituye; se libera antes para no duplicar PSRAM.
        self.tensores.remove(&d.id_tensor);
        // Se libera antes de reservar el nuevo, para que la PSRAM liberada sirva para él.
        while self.tensores.len() >= MAX_TENSORES_RETENIDOS {
            let Some(viejo) = self.tensores.iter().min_by_key(|(_, t)| t.orden).map(|(id, _)| *id) else {
                break;
            };
            self.tensores.remove(&viejo);
        }
        let Ok(mut datos) = datos_vacios(d.bytes) else {
            return Err(("memoria_insuficiente", format!("{} B para el tensor", d.bytes)));
        };
        datos.resize(d.bytes, 0);
        // Un `dtype` desconocido no se rechaza aquí sino en INFERIR, como el simulador.
        let dtype = Dtype::desde_nombre(&d.dtype);
        self.tensores.insert(d.id_tensor, TensorRx {
            tensor: Tensor { dtype: dtype.unwrap_or(Dtype::Uint8), forma: d.forma, escala: d.escala,
                             punto_cero: d.punto_cero, datos },
            dtype_valido: dtype.is_some(),
            crc_esperado: d.crc32,
            correcto: false,
            orden: self.orden_tensores,
        });
        self.orden_tensores += 1;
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
        // El pintado de la pila va fuera de la ventana de ciclos (antes de la primera repetición).
        let sp_ref = self.plat.pila_marcar();
        let motor = &mut self.motores[self.motor_actual];
        let (mut ciclos, mut tiempos) = (Vec::with_capacity(rep), Vec::with_capacity(rep));
        let mut ultima: Option<Salida> = None;
        let mut ciclos_motor: Vec<u64> = Vec::with_capacity(rep);
        let mut todos_con_ciclos_motor = true;
        for _ in 0..rep {
            let t0 = self.plat.uptime_us();
            let c0 = self.plat.ccount();
            let r = motor.inferir(entrada, self.modo);
            let c1 = self.plat.ccount();
            let t1 = self.plat.uptime_us();
            let s = match r {
                Ok(s) => s,
                Err(e) => {
                    let idx = self.motor_actual;
                    self.reenviar_mensajes(idx);
                    return Err(e.codigo());
                }
            };
            // Los ciclos son la diferencia de CCOUNT de 32 bits (válida por debajo de ~17 s).
            ciclos.push(c1.wrapping_sub(c0) as u64);
            tiempos.push(t1 - t0);
            match s.ciclos_motor {
                Some(c) => ciclos_motor.push(c),
                None => todos_con_ciclos_motor = false,
            }
            ultima = Some(s); // la salida anterior se libera aquí, fuera de lo medido
        }
        let salida = ultima.expect("rep >= 1");
        self.ciclos.actualizar(self.plat.ccount()); // mantiene al día el contador de 64 bits
        self.muestrear_memoria();
        let idx = self.motor_actual;
        self.reenviar_mensajes(idx);
        let perfil: Option<Vec<OpPerfil>> = self.motores[idx].por_operador();
        let pila = sp_ref.and_then(|r| self.plat.pila_pico(r)).map(|b| b as u64);
        let memoria = self.memoria(idx, pila);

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
            ciclos_motor: todos_con_ciclos_motor.then_some(ciclos_motor.as_slice()),
            por_operador: perfil.as_ref().map(|v| v.iter()
                .map(|o| JOp { indice: o.indice, operador: &o.operador, ciclos: o.ciclos })
                .collect()),
            memoria,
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
        let i = &self.info;
        let mut modelos = Vec::new();
        let motores = self.motores.iter().map(|m| {
            let ms = m.modelos();
            let nombres = ms.iter().map(|x| x.nombre.clone()).collect();
            modelos.extend(ms.into_iter().map(|x| JModelo { motor: m.nombre(), nombre: x.nombre,
                                                             bytes: x.bytes, sha256: x.sha256 }));
            JMotor { nombre: m.nombre(), tipo: m.tipo(), modelos: nombres }
        }).collect();
        JIdentidad {
            protocolo: 1,
            origen: "esp32s3",
            firmware: i.firmware,
            version: i.version,
            commit: if i.commit.is_empty() { None } else { Some(i.commit) },
            chip: "esp32s3",
            revision: i.revision.clone(),
            flash_bytes: i.flash_bytes, // None si la plataforma no lo lee: no se inventa
            psram_bytes: i.psram_bytes,
            cpu_mhz: self.plat.cpu_mhz(),
            max_carga: MAX_CARGA,
            max_tensor_bytes: MAX_TENSOR_BYTES,
            motores,
            plataforma: i.plataforma,
            componentes: i.componentes.iter().map(|(k, v)| (*k, v.as_str())).collect(),
            modelos,
            secuencia_ref: ref_,
        }
    }

    /// Memoria actual de la plataforma y del motor `idx`.
    fn memoria(&self, idx: usize, pila_bytes: Option<u64>) -> JMemoria {
        let m: MemoriaMotor = self.motores[idx].memoria();
        JMemoria { sram_libre: self.plat.sram_libre(), psram_libre: self.plat.psram_libre(),
                   arena_total: m.arena_total, arena_bytes: m.arena_bytes,
                   scratch_bytes: m.scratch_bytes, persistente_bytes: m.persistente_bytes, pila_bytes }
    }

    /// Reenvía como `LOG` los mensajes del runtime del motor `idx` (suprimidos en benchmark).
    fn reenviar_mensajes(&mut self, idx: usize) {
        for m in self.motores[idx].mensajes() {
            let texto = format!("{}: {}", self.motores[idx].nombre(), m.trim_end());
            self.log(&texto);
        }
    }

    fn telemetria(&mut self, ref_: u32) -> JTelemetria<'static> {
        self.muestrear_memoria();
        JTelemetria {
            origen: "esp32s3",
            sintetico: false,
            uptime_us: self.plat.uptime_us(),
            ciclos: self.ciclos.actualizar(self.plat.ccount()),
            cpu_mhz: self.plat.cpu_mhz(),
            sram_libre: self.plat.sram_libre(),
            sram_minima: self.sram_minima,
            psram_libre: self.plat.psram_libre(),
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
