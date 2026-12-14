# Rust optimizado v5, arranque 2

Mismo firmware que `2026-12-14-v5-arranque1` (B3, commit `e8a84f0`), después de reiniciar la placa con el watchdog. Las salidas son idénticas bit a bit en los tres modelos y los dos motores.

Las medianas coinciden con las del arranque 1 con menos de 0,01 % de diferencia:

| Modelo | C++ | Rust |
|---|---:|---:|
| colabnas-k2-c3 | 0,949547 M | 0,893721 M |
| wv-anas-benalla | 4,416655 M | 4,278047 M |
| wv-benx13 | 7,237638 M | 2,928164 M |

El análisis está en el README del arranque 1.
