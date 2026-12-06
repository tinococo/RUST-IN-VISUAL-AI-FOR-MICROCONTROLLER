//! Pruebas en el host de la sesión del núcleo con una plataforma falsa y un motor neuronal
//! falso. No ejecutan ninguna red: comprueban el protocolo que verá el host.
use std::cell::Cell;

use neuroyams_lab_nucleo::motor::{
    InfoModelo, InfoTensor, MemoriaMotor, OpPerfil, Preparado, datos_vacios, motores_diagnostico,
};
use neuroyams_lab_nucleo::{Dtype, ErrorMotor, InfoPlataforma, Modo, Motor, Plataforma, Salida, Sesion, Tensor};
use neuroyams_lab_protocolo::{Decodificador, Evento, Trama, bandera, codificar, crc32, tipo};
use serde_json::{Value, json};

struct Falsa {
    rx: Vec<u8>,
    tx: Vec<u8>,
    t: Cell<u64>,
}

impl Plataforma for Falsa {
    fn leer(&mut self, buf: &mut [u8]) -> usize {
        let n = buf.len().min(self.rx.len());
        buf[..n].copy_from_slice(&self.rx[..n]);
        self.rx.drain(..n);
        n
    }
    fn escribir(&mut self, datos: &[u8]) -> usize {
        self.tx.extend_from_slice(datos);
        datos.len()
    }
    fn uptime_us(&self) -> u64 {
        self.t.set(self.t.get() + 10);
        self.t.get()
    }
    fn ccount(&self) -> u32 {
        (self.t.get() * 240) as u32
    }
    fn cpu_mhz(&self) -> u32 {
        240
    }
    fn sram_libre(&self) -> usize {
        100_000
    }
    fn psram_libre(&self) -> usize {
        8_000_000
    }
    fn info(&self) -> InfoPlataforma {
        InfoPlataforma {
            firmware: "neuroyams-lab-fw-pruebas",
            version: "0.0.0",
            commit: "",
            plataforma: "host-pruebas",
            revision: None,
            flash_bytes: Some(16 << 20),
            psram_bytes: None,
            componentes: vec![("runtime_falso", "1".into())],
        }
    }
}

/// Motor neuronal falso: salida = [suma, máximo] de la entrada int8 de 4 elementos.
#[derive(Default)]
struct MotorFalso {
    preparado: bool,
    modo: Option<Modo>,
    mensajes: Vec<String>,
}

fn info(dtype: Dtype, forma: Vec<usize>) -> InfoTensor {
    let bytes = forma.iter().product::<usize>() * dtype.bytes();
    InfoTensor { dtype: Some(dtype), forma, escala: Some(0.5), punto_cero: Some(-1), bytes }
}

impl Motor for MotorFalso {
    fn nombre(&self) -> &'static str {
        "falso"
    }
    fn tipo(&self) -> &'static str {
        "neuronal"
    }
    fn modelos(&self) -> Vec<InfoModelo> {
        vec![InfoModelo { nombre: "m1".into(), bytes: 10, sha256: Some("ab".repeat(32)) }]
    }
    fn configurar(&mut self, modelo: Option<&str>, modo: Modo) -> Result<Option<Preparado>, ErrorMotor> {
        if modelo != Some("m1") {
            return Err(ErrorMotor::ModeloDesconocido(format!("{modelo:?}")));
        }
        self.preparado = true;
        self.modo = Some(modo);
        self.mensajes.push("preparado".into());
        Ok(Some(Preparado {
            entrada: info(Dtype::Int8, vec![1, 2, 2, 1]),
            salida: info(Dtype::Int8, vec![1, 2]),
            operadores: 2,
            perfil_por_operador: modo == Modo::Inspeccion,
        }))
    }
    fn inferir(&mut self, x: &Tensor, _modo: Modo) -> Result<Salida, ErrorMotor> {
        if !self.preparado {
            return Err(ErrorMotor::ModeloNoPreparado);
        }
        if x.datos.len() != 4 || x.dtype != Dtype::Int8 {
            return Err(ErrorMotor::EntradaIncompatible(format!("{} B", x.datos.len())));
        }
        let v: Vec<i8> = x.datos.iter().map(|&b| b as i8).collect();
        let mut datos = datos_vacios(2)?;
        datos.push(v.iter().map(|&a| a as i32).sum::<i32>() as i8 as u8);
        datos.push(*v.iter().max().unwrap() as u8);
        self.mensajes.push("invocado".into());
        Ok(Salida {
            nombre: "salida",
            tensor: Tensor { dtype: Dtype::Int8, forma: vec![1, 2], escala: Some(0.5), punto_cero: Some(-1), datos },
            ciclos_motor: Some(1234),
        })
    }
    fn memoria(&self) -> MemoriaMotor {
        MemoriaMotor { arena_total: Some(1024), arena_bytes: Some(512), ..Default::default() }
    }
    fn por_operador(&self) -> Option<Vec<OpPerfil>> {
        (self.modo == Some(Modo::Inspeccion)).then(|| vec![
            OpPerfil { indice: 0, operador: "CONV_2D".into(), ciclos: 1000 },
            OpPerfil { indice: 1, operador: "SOFTMAX".into(), ciclos: 234 },
        ])
    }
    fn mensajes(&mut self) -> Vec<String> {
        std::mem::take(&mut self.mensajes)
    }
}

struct Host {
    s: Sesion<Falsa>,
    seq: u32,
}

impl Host {
    fn nuevo() -> Self {
        let mut motores = motores_diagnostico();
        motores.push(Box::new(MotorFalso::default()));
        let p = Falsa { rx: Vec::new(), tx: Vec::new(), t: Cell::new(0) };
        Host { s: Sesion::new(p, motores), seq: 0 }
    }

    /// Envía una trama y devuelve las tramas de respuesta.
    fn enviar(&mut self, tp: u8, carga: &[u8], banderas: u8) -> Vec<Trama> {
        self.seq += 1;
        let b = codificar(&Trama::nueva(tp, carga.to_vec(), banderas, 7, self.seq, 0)).unwrap();
        self.s.plataforma().rx.extend_from_slice(&b);
        let mut buf = [0u8; 256];
        while !self.s.plataforma().rx.is_empty() {
            self.s.paso(&mut buf);
        }
        let tx = std::mem::take(&mut self.s.plataforma().tx);
        let mut d = Decodificador::new();
        let mut out = Vec::new();
        d.alimentar(&tx, 0, |e| {
            if let Evento::Trama(t) = e {
                out.push(t)
            }
        });
        assert_eq!(d.stats.errores_crc, 0);
        out
    }

    fn json(&mut self, tp: u8, v: Value) -> Vec<Trama> {
        self.enviar(tp, &serde_json::to_vec(&v).unwrap(), 0)
    }

    fn enviar_tensor(&mut self, id: u32, dtype: &str, forma: &[usize], datos: &[u8]) {
        let r = self.json(tipo::TENSOR_INICIO, json!({"id_tensor": id, "dtype": dtype, "forma": forma,
            "escala": 0.5, "punto_cero": -1, "bytes": datos.len(), "crc32": crc32(datos)}));
        assert!(r.is_empty());
        let mut frag = id.to_le_bytes().to_vec();
        frag.extend_from_slice(&0u32.to_le_bytes());
        frag.extend_from_slice(datos);
        let r = self.enviar(tipo::TENSOR_FRAGMENTO, &frag, bandera::REQUIERE_ACK);
        assert_eq!(r[0].tipo, tipo::ACK);
        let r = self.enviar(tipo::TENSOR_FIN, &id.to_le_bytes(), 0);
        let v: Value = serde_json::from_slice(&r[0].carga).unwrap();
        assert_eq!(v["correcto"], true);
    }
}

fn carga(t: &Trama) -> Value {
    serde_json::from_slice(&t.carga).unwrap()
}

#[test]
fn identidad_incluye_plataforma_componentes_y_modelos() {
    let mut h = Host::nuevo();
    let r = h.enviar(tipo::HOLA, b"{}", 0);
    assert_eq!(r[0].tipo, tipo::IDENTIDAD);
    let v = carga(&r[0]);
    assert_eq!(v["firmware"], "neuroyams-lab-fw-pruebas");
    assert_eq!(v["plataforma"], "host-pruebas");
    assert_eq!(v["componentes"]["runtime_falso"], "1");
    assert_eq!(v["commit"], Value::Null);
    assert_eq!(v["flash_bytes"], 16 << 20);
    assert_eq!(v["motores"][2]["nombre"], "falso");
    assert_eq!(v["motores"][2]["modelos"][0], "m1");
    assert_eq!(v["modelos"][0]["motor"], "falso");
    assert_eq!(v["modelos"][0]["sha256"], "ab".repeat(32));
}

#[test]
fn configurar_devuelve_el_modelo_preparado() {
    let mut h = Host::nuevo();
    let r = h.json(tipo::CONFIGURAR, json!({"modo": "observacion", "motor": "falso", "modelo": "m1"}));
    // El LOG del runtime ("preparado") sale antes que el ACK.
    assert_eq!(r[0].tipo, tipo::LOG);
    assert_eq!(r[0].carga, b"falso: preparado");
    let v = carga(&r[1]);
    assert_eq!(r[1].tipo, tipo::ACK);
    assert_eq!(v["entrada"]["forma"], json!([1, 2, 2, 1]));
    assert_eq!(v["entrada"]["dtype"], "int8");
    assert_eq!(v["salida"]["bytes"], 2);
    assert_eq!(v["operadores"], 2);
    assert_eq!(v["perfil_por_operador"], false);
    assert_eq!(v["memoria"]["arena_bytes"], 512);
    assert_eq!(v["memoria"]["scratch_bytes"], Value::Null);
}

#[test]
fn configurar_modelo_desconocido_es_error_y_no_cambia_el_motor() {
    let mut h = Host::nuevo();
    let r = h.json(tipo::CONFIGURAR, json!({"modo": "observacion", "motor": "falso", "modelo": "otro"}));
    assert_eq!(r[0].tipo, tipo::ERROR);
    assert_eq!(carga(&r[0])["codigo"], "modelo_desconocido");
    // Sigue el motor inicial (identidad).
    h.enviar_tensor(1, "int8", &[1, 4], &[1, 2, 3, 4]);
    let r = h.json(tipo::INFERIR, json!({"id_tensor": 1}));
    let res = carga(r.last().unwrap());
    assert_eq!(res["motor"], "identidad");
    assert_eq!(res["ciclos_motor"], Value::Null);
    assert_eq!(res["por_operador"], Value::Null);
}

#[test]
fn inferir_neuronal_en_inspeccion_devuelve_perfil_y_ciclos_del_motor() {
    let mut h = Host::nuevo();
    h.json(tipo::CONFIGURAR, json!({"modo": "inspeccion", "motor": "falso", "modelo": "m1"}));
    h.enviar_tensor(3, "int8", &[1, 2, 2, 1], &[1, 2, 3, 0xFF]);
    let r = h.json(tipo::INFERIR, json!({"id_tensor": 3, "repeticiones": 3}));
    let tipos: Vec<u8> = r.iter().map(|t| t.tipo).collect();
    assert_eq!(tipos, vec![tipo::LOG, tipo::LOG, tipo::LOG, tipo::TENSOR_INICIO, tipo::TENSOR_FRAGMENTO,
                           tipo::TENSOR_FIN, tipo::RESULTADO]);
    // Salida: suma 1+2+3-1 = 5, máximo 3.
    assert_eq!(&r[4].carga[8..], &[5u8, 3]);
    let res = carga(&r[6]);
    assert_eq!(res["ciclos_motor"], json!([1234, 1234, 1234]));
    assert_eq!(res["por_operador"][1]["operador"], "SOFTMAX");
    assert_eq!(res["memoria"]["arena_total"], 1024);
    assert_eq!(res["modelo"], "m1");
    assert_eq!(res["sintetico"], false);
}

#[test]
fn benchmark_no_emite_log_ni_perfil() {
    let mut h = Host::nuevo();
    let r = h.json(tipo::CONFIGURAR, json!({"modo": "benchmark", "motor": "falso", "modelo": "m1"}));
    assert_eq!(r.len(), 1);
    assert_eq!(r[0].tipo, tipo::ACK);
    h.enviar_tensor(4, "int8", &[1, 2, 2, 1], &[0, 0, 0, 0]);
    let r = h.json(tipo::INFERIR, json!({"id_tensor": 4, "repeticiones": 2}));
    assert!(r.iter().all(|t| t.tipo != tipo::LOG));
    assert_eq!(carga(r.last().unwrap())["por_operador"], Value::Null);
}

#[test]
fn entrada_incompatible_y_modelo_no_preparado() {
    let mut h = Host::nuevo();
    h.enviar_tensor(5, "int8", &[1, 3], &[0, 0, 0]);
    // Sin CONFIGURAR con modelo, el motor neuronal no está preparado: hay que elegirlo antes.
    let r = h.json(tipo::CONFIGURAR, json!({"modo": "observacion", "motor": "falso", "modelo": "m1"}));
    assert_eq!(r.last().unwrap().tipo, tipo::ACK);
    let r = h.json(tipo::INFERIR, json!({"id_tensor": 5}));
    let e = r.iter().find(|t| t.tipo == tipo::ERROR).expect("ERROR");
    assert_eq!(carga(e)["codigo"], "entrada_incompatible");

    let mut motor = MotorFalso::default();
    let t = Tensor { dtype: Dtype::Int8, forma: vec![4], escala: None, punto_cero: None, datos: vec![0; 4] };
    assert!(matches!(motor.inferir(&t, Modo::Observacion), Err(ErrorMotor::ModeloNoPreparado)));
}

#[test]
fn conserva_como_maximo_los_ultimos_tensores() {
    use neuroyams_lab_nucleo::sesion::MAX_TENSORES_RETENIDOS;
    let mut h = Host::nuevo();
    let n = MAX_TENSORES_RETENIDOS as u32 + 1;
    for id in 1..=n {
        h.enviar_tensor(id, "int8", &[1, 4], &[1, 2, 3, 4]);
    }
    // El primero se liberó al llegar el último; los MAX_TENSORES_RETENIDOS más recientes siguen.
    let r = h.json(tipo::INFERIR, json!({"id_tensor": 1}));
    assert!(r.iter().any(|t| t.tipo == tipo::ERROR && carga(t)["codigo"] == "tensor_no_valido"));
    for id in 2..=n {
        let r = h.json(tipo::INFERIR, json!({"id_tensor": id}));
        assert!(r.iter().any(|t| t.tipo == tipo::RESULTADO), "tensor {id}");
    }
}
