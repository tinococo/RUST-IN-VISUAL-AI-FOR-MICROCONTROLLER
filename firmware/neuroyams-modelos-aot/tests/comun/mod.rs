//! Ayudantes comunes de las pruebas del host (PT1.4): arena alineada, rutas, SHA-256 y captura de intermedios.
#![allow(dead_code)]
use neuroyams_modelos_aot::{EntradaModelo, Perfil, MODELOS_EQUIVALENTE};
use sha2::{Digest, Sha256};
use std::path::PathBuf;

pub const NOMBRES: [&str; 3] = ["colabnas-k2-c3", "wv-anas-benalla", "wv-benx13"];

/// Raíz del repositorio (dos niveles por encima del crate).
pub fn raiz_repo() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../..")
}

/// Directorio con el código generado (el mismo que se usó al compilar).
pub fn dir_aot() -> PathBuf {
    PathBuf::from(env!("NY_AOT_DIR"))
}

pub fn dir_fixtures_repo() -> PathBuf {
    raiz_repo().join("results/fases/fase2/fixtures")
}

pub fn sha_hex(b: &[u8]) -> String {
    Sha256::digest(b).iter().map(|x| format!("{x:02x}")).collect()
}

pub fn modelo(nombre: &str) -> &'static EntradaModelo {
    MODELOS_EQUIVALENTE.iter().find(|m| m.info.nombre == nombre).expect("modelo no registrado")
}

/// Arena de 64 KiB alineada a 16 B (la mayor de los tres modelos usa 45 072 B).
pub struct Arena(Vec<u128>);

impl Arena {
    pub fn nueva() -> Self {
        Arena(vec![0u128; 65536 / 16])
    }
    pub fn bytes(&mut self) -> &mut [u8] {
        // SAFETY: `Vec<u128>` es contiguo y alineado a 16 B; se reinterpreta como bytes de la misma longitud.
        unsafe { core::slice::from_raw_parts_mut(self.0.as_mut_ptr() as *mut u8, self.0.len() * 16) }
    }
}

/// Paso de un manifiesto: tensor de salida y su tramo en la arena.
#[derive(Clone, Debug)]
pub struct PasoManifiesto {
    pub operador: String,
    pub tensor_salida: u32,
    /// Tensores de entrada del paso (uno o dos, según el operador).
    pub tensores_entrada: Vec<u32>,
    pub ini: usize,
    pub len: usize,
}

pub fn pasos_manifiesto(nombre: &str) -> Vec<PasoManifiesto> {
    let ruta = dir_aot().join(nombre).join("manifiesto-equivalente.json");
    let v: serde_json::Value = serde_json::from_slice(&std::fs::read(&ruta).expect("falta el manifiesto")).unwrap();
    v["pasos"]
        .as_array()
        .unwrap()
        .iter()
        .map(|p| PasoManifiesto {
            operador: p["operador"].as_str().unwrap().to_string(),
            tensor_salida: p["tensor_salida"].as_u64().unwrap() as u32,
            tensores_entrada: ["tensor_entrada", "tensor_entrada2"].iter()
                .filter_map(|k| p.get(k).and_then(|v| v.as_u64())).map(|v| v as u32).collect(),
            ini: p["arena_salida"][0].as_u64().unwrap() as usize,
            len: p["arena_salida"][1].as_u64().unwrap() as usize,
        })
        .collect()
}

/// Perfilador que copia, al terminar cada paso, el tensor de salida desde la arena.
/// Lee la arena por un puntero crudo porque `invocar_perfil` la tiene prestada de forma exclusiva;
/// es seguro en la práctica (el kernel del paso ya terminó y el hilo es el mismo), pero no es código de producción.
pub struct Captura {
    base: *const u8,
    pasos: Vec<PasoManifiesto>,
    pub tensores: Vec<(u32, Vec<u8>)>,
    pub llamadas: (u16, u16),
}

impl Captura {
    pub fn nueva(arena: &mut [u8], pasos: Vec<PasoManifiesto>) -> Self {
        Captura { base: arena.as_ptr(), pasos, tensores: vec![], llamadas: (0, 0) }
    }
}

impl Perfil for Captura {
    fn inicio(&mut self, _paso: u16) {
        self.llamadas.0 += 1;
    }
    fn fin(&mut self, paso: u16) {
        self.llamadas.1 += 1;
        let p = &self.pasos[paso as usize];
        // SAFETY: el tramo está dentro de la arena (la comprobó `invocar_perfil`) y el paso ya escribió su salida.
        let datos = unsafe { core::slice::from_raw_parts(self.base.add(p.ini), p.len) }.to_vec();
        self.tensores.push((p.tensor_salida, datos));
    }
}

/// Describe la primera diferencia entre dos tensores: bytes distintos y máximo |Δ| (prueba 3 de la §9).
pub fn informe_discrepancia(esperado: &[u8], obtenido: &[u8]) -> String {
    if esperado.len() != obtenido.len() {
        return format!("longitudes distintas ({} frente a {})", esperado.len(), obtenido.len());
    }
    let distintos = esperado.iter().zip(obtenido).filter(|(a, b)| a != b).count();
    let max_delta = esperado.iter().zip(obtenido).map(|(a, b)| (*a as i32 - *b as i32).abs()).max().unwrap_or(0);
    let primero = esperado.iter().zip(obtenido).position(|(a, b)| a != b);
    format!("{distintos} bytes distintos de {}, max |delta| = {max_delta}, primer índice = {primero:?}", esperado.len())
}
