---
date: 2026-12-06
---

# Continuación de F2 y F3 en el ESP32-S3: núcleo, ANSI C, PSRAM, doble núcleo y memoria fuera de la arena

**Objetivo.** Medir en la placa las hipótesis que 1chan dejó pendientes en la §9.5 de [Arena de TFLM con ESP-NN en QEMU y ESP32-S3](../../model-analysis/mcu-arena-tflm-esp32s3.md): H2d, H2e, H2f, H2h y F3. Además, investigar sus tres hallazgos abiertos: el SOFTMAX lento con ESP-NN, la diferencia de ciclos entre 160 y 240 MHz y el reinicio inesperado sin ESP-NN (Issue #18).

1chan se quedó sin cuota y el usuario pidió a 3chan que continuara sus pruebas. Es trabajo de la Fase I (ingeniería inversa del runtime original). No se optimizó ni se modificó ningún modelo ni ningún runtime.

<!-- more -->

## Qué se hizo

1. **Firmware de 1chan, sin tocar su lógica de medición ni de comparación:**
    - variante `cpu1` (`b18f3af`);
    - captura con reinicio por RTS que llega al chip y con registro de desconexiones (`da1040b`);
    - opciones `NY_ARENA_PSRAM` y `NY_ESPNN_DOBLE_NUCLEO` y bloque F3 con líneas `HEAP` (`54db4d7`).
2. **Respaldo** de los 16 MB de flash (`9d355683…`, la imagen de NEUROYAMS LAB).
3. **Sesión en la placa:**
    - una base al inicio y otra al final, con el binario de 1chan;
    - un factor cada vez: núcleo 1, ANSI C, base con F3, arena en PSRAM y doble núcleo;
    - 3 arranques de 3 ciclos por configuración;
    - una captura larga sin ESP-NN.
4. **Restauración de la imagen del laboratorio** dos veces, verificada con relectura completa.
5. **Análisis:**
    - lectura del código de esp-nn para el SOFTMAX;
    - correlación de r(240/160 MHz) con los bytes de pesos por operador;
    - tamaños estáticos con `esp_idf_size`.

## Comandos principales

```bash
espflash read-flash --chip esp32s3 --port COM12 0 0x1000000 flash-antes.bin       # 9d355683…
.\herramientas\compilar.ps1 -Variante cpu1 -Build <dir> -Lotes <lotes> -Invocaciones 11 -F1Reps 3 -F1Ciclos 1 -PausaCicloMs 2000
.\herramientas\compilar.ps1 -Variante espnn -Build <dir> -ArenaPsram ...            # y -DobleNucleo
sesion2.sh <build> <etiqueta> <arranques> <ciclos_FIN> <segundos>                    # esptool write_flash + capturar_serie.py --reinicio
python scripts/vision/resumir_f1_f2.py; python scripts/vision/resumir_f3.py; python scripts/vision/resumir_sesion2.py
python scripts/vision/frecuencia_vs_pesos.py --lab <dir con upstream/>                # en .tflite-venv
espflash write-bin --chip esp32s3 --port COM12 0x0 flash-antes.bin                  # restauración, verificada por relectura
```

## Resultados (medidos en la placa)

| Factor | mcunet-in0 | micronets-vww2-oficial | person-detect-tflm | Predicción refutable |
|---|---:|---:|---:|---|
| Núcleo 1 (H2d) | ×0,99987 | ×0,99986 | ×0,99986 | ninguna: efecto no detectable, por debajo del de cambiar solo el binario |
| ANSI C (H2f) | ×7,82 | ×4,50 | ×12,67 | *head* = `arena_greedy_sin_scratch_B`: **se acepta** |
| Arena en PSRAM (H2e) | ×1,230 | ×1,054 | ×1,105 | arena igual al byte: **se acepta** |
| Doble núcleo (H2h) | ×0,910 | ×0,966 | ×0,816 | F1 192/192 y arena igual |

- **Controles.** La base repite **exactamente** las medianas de 1chan, medidas unas tres horas antes. La base final repite la inicial. En una comparación, cambiar solo el binario movió el total ≈ 0,03 % y cada operador ±1 %: un efecto de ese orden no se puede atribuir a un factor.
- **F1.** 192/192 por modelo en todas las configuraciones.
- **F3:**
    - **H3a se acepta:** construir el intérprete, `AllocateTensors()` y 11 `Invoke()` no reservan heap (0 B en 27 grupos).
    - Con doble núcleo, el *worker* de ESP-NN reserva 4 632 B internos más 37 060 B en PSRAM en la primera inferencia de mcunet-in0, aunque quedaban 61 719 B internos libres. Ese scratch en PSRAM confunde los tiempos de H2h (revisión de 1chan).
    - La pila usa ≈ 4,2 KB de 16 KB.
- **SOFTMAX lento.** `esp_nn_softmax_s8_esp32s3()` construye en cada llamada dos tablas de 256 exponenciales, aunque la fila tenga 2 elementos. Antes de medir se predijo que ANSI C costaría del orden de TFLM; costó 3 322 ciclos frente a 85 470 con ESP-NN optimizado.
- **160 frente a 240 MHz.** El cociente r crece con los bytes de pesos leídos de la flash por ciclo (Spearman 0,983, 0,753 y 0,933). Se mantiene con los pesos absolutos y dentro de las CONV_2D 1×1. Es una correlación, no una demostración.
- **Reinicio sin ESP-NN.** No se reprodujo en 1 259 s con una captura que no toca DTR ni RTS. La causa sigue sin identificar.

## Explicación técnica

- **Por qué hace falta un control del mismo código.** La instrumentación F3 está fuera del bucle de medición y aun así cambia los ciclos un 0,03 %. Lo más probable es que mueva el código y los datos en la caché, aunque no se demostró. Por eso H2e y H2h se comparan con la base con F3, y H2d y H2f con el binario de 1chan.
- **Reinicio por RTS.** usbser.sys solo envía `SET_CONTROL_LINE_STATE` cuando cambia DTR. Por eso la captura reasigna DTR tras cambiar RTS, como hace esptool, igual que se corrigió en NEUROYAMS LAB (PR #67). La ROM confirma el reinicio: `rst:0x15 (USB_UART_CHIP_RESET)`.

## Decisiones

- **Rama nueva desde `origin/main`.** El PR #68 ya estaba integrado, así que la rama parte de `54db4d7` e integra `origin/main`. Así conserva los commits con los que se compilaron las imágenes medidas, y el PR solo muestra cambios nuevos.
- **No se modificó esp-nn** ni ningún runtime: el SOFTMAX se documenta tal como se publica.

## Errores y soluciones

- **El borrado de un `diff` provisional eliminó también `diferencias-sesion2.txt`.** Se regeneró desde los `sdkconfig` de los builds.
- **Un primer intento de parche con un *heredoc*** convirtió los `\n` de las cadenas de Python en saltos de línea reales. Se corrigió a mano y se comprobó la sintaxis con `ast`.

## Evidencia

- `results/runtime/mcu-arena-tflm-esp32s3/f2/registros/{6..13}-*`, `f2/sesion2-*.csv`, `f2/frecuencia-vs-pesos.csv`, `f2/procedencia-sesion2.json` y `f2/sdkconfig/`.
- `results/runtime/mcu-arena-tflm-esp32s3/f3/`: `heap.csv`, `diferencias.csv`, `doble_nucleo.csv`, `tamano.csv` y `tamano/`.
- Respaldo fuera del repositorio: `respaldos-flash/2026-12-06-3chan-f2f3/`.

## Limitaciones y próximos pasos

- Los mecanismos de H2b, H2e y H2h siguen sin demostrar: faltan contadores de fallos de caché y el registro de la ruta de cada capa.
- La reserva exacta de los 37 060 B en PSRAM está sin verificar. El experimento de doble núcleo con la arena mínima queda propuesto para 1chan.
- Este trabajo vuelve a 1chan (Fase I), con el orden científico que fijó el usuario: no se optimiza nada hasta terminar el análisis y obtener la aprobación del equipo.
