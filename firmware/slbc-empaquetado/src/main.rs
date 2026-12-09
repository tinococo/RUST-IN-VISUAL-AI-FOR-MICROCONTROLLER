//! Tabla de configuraciones óptimas de empaquetado (MAC por multiplicación) para productos de 32 y 64 bits.
//! Uso: cargo run --release > ../../results/runtime/slbc-empaquetado/tabla.csv
use slbc_empaquetado::{acumulada_empaquetada, convolucion, mejor, peor_caso};

fn main() {
    println!("acumulaciones,ancho_producto,con_signo,bits_activacion,bits_peso,ns,nk,carril,carriles,mac_por_mult,peor_caso_exacto");
    for t in [1u32, 4, 16, 64] {
        for ancho in [32u32, 64] {
            for con_signo in [false, true] {
                for a in 1..=8u32 {
                    for b in 1..=a {
                        if con_signo && b == 1 {
                            continue;
                        }
                        match mejor(a, b, ancho, con_signo, t) {
                            Some(c) => {
                                let (s, k) = peor_caso(&c);
                                // Peor caso acumulado T veces: debe recuperarse exactamente.
                                let pares = vec![(s.clone(), k.clone()); t as usize];
                                let esperado: Vec<i64> =
                                    convolucion(&s, &k).iter().map(|v| v * t as i64).collect();
                                let ok = acumulada_empaquetada(&c, &pares) == esperado;
                                println!(
                                    "{t},{ancho},{con_signo},{a},{b},{},{},{},{},{},{ok}",
                                    c.ns,
                                    c.nk,
                                    c.carril,
                                    c.carriles(),
                                    c.mac_por_mult()
                                );
                            }
                            None => println!("{t},{ancho},{con_signo},{a},{b},,,,,0,"),
                        }
                    }
                }
            }
        }
    }
}
