# Conteo de personas con los modelos del artículo en la ESP32-S3

ColabNAS-k2-c3, WV-Anas-Benalla y WV-Benx13 son clasificadores: indican si hay o no una persona en una imagen. Para contar, cada cuadro de 1920×1080 se recorre con ventanas cuadradas de 720, 480, 320 y 240 px, solapadas al 50 %, lo que da 224 ventanas por cuadro. Cada ventana:

1. se preprocesa con el contrato del modelo;
2. se clasifica en la placa con los tres motores del firmware LAB B3-v2: TFLM con ESP-NN, Rust equivalente y Rust optimizado v2;
3. se clasifica también en el PC con TFLite `BUILTIN_REF`.

Las ventanas positivas se agrupan. Una ventana es positiva si el argmax es persona y la probabilidad es al menos 0,8. El agrupado va de las ventanas pequeñas a las grandes. Una ventana se descarta si su IoU con una aceptada pasa de 0,2. También se descarta si comparte con una aceptada más del 40 % del área de la menor. El conteo es el número de ventanas aceptadas. El código está en `lab/herramientas/contar_ventanas_modelos_paper.py`.

## Resultado

| Modelo | Personas en los cuadros 0, 310 y 610 | Motores con conteo idéntico |
|---|---:|---:|
| ColabNAS-k2-c3 | 3, 1, 5 | 3/3 |
| WV-Anas-Benalla | 8, 4, 8 | 3/3 |
| WV-Benx13 | 8, 3, 8 | 3/3 |
| Referencia: detector tinyengine | 5, 3, 9 | — |
| Referencia: detector Swift-YOLO 192 | 1, 1, 3 | — |
| Referencia: conteo visual aproximado | ≈8, ≈5, ≈10 | — |

Las 6 048 clasificaciones de ventanas coincidieron byte a byte con el host y con TFLM. Son 224 ventanas por cuadro en 3 cuadros, con 3 modelos y 3 motores. Por eso las ventanas positivas, las cajas y los conteos son idénticos entre los tres motores.

El video no tiene etiquetas. El conteo visual lo hizo el agente de apoyo mirando los cuadros: cuenta las personas del paseo e ignora las figuras lejanas al otro lado del agua. Es solo una referencia aproximada. El umbral, el IoU y la contención se eligieron mirando estos mismos tres cuadros, así que esta tabla no es una evaluación independiente de la exactitud del conteo.

**Evaluación posterior en MOT17** (`../2026-12-13-ventanas-mot17`): con etiquetas reales, el conteo por ventanas de estos tres modelos no sigue el número de personas (ρ de Spearman entre −0,26 y −0,01 en prueba) y no mejora a una constante. Las cifras de esta tabla no deben leerse como capacidad de conteo.

Limitaciones visibles en las imágenes `*-cuadro-*.jpg`:

- una persona cercana puede ocupar dos ventanas y contarse dos veces, como el corredor del cuadro 610;
- una persona que comparte ventana con otra se cuenta una sola vez;
- ColabNAS pasa el umbral de 0,8 en pocas ventanas y cuenta de menos.

Antes de agrupar, con argmax y sin umbral, los modelos marcaban también ventanas de árboles y edificios, con probabilidades de 0,56 a 0,71. Ese resultado está en `tmp-det-rust/ventanas-humo`, fuera del repositorio.

## Costo por cuadro

Es la suma del Invoke de las 224 ventanas, medida por la placa con CCOUNT. No incluye USB ni el preprocesado en el PC.

| Modelo | TFLM + ESP-NN | Rust equivalente | Rust optimizado v2 |
|---|---:|---:|---:|
| ColabNAS-k2-c3 | 1,03 s | 12,17 s | 0,90 s |
| WV-Anas-Benalla | 4,51 s | 205,11 s | 6,90 s |
| WV-Benx13 | 7,10 s | 79,19 s | 4,16 s |

## Procedencia

- Firmware `neuroyams-lab-fw-idf` 0.2.0, commit `8c9bdd79bcd2`. Es la imagen B3-v2 ya instalada; no se escribió la flash.
- Los SHA-256 del video y de los modelos y todos los parámetros están en `conteo.json`, junto con los conteos y cajas por motor.
- `ventanas.csv` tiene una fila por ventana, modelo y motor, con la salida cuantizada, la probabilidad, el Invoke y la igualdad con el host y con TFLM.
- Las imágenes dibujan las ventanas positivas en naranja y las aceptadas en verde. Son del motor Rust optimizado, idénticas a las de los otros motores.

## Reproducción

Desde `lab/`, con la placa en B3-v2:

```powershell
..\..\.lab-venv\Scripts\python.exe herramientas\contar_ventanas_modelos_paper.py --puerto COM12 `
  --video "<video del puente>.mp4" --salida ..\results\laboratorio\neuroyams-lab\2026-12-13-conteo-modelos-paper
```
