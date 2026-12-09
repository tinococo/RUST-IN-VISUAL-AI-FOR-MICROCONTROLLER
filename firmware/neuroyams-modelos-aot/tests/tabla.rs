//! Comprobaciones mínimas de la tabla `MODELOS_EQUIVALENTE` (las pruebas bit a bit son del PT1.4).
//! Requiere `NY_AOT_DIR` al compilar.
use neuroyams_modelos_aot::MODELOS_EQUIVALENTE;

#[test]
fn tabla_con_tres_modelos_y_arenas_de_tflm() {
    let esperado = [("colabnas-k2-c3", 15008), ("wv-anas-benalla", 30016), ("wv-benx13", 45072)];
    assert_eq!(MODELOS_EQUIVALENTE.len(), 3);
    for (m, (nombre, arena)) in MODELOS_EQUIVALENTE.iter().zip(esperado) {
        assert_eq!(m.info.nombre, nombre);
        assert_eq!(m.info.variante, "equivalente");
        assert_eq!(m.info.arena_bytes, arena);
        assert_eq!(m.info.scratch_bytes, 0);
        assert!(m.info.entrada.ini % 16 == 0 && m.info.salida.ini % 16 == 0);
        assert!(m.info.entrada.ini + m.info.entrada.len <= m.info.arena_bytes);
        assert!(!m.info.operadores.is_empty());
    }
}

#[test]
#[should_panic(expected = "arena insuficiente")]
fn arena_corta_se_rechaza() {
    let mut pequena = [0u8; 16];
    (MODELOS_EQUIVALENTE[0].invocar)(&mut pequena);
}

#[repr(align(16))]
struct ArenaAlineada([u8; 65536]);

/// Humo: con entrada fija cada modelo se ejecuta sin pánicos y `invocar_perfil` avisa de todos los pasos.
#[test]
fn humo_invocar_e_invocar_perfil_dan_la_misma_salida() {
    struct Cuenta(u16, u16);
    impl neuroyams_modelos_aot::Perfil for Cuenta {
        fn inicio(&mut self, _p: u16) { self.0 += 1; }
        fn fin(&mut self, _p: u16) { self.1 += 1; }
    }
    for m in MODELOS_EQUIVALENTE.iter() {
        let (mut a, mut b) = (ArenaAlineada([0; 65536]), ArenaAlineada([0; 65536]));
        let e = m.info.entrada;
        for i in 0..e.len as usize {
            let v = (i * 7 % 256) as u8;
            a.0[e.ini as usize + i] = v;
            b.0[e.ini as usize + i] = v;
        }
        (m.invocar)(&mut a.0);
        let mut c = Cuenta(0, 0);
        (m.invocar_perfil)(&mut b.0, &mut c);
        assert_eq!((c.0 as usize, c.1 as usize), (m.info.operadores.len(), m.info.operadores.len()));
        let s = m.info.salida;
        let (s0, s1) = (s.ini as usize, (s.ini + s.len) as usize);
        assert_eq!(a.0[s0..s1], b.0[s0..s1]);
    }
}
