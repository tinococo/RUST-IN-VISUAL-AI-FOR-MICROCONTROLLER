# Procedencia de las fixtures de registros NY,1

Son registros originales sin modificar, copiados byte a byte con `git show` desde el commit
`956d0208ff95` (rama `investigacion/mcu-arena-tflm-esp32s3`, PR #68 de 1chan). Git no debe convertir
sus finales de línea (`.gitattributes`: `-text`).

| Archivo | Ruta de origen | Commit | Tamaño | SHA-256 |
|---|---|---|---|---|
| `placa-espnn__2026-12-06-pyserial-sin-reinicio.txt` | `results/runtime/mcu-arena-tflm-esp32s3/registros/placa-espnn__2026-12-06-pyserial-sin-reinicio.txt` | `956d0208ff95` | 77 716 B | `8cb7a61b19e516c8360043edbafaea0da358ddba99439434c20d829035e2e326` |
| `placa-espnn__2026-12-06-reinicio-espflash-monitor.txt` | `results/runtime/mcu-arena-tflm-esp32s3/registros/placa-espnn__2026-12-06-reinicio-espflash-monitor.txt` | `956d0208ff95` | 83 547 B | `f1fedd6145242836b6b72347c4cee7a978af425783af69669cd9197a67d24f36` |
| `qemu-espnn__2026-12-06.txt` | `results/runtime/mcu-arena-tflm-esp32s3/registros/qemu-espnn__2026-12-06.txt` | `956d0208ff95` | 15 774 B | `4e84ee090f84d0a6975c988f15d49f5498d911fdc73afad18e75159c039c63bb` |
