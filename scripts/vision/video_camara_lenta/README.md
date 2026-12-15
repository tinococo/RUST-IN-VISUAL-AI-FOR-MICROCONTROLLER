# Video: un fotograma en cámara lenta, C++ frente a Rust

Genera un video de 35 s en 1080p que muestra cómo WV-Anas-Benalla procesa un fotograma en la ESP32-S3 con TFLM + ESP-NN (C++) y con el Rust optimizado v5. Usa una escala de cámara lenta ×1000: 1 s de video equivale a 1 ms en el chip.

## Datos

- **Tiempos:** ciclos por paso medidos en la placa, tomados de `results/fases/fase3/2026-12-14-v5-arranque1/por_paso.csv` (240 MHz, pasada de inspección). Suman 20,16 ms en C++ y 19,17 ms en Rust.
- **Activaciones:** calculadas en el PC con TFLite `BUILTIN_REF`. La placa produce los mismos bytes (Fase III: 0 bytes distintos).
- **Imagen:** `person.bmp` de los ejemplos de TFLM (Apache 2.0), decodificada como lo hace el LAB (píxel XOR 0x80). El modelo da «persona» con un 92,2 %, el mismo valor que la placa en la validación de B3-v5.

## Uso

Ejecútalo desde una carpeta de salida cualquiera. La raíz de NEUROYAMS-LAB, la que contiene `upstream/`, se toma de `NEUROYAMS_LAB_RAIZ` o, por defecto, de la carpeta superior del repositorio.

```
<raiz>\.lab-venv\Scripts\python.exe     scripts\vision\video_camara_lenta\paso1_entrada.py
<raiz>\.tflite-venv\Scripts\python.exe  scripts\vision\video_camara_lenta\paso2_activaciones.py
<raiz>\.lab-venv\Scripts\python.exe     scripts\vision\video_camara_lenta\paso3_video.py
```

| Paso | Qué hace |
|---|---|
| 1 | Prepara la entrada 50×50 RGB con el preprocesado del contrato del LAB |
| 2 | Calcula y guarda las activaciones de cada paso |
| 3 | Dibuja los cuadros y codifica el MP4 con ffmpeg (`FFMPEG` o el que esté en el `PATH`) |

El paso 3 usa la fuente Segoe UI de Windows.

Resultado publicado: `results/laboratorio/neuroyams-lab/2026-12-14-video-camara-lenta/`.
