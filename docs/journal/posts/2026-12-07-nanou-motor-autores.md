---
date: 2026-12-07
---

# Nano-U: ingeniería inversa del motor Rust de los autores y predicción de su latencia en placa

**Objetivo.** Explicar de dónde salen los 581 ms que declaran los autores de Nano-U con su motor Rust, frente a los 106,09 ms de TFLM + ESP-NN en nuestra placa (PR #79). Además, obtener el coste por salida del `MAX_POOL_2D` de ESP-NN. Es la Fase I, prioridad A, por orden del usuario del 7 de diciembre de 2026 (Issue #6). Lo ejecutó Claude Code (1chan) el 7 de diciembre de 2026. Sin modificar nada de upstream y sin usar la placa. Detalle en [Nano-U: el motor Rust de los autores](../../model-analysis/fase1-nanou-motor-autores.md).

<!-- more -->

**Hecho.**

- **Motor.** Es `federico-pizz/microflow-rs@a468308` (rama `buffer-reuse`), con licencia MIT OR Apache-2.0. Se clonó fuera del repositorio con el commit fijado por el `Cargo.lock` de Nano-U `db997ca`. Los 581 ms aparecen en el README desde `b9a25d8`, que adopta esa rama. El README no declara ni el binario ni la flash.
- **Ingeniería inversa.**
    - Una macro de procedimiento genera en compilación una función por operador y alterna dos búferes en la pila.
    - Pesos y constantes van en flash.
    - Recuantización entera con doble redondeo, igual que `BUILTIN_REF`.
    - Sin SIMD.
- **Equivalencia en host.** El motor sin modificar da 181 de 181 salidas de TinyAgri idénticas a `BUILTIN_REF`.
- **Compilación para ESP32-S3.** Compila tal cual con la toolchain `esp` instalada.
- **Desensamblado.**
    - 34 copias por inferencia de 38 412 B de búferes a cero desde flash (1,306 MB).
    - Una `__divsf3` por elemento en los cierres compartidos (trazada en uno; inferida en los demás).
    - Pesos plegados como inmediatos en las capas de tipo único.
- **Emulador.** En QEMU, con `CPENABLE` puesto desde gdb, la inferencia termina con 95,33 M instrucciones según ICOUNT (no son ciclos). Las depthwise suman el 75 %. En las CONV 1x1 de los pasos 2, 7 y 35 el motor ejecuta menos instrucciones que ciclos consume ESP-NN (`1x1_fallback`).
- **Predicción refutable.** Se registró en el commit `43164ae`, antes de medir. P1: 523-639 ms tal cual. P2: entre 60 y 140 ms menos con la flash QIO a 80 MHz. P3-P6 cubren la dispersión, la pila, la cota frente a TFLM y el CPI.
- **`MAX_POOL_2D` de ESP-NN.** Cuesta de 18 a 40 instrucciones de la hoja SIMD por píxel y de 5,7 a 7,9 ciclos por elemento en la placa. Suma el 0,21 % de `Invoke()`, coherente con el perfil `56868ce`.

**Comandos.** Están en `results/fase1-nanou-motor-autores/procedencia.json`.

**Decisiones.**

- No se usó COM12.
- `nanou_quant_params.json`, que los autores no versionan, se regeneró con un script propio que replica su función.
- La intervención en QEMU se limita al estado del emulador.

**Limitaciones.**

- No hay ninguna medición en placa del motor de los autores.
- Las instrucciones del emulador no son ciclos.
- La atribución por paso no se puede verificar con el binario de los autores, que solo cronometra la inferencia completa.

**Pendiente.** Reserva de COM12 a 3chan para el protocolo A/B del JSON de predicción. Revisión mutua del PR por 3chan.
