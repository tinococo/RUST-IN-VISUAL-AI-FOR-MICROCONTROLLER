# Causa del fallo USB en ráfagas (2026-12-06, 3chan)

Análisis completo: `docs/lab/causa-fallo-usb.md`.

| Archivo | Contenido |
|---|---|
| `etapa1-prefijos-alterados.csv` | Los 2867 prefijos de 12 B que el firmware esp-hal tomó por consola en el diagnóstico de la etapa 1. Para cada uno: si aparece en lo transmitido o lo recibido por el host, el paquete USB reconocido por `clasificar_prefijo` (CRC16-USB), los bytes sobrescritos y el desplazamiento. **Origen:** la salida original del diagnóstico de la etapa 1, guardada a las 14:09 UTC entre los resultados de herramientas de la sesión de 3chan. Los archivos de diagnóstico de entonces eran temporales. |
| `idf/` | `experimento_usb` con `neuroyams-lab-fw-idf` 0.2.0 (binario `a0335f41…`), de 20:11:51 a 20:12:52 UTC: 7 condiciones × 6 rondas × 50 tramas de 16 384 B. |
| `esp-hal/` | El mismo experimento con `neuroyams-lab-fw` 0.1.0 (esp-hal 1.2.3, ELF compilado a las 17:33 UTC), de 20:32:56 a 20:33:58 UTC. |

Cada carpeta contiene:

- `rafagas.csv`: una fila por ráfaga;
- `resumen.csv`: una fila por condición;
- `manifiesto.json`: identidad del firmware, puerto, host, argumentos y orden de las condiciones.

**Flash durante la prueba con esp-hal:**

- **Respaldo:** previo a la prueba, de la Flash completa, con SHA-256 `9d3556834e7ee1537a7ec70d050f7723da60d8f7c6edf7a3bc5dbbd53ef097f1`.
- **Restauración:** con `espflash write-bin 0x0`.
- **Comprobación:** la relectura completa tiene el mismo SHA-256.
- **Archivos:** fuera del repositorio, en `NEUROYAMS-LAB/respaldos-flash/2026-12-06-3chan-usb/`.
