//! PT2.2: prueba de sesión en el host. `MotorAot` sobre los modelos AOT de la variante equivalente, con una
//! `FuenteArena` simulada y una plataforma falsa (los ciclos y la pila son valores falsos: no son mediciones).
//! Comprueba que `IDENTIDAD` lista los dos motores Rust, que `CONFIGURAR` + `INFERIR` reproducen la salida de
//! `BUILTIN_REF` de las fixtures del repositorio y que `ciclos_motor` y `memoria.pila_bytes` llegan al host.
use std::cell::Cell;
use std::path::PathBuf;

use neuroyams_lab_motor_aot::{FuenteArena, MotorAot};
use neuroyams_lab_nucleo::motor::motores_diagnostico;
use neuroyams_lab_nucleo::{InfoPlataforma, Plataforma, Sesion};
use neuroyams_lab_protocolo::{Decodificador, Evento, Trama, bandera, codificar, crc32, tipo};
use neuroyams_modelos_aot::MODELOS_EQUIVALENTE;
use serde_json::{Value, json};

struct Falsa {
    rx: Vec<u8>,
    tx: Vec<u8>,
    t: Cell<u64>,
    marcas: u32,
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
    fn pila_marcar(&mut self) -> Option<usize> {
        self.marcas += 1;
        Some(0x1000)
    }
    fn pila_pico(&self, sp_ref: usize) -> Option<usize> {
        (sp_ref == 0x1000).then_some(4321)
    }
    fn info(&self) -> InfoPlataforma {
        InfoPlataforma {
            firmware: "neuroyams-lab-fw-pruebas",
            version: "0.0.0",
            commit: "",
            plataforma: "host-pruebas",
            revision: None,
            flash_bytes: None,
            psram_bytes: None,
            componentes: vec![],
        }
    }
}

/// Arena simulada: un único bloque de 240 KiB alineado a 16 B, compartido por todos los motores.
#[repr(align(16))]
struct Bloque([u8; 245_760]);

struct ArenaSim(*mut u8);

impl FuenteArena for ArenaSim {
    fn tomar(&mut self) -> Option<&'static mut [u8]> {
        // SAFETY: el bloque se filtra (`Box::leak`) y solo el motor activo lo usa a la vez.
        Some(unsafe { core::slice::from_raw_parts_mut(self.0, 245_760) })
    }
}

fn blob_coincidente(nombre: &str) -> Option<(usize, [u8; 32])> {
    MODELOS_EQUIVALENTE.iter().find(|m| m.info.nombre == nombre).map(|m| (1234, m.info.sha256_tflite))
}

fn blob_ausente(_n: &str) -> Option<(usize, [u8; 32])> {
    None
}

struct Host {
    s: Sesion<Falsa>,
    seq: u32,
}

impl Host {
    fn nuevo(sha_blob: fn(&str) -> Option<(usize, [u8; 32])>) -> Self {
        let bloque: &'static mut Bloque = Box::leak(Box::new(Bloque([0xAA; 245_760])));
        let p = bloque.0.as_mut_ptr();
        let mut motores = motores_diagnostico();
        motores.push(Box::new(MotorAot::new("rust-equivalente", &MODELOS_EQUIVALENTE, ArenaSim(p), sha_blob)));
        // Doble de prueba del motor optimizado: la misma tabla bajo otro nombre, sobre la misma arena.
        motores.push(Box::new(MotorAot::new("rust-optimizado", &MODELOS_EQUIVALENTE, ArenaSim(p), sha_blob)));
        let plat = Falsa { rx: vec![], tx: vec![], t: Cell::new(0), marcas: 0 };
        Host { s: Sesion::new(plat, motores), seq: 0 }
    }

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

    fn enviar_tensor(&mut self, id: u32, forma: &[usize], datos: &[u8]) {
        let r = self.json(tipo::TENSOR_INICIO, json!({"id_tensor": id, "dtype": "uint8", "forma": forma,
            "escala": 1.0, "punto_cero": 0, "bytes": datos.len(), "crc32": crc32(datos)}));
        assert!(r.is_empty());
        let mut frag = id.to_le_bytes().to_vec();
        frag.extend_from_slice(&0u32.to_le_bytes());
        frag.extend_from_slice(datos);
        let r = self.enviar(tipo::TENSOR_FRAGMENTO, &frag, bandera::REQUIERE_ACK);
        assert_eq!(r[0].tipo, tipo::ACK);
        let r = self.enviar(tipo::TENSOR_FIN, &id.to_le_bytes(), 0);
        assert_eq!(carga(&r[0])["correcto"], true);
    }

    /// CONFIGURAR + INFERIR: devuelve el JSON de RESULTADO y los bytes del tensor de salida.
    fn inferir(&mut self, motor: &str, modelo: &str, modo: &str, entrada: &[u8], forma: &[usize], rep: u32) -> (Value, Vec<u8>, Vec<Trama>) {
        let ack = self.json(tipo::CONFIGURAR, json!({"motor": motor, "modelo": modelo, "modo": modo}));
        let tramas_config = ack;
        assert!(tramas_config.iter().any(|t| t.tipo == tipo::ACK), "CONFIGURAR sin ACK: {:?}",
                tramas_config.iter().map(|t| String::from_utf8_lossy(&t.carga).to_string()).collect::<Vec<_>>());
        self.enviar_tensor(1, forma, entrada);
        let r = self.json(tipo::INFERIR, json!({"id_tensor": 1, "repeticiones": rep}));
        let res = r.iter().find(|t| t.tipo == tipo::RESULTADO).expect("sin RESULTADO");
        let mut salida = Vec::new();
        for t in r.iter().filter(|t| t.tipo == tipo::TENSOR_FRAGMENTO) {
            salida.extend_from_slice(&t.carga[8..]);
        }
        (carga(res), salida, tramas_config)
    }
}

fn carga(t: &Trama) -> Value {
    serde_json::from_slice(&t.carga).unwrap()
}

fn fixture(modelo: &str, caso: usize, f: &str) -> Vec<u8> {
    let ruta = PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join(format!("../../../results/fases/fase2/fixtures/{modelo}/sinteticas/{caso:02}/{f}.bin"));
    std::fs::read(&ruta).unwrap_or_else(|e| panic!("{ruta:?}: {e}"))
}

#[test]
fn identidad_lista_los_motores_rust_y_sus_modelos_con_sha() {
    let mut h = Host::nuevo(blob_coincidente);
    let r = h.enviar(tipo::HOLA, b"{}", 0);
    let v = carga(&r[0]);
    let nombres: Vec<&str> = v["motores"].as_array().unwrap().iter().map(|m| m["nombre"].as_str().unwrap()).collect();
    assert_eq!(nombres, ["identidad", "estadisticas", "rust-equivalente", "rust-optimizado"]);
    assert_eq!(v["motores"][2]["tipo"], "neuronal");
    let mods: Vec<&Value> = v["modelos"].as_array().unwrap().iter().filter(|m| m["motor"] == "rust-equivalente").collect();
    assert_eq!(mods.len(), 3);
    for (m, e) in mods.iter().zip(MODELOS_EQUIVALENTE.iter()) {
        assert_eq!(m["nombre"], e.info.nombre);
        let hex: String = e.info.sha256_tflite.iter().map(|b| format!("{b:02x}")).collect();
        assert_eq!(m["sha256"], hex);
    }
}

#[test]
fn modelo_sin_blob_coincidente_se_anuncia_sin_sha_y_con_log() {
    let mut h = Host::nuevo(blob_ausente);
    let v = carga(&h.enviar(tipo::HOLA, b"{}", 0)[0]);
    assert!(v["modelos"].as_array().unwrap().iter().filter(|m| m["motor"] == "rust-equivalente")
        .all(|m| m["sha256"].is_null()));
    let r = h.json(tipo::CONFIGURAR, json!({"motor": "rust-equivalente", "modelo": "wv-benx13", "modo": "observacion"}));
    let logs: Vec<String> = r.iter().filter(|t| t.tipo == tipo::LOG).map(|t| String::from_utf8_lossy(&t.carga).to_string()).collect();
    assert!(logs.iter().any(|l| l.contains("no coincide con el del blob")), "{logs:?}");
}

#[test]
fn configurar_e_inferir_reproducen_la_salida_de_builtin_ref() {
    let mut h = Host::nuevo(blob_coincidente);
    let mut casos = 0;
    // Dos motores sobre la misma arena y los tres modelos, alternando para detectar interferencias.
    for caso in [0usize, 5, 31] {
        for motor in ["rust-equivalente", "rust-optimizado"] {
            for e in MODELOS_EQUIVALENTE.iter() {
                let nombre = e.info.nombre;
                let entrada = fixture(nombre, caso, "entrada");
                let (res, salida, _) = h.inferir(motor, nombre, "benchmark", &entrada, e.info.forma_entrada, 3);
                assert_eq!(salida, fixture(nombre, caso, "salida"), "{motor}/{nombre} caso {caso}");
                assert_eq!(res["motor"], motor);
                assert_eq!(res["modelo"], nombre);
                assert_eq!(res["repeticiones"], 3);
                let cm = res["ciclos_motor"].as_array().expect("ciclos_motor presente");
                assert_eq!(cm.len(), 3);
                assert!(cm.iter().all(|c| c.as_u64().unwrap() > 0));
                assert_eq!(res["memoria"]["arena_bytes"], e.info.arena_bytes);
                assert_eq!(res["memoria"]["scratch_bytes"], 0);
                assert_eq!(res["memoria"]["persistente_bytes"], 0);
                assert_eq!(res["memoria"]["arena_total"], 245_760);
                assert_eq!(res["memoria"]["pila_bytes"], 4321);
                assert!(res["por_operador"].is_null(), "benchmark no perfila");
                casos += 1;
            }
        }
    }
    assert_eq!(casos, 18);
}

#[test]
fn inspeccion_da_ciclos_por_paso_con_el_nombre_de_cada_operador() {
    let mut h = Host::nuevo(blob_coincidente);
    let e = &MODELOS_EQUIVALENTE[0];
    let entrada = fixture(e.info.nombre, 2, "entrada");
    let (res, salida, _) = h.inferir("rust-equivalente", e.info.nombre, "inspeccion", &entrada, e.info.forma_entrada, 1);
    assert_eq!(salida, fixture(e.info.nombre, 2, "salida"));
    let ops = res["por_operador"].as_array().expect("por_operador en inspeccion");
    assert_eq!(ops.len(), e.info.operadores.len());
    for (k, (o, nombre)) in ops.iter().zip(e.info.operadores).enumerate() {
        assert_eq!(o["indice"], k);
        assert_eq!(o["operador"], *nombre);
        assert!(o["ciclos"].as_u64().unwrap() > 0);
    }
}

#[test]
fn entrada_incompatible_y_modelo_desconocido() {
    let mut h = Host::nuevo(blob_coincidente);
    let r = h.json(tipo::CONFIGURAR, json!({"motor": "rust-equivalente", "modelo": "no-existe", "modo": "benchmark"}));
    assert_eq!(carga(&r[0])["codigo"], "modelo_desconocido");
    h.json(tipo::CONFIGURAR, json!({"motor": "rust-equivalente", "modelo": "wv-benx13", "modo": "benchmark"}));
    h.enviar_tensor(1, &[1, 4], &[1, 2, 3, 4]);
    let r = h.json(tipo::INFERIR, json!({"id_tensor": 1}));
    assert_eq!(carga(&r[0])["codigo"], "entrada_incompatible");
}
