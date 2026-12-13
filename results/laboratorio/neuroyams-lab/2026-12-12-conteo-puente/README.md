# Conteo en la ESP32-S3 desde la pestaña de Astra

La medición usa los fotogramas 0, 310 y 610 del video original de 1920×1080. La pestaña «Conteo de personas» ejecutó cada cuadro en los dos modos de envío. El firmware usó TFLM con ESP-NN y ejecutó ambos detectores en la placa.

| Detector | Personas en los cuadros 0, 310 y 610 | CRC de entrada idénticos | Mediana de tiempo total, envío reducido | Mediana de tiempo total, cuadro completo | Fotogramas/s con envío reducido | Fotogramas/s con cuadro completo |
|---|---:|---:|---:|---:|---:|---:|
| Swift-YOLO 192 | 1, 1, 3 | 3/3 | 591,090 ms | 7 980,782 ms | 1,6918 | 0,1253 |
| tinyengine detection | 5, 3, 9 | 3/3 | 526,599 ms | 8 002,480 ms | 1,8990 | 0,1250 |

En los seis pares de mediciones, el CRC32 de la entrada del modelo y los SHA-256 de las salidas coinciden exactamente entre modos. El RGB original también coincide en cada par. La mayor diferencia entre coordenadas y puntuaciones de las cajas fue 4,69×10⁻⁶ píxeles. Los conteos fueron idénticos.

El modo reducido envió 110 592 bytes por cuadro para Swift-YOLO y 61 440 bytes para tinyengine. El modo completo envió 6 220 800 bytes. Los tiempos totales incluyen reducción local cuando corresponde, transporte USB, inferencia y recepción del resultado. La tasa de fotogramas se calcula como 1000 / `total_host_ms`. La etiqueta FPS de la interfaz muestra la tasa de inferencia de la placa, sin el tiempo USB.

| Detector | Inferencia en placa, mediana | Preprocesado en placa, reducido | Preprocesado en placa, completo |
|---|---:|---:|---:|
| Swift-YOLO 192 | 441,979 ms | 8,235 ms | 8,090 ms |
| tinyengine detection | 154,805 ms | 240,114 ms | 1 231,508 ms |

La pestaña cargó el video de 620 cuadros. Las doce capturas `gui-0.png`, `gui-310.png` y `gui-610.png` muestran los conteos en los dos modos por detector. Cada directorio incluye `verificacion-gui.json` con el texto visible, las métricas de placa, el CRC de entrada y la ruta del registro de Astra.

## Reproducción continua de los 620 cuadros

La GUI procesó consecutivamente todos los cuadros en modo reducido. No hubo cuadros omitidos ni repetidos. La tasa de reproducción incluye la lectura del video, la reducción local, el envío USB, la inferencia, la respuesta y la actualización de la interfaz. La tasa basada en la suma del tiempo por solicitud excluye los intervalos de lectura y presentación.

| Detector | Cuadros | Tiempo de reproducción GUI | Cuadros/s en GUI | Cuadros/s por suma de solicitudes | Mediana total por solicitud |
|---|---:|---:|---:|---:|---:|
| Swift-YOLO 192 | 620/620 | 523,177 s | 1,1851 | 1,6920 | 591,006 ms |
| tinyengine detection | 620/620 | 482,735 s | 1,2844 | 1,9023 | 527,732 ms |

El tiempo de Swift-YOLO usa un intervalo conservador desde el inicio del proceso de la GUI hasta la escritura del resultado final, por un defecto del cronómetro interno que ya fue corregido en `medir_gui_conteo_continuo.py`. Ese intervalo incluye el arranque y cierre de la aplicación; por eso su tasa representa un límite inferior. La fuente de tiempo queda registrada en `continuo-swift-reducido/tiempo-proceso.json`. tinyengine registró el intervalo dentro de la GUI. La corrección del cronómetro aplica en ejecuciones nuevas.

Distribución de conteos por fotograma en la secuencia completa:

| Personas detectadas | Swift-YOLO: cuadros | tinyengine: cuadros |
|---:|---:|---:|
| 1 | 86 | 8 |
| 2 | 184 | 10 |
| 3 | 286 | 22 |
| 4 | 57 | 46 |
| 5 | 7 | 84 |
| 6 | 0 | 136 |
| 7 | 0 | 134 |
| 8 | 0 | 101 |
| 9 | 0 | 69 |
| 10 | 0 | 10 |

Estos histogramas son conteos producidos por los modelos; el video no tiene aquí etiquetas completas para calcular exactitud. Los datos por cuadro están en `continuo-*/continuo.json`. La interfaz fue operada por el verificador de Astra con OpenCV 4.10 y PySide6 6.8. El conteo continuo usa el firmware detector C++ con TFLM y ESP-NN; no prueba equivalencia con una implementación Rust.

## Procedencia

- Placa ESP32-S3 identificada por COM12 y número de serie USB `AC:27:6E:AA:E9:1C`.
- Modelos verificados por identidad del firmware. Swift-YOLO `4bb86d233a2e5765e138972c2698cce46c27be0c076c94c81799ffb5f373b108` y tinyengine `ae2bf7c4d5a68def47db4c8181c051ad30d1d97ec7573555fd753faebe38ef53`.
- Imagen detector usada `D:\nyb\detusb\tflm_esp_nn_arena.bin`, SHA-256 `44A4FC9B3EC563EE4020D5D59F46F2F38CA27233176168D05F0BA16175394D19`.
- La compilación limpia de comprobación desde `CLAUDE1-MEDICION` terminó correctamente, con SHA-256 `FB3618B5EB8D0B2392781037AC0AB092C2161430384C91129136468186F6357A`. Difiere del binario usado en la placa; la imagen recién compilada no se flasheó y no se atribuye a ella ningún resultado. Configuración y procedencia: `compilacion-reproducible.json`.
- Firmware reportó el origen `8ea0d7dfe2cd-dirty`. La interfaz se ejecutó desde `31c4178a536476cbb73a7dc9c3c5bc7477c17232` con archivos de trabajo modificados por el procedimiento de prueba.
- Video SHA-256 `368ba670d4719844376521b9cd19efe28b314d17718486f0cc3781489d7c7555`.
- B3-v2 estaba presente antes de la prueba. La flash completa de 16 MB se leyó antes y después. La restauración final coincidió con el respaldo de referencia, SHA-256 `E27B6BD24290B574B41281218479B3A5E9E13B5F1E80B63AB0EB0CA83532FB5C`.
- `restauracion-b3-v2.txt` conserva el estado verificado. Los registros completos de esptool están en `D:\investigacion\NEUROYAMS-LAB\tmp-det-medicion\gui-20261212-201515`; el script comparó la lectura completa posterior con el SHA-256 de referencia antes de borrar el archivo temporal.

## Reproducción

Desde la raíz de este worktree, con la placa conectada, el firmware detector compilado y la GUI Python del repositorio padre:

```powershell
.\scripts\vision\medir_conteo_placa.ps1 -Build D:\nyb\detusb
& ..\.lab-venv\Scripts\python.exe .\scripts\vision\comparar_envios_conteo.py `
  .\results\laboratorio\neuroyams-lab\2026-12-12-conteo-puente
```

El procedimiento guarda los registros GUI y capturas, valida que la flash inicial coincida con B3-v2 y restaura y vuelve a verificar B3-v2 incluso si falla una de las cuatro ejecuciones. `comparacion-envio.csv` contiene una fila por detector y cuadro. `resumen-envio.json` contiene los conteos agregados y las tasas medianas.
