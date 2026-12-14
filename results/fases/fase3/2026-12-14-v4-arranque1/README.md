# Rust optimizado v4 (recuantización intercalada) y perfil por etapas de la DEPTHWISE

Medido el 2026-12-14 en COM12 (`ac:27:6e:aa:e9:1c`):

- Firmware B3 compilado desde el commit `ef32eb9` (identidad sin «-dirty»), rama `optimizacion/recuantizacion-v3`.
- Arnés `scripts/fase2/arnes_fase3.py`, motores `tflm-esp-nn` y `rust-optimizado`, un arranque.
- Perfil por etapas: firmware `neuroyams-autoprueba-pie` del mismo commit, con CCOUNT y el mínimo de 20 ejecuciones (`perfil_dw_etapas.csv`).

## Equivalencia

- **Arnés:** en los tres modelos, los dos motores dieron 32/32 salidas sintéticas y 500/500 de Wake Vision **idénticas bit a bit** a BUILTIN_REF. El top-1 no cambia.
- **Autoprueba en la placa:** 12 000 casos (v1 y v2), 0 fallos. Huellas V1 `7520727d 52d50354 814d9b82 02727bd1`; V2 `ca309321 8dabf951 1ab4e135 9f1805f2`, iguales a las del host y a las de la sesión de la v3.
- **Perfil:** antes de medir, la v4 y la v3 dieron en la placa la salida de `referencia::depthwise` en las tres capas (`igual_referencia=1`).

## Latencia (`ciclos_motor`, mediana)

| Modelo | C++ (TFLM + ESP-NN) | Rust v2 | Rust v3 | **Rust v4** | v4 / C++ |
|---|---:|---:|---:|---:|---:|
| colabnas-k2-c3 | 0,943 M | 0,923 M | 0,883 M | **0,883 M** | 0,94 |
| wv-anas-benalla | 4,42 M | 7,09 M | 6,68 M | **6,55 M** | 1,48 |
| wv-benx13 | 7,24 M | 4,07 M | 3,78 M | **3,76 M** | 0,52 |

En wv-anas-benalla, las DEPTHWISE de Rust suman 3,89 M en la v2, 3,71 M en la v3 y **3,58 M** en la v4; las de C++, 1,94 M. Las CONV_2D de Rust siguen en 3,20 M; las de C++, 2,72 M.

## Perfil por etapas (ciclos por salida)

| Capa | Total v4 | Total v3 | Copia de filas | MAC + volcado | Desempaquetado | Recuantización v4 | Recuantización v3 |
|---|---:|---:|---:|---:|---:|---:|---:|
| p2, 25×25×24, paso 1 | 55,0 | 58,0 | 9,9 | 12,1 | 8,5 | 26,0 | 28,5 |
| p6, 25×25×24, paso 2 | 80,4 | 83,8 | 35,7 | 12,5 | 8,5 | 25,5 | 28,5 |
| p8, 13×13×48, paso 1 | 44,7 | 48,2 | 5,3 | 9,2 | 6,4 | 25,1 | 28,1 |

Las etapas sumadas dan el total con un 3 % de diferencia como mucho. El recorrido vacío cuesta menos de 0,5 ciclos por salida. Como referencia, C++ gasta entre 26 y 33 ciclos por salida en la capa DEPTHWISE completa (`por_paso.csv`).

## Lectura

- **La hipótesis de las esperas fue solo parcialmente correcta.** Intercalar dos salidas ahorra unos 3 ciclos por salida en la recuantización (un 10 %) y entre un 4 % y un 7 % en la capa.
- **La recuantización sigue siendo la etapa más cara**, con unos 25 ciclos por salida, el 45-55 % de la capa. El bucle en ensamblador hace unas 13 instrucciones por salida. El resto es el coste fijo de cada canal y tesela: el compilador vuelve a cargar desde la pila los parámetros y punteros (unas 45 instrucciones por canal, según el desensamblado), y con teselas de 8 píxeles o menos eso se reparte entre muy pocas salidas.
- **La copia de filas al anillo es lenta en el paso 2**: 35,7 ciclos por salida, el 44 % de la capa p6. Copia por columnas con comprobaciones escalares, unos 150-175 ciclos por columna de 24-48 bytes.
- **MAC + volcado y desempaquetado** cuestan 15-21 ciclos por salida juntos.

## Siguiente paso propuesto

1. Llevar todo el bucle de canales de la tesela a un solo `asm!`, con parámetros y punteros en memoria contigua, para quitar las recargas por canal. Usar `clamps` cuando la activación es (−128, 127) y teselas más largas.
2. Copiar las filas al anillo con cargas y escrituras de 128 bits cuando la fila es contigua.

## Placa

- Antes de flashear, la flash completa era B3-v2 (SHA-256 `e27b6bd2…32fb5c`).
- Al terminar se restauró B3-v2, la relectura completa dio el mismo SHA-256 y la placa responde con B3-v2.
- Los registros y la sesión del arnés (34 MB) están en `respaldos-flash/2026-12-14-v4-perfil/`.

## En NEUROYAMS LAB

La pestaña **«Evolución de Rust»** (`lab/neuroyams_lab/gui/panel_evolucion.py`) muestra estas cifras y las de la v2 y la v3: por modelo, C++ frente a cada versión de Rust, y el perfil por etapas de la DEPTHWISE. Lee los `resumen.csv` y `perfil_dw_etapas.csv` de estas carpetas y no usa la placa. Captura: `captura-lab-evolucion-rust.png`.
