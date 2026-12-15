# NEUROYAMS LAB: nueva dirección, modelos y traspaso

Documento de traspaso redactado por 1chan el 2026-12-09 para que otro agente continúe sin perder contexto. Contiene el estado real, los modelos, las decisiones del usuario, lo que está hecho y lo pendiente, y los procedimientos imprescindibles. Las cifras llevan su tipo de evidencia: **[M-placa]** medido en el ESP32-S3, **[M-host]** medido en el PC, **[P]** demostrado, **[H]** hipótesis o predicción y **[publicado]** cifra de terceros.

## 1. Qué es NEUROYAMS y en qué fase está

Investigación sobre Visual TinyAI en el **ESP32-S3** (WROOM-1, 240 MHz, 512 KB de SRAM, 8 MB de PSRAM y 16 MB de flash, placa en **COM12**). El objetivo es comparar la implementación original en **C/C++ (TFLM + ESP-NN)** con implementaciones en **Rust** (equivalente y optimizada) y validarlas en **NEUROYAMS LAB**, la aplicación de escritorio y el firmware de laboratorio.

| Fase | Contenido | Estado |
|---|---|---|
| I | Ingeniería inversa de las arquitecturas de los 20 papers | Cerrada (PR #83, matriz comparativa) |
| II | Rust equivalente y optimizado, bit a bit iguales a TFLite `BUILTIN_REF` | **Completa** para 3 clasificadores (PR #88, en `main`) |
| III | Validación y comparación en el LAB y en la placa | **Completa** para los 3 clasificadores (PR #88). LAB rediseñado en el PR #89 |
| **Ampliación** | **Contar personas en video**: detectores | Fase I de selección hecha (PR #90). Faltan las Fases I (medición), II y III de los detectores |

Reglas obligatorias: ver `AGENTS.md`.

- Todo en español.
- No inventar resultados.
- Distinguir predicción, simulación y medición.
- Revisión mutua.
- `main` es la única rama permanente.
- **No integrar en `main`** sin el usuario.
- Respaldo y restauración de la flash en cada uso de la placa.
- Predicción refutable registrada **antes** de medir.

## 2. Dirección actual que pidió el usuario (2026-12-09)

Palabras del usuario, resumidas:

> «En NEUROYAMS LAB quiero que aparezcan 2 métricas: cuánto se demora con C++ y con Rust, y que se vea en un video la velocidad de ejecución de cada uno. No entiendo para qué hay como 5 imágenes. Yo solo quería ver cómo el modelo de IA hace todo el proceso para analizar la imagen. Aún debemos probar en videos. Podríamos evaluar la detección de la cantidad de personas para verificar que la IA procesa rápido o no en nuestros modelos.»

Decisiones del usuario:

1. **Vista de carrera lado a lado:** C++ a la izquierda y Rust optimizado a la derecha, sobre el mismo video. Cada panel avanza al ritmo medido en la placa. Arriba, ms y FPS; sobre el fotograma, el resultado; abajo, «Rust ×N» y «salidas idénticas k/n».
2. **Vista del proceso:** imagen original → lo que ve el modelo → barras de tiempo por capa (C++ frente a Rust) → resultado.
3. **Las 5 vistas antiguas** (Original, Con estímulos, Preprocesada…) pasan a una pestaña «Avanzado».
4. **Contar personas**, una ampliación de alcance aprobada por el usuario:
    - **Swift-YOLO persona 192** como detector principal;
    - **`tinyengine-detection`** como alternativa ligera;
    - **ESP-DL `pedestrian_detect`** solo como referencia del fabricante (sin pasarlo a Rust);
    - **MOT17** solo para uso académico, con la licencia del dataset de Swift-YOLO sin verificar y aceptada.
5. **B3-v5** es el firmware de referencia del LAB desde el 2026-12-14, con los tres motores y el optimizado v5. Sustituye a B3-v2.

## 3. Modelos

### 3.1 Clasificadores de persona sí/no: Fases II y III completas

Son clasificadores binarios: dicen si hay persona, **no cuentan personas**. Los tres son modelos de Wake Vision, elegidos en el PR #83 y aprobados en el Issue #87.

| Modelo | Familia | Entrada | Exactitud top-1 [M-placa, 500 imágenes de Wake Vision] |
|---|---|---|---|
| `colabnas-k2-c3` | CNN plana (ColabNAS) | 50×50×3 | 71,8 % |
| `wv-anas-benalla` | Separable tipo BlazeFace | Ver su contrato | 83,4 % |
| `wv-benx13` | Residual invertida tipo MobileNetV2 | 48×48×3 | 82,0 % |

**Fase III, ciclos en caliente**: la mediana de `ciclos_motor`, en dos arranques, a 240 MHz [M-placa] (`results/fases/fase3/2026-12-09*/`).

| Modelo | C++ (TFLM + ESP-NN) | Rust equivalente | Rust optimizado v1 | **Rust optimizado v2** | v2 / C++ |
|---|---|---|---|---|---|
| colabnas-k2-c3 | 0,945 M (3,93 ms) | 12,99 M | 4,91 M | **0,923 M** | **0,98** |
| wv-anas-benalla | 4,41 M (18,4 ms) | 219,5 M | 24,95 M | **7,09 M** | **1,61** |
| wv-benx13 | 7,23 M (30,1 ms) | 84,6 M | 13,51 M | **4,07 M** | **0,56** |

**Carrera en el LAB por fotograma** [M-placa, 2026-12-09]. Son 100 fotogramas con las imágenes de prueba de TFLM (`person.bmp` y `no_person.bmp`), en `results/laboratorio/neuroyams-lab/2026-12-09-carrera-placa/`. Cada fotograma reconfigura el motor, así que **son tiempos en frío**, más altos que los de la tabla anterior y coherentes con la «fría» de la Fase III.

| Modelo | C++ | Rust optimizado v2 | Comparación | Salidas idénticas |
|---|---|---|---|---|
| colabnas-k2-c3 | 4,54 ms (220 FPS) | 4,04 ms (248 FPS) | Rust ×1,13 más rápido | 100/100 |
| wv-anas-benalla | 20,21 ms (49,5 FPS) | 30,80 ms (32,5 FPS) | Rust ×1,52 más lento | 100/100 |
| wv-benx13 | 31,87 ms (31,4 FPS) | 18,83 ms (53,1 FPS) | Rust ×1,69 más rápido | 100/100 |

**Conclusiones** (detalle en `docs/fase2/estado-fase2-fase3.md` §6-§8):

- **Rust reproduce bit a bit:** 0 bytes distintos en 30 combinaciones de motor, modelo y arranque.
- **Memoria:** Rust usa entre un 17 % y un 73 % menos de arena y unas 3 veces menos pila.
- **Velocidad:** Rust optimizado v2 gana donde ESP-NN cae a rutas escalares (benx13) y pierde donde ESP-NN tiene rutas SIMD muy afinadas (anas).
- **La v1** (entre 1,9 y 5,6 veces más lenta) se conserva como resultado negativo. El diagnóstico con el desensamblado mostró que todo el retraso venía del número de instrucciones, con un CPI casi constante.

### 3.2 Detectores para contar personas: ampliación aprobada, Fase I de selección hecha

La selección está en el PR #90, con su documento `docs/model-analysis/detector-personas.md` y la tabla `results/fases/fase1/detector-personas/candidatos.csv`. Las descargas oficiales están fuera del repositorio: `upstream/sscma-person-swift-yolo/` y `upstream/esp-dl-pedestrian-detect/` (commit `28b6fa8`).

| Papel | Modelo | Pesos y licencia | Formato y entrada | MAC | Compatibilidad | Latencia en ESP32-S3 |
|---|---|---|---|---|---|---|
| **Principal** | **Swift-YOLO persona 192** (Seeed SSCMA) | Entrenados, MIT. El dataset `ssperson` tiene la licencia sin verificar (aceptado para uso académico) | TFLite INT8, 192×192 | 89,0 M | Operadores estándar de TFLM; 99,7 % del MAC por rutas SIMD de ESP-NN [predicho]; arena de 411 712 B [predicho] → **PSRAM** | 608 ms [publicado, runtime no declarado] |
| **Ligero** | **`tinyengine-detection`** (MCUNet/TinyEngine, ya en el inventario) | Entrenados, MIT; **sin exactitud publicada** | TFLite INT8 con entrada FLOAT32, 128×160 | 18,3 M | 8 tipos de operador; 100 % SIMD [predicho]; arena de 337 024 B [predicho] → **PSRAM** | No publicada |
| Referencia | ESP-DL `pedestrian_detect` (Espressif) | MIT; dataset no publicado | Solo `.espdl`, 224×224 | 67,7 M (solo convoluciones) | ESP-DL, no TFLM | **113,3 ms** [publicado] |

Descartados: TinyissimoYOLO (no tiene pesos entrenados, verificado en `19bea4b`), FOMO (requiere una cuenta de Edge Impulse), los YOLO de 80 clases de ESP-DL (AGPL-3.0 y lentos) y YOLO-Fastest/PicoDet (conversión no trivial).

**Operadores nuevos que habrá que hacer en Rust** (hoy no están en `firmware/neuroyams-kernels`):

- **Swift-YOLO:** CONCATENATION, MUL, LOGISTIC, RESIZE_NEAREST_NEIGHBOR, PADV2, SPLIT_V, TRANSPOSE y QUANTIZE.
- **tinyengine-detection:** QUANTIZE, DEQUANTIZE y RESIZE_NEAREST_NEIGHBOR, más la decodificación de cajas tipo YOLOv3.
- **Ambos:** la NMS (supresión de cajas duplicadas) fuera del grafo.

## 4. Estado de los PR (2026-12-09)

| PR | Contenido | Estado |
|---|---|---|
| #88 | Fases II y III de los 3 clasificadores | **Integrado** en `main` (`9d9054c`) |
| #89 | Rediseño del LAB (carrera, proceso, Avanzado y CLI `carrera`), más la validación B3-v2 como imagen de referencia (que quedó fuera del #88), más este documento y las mediciones de la carrera | Integrado en `main` |
| #90 | Fase I de selección de detectores | Integrado en `main` |

## 5. La placa y el firmware: procedimiento imprescindible

- **Firmware de referencia actual del LAB (desde el 2026-12-14):** build **B3-v5** de `neuroyams-lab-fw-idf` 0.2.0 (identidad `e8a84f08cd86-dirty`, motores `tflm-esp-nn`, `rust-equivalente` y `rust-optimizado` v5).
    - Imagen completa de 16 MB: **SHA-256 `82436cf0f978c605e126b320c1e82ce7247e2cc64efc49e848c9ef1b6ef28939`**, en `D:\investigacion\NEUROYAMS-LAB\respaldos-flash\2026-12-14-lab-b3v5\flash-referencia-lab-b3v5.bin`.
    - Imágenes anteriores: B3-v2 `e27b6bd2…` (`respaldos-flash\2026-12-09-lab-b3v2\flash-referencia-lab-b3v2.bin`), `941c0775…` y `9d355683…`.
- **Respaldo** antes de flashear: `espflash read-flash --chip esp32s3 --port COM12 0x0 0x1000000 <archivo>`, y `sha256sum`.
- **Restauración:** `espflash write-bin --chip esp32s3 --port COM12 0x0 <archivo>`, relectura y comparación del SHA.
- **Flasheo de un build ESP-IDF:** con el Python de ESP-IDF (`C:\Espressif\tools\python\v5.5.4\venv\Scripts\python.exe`):
  ```
  python -m esptool --chip esp32s3 -p COM12 -b 460800 --before default_reset --after watchdog_reset write_flash --flash_mode dio --flash_size 16MB --flash_freq 80m 0x0 bootloader/bootloader.bin 0x8000 partition_table/partition-table.bin 0x10000 neuroyams_lab_fw_idf.bin
  ```
- **Problema frecuente: la placa en modo descarga (`boot:0x0`).** Pasa después de `espflash read-flash` o de un pulso de RTS sin DTR, y entonces la aplicación no conecta («sin respuesta a HOLA»). **Solución:** `python -m esptool --chip esp32s3 -p COM12 --before default_reset --after watchdog_reset chip_id` y esperar unos 8 s. **Hay que hacerlo siempre después de leer la flash.**
- **Si COM12 desaparece:** la placa está desconectada; el usuario la reconecta.
- **Mediciones largas:** se lanzan **desacopladas de la sesión** (`powershell Start-Process cmd /c <script.cmd>`), porque si no mueren cuando la sesión se corta.
- **Puerto serie:** `dtr=False` y `rts=False` antes de `open()`; no reasignar `ser.timeout` en bucle.

## 6. Cómo usar el LAB (para el usuario)

Arranque: `cd D:\investigacion\NEUROYAMS-LAB\<worktree>\lab` y `.\lanzar.ps1`. Después:

1. Conectar a COM12 en «Monitor USB».
2. Pestaña **«Comparación C++ vs Rust»**: elegir el modelo, cargar una imagen, un video o la webcam y pulsar «Iniciar».
3. Pestaña **«Proceso del modelo»**: ver lo que ve el modelo y el tiempo por capa.

Hay una CLI sin interfaz, desde `lab/`:

```
python -m neuroyams_lab.carrera --puerto COM12 --video <ruta> --modelo wv-benx13 --salida <carpeta>
```

En lugar de `--video` se puede usar `--imagen <ruta>` o `--webcam <índice>`; hay una webcam USB UVC en el PC. Escribe `carrera.csv` y `manifiesto-carrera.json`. Salida: 0 si las salidas son idénticas, 3 si alguna difiere.

## 7. Pendiente, en orden recomendado

1. **Carrera con video real o con la webcam** (los 3 clasificadores) y prueba de la GUI nueva en la placa. El usuario debe aportar un video con personas o usar la webcam. Registrar los resultados en el PR #89.
2. **Fase I (medición) de los detectores:**
    - **En la placa,** con TFLM + ESP-NN y la arena en PSRAM: usar `firmware/tflm-esp-nn-arena` (lista de modelos `NY_MODELOS`, `NY_ARENA_BYTES` y `NY_ARENA_PSRAM=1`; ver su README). Escribir antes la predicción de arena y latencia y medir F1 bit a bit.
    - **En el host:** conteo en MOT17 (descargar de la fuente oficial, sin versionar imágenes), con la decodificación de cajas y la NMS de referencia en Python, y la métrica del error medio de conteo y del mAP50 de personas.
    - **Referencia del fabricante:** medir ESP-DL `pedestrian_detect` con su propio ejemplo.
3. **Fase II de los detectores:**
    - kernels Rust de los operadores nuevos (§3.2) en `firmware/neuroyams-kernels`, reutilizando la aritmética y los kernels existentes;
    - generador AOT (`scripts/fase2/generar_aot.py`) para los 2 detectores;
    - pruebas bit a bit frente a `BUILTIN_REF` (como en el PR #88);
    - después, la versión optimizada con una predicción PT3.0 previa.
4. **Fase III de los detectores:**
    - incorporar los detectores al firmware del LAB (un build nuevo con arena en PSRAM);
    - una vista de **conteo de personas** (cajas y número por fotograma) en la carrera C++ frente a Rust;
    - medición con el arnés (`scripts/fase2/arnes_fase3.py`).
5. **Opcional:** pasar los contratos con fixture para que `validacion_modelos` haga también la numérica, y añadir la desconexión física del cable y el modo continuo con la webcam real.

## 7b. Trabajo en curso al cierre de 1chan (2026-12-09, ~20:40 UTC)

> **2026-12-14:** estas líneas quedaron fuera del alcance final. Lo fusionado está en `main` (PR #90, #99-#103 y #109); sus ramas y worktrees se archivaron en `respaldos-git/2026-12-14-cierre/` (ver `HANDOFF.md`, «Estado final»).

Dos líneas lanzadas en paralelo. Si se cortan, su estado está en los commits de sus ramas y en los comentarios de los PR:

| Línea | Rama y worktree | Qué hace | Qué falta después |
|---|---|---|---|
| Fase I de los detectores, sin placa | `investigacion/detector-personas` (PR #90), `D:\investigacion\NEUROYAMS-LAB\CLAUDE1-DETECTOR` | Decodificación de cajas y NMS de referencia en Python; descarga de MOT17 (uso académico); conteo y mAP50 en el host; **predicción refutable** de arena y latencia; firmware de medición compilado con los 2 detectores (arena en PSRAM); preparación del ejemplo ESP-DL | **Medición en la placa** (COM12): respaldo, flasheo del firmware de medición, captura, contraste con la predicción y **restauración de `e27b6bd2…`**, terminando con un reinicio por watchdog |
| Fase II de los detectores: Rust equivalente | `implementacion/fase2-detectores`, `D:\investigacion\NEUROYAMS-LAB\CLAUDE1-DET-RUST` | Kernels Rust nuevos (CONCATENATION, MUL, LOGISTIC, RESIZE_NEAREST, PADV2, SPLIT_V, TRANSPOSE, QUANTIZE y DEQUANTIZE); oráculo y AOT para los 2 detectores; pruebas bit a bit en el host; compilación xtensa | La versión optimizada (con predicción previa), su integración en el firmware del LAB y la Fase III con la vista de conteo |

## 8. Rutas y archivos clave

| Qué | Dónde |
|---|---|
| Reglas | `AGENTS.md` |
| Plan y estado | `docs/gestion/PLAN.md` y `docs/fase2/estado-fase2-fase3.md` (§6-§9) |
| Diseño de Rust | `docs/fase2/diseno-rust.md` y `docs/fase2/optimizada-v2.md` |
| Kernels Rust | `firmware/neuroyams-kernels/src/{referencia,optimizado}/` |
| Generador AOT | `scripts/fase2/generar_aot.py` (y `generar_aot_optimizada.py`) |
| Firmware del LAB | `firmware/neuroyams-lab-fw/` (`idf/herramientas/compilar.ps1 -Variante B0..B3`) |
| Firmware de medición | `firmware/tflm-esp-nn-arena/` |
| Aplicación del LAB | `lab/neuroyams_lab/` (GUI en `gui/`; carrera en `carrera.py`) |
| Arnés e informe de la Fase III | `scripts/fase2/arnes_fase3.py` y `informe_fase3.py` |
| Resultados de la Fase III | `results/fases/fase3/2026-12-09/` (v1) y `results/fases/fase3/2026-12-09-v2/` (v2) |
| Validación del LAB B3-v2 | `docs/lab/validacion-lab-b3v2.md` y `results/laboratorio/neuroyams-lab/2026-12-09-validacion-lab-b3v2/` |
| Validación del LAB B3-v5 (cierre de la Fase III) | `docs/lab/validacion-lab-b3v5.md` y `results/laboratorio/neuroyams-lab/2026-12-14-validacion-lab-b3v5/` |
| Carrera en la placa | `results/laboratorio/neuroyams-lab/2026-12-09-carrera-placa/` |
| Detectores | `docs/model-analysis/detector-personas.md` (PR #90) |
| Entornos | LAB: `D:\investigacion\NEUROYAMS-LAB\.lab-venv`. TFLite: `.tflite-venv`. ESP-IDF v5.5.4: `C:\Espressif\tools`. Rust: `cargo +esp`. Documentación: `$TEMP\neuroyams-mkdocs-v8` (`mkdocs build --strict`) |
| Respaldos | Flash: `respaldos-flash\`. Ramas de la Fase II: `respaldos-git\2026-12-09-fase2\ramas-fase2.bundle` |
| Datasets (fuera del repositorio) | `datasets\wake-vision\test` y `datasets\nano-u\TinyAgri` |
