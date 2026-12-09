//! PT1.4, prueba 4 de la §9: 3 x 500 imágenes de Wake Vision (protocolo `zoo`), salida idéntica a `BUILTIN_REF`.
//! Las imágenes viven fuera del repositorio (`NY_FIXTURES_WV`, generadas por `scripts/fase2/oraculo_builtin_ref.py`)
//! y se identifican solo por su número y el SHA-256 de su tensor: no se imprime ningún nombre de archivo.
//! Ejecutar con: `cargo test --release --test wake_vision -- --ignored --nocapture`.
mod comun;
use comun::*;

#[test]
#[ignore = "requiere NY_FIXTURES_WV (500 imágenes de Wake Vision fuera del repositorio)"]
fn wake_vision_3x500_identicas() {
    let dir = std::env::var("NY_FIXTURES_WV").expect("defina NY_FIXTURES_WV con las fixtures de Wake Vision");
    let resumen: serde_json::Value =
        serde_json::from_slice(&std::fs::read(dir_fixtures_repo().join("wake-vision-resumen.json")).unwrap()).unwrap();
    let n_esperado = resumen["N"].as_u64().unwrap() as usize;
    let mut total = 0;
    for nombre in NOMBRES {
        let m = modelo(nombre);
        let indice = std::fs::read_to_string(format!("{dir}/{nombre}/indice.csv")).unwrap();
        let filas: Vec<Vec<&str>> = indice.lines().skip(1).map(|l| l.split(',').collect()).collect();
        assert_eq!(filas.len(), n_esperado, "{nombre}: número de imágenes");
        let mut arena = Arena::nueva();
        let (e, s) = (m.info.entrada, m.info.salida);
        let (mut identicas, mut aciertos) = (0usize, 0usize);
        for (n, fila) in filas.iter().enumerate() {
            let base = format!("{dir}/{nombre}/{n:03}");
            let entrada = std::fs::read(format!("{base}/entrada.bin")).unwrap();
            let salida_ref = std::fs::read(format!("{base}/salida.bin")).unwrap();
            assert_eq!(sha_hex(&entrada), fila[1], "{nombre} #{n}: SHA de la entrada");
            assert_eq!(sha_hex(&salida_ref), fila[3], "{nombre} #{n}: SHA de la salida de referencia");
            let a = arena.bytes();
            a[e.ini as usize..(e.ini + e.len) as usize].copy_from_slice(&entrada);
            (m.invocar)(a);
            let obtenida = &a[s.ini as usize..(s.ini + s.len) as usize];
            if obtenida != &salida_ref[..] {
                panic!("{nombre} #{n}: salida distinta de BUILTIN_REF: {}", informe_discrepancia(&salida_ref, obtenida));
            }
            identicas += 1;
            let etiqueta: usize = fila[2].parse().unwrap();
            let pred = if obtenida[1] > obtenida[0] { 1 } else { 0 }; // argmax; empate -> clase 0, como numpy
            aciertos += (pred == etiqueta) as usize;
        }
        let esperado = resumen["acierto_builtin_ref"][nombre]["aciertos"].as_u64().unwrap() as usize;
        assert_eq!(aciertos, esperado, "{nombre}: aciertos distintos de los de BUILTIN_REF");
        println!("{nombre}: {identicas}/{} salidas idénticas; aciertos {aciertos}/{} (BUILTIN_REF: {esperado})", filas.len(), filas.len());
        total += identicas;
    }
    assert_eq!(total, 3 * n_esperado);
    println!("wake vision: {total} inferencias idénticas bit a bit");
}
