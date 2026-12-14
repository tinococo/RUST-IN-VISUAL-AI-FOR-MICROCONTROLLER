# Informe de la Fase III: tres motores sobre tres modelos de Wake Vision

Fuente: arnés `scripts/fase2/arnes_fase3.py`. Ciclos = `ciclos_motor` (Invoke() medido por el dispositivo). **Lo medido en placa y lo simulado se separan**; el simulador usa un coste sintético y no mide hardware.

## Procedencia

| directorio | origen | arranque(s) | inicio UTC | commit del repositorio | commit del firmware | árbol sucio |
|---|---|---|---|---|---|---|
| 2026-12-14-v5-arranque1 | esp32s3 | 1 | 2026-12-14T16:10:38.419491+00:00 | e8a84f08cd86 | e8a84f08cd86-dirty | sí |
| 2026-12-14-v5-arranque2 | esp32s3 | 2 | 2026-12-14T16:12:33.328966+00:00 | e8a84f08cd86 | e8a84f08cd86-dirty | sí |


# Resultados (medido en placa)


## colabnas-k2-c3 (medido en placa)

### Disponibilidad (medido en placa)

| motor | arranque | estado | motivo |
|---|---|---|---|
| rust-optimizado | 1 | medido |  |
| rust-optimizado | 2 | medido |  |
| tflm-esp-nn | 1 | medido |  |
| tflm-esp-nn | 2 | medido |  |

### Equivalencia byte a byte frente a BUILTIN_REF (medido en placa)

| motor | arranque | fuente | n | idénticas | bytes distintos | idénticas entre motores |
|---|---|---|---|---|---|---|
| tflm-esp-nn | 1 | sintetica | 32 | 32 | 0 | 32/32 |
| tflm-esp-nn | 1 | wake_vision | 500 | 500 | 0 | 500/500 |
| rust-optimizado | 1 | sintetica | 32 | 32 | 0 | 32/32 |
| rust-optimizado | 1 | wake_vision | 500 | 500 | 0 | 500/500 |
| tflm-esp-nn | 2 | sintetica | 32 | 32 | 0 | 32/32 |
| tflm-esp-nn | 2 | wake_vision | 500 | 500 | 0 | 500/500 |
| rust-optimizado | 2 | sintetica | 32 | 32 | 0 | 32/32 |
| rust-optimizado | 2 | wake_vision | 500 | 500 | 0 | 500/500 |

### Exactitud top-1 en Wake Vision, IC de Wilson al 95 % (medido en placa)

| motor | arranque | aciertos | n | top-1 | IC 95 % | aciertos de BUILTIN_REF |
|---|---|---|---|---|---|---|
| tflm-esp-nn | 1 | 359 | 500 | 71.80 % | 67.70 % – 75.57 % | 359 |
| rust-optimizado | 1 | 359 | 500 | 71.80 % | 67.70 % – 75.57 % | 359 |
| tflm-esp-nn | 2 | 359 | 500 | 71.80 % | 67.70 % – 75.57 % | 359 |
| rust-optimizado | 2 | 359 | 500 | 71.80 % | 67.70 % – 75.57 % | 359 |

### Latencia, ciclos del motor (medido en placa)

| motor | arranque | mediana | fría (mediana) | dispersión | mín – máx | cociente frente a TFLM |
|---|---|---|---|---|---|---|
| rust-optimizado | 1 | 893 717 | 922 746 | 0.17 % | 893 686 – 895 211 | 0.941 |
| rust-optimizado | 2 | 893 720 | 921 964 | 0.17 % | 893 686 – 895 193 | 0.941 |
| tflm-esp-nn | 1 | 949 553 | 1 086 758 | 0.37 % | 947 506 – 951 035 | 1.000 |
| tflm-esp-nn | 2 | 949 547 | 1 084 958 | 0.35 % | 947 732 – 951 044 | 1.000 |

Mediana y dispersión sobre las repeticiones no frías; el cociente se calcula en el mismo arranque, sin umbral de superioridad.

### Atribución por paso (medido en placa)

| motor | arranque | ciclos en inspección | suma de los pasos | suma / total | sobrecarga del perfilador |
|---|---|---|---|---|---|
| tflm-esp-nn | 1 | 1 105 447 | 1 098 777 | 99.4 % | 16.4 % |
| rust-optimizado | 1 | 935 393 | 932 843 | 99.7 % | 4.7 % |
| tflm-esp-nn | 2 | 1 105 480 | 1 098 810 | 99.4 % | 16.4 % |
| rust-optimizado | 2 | 935 798 | 933 248 | 99.7 % | 4.7 % |

### Memoria (medido en placa)

| motor | arranque | arena (B) | scratch (B) | arena + scratch (B) | pila (B) | arena total (B) | arena cabe | pila cabe |
|---|---|---|---|---|---|---|---|---|
| tflm-esp-nn | 1 | 18 188 | — | — | 2 544 | 245 760 | sí | sí |
| rust-optimizado | 1 | 15 008 | 0 | 15 008 | 760 | 245 760 | sí | sí |
| tflm-esp-nn | 2 | 18 188 | — | — | 2 544 | 245 760 | sí | sí |
| rust-optimizado | 2 | 15 008 | 0 | 15 008 | 760 | 245 760 | sí | sí |


## wv-anas-benalla (medido en placa)

### Disponibilidad (medido en placa)

| motor | arranque | estado | motivo |
|---|---|---|---|
| rust-optimizado | 1 | medido |  |
| rust-optimizado | 2 | medido |  |
| tflm-esp-nn | 1 | medido |  |
| tflm-esp-nn | 2 | medido |  |

### Equivalencia byte a byte frente a BUILTIN_REF (medido en placa)

| motor | arranque | fuente | n | idénticas | bytes distintos | idénticas entre motores |
|---|---|---|---|---|---|---|
| tflm-esp-nn | 1 | sintetica | 32 | 32 | 0 | 32/32 |
| tflm-esp-nn | 1 | wake_vision | 500 | 500 | 0 | 500/500 |
| rust-optimizado | 1 | sintetica | 32 | 32 | 0 | 32/32 |
| rust-optimizado | 1 | wake_vision | 500 | 500 | 0 | 500/500 |
| tflm-esp-nn | 2 | sintetica | 32 | 32 | 0 | 32/32 |
| tflm-esp-nn | 2 | wake_vision | 500 | 500 | 0 | 500/500 |
| rust-optimizado | 2 | sintetica | 32 | 32 | 0 | 32/32 |
| rust-optimizado | 2 | wake_vision | 500 | 500 | 0 | 500/500 |

### Exactitud top-1 en Wake Vision, IC de Wilson al 95 % (medido en placa)

| motor | arranque | aciertos | n | top-1 | IC 95 % | aciertos de BUILTIN_REF |
|---|---|---|---|---|---|---|
| tflm-esp-nn | 1 | 417 | 500 | 83.40 % | 79.89 % – 86.40 % | 417 |
| rust-optimizado | 1 | 417 | 500 | 83.40 % | 79.89 % – 86.40 % | 417 |
| tflm-esp-nn | 2 | 417 | 500 | 83.40 % | 79.89 % – 86.40 % | 417 |
| rust-optimizado | 2 | 417 | 500 | 83.40 % | 79.89 % – 86.40 % | 417 |

### Latencia, ciclos del motor (medido en placa)

| motor | arranque | mediana | fría (mediana) | dispersión | mín – máx | cociente frente a TFLM |
|---|---|---|---|---|---|---|
| rust-optimizado | 1 | 4 278 105 | 4 597 530 | 1.34 % | 4 249 062 – 4 306 560 | 0.969 |
| rust-optimizado | 2 | 4 278 046 | 4 597 834 | 1.34 % | 4 249 062 – 4 306 431 | 0.969 |
| tflm-esp-nn | 1 | 4 416 062 | 4 838 164 | 1.91 % | 4 374 787 – 4 459 265 | 1.000 |
| tflm-esp-nn | 2 | 4 416 655 | 4 838 771 | 1.90 % | 4 375 117 – 4 459 232 | 1.000 |

Mediana y dispersión sobre las repeticiones no frías; el cociente se calcula en el mismo arranque, sin umbral de superioridad.

### Atribución por paso (medido en placa)

| motor | arranque | ciclos en inspección | suma de los pasos | suma / total | sobrecarga del perfilador |
|---|---|---|---|---|---|
| tflm-esp-nn | 1 | 4 847 615 | 4 839 253 | 99.8 % | 9.8 % |
| rust-optimizado | 1 | 4 605 829 | 4 601 506 | 99.9 % | 7.7 % |
| tflm-esp-nn | 2 | 4 847 633 | 4 839 271 | 99.8 % | 9.8 % |
| rust-optimizado | 2 | 4 606 252 | 4 601 929 | 99.9 % | 7.7 % |

### Memoria (medido en placa)

| motor | arranque | arena (B) | scratch (B) | arena + scratch (B) | pila (B) | arena total (B) | arena cabe | pila cabe |
|---|---|---|---|---|---|---|---|---|
| tflm-esp-nn | 1 | 53 484 | — | — | 3 072 | 245 760 | sí | sí |
| rust-optimizado | 1 | 34 672 | 0 | 34 672 | 2 848 | 245 760 | sí | sí |
| tflm-esp-nn | 2 | 53 484 | — | — | 3 072 | 245 760 | sí | sí |
| rust-optimizado | 2 | 34 672 | 0 | 34 672 | 2 848 | 245 760 | sí | sí |


## wv-benx13 (medido en placa)

### Disponibilidad (medido en placa)

| motor | arranque | estado | motivo |
|---|---|---|---|
| rust-optimizado | 1 | medido |  |
| rust-optimizado | 2 | medido |  |
| tflm-esp-nn | 1 | medido |  |
| tflm-esp-nn | 2 | medido |  |

### Equivalencia byte a byte frente a BUILTIN_REF (medido en placa)

| motor | arranque | fuente | n | idénticas | bytes distintos | idénticas entre motores |
|---|---|---|---|---|---|---|
| tflm-esp-nn | 1 | sintetica | 32 | 32 | 0 | 32/32 |
| tflm-esp-nn | 1 | wake_vision | 500 | 500 | 0 | 500/500 |
| rust-optimizado | 1 | sintetica | 32 | 32 | 0 | 32/32 |
| rust-optimizado | 1 | wake_vision | 500 | 500 | 0 | 500/500 |
| tflm-esp-nn | 2 | sintetica | 32 | 32 | 0 | 32/32 |
| tflm-esp-nn | 2 | wake_vision | 500 | 500 | 0 | 500/500 |
| rust-optimizado | 2 | sintetica | 32 | 32 | 0 | 32/32 |
| rust-optimizado | 2 | wake_vision | 500 | 500 | 0 | 500/500 |

### Exactitud top-1 en Wake Vision, IC de Wilson al 95 % (medido en placa)

| motor | arranque | aciertos | n | top-1 | IC 95 % | aciertos de BUILTIN_REF |
|---|---|---|---|---|---|---|
| tflm-esp-nn | 1 | 410 | 500 | 82.00 % | 78.39 % – 85.12 % | 410 |
| rust-optimizado | 1 | 410 | 500 | 82.00 % | 78.39 % – 85.12 % | 410 |
| tflm-esp-nn | 2 | 410 | 500 | 82.00 % | 78.39 % – 85.12 % | 410 |
| rust-optimizado | 2 | 410 | 500 | 82.00 % | 78.39 % – 85.12 % | 410 |

### Latencia, ciclos del motor (medido en placa)

| motor | arranque | mediana | fría (mediana) | dispersión | mín – máx | cociente frente a TFLM |
|---|---|---|---|---|---|---|
| rust-optimizado | 1 | 2 928 173 | 3 330 652 | 4.15 % **MARCADA (> 2 %)** | 2 852 853 – 2 974 414 | 0.405 |
| rust-optimizado | 2 | 2 928 164 | 3 327 524 | 4.15 % **MARCADA (> 2 %)** | 2 852 877 – 2 974 309 | 0.405 |
| tflm-esp-nn | 1 | 7 237 841 | 7 598 424 | 0.47 % | 7 217 407 – 7 251 225 | 1.000 |
| tflm-esp-nn | 2 | 7 237 638 | 7 598 964 | 0.46 % | 7 217 756 – 7 250 973 | 1.000 |

Mediana y dispersión sobre las repeticiones no frías; el cociente se calcula en el mismo arranque, sin umbral de superioridad.

### Atribución por paso (medido en placa)

| motor | arranque | ciclos en inspección | suma de los pasos | suma / total | sobrecarga del perfilador |
|---|---|---|---|---|---|
| tflm-esp-nn | 1 | 7 654 870 | 7 646 855 | 99.9 % | 5.8 % |
| rust-optimizado | 1 | 3 287 857 | 3 283 884 | 99.9 % | 12.3 % |
| tflm-esp-nn | 2 | 7 655 395 | 7 647 422 | 99.9 % | 5.8 % |
| rust-optimizado | 2 | 3 285 874 | 3 281 900 | 99.9 % | 12.2 % |

### Memoria (medido en placa)

| motor | arranque | arena (B) | scratch (B) | arena + scratch (B) | pila (B) | arena total (B) | arena cabe | pila cabe |
|---|---|---|---|---|---|---|---|---|
| tflm-esp-nn | 1 | 107 612 | — | — | 2 832 | 245 760 | sí | sí |
| rust-optimizado | 1 | 29 536 | 0 | 29 536 | 2 664 | 245 760 | sí | sí |
| tflm-esp-nn | 2 | 107 612 | — | — | 2 832 | 245 760 | sí | sí |
| rust-optimizado | 2 | 29 536 | 0 | 29 536 | 2 664 | 245 760 | sí | sí |


## Contraste con la predicción de PT3.0 (medido en placa)

_`prediccion-fase3.json` no tiene la forma esperada (`predicciones`): no se contrasta._


![Latencia por modelo y motor (medido en placa)](latencia-placa.svg)


![Memoria por modelo y motor (medido en placa)](memoria-placa.svg)


## Flash

_No se entregó `--tamanos`: la comparación de flash (§7.7, builds B0–B3) queda pendiente. No se estima._


## Limitaciones

- La «fría» es la primera invocación de cada lote de k, no la primera tras el arranque.
- Los criterios piden 2 arranques: solo se informan los directorios entregados.
- Nada de lo marcado SIMULADO es medición de hardware.
