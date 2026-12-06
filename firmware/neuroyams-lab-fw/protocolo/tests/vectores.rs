//! Pruebas de compatibilidad con `lab/pruebas/fixtures/tramas-v1.json` y el simulador de referencia.
use neuroyams_lab_protocolo::*;
use serde_json::Value;

fn hex(s: &str) -> Vec<u8> {
    (0..s.len()).step_by(2).map(|i| u8::from_str_radix(&s[i..i + 2], 16).unwrap()).collect()
}

fn fixtures() -> Value {
    let ruta = concat!(env!("CARGO_MANIFEST_DIR"), "/../../../lab/pruebas/fixtures/tramas-v1.json");
    serde_json::from_str(&std::fs::read_to_string(ruta).expect("fixtures")).unwrap()
}

fn recoger(dec: &mut Decodificador, datos: &[u8], t: u64, tramas: &mut Vec<Trama>, consola: &mut Vec<u8>) {
    dec.alimentar(datos, t, |e| match e {
        Evento::Trama(t) => tramas.push(t),
        Evento::Consola(c) => consola.extend_from_slice(c),
    });
}

#[test]
fn crc_valor_de_comprobacion() {
    assert_eq!(crc32(b"123456789"), 0xCBF4_3926);
    assert_eq!(crc32_con(crc32(b"1234"), b"56789"), 0xCBF4_3926);
    let f = fixtures();
    assert_eq!(f["crc32_123456789"].as_str().unwrap(), "cbf43926");
}

#[test]
fn vectores_codificar_y_decodificar() {
    let f = fixtures();
    let casos = f["casos"].as_array().unwrap();
    assert!(casos.len() >= 6);
    for c in casos {
        let nombre = c["nombre"].as_str().unwrap();
        let t = Trama::nueva(
            c["tipo"].as_u64().unwrap() as u8, hex(c["carga_hex"].as_str().unwrap()),
            c["banderas"].as_u64().unwrap() as u8, c["sesion"].as_u64().unwrap() as u16,
            c["secuencia"].as_u64().unwrap() as u32, c["timestamp_us"].as_u64().unwrap());
        let esperado = hex(c["trama_hex"].as_str().unwrap());
        assert_eq!(codificar(&t).unwrap(), esperado, "codificar {nombre}");
        let (mut tr, mut co) = (vec![], vec![]);
        recoger(&mut Decodificador::new(), &esperado, 0, &mut tr, &mut co);
        assert_eq!(tr, vec![t], "decodificar {nombre}");
        assert!(co.is_empty());
    }
}

#[test]
fn carga_maxima() {
    let mut v = vec![];
    assert!(codificar_en(&mut v, 1, tipo::ECO, 0, 0, 0, 0, &vec![0; MAX_CARGA]).is_ok());
    assert_eq!(codificar_en(&mut v, 1, tipo::ECO, 0, 0, 0, 0, &vec![0; MAX_CARGA + 1]),
               Err(ErrorCodificar::CargaDemasiadoGrande(MAX_CARGA + 1)));
}

/// Equivalente de `test_resincronizacion_con_ruido_y_crc_corrupto` de `test_protocolo.py`.
#[test]
fn resincronizacion_con_ruido_y_crc_corrupto() {
    let mut estado: u32 = 12345; // LCG determinista
    let mut azar = move || {
        estado = estado.wrapping_mul(1_664_525).wrapping_add(1_013_904_223);
        (estado >> 16) as usize
    };
    let (mut flujo, mut esperado, mut ruido_total) = (vec![], vec![], 0usize);
    for i in 0..50u32 {
        let n = azar() % 300;
        let carga: Vec<u8> = (0..n).map(|_| azar() as u8).collect();
        let t = Trama::nueva(tipo::ECO, carga, 0, 1, i, i as u64);
        if i % 7 == 0 {
            flujo.extend_from_slice(b"I (12) boot: NY ruido N");
            ruido_total += 1;
        }
        let mut b = codificar(&t).unwrap();
        if i % 11 == 5 {
            *b.last_mut().unwrap() ^= 0x10; // corromper el CRC
        } else {
            esperado.push(t);
        }
        flujo.extend_from_slice(&b);
    }
    let mut dec = Decodificador::new();
    let (mut tr, mut co) = (vec![], vec![]);
    for trozo in flujo.chunks(13) {
        recoger(&mut dec, trozo, 0, &mut tr, &mut co);
    }
    assert_eq!(tr, esperado);
    let corruptas = (0..50).filter(|i| i % 11 == 5).count() as u64;
    assert_eq!(dec.stats.errores_crc, corruptas);
    // Cada trama corrupta deja un hueco de secuencia, salvo la última (49).
    assert_eq!(dec.stats.perdidas, corruptas - 1);
    assert_eq!(dec.stats.tramas as usize, esperado.len());
    let aparece = co.windows(13).filter(|w| *w == b"I (12) boot: ").count();
    assert_eq!(aparece, ruido_total);
}

#[test]
fn timeout_de_trama_incompleta() {
    let mut dec = Decodificador::new();
    let b = codificar(&Trama::nueva(tipo::PING, vec![b'x'; 10], 0, 0, 0, 0)).unwrap();
    let (mut tr, mut co) = (vec![], vec![]);
    recoger(&mut dec, &b[..15], 0, &mut tr, &mut co);
    assert!(tr.is_empty() && co.is_empty());
    dec.vencer(100_000, |_| panic!("no debe vencer antes de 250 ms"));
    let mut consola = vec![];
    dec.vencer(300_000, |e| if let Evento::Consola(c) = e { consola.extend_from_slice(c) });
    assert_eq!(consola.first(), Some(&b'N'));
    assert_eq!(dec.stats.timeouts, 1);
}

#[test]
fn cabecera_invalida_descarta_un_byte() {
    let mut b = codificar(&Trama::nueva(tipo::PING, vec![], 0, 0, 0, 0)).unwrap();
    b[5] = 1; // reservado distinto de 0
    let mut dec = Decodificador::new();
    let (mut tr, mut co) = (vec![], vec![]);
    recoger(&mut dec, &b, 0, &mut tr, &mut co);
    assert!(tr.is_empty());
    assert_eq!(dec.stats.cabeceras_invalidas, 1);
    assert_eq!(co.len() + dec.pendientes(), b.len());
}

#[test]
fn trama_partes_equivale_a_codificar() {
    let mut e = Emisor::new(0x1234, 0);
    let mut obtenida = vec![];
    e.trama_partes(tipo::TENSOR_FRAGMENTO, bandera::RESPUESTA, 99, &[&[1, 2, 3, 4], b"", &[5, 6]],
                   |b| obtenida.extend_from_slice(b)).unwrap();
    let esperada = codificar(&Trama::nueva(tipo::TENSOR_FRAGMENTO, vec![1, 2, 3, 4, 5, 6],
                                            bandera::RESPUESTA, 0x1234, 0, 99)).unwrap();
    assert_eq!(obtenida, esperada);
    assert_eq!(e.secuencia, 1);
}
