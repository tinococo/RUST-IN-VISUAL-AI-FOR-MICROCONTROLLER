//! PT1.4, pruebas 2, 3 y 6 de la §9: los tres modelos de la variante equivalente son bit a bit idénticos a
//! `BUILTIN_REF` de TFLite en las 32 entradas sintéticas (salida e intermedios por SHA-256), y el generador
//! AOT es determinista. Requiere `NY_AOT_DIR` al compilar (y al ejecutar la prueba del generador).
mod comun;
use comun::*;
use std::collections::BTreeMap;
use std::path::Path;

fn leer(ruta: impl AsRef<Path>) -> Vec<u8> {
    std::fs::read(ruta.as_ref()).unwrap_or_else(|e| panic!("no se pudo leer {:?}: {e}", ruta.as_ref()))
}

/// Hallazgo del oráculo: con `experimental_preserve_all_tensors`, el intérprete de TFLite 2.15.1 ejecuta ADD
/// en situ y el volcado de uno de sus operandos contiene la salida del ADD (mismo búfer), no el valor que
/// tenía al terminar su propio operador. El tensor `t` solo se admite sin coincidir si (a) lo consume un ADD,
/// (b) el SHA de referencia de `t` es el de la salida `u` de ese ADD y (c) nuestra `u` coincide con ese SHA.
/// Así `t` queda verificado de forma indirecta: el ADD, que lo consume, produce la salida exacta.
fn es_alias_en_situ(
    t: u32,
    pasos: &[PasoManifiesto],
    esperados: &serde_json::Map<String, serde_json::Value>,
    vistos: &BTreeMap<u32, Vec<u8>>,
) -> bool {
    let sha_t = esperados[&t.to_string()].as_str().unwrap();
    pasos.iter().any(|p| {
        p.operador == "ADD"
            && p.tensores_entrada.contains(&t)
            && esperados[&p.tensor_salida.to_string()].as_str().unwrap() == sha_t
            && vistos.get(&p.tensor_salida).map(|d| sha_hex(d) == sha_t).unwrap_or(false)
    })
}

/// Prueba 2: salida e intermedios idénticos en 3 x 32 sintéticas. Prueba 3: si falla, localiza la capa.
#[test]
fn sinteticas_bit_a_bit_salida_e_intermedios() {
    let fixtures = dir_fixtures_repo();
    let dir_tmp = std::env::var("NY_FIXTURES_DIR").ok();
    let mut total_casos = 0;
    let mut total_intermedios = 0;
    let mut total_alias = 0;
    for nombre in NOMBRES {
        let m = modelo(nombre);
        let pasos = pasos_manifiesto(nombre);
        assert_eq!(pasos.len(), m.info.operadores.len(), "{nombre}: manifiesto y tabla no coinciden");
        let inter: serde_json::Value = serde_json::from_slice(&leer(fixtures.join(nombre).join("intermedios.json"))).unwrap();
        let metadatos = &inter["_tensores"];
        let mut arena = Arena::nueva();
        for caso in 0..32 {
            let nn = format!("{caso:02}");
            let dir = fixtures.join(nombre).join("sinteticas").join(&nn);
            let entrada = leer(dir.join("entrada.bin"));
            let salida_ref = leer(dir.join("salida.bin"));
            let e = m.info.entrada;
            assert_eq!(entrada.len(), e.len as usize);
            let esperados = inter[&nn].as_object().expect("falta el caso en intermedios.json");
            // Ejecución con perfil: captura cada tensor de salida de paso.
            let a = arena.bytes();
            a.fill(0xCD); // memoria "sucia": ningún kernel debe depender del contenido previo
            a[e.ini as usize..(e.ini + e.len) as usize].copy_from_slice(&entrada);
            let mut cap = Captura::nueva(a, pasos.clone());
            (m.invocar_perfil)(a, &mut cap);
            assert_eq!(cap.llamadas, (pasos.len() as u16, pasos.len() as u16));
            let s = m.info.salida;
            let obtenida = a[s.ini as usize..(s.ini + s.len) as usize].to_vec();
            if obtenida != salida_ref {
                panic!("{nombre} caso {nn}: salida distinta de BUILTIN_REF: {}", informe_discrepancia(&salida_ref, &obtenida));
            }
            // Entrada preservada tal cual (tensor 0) e intermedios por SHA.
            let mut vistos: BTreeMap<u32, Vec<u8>> = BTreeMap::new();
            for (t, d) in cap.tensores {
                vistos.insert(t, d);
            }
            // Tensores cuyo SHA no coincide: solo se admite el alias en situ de TFLite (véase `es_alias_en_situ`).
            let mut sospechosos = vec![];
            for (t, d) in &vistos {
                let esperado_sha = esperados.get(&t.to_string()).and_then(|v| v.as_str())
                    .unwrap_or_else(|| panic!("{nombre} caso {nn}: tensor {t} sin SHA en intermedios.json"));
                if sha_hex(d) == esperado_sha {
                    total_intermedios += 1;
                } else {
                    sospechosos.push(*t);
                }
            }
            for t in sospechosos {
                if es_alias_en_situ(t, &pasos, esperados, &vistos) {
                    total_alias += 1;
                    continue;
                }
                let detalle = dir_tmp.as_ref().map(|d0| {
                    let completo = leer(format!("{d0}/{nombre}/{nn}/t{t}.bin"));
                    informe_discrepancia(&completo, &vistos[&t])
                }).unwrap_or_else(|| "defina NY_FIXTURES_DIR para ver los bytes distintos".into());
                let op = metadatos[&t.to_string()]["operador_productor"].as_str().unwrap_or("?");
                panic!("{nombre} caso {nn}: intermedio t{t} ({op}) distinto de BUILTIN_REF: {detalle}");
            }
            assert_eq!(sha_hex(&entrada), esperados["0"].as_str().unwrap(), "SHA de entrada de la fixture");
            // `invocar` (sin perfil) debe dar lo mismo.
            let b = arena.bytes();
            b.fill(0x3C);
            b[e.ini as usize..(e.ini + e.len) as usize].copy_from_slice(&entrada);
            (m.invocar)(b);
            assert_eq!(&b[s.ini as usize..(s.ini + s.len) as usize], &salida_ref[..], "{nombre} caso {nn}: invocar sin perfil");
            total_casos += 1;
        }
    }
    println!("sinteticas: {total_casos} casos idénticos; {total_intermedios} intermedios idénticos por SHA-256; {total_alias} operandos de ADD con alias en situ en BUILTIN_REF");
    assert_eq!(total_casos, 96);
}

/// Los SHA incrustados coinciden con el contrato del LAB, con el `pesos-equivalente.bin` y con el manifiesto.
#[test]
fn sha_de_tflite_y_pesos_coinciden() {
    for nombre in NOMBRES {
        let m = modelo(nombre);
        let contrato: serde_json::Value =
            serde_json::from_slice(&leer(raiz_repo().join(format!("lab/modelos/{nombre}.json")))).unwrap();
        let hex = |b: &[u8; 32]| b.iter().map(|x| format!("{x:02x}")).collect::<String>();
        assert_eq!(hex(&m.info.sha256_tflite), contrato["sha256"].as_str().unwrap(), "{nombre}: SHA del .tflite");
        let pesos = leer(dir_aot().join(nombre).join("pesos-equivalente.bin"));
        assert_eq!(hex(&m.info.sha256_pesos), sha_hex(&pesos), "{nombre}: SHA de los pesos");
        let man: serde_json::Value =
            serde_json::from_slice(&leer(dir_aot().join(nombre).join("manifiesto-equivalente.json"))).unwrap();
        assert_eq!(man["pesos"]["sha256"].as_str().unwrap_or(""), sha_hex(&pesos), "{nombre}: manifiesto");
        assert_eq!(m.info.nombre, contrato["nombre_dispositivo"].as_str().unwrap_or(nombre));
    }
}

/// Prueba 3 (mecanismo de diagnóstico): el informe localiza bytes distintos y el máximo |Δ|.
#[test]
fn informe_de_discrepancia_cuenta_bytes_y_delta() {
    let a = [1u8, 2, 3, 4];
    let b = [1u8, 9, 3, 0];
    assert_eq!(informe_discrepancia(&a, &b), "2 bytes distintos de 4, max |delta| = 7, primer índice = Some(1)");
    assert!(informe_discrepancia(&a, &a[..3]).contains("longitudes distintas"));
}

/// Prueba 6: dos ejecuciones del generador producen los mismos bytes, que además coinciden con los
/// que se compilaron (`NY_AOT_DIR`). Usa `NY_PYTHON` (por defecto, el de `.tflite-venv` del LAB).
#[test]
fn generador_determinista() {
    let python = std::env::var("NY_PYTHON")
        .unwrap_or_else(|_| "D:/investigacion/NEUROYAMS-LAB/.tflite-venv/Scripts/python.exe".into());
    let temp = std::env::temp_dir().join(format!("ny-aot-det-{}", std::process::id()));
    let mut dirs = vec![];
    for k in 0..2 {
        let d = temp.join(format!("{k}"));
        let out = std::process::Command::new(&python)
            .args(["-I", raiz_repo().join("scripts/fase2/generar_aot.py").to_str().unwrap(), "--variante", "equivalente", "--salida"])
            .arg(&d)
            .output()
            .unwrap_or_else(|e| panic!("no se pudo ejecutar {python}: {e}"));
        assert!(out.status.success(), "generar_aot.py falló: {}", String::from_utf8_lossy(&out.stderr));
        dirs.push(d);
    }
    for nombre in NOMBRES {
        for f in ["equivalente.rs", "pesos-equivalente.bin", "manifiesto-equivalente.json"] {
            let a = leer(dirs[0].join(nombre).join(f));
            let b = leer(dirs[1].join(nombre).join(f));
            assert_eq!(sha_hex(&a), sha_hex(&b), "{nombre}/{f}: no determinista");
            if f != "manifiesto-equivalente.json" {
                // el manifiesto puede llevar el commit del generador, que no cambia entre ejecuciones; se compara igualmente
                assert_eq!(sha_hex(&a), sha_hex(&leer(dir_aot().join(nombre).join(f))), "{nombre}/{f}: difiere del compilado");
            }
        }
    }
    let _ = std::fs::remove_dir_all(&temp);
}
