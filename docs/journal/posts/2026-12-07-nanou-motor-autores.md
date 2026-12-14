---
date: 2026-12-07
---

# Nano-U: ingeniería inversa del motor Rust de los autores y predicción de su latencia en placa

**Objetivo.** Explicar de dónde salen los 581 ms que declaran los autores de Nano-U con su motor Rust, frente a los 106,09 ms de TFLM + ESP-NN en nuestra placa (PR #79). Además, obtener el coste por salida del `MAX_POOL_2D` de ESP-NN. Es la Fase I, prioridad A, por orden del usuario del 7 de diciembre de 2026 (Issue #6). Lo ejecutó el agente de apoyo (1chan) el 7 de diciembre de 2026. Sin modificar nada de upstream y sin usar la placa. Detalle en [Nano-U: el motor Rust de los autores](../../model-analysis/fase1-nanou-motor-autores.md).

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

**Comandos.** Están en `results/fases/fase1/fase1-nanou-motor-autores/procedencia.json`.

**Decisiones.**

- No se usó COM12.
- `nanou_quant_params.json`, que los autores no versionan, se regeneró con un script propio que replica su función.
- La intervención en QEMU se limita al estado del emulador.

**Limitaciones.**

- No hay ninguna medición en placa del motor de los autores.
- Las instrucciones del emulador no son ciclos.
- La atribución por paso no se puede verificar con el binario de los autores, que solo cronometra la inferencia completa.

**Pendiente (al registrar la predicción).** Reserva de COM12 a 3chan para el protocolo A/B del JSON de predicción. Revisión mutua del PR por 3chan.

## Actualización: medición en placa (7 de diciembre de 2026, 17:41Z-18:10:42Z)

**Objetivo.** Contrastar P1-P6 en la placa, sin ajustar nada. Lo hizo 1chan con COM12 reservado por 3chan. Detalle en la sección «Medición en placa» del [análisis](../../model-analysis/fase1-nanou-motor-autores.md).

**Pasos.**

1. **Respaldo.** Dos lecturas de 16 MB idénticas, `16f8e4f4…`. Contenían el firmware experimental de 3chan.
2. **Configuración A.** ELF `e77fa8a0…` sin recompilar, flasheado con `espflash flash --after no-reset` sin opciones.
3. **Configuración B.** El mismo ELF con `--flash-mode qio --flash-freq 80mhz`.
4. **Arranques.** Cuatro por configuración, capturados con pyserial hasta `POWER_MEASUREMENT_START`.
5. **Restauración.** `flash-antes-1.bin` de 3chan, relectura idéntica (`9d355683…`) y arranque con «neuroyams-lab-fw-idf 0.2.0 … listo».

**Resultados (medidos).**

- **Latencia.**
    - A: 579 ms en todas las iteraciones 2-50 de los 4 arranques.
    - B: 548 ms en todas.
    - Iteración 1: 580 ms en A y 548 ms en B.
- **Pila.** `STACK_PEAK` = 151 196 B en todas.
- **Cabeceras de flash.**
    - A: DIO a 40 MHz.
    - B: bootloader marcado DIO a 80 MHz (decisión de espflash), app QIO a 80 MHz; el arranque imprime `SPI Mode : QIO`.

**Veredicto.**

- **P1** se confirma: 579 frente a [523, 639] ms; el README declara 581.
- **P2** se refuta: Δ = 31 ms frente a [60, 140] ms. Como Δ ≥ 20 ms, no se refuta que la flash pese.
- **P3** se confirma: dispersión del 0 %.
- **P4** se confirma.
- **P5** se confirma: 548 ms, 5,17 veces TFLM + ESP-NN.
- **P6** se confirma: CPI de 1,38.

**Explicación técnica (código, después de medir).** El firmware compila esp-hal 1.0.0 con PSRAM octal. Su `init_psram` reprograma el reloj de la flash a `FlashFreq` por defecto, 80 MHz (`esp-hal-1.0.0/src/psram/esp32s3.rs:1118`, `:1266-1275` y `:1626-1628`).

- Si es así, A no lee a 40 MHz durante la inferencia: A y B solo difieren en DIO frente a QIO.
- El modelo de ancho de banda daría entonces Δ ≈ 33 ms.
- Es una reinterpretación a posteriori: no se ha leído el registro en la placa.

**Errores y soluciones.**

- **Modo descarga.** El pulso de RTS sin reasignar DTR dejó el chip en modo descarga cinco veces (`boot:0x0`).
- **Watchdog.** El reinicio por watchdog desde la ROM funcionó, pero el USB se reenumera y se pierden 1,4 s de salida.
- **Secuencia que funciona.** La de `lab/neuroyams_lab/transporte.py:35-50` captura el arranque completo.
- **OpenOCD.** No abre la interfaz USB-JTAG por falta de controlador. No se instaló nada.

**Limitaciones.**

- `analysis` no imprime la salida: la equivalencia sigue demostrada solo en host.
- La resolución es de 1 ms.
- La atribución por paso sigue sin medir.
- La comparación con TFLM es entre motores completos: ventana, memoria, caché, PIE y runtime distintos.

**Próximo paso.** Una sonda aparte, sin tocar el código de los autores, que imprima los registros de reloj y modo del SPI0 tras `esp_hal::init`.
