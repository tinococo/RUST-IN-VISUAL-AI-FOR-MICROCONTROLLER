# Informe de la Fase III: tres motores sobre tres modelos de Wake Vision

Fuente: arnés `scripts/fase2/arnes_fase3.py`. Ciclos = `ciclos_motor` (Invoke() medido por el dispositivo). **Lo medido en placa y lo simulado se separan**; el simulador usa un coste sintético y no mide hardware.

## Procedencia

| directorio | origen | arranque(s) | inicio UTC | commit del repositorio | commit del firmware | árbol sucio |
|---|---|---|---|---|---|---|
| 2026-12-09-v2-arranque1 | esp32s3 | 1 | 2026-12-09T15:24:01.427890+00:00 | 1499423c14f9 | 8c9bdd79bcd2 | sí |
| 2026-12-09-v2-arranque2 | esp32s3 | 2 | 2026-12-09T15:26:24.138444+00:00 | 1499423c14f9 | 8c9bdd79bcd2 | sí |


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
| rust-optimizado | 1 | 923 023 | 949 468 | 0.16 % | 922 989 – 924 485 | 0.977 |
| rust-optimizado | 2 | 923 026 | 948 514 | 0.16 % | 922 989 – 924 505 | 0.977 |
| tflm-esp-nn | 1 | 945 000 | 1 081 342 | 0.29 % | 944 067 – 946 800 | 1.000 |
| tflm-esp-nn | 2 | 944 932 | 1 081 844 | 0.29 % | 944 083 – 946 791 | 1.000 |

Mediana y dispersión sobre las repeticiones no frías; el cociente se calcula en el mismo arranque, sin umbral de superioridad.

### Atribución por paso (medido en placa)

| motor | arranque | ciclos en inspección | suma de los pasos | suma / total | sobrecarga del perfilador |
|---|---|---|---|---|---|
| tflm-esp-nn | 1 | 1 103 539 | 1 097 203 | 99.4 % | 16.8 % |
| rust-optimizado | 1 | 964 953 | 962 058 | 99.7 % | 4.5 % |
| tflm-esp-nn | 2 | 1 104 795 | 1 098 442 | 99.4 % | 16.9 % |
| rust-optimizado | 2 | 964 953 | 962 058 | 99.7 % | 4.5 % |

### Memoria (medido en placa)

| motor | arranque | arena (B) | scratch (B) | arena + scratch (B) | pila (B) | arena total (B) | arena cabe | pila cabe |
|---|---|---|---|---|---|---|---|---|
| tflm-esp-nn | 1 | 18 188 | — | — | 2 864 | 245 760 | sí | sí |
| rust-optimizado | 1 | 15 008 | 0 | 15 008 | 960 | 245 760 | sí | sí |
| tflm-esp-nn | 2 | 18 188 | — | — | 2 544 | 245 760 | sí | sí |
| rust-optimizado | 2 | 15 008 | 0 | 15 008 | 756 | 245 760 | sí | sí |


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
| rust-optimizado | 1 | 7 087 236 | 7 383 690 | 1.64 % | 7 030 194 – 7 146 288 | 1.607 |
| rust-optimizado | 2 | 7 087 338 | 7 383 688 | 1.64 % | 7 030 317 – 7 146 288 | 1.607 |
| tflm-esp-nn | 1 | 4 410 800 | 4 833 256 | 1.89 % | 4 370 953 – 4 454 147 | 1.000 |
| tflm-esp-nn | 2 | 4 410 822 | 4 835 774 | 1.92 % | 4 369 546 – 4 454 195 | 1.000 |

Mediana y dispersión sobre las repeticiones no frías; el cociente se calcula en el mismo arranque, sin umbral de superioridad.

### Atribución por paso (medido en placa)

| motor | arranque | ciclos en inspección | suma de los pasos | suma / total | sobrecarga del perfilador |
|---|---|---|---|---|---|
| tflm-esp-nn | 1 | 4 845 828 | 4 837 871 | 99.8 % | 9.9 % |
| rust-optimizado | 1 | 7 395 236 | 7 391 261 | 99.9 % | 4.3 % |
| tflm-esp-nn | 2 | 4 845 267 | 4 837 311 | 99.8 % | 9.8 % |
| rust-optimizado | 2 | 7 394 774 | 7 390 799 | 99.9 % | 4.3 % |

### Memoria (medido en placa)

| motor | arranque | arena (B) | scratch (B) | arena + scratch (B) | pila (B) | arena total (B) | arena cabe | pila cabe |
|---|---|---|---|---|---|---|---|---|
| tflm-esp-nn | 1 | 53 484 | — | — | 2 848 | 245 760 | sí | sí |
| rust-optimizado | 1 | 34 672 | 0 | 34 672 | 832 | 245 760 | sí | sí |
| tflm-esp-nn | 2 | 53 484 | — | — | 2 848 | 245 760 | sí | sí |
| rust-optimizado | 2 | 34 672 | 0 | 34 672 | 848 | 245 760 | sí | sí |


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
| rust-optimizado | 1 | 4 068 778 | 4 457 646 | 2.68 % **MARCADA (> 2 %)** | 4 012 693 – 4 121 814 | 0.563 |
| rust-optimizado | 2 | 4 068 758 | 4 452 648 | 2.68 % **MARCADA (> 2 %)** | 4 012 741 – 4 121 817 | 0.563 |
| tflm-esp-nn | 1 | 7 230 586 | 7 584 644 | 0.43 % | 7 211 698 – 7 242 758 | 1.000 |
| tflm-esp-nn | 2 | 7 230 382 | 7 585 000 | 0.43 % | 7 211 728 – 7 242 779 | 1.000 |

Mediana y dispersión sobre las repeticiones no frías; el cociente se calcula en el mismo arranque, sin umbral de superioridad.

### Atribución por paso (medido en placa)

| motor | arranque | ciclos en inspección | suma de los pasos | suma / total | sobrecarga del perfilador |
|---|---|---|---|---|---|
| tflm-esp-nn | 1 | 7 648 135 | 7 640 029 | 99.9 % | 5.8 % |
| rust-optimizado | 1 | 4 392 683 | 4 388 864 | 99.9 % | 8.0 % |
| tflm-esp-nn | 2 | 7 649 527 | 7 641 421 | 99.9 % | 5.8 % |
| rust-optimizado | 2 | 4 394 021 | 4 390 202 | 99.9 % | 8.0 % |

### Memoria (medido en placa)

| motor | arranque | arena (B) | scratch (B) | arena + scratch (B) | pila (B) | arena total (B) | arena cabe | pila cabe |
|---|---|---|---|---|---|---|---|---|
| tflm-esp-nn | 1 | 107 612 | — | — | 2 832 | 245 760 | sí | sí |
| rust-optimizado | 1 | 29 536 | 0 | 29 536 | 848 | 245 760 | sí | sí |
| tflm-esp-nn | 2 | 107 612 | — | — | 2 832 | 245 760 | sí | sí |
| rust-optimizado | 2 | 29 536 | 0 | 29 536 | 848 | 245 760 | sí | sí |


## Contraste con la predicción de PT3.0 (medido en placa)

_`prediccion-fase3-v2.json` no tiene la forma esperada (`predicciones`): no se contrasta._


![Latencia por modelo y motor (medido en placa)](latencia-placa.svg)


![Memoria por modelo y motor (medido en placa)](memoria-placa.svg)


## Flash

_No se entregó `--tamanos`: la comparación de flash (§7.7, builds B0–B3) queda pendiente. No se estima._


## Limitaciones

- La «fría» es la primera invocación de cada lote de k, no la primera tras el arranque.
- Los criterios piden 2 arranques: solo se informan los directorios entregados.
- Nada de lo marcado SIMULADO es medición de hardware.
