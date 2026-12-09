//! PT3: pruebas del host de la variante **optimizada** frente a `BUILTIN_REF` (diseño §9-§10).
//! - 3 x 32 sintéticas: salida idéntica y SHA-256 idéntico en todos los intermedios que existen tras las fusiones.
//! - 3 x 500 de Wake Vision (`#[ignore]` sin `NY_FIXTURES_WV`): salida idéntica.
//! - Exhaustivas de las tablas generadas: SOFTMAX (2^16 pares) y cada ADD (2^16 pares) frente a la referencia.
//! - Precondiciones por capa del manifiesto.
//! Requiere `NY_AOT_DIR` y la característica `optimizado`:
//! `cargo test --release --features optimizado --test optimizada [-- --ignored]`.
#![cfg(feature = "optimizado")]
mod comun;
use comun::*;
use neuroyams_kernels::{Add, Softmax, referencia};
use neuroyams_modelos_aot::{EntradaModelo, MODELOS_OPTIMIZADO, Perfil};
use std::collections::BTreeMap;

fn leer(ruta: impl AsRef<std::path::Path>) -> Vec<u8> {
    std::fs::read(ruta.as_ref()).unwrap_or_else(|e| panic!("no se pudo leer {:?}: {e}", ruta.as_ref()))
}

fn json(ruta: impl AsRef<std::path::Path>) -> serde_json::Value {
    serde_json::from_slice(&leer(ruta)).unwrap()
}

fn modelo_opt(nombre: &str) -> &'static EntradaModelo {
    MODELOS_OPTIMIZADO.iter().find(|m| m.info.nombre == nombre).expect("modelo no registrado")
}

#[derive(Clone)]
struct PasoOpt {
    tensor_salida: u32,
    tensores_entrada: Vec<u32>,
    operador: String,
    ini: usize,
    len: usize,
}

fn pasos_opt(nombre: &str) -> Vec<PasoOpt> {
    let v = json(dir_aot().join(nombre).join("manifiesto-optimizada.json"));
    v["pasos"].as_array().unwrap().iter().map(|p| PasoOpt {
        tensor_salida: p["tensor_salida"].as_u64().unwrap() as u32,
        tensores_entrada: ["tensor_entrada", "tensor_entrada2"].iter()
            .filter_map(|k| p.get(k).and_then(|v| v.as_u64())).map(|v| v as u32).collect(),
        operador: p["operador"].as_str().unwrap().to_string(),
        ini: p["arena_salida"][0].as_u64().unwrap() as usize,
        len: p["arena_salida"][1].as_u64().unwrap() as usize,
    }).collect()
}

struct CapturaOpt {
    base: *const u8,
    pasos: Vec<PasoOpt>,
    tensores: Vec<(u32, Vec<u8>)>,
}

impl Perfil for CapturaOpt {
    fn inicio(&mut self, _paso: u16) {}
    fn fin(&mut self, paso: u16) {
        let p = &self.pasos[paso as usize];
        // SAFETY: el tramo está dentro de la arena (comprobado por `invocar_perfil`) y el paso ya escribió su salida.
        let d = unsafe { core::slice::from_raw_parts(self.base.add(p.ini), p.len) }.to_vec();
        self.tensores.push((p.tensor_salida, d));
    }
}

/// Mismo criterio que la equivalente (`tests/modelos.rs`): en `BUILTIN_REF` un operando de ADD puede quedar
/// sobrescrito por la salida (alias en situ); su SHA registrado es entonces el de la salida del ADD.
fn alias_en_situ(t: u32, pasos: &[PasoOpt], esperados: &serde_json::Map<String, serde_json::Value>,
                 vistos: &BTreeMap<u32, Vec<u8>>) -> bool {
    let sha_t = esperados[&t.to_string()].as_str().unwrap();
    pasos.iter().any(|p| p.operador == "ADD" && p.tensores_entrada.contains(&t)
        && esperados[&p.tensor_salida.to_string()].as_str().unwrap() == sha_t
        && vistos.get(&p.tensor_salida).map(|d| sha_hex(d) == sha_t).unwrap_or(false))
}

#[test]
fn optimizada_sinteticas_bit_a_bit_salida_e_intermedios() {
    let fixtures = dir_fixtures_repo();
    let (mut casos, mut inter, mut alias) = (0, 0, 0);
    for nombre in NOMBRES {
        let m = modelo_opt(nombre);
        assert_eq!(m.info.variante, "optimizada");
        let pasos = pasos_opt(nombre);
        assert_eq!(pasos.len(), m.info.operadores.len());
        let im = json(fixtures.join(nombre).join("intermedios.json"));
        let mut arena = Arena::nueva();
        for caso in 0..32 {
            let nn = format!("{caso:02}");
            let dir = fixtures.join(nombre).join("sinteticas").join(&nn);
            let entrada = leer(dir.join("entrada.bin"));
            let salida_ref = leer(dir.join("salida.bin"));
            let esperados = im[&nn].as_object().unwrap();
            let (e, s) = (m.info.entrada, m.info.salida);
            let a = arena.bytes();
            a.fill(0xCD);
            a[e.ini as usize..(e.ini + e.len) as usize].copy_from_slice(&entrada);
            let mut cap = CapturaOpt { base: a.as_ptr(), pasos: pasos.clone(), tensores: vec![] };
            (m.invocar_perfil)(a, &mut cap);
            let obtenida = a[s.ini as usize..(s.ini + s.len) as usize].to_vec();
            if obtenida != salida_ref {
                panic!("{nombre} caso {nn}: salida distinta de BUILTIN_REF: {}", informe_discrepancia(&salida_ref, &obtenida));
            }
            let vistos: BTreeMap<u32, Vec<u8>> = cap.tensores.into_iter().collect();
            for (t, d) in &vistos {
                let sha = esperados.get(&t.to_string()).and_then(|v| v.as_str())
                    .unwrap_or_else(|| panic!("{nombre} {nn}: t{t} sin SHA"));
                if sha_hex(d) == sha {
                    inter += 1;
                } else if alias_en_situ(*t, &pasos, esperados, &vistos) {
                    alias += 1;
                } else {
                    let op = &pasos.iter().find(|p| p.tensor_salida == *t).unwrap().operador;
                    panic!("{nombre} caso {nn}: intermedio t{t} ({op}) distinto de BUILTIN_REF");
                }
            }
            // Sin perfil y con otra basura en la arena.
            let b = arena.bytes();
            b.fill(0x3C);
            b[e.ini as usize..(e.ini + e.len) as usize].copy_from_slice(&entrada);
            (m.invocar)(b);
            assert_eq!(&b[s.ini as usize..(s.ini + s.len) as usize], &salida_ref[..], "{nombre} {nn}: invocar");
            casos += 1;
        }
    }
    println!("optimizada, sintéticas: {casos} casos idénticos; {inter} intermedios idénticos por SHA-256; {alias} alias en situ de ADD");
    assert_eq!(casos, 96);
}

#[test]
#[ignore = "requiere NY_FIXTURES_WV (500 imágenes de Wake Vision fuera del repositorio)"]
fn optimizada_wake_vision_3x500_identicas() {
    let dir = std::env::var("NY_FIXTURES_WV").expect("defina NY_FIXTURES_WV");
    let resumen = json(dir_fixtures_repo().join("wake-vision-resumen.json"));
    let n_esperado = resumen["N"].as_u64().unwrap() as usize;
    let mut total = 0;
    for nombre in NOMBRES {
        let m = modelo_opt(nombre);
        let indice = std::fs::read_to_string(format!("{dir}/{nombre}/indice.csv")).unwrap();
        let filas: Vec<Vec<&str>> = indice.lines().skip(1).map(|l| l.split(',').collect()).collect();
        assert_eq!(filas.len(), n_esperado);
        let mut arena = Arena::nueva();
        let (e, s) = (m.info.entrada, m.info.salida);
        let (mut identicas, mut aciertos) = (0usize, 0usize);
        for (n, fila) in filas.iter().enumerate() {
            let base = format!("{dir}/{nombre}/{n:03}");
            let entrada = leer(format!("{base}/entrada.bin"));
            let salida_ref = leer(format!("{base}/salida.bin"));
            assert_eq!(sha_hex(&entrada), fila[1], "{nombre} #{n}: SHA de la entrada");
            let a = arena.bytes();
            a.fill(0xA7);
            a[e.ini as usize..(e.ini + e.len) as usize].copy_from_slice(&entrada);
            (m.invocar)(a);
            let obtenida = &a[s.ini as usize..(s.ini + s.len) as usize];
            if obtenida != &salida_ref[..] {
                panic!("{nombre} #{n}: salida distinta de BUILTIN_REF: {}", informe_discrepancia(&salida_ref, obtenida));
            }
            identicas += 1;
            let etiqueta: usize = fila[2].parse().unwrap();
            aciertos += ((if obtenida[1] > obtenida[0] { 1 } else { 0 }) == etiqueta) as usize;
        }
        let esperado = resumen["acierto_builtin_ref"][nombre]["aciertos"].as_u64().unwrap() as usize;
        assert_eq!(aciertos, esperado);
        println!("{nombre} (optimizada): {identicas}/{} idénticas; aciertos {aciertos} (BUILTIN_REF: {esperado})", filas.len());
        total += identicas;
    }
    assert_eq!(total, 3 * n_esperado);
}

fn paso_equivalente(nombre: &str, indice: usize) -> serde_json::Value {
    let v = json(dir_aot().join(nombre).join("manifiesto-equivalente.json"));
    v["pasos"].as_array().unwrap().iter().find(|p| p["indice"].as_u64() == Some(indice as u64)).unwrap().clone()
}

/// O1: la tabla generada por el generador (Python) es igual a la referencia Rust en los 2^16 pares.
#[test]
fn tabla_softmax_generada_exhaustiva() {
    use neuroyams_modelos_aot::{colabnas_k2_c3_opt, wv_anas_benalla_opt, wv_benx13_opt};
    let tablas = [("colabnas-k2-c3", colabnas_k2_c3_opt::TABLA_SOFTMAX), ("wv-anas-benalla", wv_anas_benalla_opt::TABLA_SOFTMAX),
                  ("wv-benx13", wv_benx13_opt::TABLA_SOFTMAX)];
    let mut n = 0;
    for (nombre, t) in tablas {
        let Some((indice, tabla)) = t else { continue };
        let p = paso_equivalente(nombre, indice);
        let sm = Softmax { mult_entrada: p["mult_entrada"].as_i64().unwrap() as i32,
                           left_shift_entrada: p["left_shift_entrada"].as_i64().unwrap() as i32,
                           diff_min: p["diff_min"].as_i64().unwrap() as i32 };
        for a in -128..=127i32 {
            for b in -128..=127i32 {
                let mut r = [0i8; 2];
                referencia::softmax(&sm, 1, 2, &[a as i8, b as i8], &mut r);
                let mut o = [0u8; 2];
                neuroyams_kernels::optimizado::softmax::softmax2_u8(tabla, &[a as i8, b as i8], &mut o);
                assert_eq!(o, [(r[0] as u8) ^ 0x80, (r[1] as u8) ^ 0x80], "{nombre} a={a} b={b}");
                n += 1;
            }
        }
    }
    assert_eq!(n, 2 * 65536);
}

/// O8: las tablas de cada ADD generadas por el generador reproducen `referencia::add` en los 2^16 pares.
#[test]
fn tablas_add_generadas_exhaustivas() {
    use neuroyams_modelos_aot::wv_benx13_opt;
    let man = json(dir_aot().join("wv-benx13").join("manifiesto-optimizada.json"));
    assert_eq!(wv_benx13_opt::TABLAS_ADD.len(), 3);
    for (indice, t1, t2) in wv_benx13_opt::TABLAS_ADD.iter() {
        let p = paso_equivalente("wv-benx13", *indice);
        let q = man["pasos"].as_array().unwrap().iter().find(|q| q["indices"][0].as_u64() == Some(*indice as u64)).unwrap();
        let g = |k: &str| p[k].as_i64().unwrap() as i32;
        let par = |k: &str, i: usize| p[k][i].as_i64().unwrap() as i32;
        let pr = Add { off1: g("off1"), off2: g("off2"), off_salida: g("off_salida"), left_shift: 20,
                       m1: par("m1", 0), s1: par("m1", 1), m2: par("m2", 0), s2: par("m2", 1), mo: par("mo", 0), so: par("mo", 1),
                       act: (par("act", 0) as i8, par("act", 1) as i8) };
        let po = neuroyams_kernels::optimizado::add::AddOpt { t1, t2, mo: q["mo"].as_i64().unwrap() as i32,
                     rs_o: q["rs_o"].as_u64().unwrap() as u8, off_salida: q["off_salida"].as_i64().unwrap() as i32,
                     act: (pr.act.0, pr.act.1) };
        let a: Vec<i8> = (0..65536usize).map(|i| (i & 0xFF) as u8 as i8).collect();
        let b: Vec<i8> = (0..65536usize).map(|i| (i >> 8) as u8 as i8).collect();
        let (mut sr, mut so) = (vec![0i8; 65536], vec![0i8; 65536]);
        referencia::add(&pr, &a, &b, &mut sr);
        neuroyams_kernels::optimizado::add::add(&po, &a, &b, &mut so);
        assert_eq!(sr, so, "ADD {indice}");
    }
}

/// Precondiciones por capa escritas por el generador (las necesarias para la equivalencia).
#[test]
fn precondiciones_del_manifiesto() {
    for nombre in NOMBRES {
        let man = json(dir_aot().join(nombre).join("manifiesto-optimizada.json"));
        for p in man["pasos"].as_array().unwrap() {
            let pre = &p["precondiciones"];
            match p["ruta"].as_str().unwrap() {
                "pie_conv" | "pie_dw" => {
                    for k in ["shift_en_m31_m1", "mult_en_2e30_2e31", "menos_o_x_en_int8", "cota_menor_2e30", "dilatacion_1"] {
                        assert_eq!(pre[k], true, "{nombre} paso {}: {k}", p["paso"]);
                    }
                    assert!(pre["cota_acumulador_plegado"].as_i64().unwrap() < 1 << 30);
                    if p["ruta"] == "pie_conv" {
                        let tramo = pre["lema_a_carril_tramo"].as_u64().unwrap();
                        assert!(tramo >= 1 && tramo == p["tramo"].as_u64().unwrap());
                    } else {
                        assert!(pre["tomas"].as_u64().unwrap() <= 31);
                    }
                    if pre.get("pad_fusionado").is_some() {
                        assert_eq!(pre["relleno_igual_menos_o_x"], true);
                        assert_eq!(pre["valor_relleno"].as_i64().unwrap(), -p["off_entrada"].as_i64().unwrap());
                    }
                }
                "accx_conv" | "dw_anillo" => {
                    for k in ["shift_en_m31_m1", "mult_en_2e30_2e31", "menos_o_x_en_int8", "cota_menor_2e30", "dilatacion_1",
                              "rs_le_21", "cota_menor_2e29", "zp_salida_int8"] {
                        assert_eq!(pre[k], true, "{nombre} paso {}: {k}", p["paso"]);
                    }
                    assert!(pre["cota_acumulador_plegado"].as_i64().unwrap() < 1 << 29);
                    assert!(p["rs"].as_array().unwrap().iter().all(|r| (1..=21).contains(&r.as_i64().unwrap())));
                    if p["ruta"] == "accx_conv" {
                        assert_eq!(pre["nv_le_6"], true);
                        assert!(p["nv"].as_u64().unwrap() <= 6);
                    } else {
                        assert!(pre["tomas"].as_u64().unwrap() <= 31 && p["kernel"][0].as_u64().unwrap() <= 8);
                    }
                    if pre.get("pad_fusionado").is_some() {
                        assert_eq!(pre["relleno_igual_menos_o_x"], true);
                        assert_eq!(pre["valor_relleno"].as_i64().unwrap(), -p["off_entrada"].as_i64().unwrap());
                    }
                    // Los parámetros ACCX son los de param_accx con el sesgo plegado del manifiesto.
                    let rs = p["rs"].as_array().unwrap();
                    let mult = p["mult"].as_array().unwrap();
                    let zp = p["off_salida"].as_i64().unwrap() as i32;
                    for (c, pk) in p["params_accx"].as_array().unwrap().iter().enumerate() {
                        let v: Vec<i32> = pk.as_array().unwrap().iter().map(|x| x.as_i64().unwrap() as i32).collect();
                        let esperado = neuroyams_kernels::optimizado::aritmetica::param_accx(
                            v[0] / 4, mult[c].as_i64().unwrap() as i32, rs[c].as_u64().unwrap() as u32, zp);
                        assert_eq!(v[..], esperado[..], "{nombre} paso {} canal {c}", p["paso"]);
                    }
                }
                "maxpool_swar" => assert_eq!(pre["swar_2x2_valid_act_completa_alineado"], true),
                "fc_plegado" => assert_eq!(pre["cota_menor_2e30"], true),
                _ => {}
            }
        }
    }
}

#[test]
fn tabla_optimizada_coherente() {
    let esperado_ops = [12usize, 32, 30];
    for (m, (nombre, n)) in MODELOS_OPTIMIZADO.iter().zip(NOMBRES.iter().zip(esperado_ops)) {
        assert_eq!(m.info.nombre, *nombre);
        assert_eq!(m.info.operadores.len(), n);
        assert!(m.info.entrada.ini + m.info.entrada.len <= m.info.arena_bytes);
        assert!(m.info.arena_bytes as usize <= 65536);
        let eq = modelo(nombre);
        assert_eq!(m.info.sha256_tflite, eq.info.sha256_tflite);
        assert_eq!((m.info.entrada.len, m.info.salida.len), (eq.info.entrada.len, eq.info.salida.len));
    }
}
