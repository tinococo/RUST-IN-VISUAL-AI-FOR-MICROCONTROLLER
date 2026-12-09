# Validación en placa de los modelos de prioridad A (2026-12-07)

**Objetivo:** comprobar en el ESP32-S3, a través del protocolo USB v1 del LAB, que el firmware del PR #85 ejecuta los 11 modelos de prioridad A con salidas idénticas bit a bit a las de referencia. Ese firmware lleva TFLM + ESP-NN con 14 modelos embebidos. La validación también cubre los 3 modelos de control.

## Procedimiento

1. **Compilación** con `herramientas/compilar.ps1`.
    - Binario: `neuroyams_lab_fw_idf.bin`, SHA-256 `966ee59b…2b90`.
    - Tabla de particiones con `factory` de 0x600000.
2. **Respaldo de la flash.** Dos lecturas completas de 16 MB con `espflash read-flash`, con SHA-256 idénticos `9d355683…97f1`. Es la imagen de referencia anterior del LAB. Los respaldos están fuera del repositorio, en `respaldos-flash/2026-12-07-lab-modelos-a/`.
3. **Flasheo** con `esptool write_flash "@flash_args"` del bootloader, la tabla de particiones y la aplicación. El hash se verificó en las tres regiones.
4. **Validación** con `python -m neuroyams_lab.validacion_tensores --puerto COM12 --salida <dir> --nanou-tensores <tensores-tinyagri-test> --repeticiones 5`.
    - **Wake Vision y ColabNAS:** los 8 casos de `results/fases/fase1/fase1-3chan-placa/tensores/<modelo>/` (aleatorios y extremos), con SHA comprobado contra `SHA256SUMS`.
    - **Nano-U TinyAgri:** las 181 imágenes de test, comparadas con la salida `BUILTIN_REF` del host.
    - **Controles:** entrada de ceros, comparada con TFLite `BUILTIN_REF` en el host.
5. **Nueva imagen de referencia del LAB:** se releyó la flash tras validar y su SHA-256 es `941c0775…28a8`.

Los SHA completos están en `results/laboratorio/neuroyams-lab/2026-12-07-validacion-modelos-a/SHA256SUMS`.

## Resultado (medido)

**Los 13 modelos con referencia dan salidas idénticas bit a bit**: 0 bytes distintos y el SHA-256 de cada modelo embebido coincide con su contrato. `nanou-botanicgarden` está embebido pero no tiene tensores de referencia, así que no se validó.

| Modelo | Casos idénticos | Arena (B) | Ciclos de `Invoke()`, mediana de 5 | PR #79 (mediana) | Diferencia |
|---|---:|---:|---:|---:|---:|
| colabnas-k2-c3 | 8/8 | 18 188 | 945 248 | 941 905 | +0,4 % |
| colabnas-k4-c5 | 8/8 | 31 260 | 1 204 531 | 1 193 466 | +0,9 % |
| colabnas-k8-c5 | 8/8 | 49 660 | 1 720 302 | 1 709 843 | +0,6 % |
| wv-anas-benalla | 8/8 | 53 484 | 4 447 103 | 4 366 112 | +1,9 % |
| wv-apighetti | 8/8 | 48 444 | 10 405 153 | 10 392 669 | +0,1 % |
| wv-benx13 | 8/8 | 107 612 | 7 255 837 | 7 223 118 | +0,5 % |
| wv-mohammad-hallaq | 8/8 | 133 372 | 13 073 575 | 13 061 084 | +0,1 % |
| wv-samy | 8/8 | 77 356 | 3 408 387 | 3 418 163 | −0,3 % |
| wv-ymac | 8/8 | 34 092 | 5 299 143 | 5 277 969 | +0,4 % |
| nanou-tinyagri | 181/181 | 161 756 | 25 460 459 | — | — |
| mcunet-in0 | 1/1 | 164 044 | 13 029 730 | — | — |
| micronets-vww2-oficial | 1/1 | 107 420 | 12 708 624 | — | — |
| person-detect-tflm | 1/1 | 101 020 | 8 407 504 | — | — |

- La arena coincide exactamente con la que midió el firmware del PR #79.
- Los ciclos de `Invoke()` quedan entre −0,3 % y +1,9 % de los de ese firmware. Son firmwares distintos (sesión USB, tareas de FreeRTOS y disposición de la flash), así que no se espera que coincidan exactamente.

Archivos: `results/laboratorio/neuroyams-lab/2026-12-07-validacion-modelos-a/`, con `validacion-tensores.csv` (por caso), `resumen.csv` (por modelo) y `procedencia.json`.

## Limitaciones

- Son 5 repeticiones por modelo, después de la validación. No se ha medido la variabilidad entre arranques.
- Las entradas de Wake Vision y ColabNAS son sintéticas: aleatorias y extremos. La exactitud con imágenes reales es la del PR #84 (`BUILTIN_REF`), cuya aritmética reproduce la placa.
- El modo continuo con webcam real sobre la placa no se ha ejercitado en esta validación.
