# F4: los 96 casos de referencia a través de NEUROYAMS LAB (2026-12-06, 3chan)

- **Protocolo:** el de 1chan, `docs/model-analysis/protocolo-experimentos-fisicos.md` §4.4 (commit `6363783`, PR #71).
- **Comando:** `python -m neuroyams_lab.validacion_f4 --puerto COM12 --tensores <CLAUDE1-WORKSPACE>/results/protocolos/protocolo-experimentos-fisicos/tensores --salida <dir>`, con 3 inferencias por caso y 2 ciclos separados por un reinicio por RTS.
- **Firmware:** `neuroyams-lab-fw-idf` 0.2.0, binario `a0335f41…`.
- **Ejecución:** de 20:43:26 a 20:44:04 UTC.

**Resultado:** H4 aceptada.

- 576/576 inferencias idénticas a `salida_tflite.bin`.
- Los 18 lotes coinciden con `procedencia.json` y con F1.
- 0 errores de CRC, 0 tramas perdidas, 0 timeouts y 0 reintentos.

**Archivos:**

| Archivo | Contenido |
|---|---|
| `casos.csv` | Una fila por inferencia: ciclo, modelo, orden, caso, categoría, `identica`, `max_abs_dif`, SHA-256 del dispositivo y de la referencia, `argmax` y ciclos de `Invoke()` en modo observación. |
| `resumen.csv` | Una fila por ciclo y modelo: lotes, contadores del dispositivo y reintentos. |
| `manifiesto.json` | Identidad, reinicio (uptime antes y después), telemetría final y estadísticas del decodificador del host. |

**Primer intento (`20261206-r1`):** el ciclo 0 dio 288/288 inferencias idénticas, pero el reinicio por RTS no reinició el chip. La causa y la corrección están en `docs/lab/causa-fallo-usb.md` §5. No se guardaron archivos de ese intento.
