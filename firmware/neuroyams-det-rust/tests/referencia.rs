//! Compara las dos variantes del motor con las salidas de TFLite BUILTIN_REF.
//! Requiere NY_DET_CASOS (casos de `generar_casos.py`); sin ella la prueba no hace nada.
use std::fs;
use std::path::PathBuf;
use std::time::Instant;

use neuroyams_det_rust::{ny_det_arena, ny_det_run};

#[repr(C, align(16))]
struct Bloque([u8; 16]);

#[test]
fn bit_a_bit_con_builtin_ref() {
    let Some(dir) = std::env::var_os("NY_DET_CASOS").map(PathBuf::from) else {
        eprintln!("NY_DET_CASOS no definida: prueba omitida");
        return;
    };
    let mut total = 0;
    for (modelo, nombre) in [(0u32, "swift"), (1, "tiny")] {
        for k in 0.. {
            let Ok(entrada) = fs::read(dir.join(format!("{nombre}-{k}-entrada.bin"))) else { break };
            let esperadas: Vec<Vec<u8>> = (0..3)
                .map_while(|j| fs::read(dir.join(format!("{nombre}-{k}-salida{j}.bin"))).ok())
                .collect();
            for variante in [0u32, 1] {
                let bytes = ny_det_arena(modelo, variante);
                let mut arena: Vec<Bloque> = (0..bytes.div_ceil(16)).map(|_| Bloque([0xA5; 16])).collect();
                let mut salidas: Vec<Vec<u8>> = esperadas.iter().map(|e| vec![0x5A; e.len()]).collect();
                while salidas.len() < 3 {
                    salidas.push(vec![0; 4]);
                }
                let t = Instant::now();
                let r = unsafe {
                    ny_det_run(modelo, variante, entrada.as_ptr(), arena.as_mut_ptr() as *mut u8, bytes,
                               salidas[0].as_mut_ptr(), salidas[1].as_mut_ptr(), salidas[2].as_mut_ptr())
                };
                let ms = t.elapsed().as_secs_f64() * 1e3;
                assert_eq!(r, 0);
                for (j, e) in esperadas.iter().enumerate() {
                    let distintos = e.iter().zip(&salidas[j]).filter(|(a, b)| a != b).count();
                    assert_eq!(distintos, 0, "{nombre} caso {k} variante {variante} salida {j}: {distintos} bytes distintos");
                }
                eprintln!("{nombre} caso {k} variante {variante}: idéntico ({ms:.1} ms en host)");
                total += 1;
            }
        }
    }
    assert!(total > 0, "no se encontraron casos en NY_DET_CASOS");
}
