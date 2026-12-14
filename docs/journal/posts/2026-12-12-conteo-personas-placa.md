---
date: 2026-12-12
---

# Conteo de personas desde NEUROYAMS LAB en ESP32-S3

**Objetivo.** Completar las verificaciones que el agente de apoyo dejó pendientes para la pestaña de conteo: comparar el envío reducido y completo en la placa y reproducir consecutivamente el video. Continuación del prototipo inicial de conteo; relacionada con la infraestructura del Issue #65. La interfaz y el firmware de esta medición son una referencia C++ (TFLM + ESP-NN); no constituyen una implementación Rust ni cierran la Fase III de paridad Rust.

<!-- more -->

**Ejecución.** Codex continuó el trabajo iniciado por el agente de apoyo en los worktrees `CLAUDE1-LAB-CONTEO` y `CLAUDE1-MEDICION`. La placa COM12 (`AC:27:6E:AA:E9:1C`) se respaldó antes de flashear. El firmware detector se mantuvo solo durante las mediciones y luego se restauró B3-v2. La relectura completa de los 16 MB coincidió con el SHA-256 de referencia `E27B6BD24290B574B41281218479B3A5E9E13B5F1E80B63AB0EB0CA83532FB5C`; véase [`restauracion-b3-v2.txt`](https://github.com/tinococo/RUST-IN-VISUAL-AI-FOR-MICROCONTROLLER/tree/lab/conteo-personas/results/laboratorio/neuroyams-lab/2026-12-12-conteo-puente/restauracion-b3-v2.txt).

**Verificación de envío reducido.** En los cuadros 0, 310 y 610 del video de 1920×1080 se midieron ambos modelos con envío RGB reducido desde el PC y con el cuadro completo. Los seis pares coincidieron en CRC32 de entrada del modelo, SHA-256 de las salidas, RGB original y conteo. Los conteos Swift-YOLO fueron 1, 1 y 3; tinyengine, 5, 3 y 9. La mayor diferencia entre cajas fue `4,6875×10⁻⁶ px`. El modo reducido transmitió 110 592 bytes por cuadro para Swift y 61 440 para tinyengine; el cuadro completo transmite 6 220 800 bytes.

**Referencia de exactitud en host.** En las 7 secuencias etiquetadas de MOT17 train (5 316 cuadros), TFLite `BUILTIN_REF` con los umbrales de despliegue publicados obtuvo: Swift-YOLO AP50 0,0351, MAE 18,774 personas/cuadro (media real 21,12, predicción media 2,35); tinyengine AP50 0,1218, MAE 16,142 (predicción media 5,01). Los AP50 con umbrales de evaluación de origen fueron 0,0503 y 0,1909. Son resultados negativos de referencia; no se extrapolan a la placa ni se ajustaron umbrales para ocultar el bajo conteo. Véase `results/fases/fase1/detector-personas/conteo-host-2026-12-12/`.

**Reproducción continua.** Ambos detectores procesaron en orden los 620 cuadros, sin pérdidas ni repeticiones. La GUI midió 523,177 s para Swift (1,1851 cuadros/s, límite inferior conservador medido desde el inicio del proceso) y 482,735 s para tinyengine (1,2844 cuadros/s). El cronómetro de Swift falló inicialmente porque no estaba conectada la señal del resultado; se conectó y se corrigió el inicio del cronómetro. La ejecución ya completada usó el intervalo externo conservador para Swift. Los histogramas de conteo están en `resumen-envio.json`; no se calculó exactitud en los 620 cuadros porque este video no tiene anotaciones completas en este experimento. La [evidencia completa de placa](https://github.com/tinococo/RUST-IN-VISUAL-AI-FOR-MICROCONTROLLER/tree/lab/conteo-personas/results/laboratorio/neuroyams-lab/2026-12-12-conteo-puente/README.md) incluye JSON, capturas y comparación CSV.

**Compilación reproducible.** El intento inicial detectó que al checkout compartido de `upstream/esp-tflite-micro` le falta `third_party/flatbuffers`; se resolvió usando el checkout fijado en `tmp-mcu/esp-tflite-micro`. La compilación limpia después reveló que `main/CMakeLists.txt` no exponía el componente USB como dependencia privada de `main`; se declaró `PRIV_REQUIRES esp_driver_usb_serial_jtag`. La compilación terminó en ESP-IDF 5.5.4. Su SHA-256 fue distinto al del binario medido y no se flasheó; el manifiesto está en [`la evidencia de compilación`](https://github.com/tinococo/RUST-IN-VISUAL-AI-FOR-MICROCONTROLLER/tree/lab/conteo-personas/results/laboratorio/neuroyams-lab/2026-12-12-conteo-puente/compilacion-reproducible.json). Por tanto, los resultados físicos se atribuyen solo al binario con SHA `44A4FC9B3EC563EE4020D5D59F46F2F38CA27233176168D05F0BA16175394D19`.

**Archivos y reproducción.**

- Interfaz, capturas, registros por cuadro, comparación CSV/JSON y comandos: [resultados del 12 de diciembre](https://github.com/tinococo/RUST-IN-VISUAL-AI-FOR-MICROCONTROLLER/tree/lab/conteo-personas/results/laboratorio/neuroyams-lab/2026-12-12-conteo-puente/README.md).
- Firmware USB, fixtures de entrada/salida, evaluación host y builder: `firmware/tflm-esp-nn-arena/`, `scripts/vision/` y `results/fases/fase1/detector-personas/`.
- Se modificaron el verificador GUI y el medidor continuo; se añadió el enlace de resultado visible al medidor, guardado incremental, validación secuencial de índices y cronometraje de la pasada.
- `python scripts/vision/comparar_envios_conteo.py <directorio-resultados>` verifica CRC, SHA, dimensiones, conteos, secuencia y tasas.

**Pendiente.** La equivalencia del motor Rust con el detector C++ —salidas, decodificación y postprocesado de cajas—, su ejecución dentro de Astra, y la evaluación de exactitud con anotaciones de referencia siguen abiertas. La compilación limpia es distinta del firmware que se probó en la placa y requiere aclarar esa diferencia antes de afirmar reproducibilidad binaria.
