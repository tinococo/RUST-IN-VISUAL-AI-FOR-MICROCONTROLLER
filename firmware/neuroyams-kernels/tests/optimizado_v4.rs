//! v4: medición por etapas del DEPTHWISE (con el modelo de carriles en el host) y etapas del kernel.

use neuroyams_kernels::optimizado::carriles::Modelo;
use neuroyams_kernels::optimizado::perfil_dw::{self, CAPAS, VARIANTES};

fn reloj_falso() -> u32 {
    0
}

#[test]
fn perfil_dw_coincide_con_la_referencia_y_mide_todo() {
    let mut trabajo = vec![0u8; 160 * 1024];
    let mut medidas = Vec::new();
    let igual = perfil_dw::perfilar(&mut Modelo::default(), reloj_falso, &mut trabajo, 1, |m| medidas.push(m));
    assert_eq!(igual, Some(true), "v4 o v3 distinta de la referencia");
    assert_eq!(medidas.len(), CAPAS.len() * VARIANTES.len());
    let salidas: Vec<u32> = CAPAS.iter().map(|c| {
        let s = c.lado.div_ceil(c.stride);
        (s * s * c.canales) as u32
    }).collect();
    for (i, m) in medidas.iter().enumerate() {
        assert_eq!(m.salidas, salidas[i / VARIANTES.len()]);
    }
}

#[test]
fn perfil_dw_cabe_en_el_bufer_de_la_placa() {
    // El firmware de autoprueba reserva 160 KiB; con menos debe avisar (None) en vez de fallar.
    let mut poco = vec![0u8; 1024];
    assert_eq!(perfil_dw::perfilar(&mut Modelo::default(), reloj_falso, &mut poco, 1, |_| {}), None);
}
