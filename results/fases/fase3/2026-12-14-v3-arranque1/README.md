# Rust optimizado v3 (recuantización por tesela, Lema R2): medición en placa

Medido el 2026-12-14 en COM12 (`ac:27:6e:aa:e9:1c`) con el firmware B3 compilado desde el commit `cb7fdf1` y la rama `optimizacion/recuantizacion-v3`. El arnés es `scripts/fase2/arnes_fase3.py`, con los motores `tflm-esp-nn` y `rust-optimizado` y un solo arranque.

## Equivalencia

En los tres modelos, los dos motores dieron 32/32 salidas sintéticas y 500/500 de Wake Vision **idénticas bit a bit** a BUILTIN_REF.

Antes, la autoprueba en la placa ejecutó 12 000 casos (v1 y v2) con 0 fallos, y sus huellas V2 coinciden con las del host. El registro está fuera del repositorio, en `respaldos-flash/2026-12-13-recuant-v3/autoprueba-placa.txt`.

## Latencia (`ciclos_motor`, mediana)

| Modelo | C++ (TFLM + ESP-NN) | Rust v2 (2026-12-09) | **Rust v3** | v3 / C++ |
|---|---:|---:|---:|---:|
| colabnas-k2-c3 | 0,943 M | 0,923 M | **0,883 M** | 0,94 |
| wv-anas-benalla | 4,42 M | 7,09 M | **6,68 M** | 1,51 |
| wv-benx13 | 7,24 M | 4,07 M | **3,78 M** | 0,52 |

## Lectura

- La v3 mejora entre un 4 % y un 7 % frente a la v2 y no cambia ninguna salida.
- En wv-anas-benalla, las DEPTHWISE pasan de 3,89 M a 3,71 M ciclos. Las de C++ suman 1,95 M.
- **La recuantización no era el cuello de botella principal de la DW**: bajarla de 21 a 12 instrucciones por salida solo quitó un 5 %.
- El resto del tiempo de la DW (MAC sobre el anillo, volcado y desempaquetado de QACC, copia de filas) está sin atribuir. Hace falta medir por etapas dentro del kernel antes de seguir optimizando.

## Placa

- Antes de flashear, la flash completa era B3-v2 (SHA-256 `e27b6bd2…32fb5c`).
- Al terminar se restauró B3-v2 y la relectura completa dio el mismo SHA-256. Los registros, y la sesión USB del arnés (`sesion-arnes/`, 34 MB), están fuera del repositorio, en `respaldos-flash/2026-12-13-recuant-v3/`.
