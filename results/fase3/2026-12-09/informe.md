# Informe de la Fase III: tres motores sobre tres modelos de Wake Vision

Fuente: arnés `scripts/fase2/arnes_fase3.py`. Ciclos = `ciclos_motor` (Invoke() medido por el dispositivo). **Lo medido en placa y lo simulado se separan**; el simulador usa un coste sintético y no mide hardware.

## Procedencia

| directorio | origen | arranque(s) | inicio UTC | commit del repositorio | commit del firmware | árbol sucio |
|---|---|---|---|---|---|---|
| 2026-12-09-arranque1 | esp32s3 | 1 | 2026-12-09T14:17:12.537424+00:00 | 8823cdfa83e1 | 9e7adf04c2dc | sí |
| 2026-12-09-arranque2 | esp32s3 | 2 | 2026-12-09T14:34:56.894153+00:00 | 8823cdfa83e1 | 9e7adf04c2dc | sí |


# Resultados (medido en placa)


## colabnas-k2-c3 (medido en placa)

### Disponibilidad (medido en placa)

| motor | arranque | estado | motivo |
|---|---|---|---|
| rust-equivalente | 1 | medido |  |
| rust-equivalente | 2 | medido |  |
| rust-optimizado | 1 | medido |  |
| rust-optimizado | 2 | medido |  |
| tflm-esp-nn | 1 | medido |  |
| tflm-esp-nn | 2 | medido |  |

### Equivalencia byte a byte frente a BUILTIN_REF (medido en placa)

| motor | arranque | fuente | n | idénticas | bytes distintos | idénticas entre motores |
|---|---|---|---|---|---|---|
| tflm-esp-nn | 1 | sintetica | 32 | 32 | 0 | 32/32 |
| tflm-esp-nn | 1 | wake_vision | 500 | 500 | 0 | 500/500 |
| rust-equivalente | 1 | sintetica | 32 | 32 | 0 | 32/32 |
| rust-equivalente | 1 | wake_vision | 500 | 500 | 0 | 500/500 |
| rust-optimizado | 1 | sintetica | 32 | 32 | 0 | 32/32 |
| rust-optimizado | 1 | wake_vision | 500 | 500 | 0 | 500/500 |
| tflm-esp-nn | 2 | sintetica | 32 | 32 | 0 | 32/32 |
| tflm-esp-nn | 2 | wake_vision | 500 | 500 | 0 | 500/500 |
| rust-equivalente | 2 | sintetica | 32 | 32 | 0 | 32/32 |
| rust-equivalente | 2 | wake_vision | 500 | 500 | 0 | 500/500 |
| rust-optimizado | 2 | sintetica | 32 | 32 | 0 | 32/32 |
| rust-optimizado | 2 | wake_vision | 500 | 500 | 0 | 500/500 |

### Exactitud top-1 en Wake Vision, IC de Wilson al 95 % (medido en placa)

| motor | arranque | aciertos | n | top-1 | IC 95 % | aciertos de BUILTIN_REF |
|---|---|---|---|---|---|---|
| tflm-esp-nn | 1 | 359 | 500 | 71.80 % | 67.70 % – 75.57 % | 359 |
| rust-equivalente | 1 | 359 | 500 | 71.80 % | 67.70 % – 75.57 % | 359 |
| rust-optimizado | 1 | 359 | 500 | 71.80 % | 67.70 % – 75.57 % | 359 |
| tflm-esp-nn | 2 | 359 | 500 | 71.80 % | 67.70 % – 75.57 % | 359 |
| rust-equivalente | 2 | 359 | 500 | 71.80 % | 67.70 % – 75.57 % | 359 |
| rust-optimizado | 2 | 359 | 500 | 71.80 % | 67.70 % – 75.57 % | 359 |

### Latencia, ciclos del motor (medido en placa)

| motor | arranque | mediana | fría (mediana) | dispersión | mín – máx | cociente frente a TFLM |
|---|---|---|---|---|---|---|
| rust-equivalente | 1 | 12 988 280 | 13 029 309 | 0.13 % | 12 978 476 – 12 995 554 | 13.767 |
| rust-equivalente | 2 | 12 988 291 | 13 028 570 | 0.13 % | 12 978 480 – 12 995 547 | 13.767 |
| rust-optimizado | 1 | 4 911 837 | 4 939 504 | 0.21 % | 4 906 870 – 4 917 026 | 5.206 |
| rust-optimizado | 2 | 4 911 856 | 4 939 128 | 0.20 % | 4 906 805 – 4 916 681 | 5.206 |
| tflm-esp-nn | 1 | 943 432 | 1 087 576 | 0.17 % | 943 347 – 944 915 | 1.000 |
| tflm-esp-nn | 2 | 943 412 | 1 086 348 | 0.17 % | 943 347 – 944 930 | 1.000 |

Mediana y dispersión sobre las repeticiones no frías; el cociente se calcula en el mismo arranque, sin umbral de superioridad.

### Atribución por paso (medido en placa)

| motor | arranque | ciclos en inspección | suma de los pasos | suma / total | sobrecarga del perfilador |
|---|---|---|---|---|---|
| tflm-esp-nn | 1 | 1 102 600 | 1 095 400 | 99.3 % | 16.9 % |
| rust-equivalente | 1 | 13 052 430 | 13 049 498 | 100.0 % | 0.5 % |
| rust-optimizado | 1 | 4 961 399 | 4 959 432 | 100.0 % | 1.0 % |
| tflm-esp-nn | 2 | 1 103 736 | 1 096 536 | 99.3 % | 17.0 % |
| rust-equivalente | 2 | 13 050 927 | 13 047 995 | 100.0 % | 0.5 % |
| rust-optimizado | 2 | 4 961 762 | 4 959 795 | 100.0 % | 1.0 % |

### Memoria (medido en placa)

| motor | arranque | arena (B) | scratch (B) | arena + scratch (B) | pila (B) | arena total (B) | arena cabe | pila cabe |
|---|---|---|---|---|---|---|---|---|
| tflm-esp-nn | 1 | 18 188 | — | — | 2 544 | 245 760 | sí | sí |
| rust-equivalente | 1 | 15 008 | 0 | 15 008 | 752 | 245 760 | sí | sí |
| rust-optimizado | 1 | 15 008 | 0 | 15 008 | 1 040 | 245 760 | sí | sí |
| tflm-esp-nn | 2 | 18 188 | — | — | 2 544 | 245 760 | sí | sí |
| rust-equivalente | 2 | 15 008 | 0 | 15 008 | 752 | 245 760 | sí | sí |
| rust-optimizado | 2 | 15 008 | 0 | 15 008 | 1 040 | 245 760 | sí | sí |


## wv-anas-benalla (medido en placa)

### Disponibilidad (medido en placa)

| motor | arranque | estado | motivo |
|---|---|---|---|
| rust-equivalente | 1 | medido |  |
| rust-equivalente | 2 | medido |  |
| rust-optimizado | 1 | medido |  |
| rust-optimizado | 2 | medido |  |
| tflm-esp-nn | 1 | medido |  |
| tflm-esp-nn | 2 | medido |  |

### Equivalencia byte a byte frente a BUILTIN_REF (medido en placa)

| motor | arranque | fuente | n | idénticas | bytes distintos | idénticas entre motores |
|---|---|---|---|---|---|---|
| tflm-esp-nn | 1 | sintetica | 32 | 32 | 0 | 32/32 |
| tflm-esp-nn | 1 | wake_vision | 500 | 500 | 0 | 500/500 |
| rust-equivalente | 1 | sintetica | 32 | 32 | 0 | 32/32 |
| rust-equivalente | 1 | wake_vision | 500 | 500 | 0 | 500/500 |
| rust-optimizado | 1 | sintetica | 32 | 32 | 0 | 32/32 |
| rust-optimizado | 1 | wake_vision | 500 | 500 | 0 | 500/500 |
| tflm-esp-nn | 2 | sintetica | 32 | 32 | 0 | 32/32 |
| tflm-esp-nn | 2 | wake_vision | 500 | 500 | 0 | 500/500 |
| rust-equivalente | 2 | sintetica | 32 | 32 | 0 | 32/32 |
| rust-equivalente | 2 | wake_vision | 500 | 500 | 0 | 500/500 |
| rust-optimizado | 2 | sintetica | 32 | 32 | 0 | 32/32 |
| rust-optimizado | 2 | wake_vision | 500 | 500 | 0 | 500/500 |

### Exactitud top-1 en Wake Vision, IC de Wilson al 95 % (medido en placa)

| motor | arranque | aciertos | n | top-1 | IC 95 % | aciertos de BUILTIN_REF |
|---|---|---|---|---|---|---|
| tflm-esp-nn | 1 | 417 | 500 | 83.40 % | 79.89 % – 86.40 % | 417 |
| rust-equivalente | 1 | 417 | 500 | 83.40 % | 79.89 % – 86.40 % | 417 |
| rust-optimizado | 1 | 417 | 500 | 83.40 % | 79.89 % – 86.40 % | 417 |
| tflm-esp-nn | 2 | 417 | 500 | 83.40 % | 79.89 % – 86.40 % | 417 |
| rust-equivalente | 2 | 417 | 500 | 83.40 % | 79.89 % – 86.40 % | 417 |
| rust-optimizado | 2 | 417 | 500 | 83.40 % | 79.89 % – 86.40 % | 417 |

### Latencia, ciclos del motor (medido en placa)

| motor | arranque | mediana | fría (mediana) | dispersión | mín – máx | cociente frente a TFLM |
|---|---|---|---|---|---|---|
| rust-equivalente | 1 | 219 507 328 | 219 738 159 | 0.05 % | 219 456 783 – 219 572 359 | 49.643 |
| rust-equivalente | 2 | 219 507 598 | 219 737 895 | 0.05 % | 219 456 810 – 219 572 371 | 49.643 |
| rust-optimizado | 1 | 24 951 000 | 25 301 480 | 0.40 % | 24 916 398 – 25 015 563 | 5.643 |
| rust-optimizado | 2 | 24 950 958 | 25 302 010 | 0.40 % | 24 916 404 – 25 015 612 | 5.643 |
| tflm-esp-nn | 1 | 4 421 690 | 4 832 445 | 1.87 % | 4 381 369 – 4 464 142 | 1.000 |
| tflm-esp-nn | 2 | 4 421 686 | 4 831 930 | 1.87 % | 4 381 399 – 4 464 142 | 1.000 |

Mediana y dispersión sobre las repeticiones no frías; el cociente se calcula en el mismo arranque, sin umbral de superioridad.

### Atribución por paso (medido en placa)

| motor | arranque | ciclos en inspección | suma de los pasos | suma / total | sobrecarga del perfilador |
|---|---|---|---|---|---|
| tflm-esp-nn | 1 | 4 852 758 | 4 843 517 | 99.8 % | 9.7 % |
| rust-equivalente | 1 | 219 775 447 | 219 771 680 | 100.0 % | 0.1 % |
| rust-optimizado | 1 | 25 280 096 | 25 277 131 | 100.0 % | 1.3 % |
| tflm-esp-nn | 2 | 4 853 037 | 4 843 796 | 99.8 % | 9.8 % |
| rust-equivalente | 2 | 219 776 425 | 219 772 658 | 100.0 % | 0.1 % |
| rust-optimizado | 2 | 25 282 520 | 25 279 554 | 100.0 % | 1.3 % |

### Memoria (medido en placa)

| motor | arranque | arena (B) | scratch (B) | arena + scratch (B) | pila (B) | arena total (B) | arena cabe | pila cabe |
|---|---|---|---|---|---|---|---|---|
| tflm-esp-nn | 1 | 53 484 | — | — | 2 848 | 245 760 | sí | sí |
| rust-equivalente | 1 | 30 016 | 0 | 30 016 | 688 | 245 760 | sí | sí |
| rust-optimizado | 1 | 34 672 | 0 | 34 672 | 992 | 245 760 | sí | sí |
| tflm-esp-nn | 2 | 53 484 | — | — | 2 848 | 245 760 | sí | sí |
| rust-equivalente | 2 | 30 016 | 0 | 30 016 | 688 | 245 760 | sí | sí |
| rust-optimizado | 2 | 34 672 | 0 | 34 672 | 992 | 245 760 | sí | sí |


## wv-benx13 (medido en placa)

### Disponibilidad (medido en placa)

| motor | arranque | estado | motivo |
|---|---|---|---|
| rust-equivalente | 1 | medido |  |
| rust-equivalente | 2 | medido |  |
| rust-optimizado | 1 | medido |  |
| rust-optimizado | 2 | medido |  |
| tflm-esp-nn | 1 | medido |  |
| tflm-esp-nn | 2 | medido |  |

### Equivalencia byte a byte frente a BUILTIN_REF (medido en placa)

| motor | arranque | fuente | n | idénticas | bytes distintos | idénticas entre motores |
|---|---|---|---|---|---|---|
| tflm-esp-nn | 1 | sintetica | 32 | 32 | 0 | 32/32 |
| tflm-esp-nn | 1 | wake_vision | 500 | 500 | 0 | 500/500 |
| rust-equivalente | 1 | sintetica | 32 | 32 | 0 | 32/32 |
| rust-equivalente | 1 | wake_vision | 500 | 500 | 0 | 500/500 |
| rust-optimizado | 1 | sintetica | 32 | 32 | 0 | 32/32 |
| rust-optimizado | 1 | wake_vision | 500 | 500 | 0 | 500/500 |
| tflm-esp-nn | 2 | sintetica | 32 | 32 | 0 | 32/32 |
| tflm-esp-nn | 2 | wake_vision | 500 | 500 | 0 | 500/500 |
| rust-equivalente | 2 | sintetica | 32 | 32 | 0 | 32/32 |
| rust-equivalente | 2 | wake_vision | 500 | 500 | 0 | 500/500 |
| rust-optimizado | 2 | sintetica | 32 | 32 | 0 | 32/32 |
| rust-optimizado | 2 | wake_vision | 500 | 500 | 0 | 500/500 |

### Exactitud top-1 en Wake Vision, IC de Wilson al 95 % (medido en placa)

| motor | arranque | aciertos | n | top-1 | IC 95 % | aciertos de BUILTIN_REF |
|---|---|---|---|---|---|---|
| tflm-esp-nn | 1 | 410 | 500 | 82.00 % | 78.39 % – 85.12 % | 410 |
| rust-equivalente | 1 | 410 | 500 | 82.00 % | 78.39 % – 85.12 % | 410 |
| rust-optimizado | 1 | 410 | 500 | 82.00 % | 78.39 % – 85.12 % | 410 |
| tflm-esp-nn | 2 | 410 | 500 | 82.00 % | 78.39 % – 85.12 % | 410 |
| rust-equivalente | 2 | 410 | 500 | 82.00 % | 78.39 % – 85.12 % | 410 |
| rust-optimizado | 2 | 410 | 500 | 82.00 % | 78.39 % – 85.12 % | 410 |

### Latencia, ciclos del motor (medido en placa)

| motor | arranque | mediana | fría (mediana) | dispersión | mín – máx | cociente frente a TFLM |
|---|---|---|---|---|---|---|
| rust-equivalente | 1 | 84 622 531 | 84 848 812 | 0.04 % | 84 598 386 – 84 635 166 | 11.693 |
| rust-equivalente | 2 | 84 622 596 | 84 847 761 | 0.04 % | 84 598 384 – 84 635 082 | 11.693 |
| rust-optimizado | 1 | 13 511 290 | 13 873 030 | 0.38 % | 13 483 990 – 13 535 529 | 1.867 |
| rust-optimizado | 2 | 13 511 310 | 13 873 320 | 0.38 % | 13 483 993 – 13 535 568 | 1.867 |
| tflm-esp-nn | 1 | 7 237 321 | 7 601 385 | 0.46 % | 7 216 933 – 7 250 016 | 1.000 |
| tflm-esp-nn | 2 | 7 237 195 | 7 601 967 | 0.45 % | 7 217 014 – 7 249 826 | 1.000 |

Mediana y dispersión sobre las repeticiones no frías; el cociente se calcula en el mismo arranque, sin umbral de superioridad.

### Atribución por paso (medido en placa)

| motor | arranque | ciclos en inspección | suma de los pasos | suma / total | sobrecarga del perfilador |
|---|---|---|---|---|---|
| tflm-esp-nn | 1 | 7 656 470 | 7 647 439 | 99.9 % | 5.8 % |
| rust-equivalente | 1 | 84 827 990 | 84 824 448 | 100.0 % | 0.2 % |
| rust-optimizado | 1 | 13 845 754 | 13 842 538 | 100.0 % | 2.5 % |
| tflm-esp-nn | 2 | 7 654 940 | 7 645 909 | 99.9 % | 5.8 % |
| rust-equivalente | 2 | 84 827 239 | 84 823 697 | 100.0 % | 0.2 % |
| rust-optimizado | 2 | 13 846 206 | 13 843 231 | 100.0 % | 2.5 % |

### Memoria (medido en placa)

| motor | arranque | arena (B) | scratch (B) | arena + scratch (B) | pila (B) | arena total (B) | arena cabe | pila cabe |
|---|---|---|---|---|---|---|---|---|
| tflm-esp-nn | 1 | 107 612 | — | — | 2 832 | 245 760 | sí | sí |
| rust-equivalente | 1 | 45 072 | 0 | 45 072 | 688 | 245 760 | sí | sí |
| rust-optimizado | 1 | 29 536 | 0 | 29 536 | 992 | 245 760 | sí | sí |
| tflm-esp-nn | 2 | 107 612 | — | — | 3 056 | 245 760 | sí | sí |
| rust-equivalente | 2 | 45 072 | 0 | 45 072 | 688 | 245 760 | sí | sí |
| rust-optimizado | 2 | 29 536 | 0 | 29 536 | 992 | 245 760 | sí | sí |


## Contraste con la predicción de PT3.0 (medido en placa)

_`prediccion-fase3.json` no tiene la forma esperada (`predicciones`): no se contrasta._


![Latencia por modelo y motor (medido en placa)](latencia-placa.svg)


![Memoria por modelo y motor (medido en placa)](memoria-placa.svg)


## Flash

Fuente: `tamanos-b0-b3.csv`. Los tres modelos comparten el binario: el delta es del motor con sus modelos y pesos, no por modelo.

| motor | delta | .text + .rodata (flash, B) | .data + .bss (DRAM, B) |
|---|---|---|---|
| tflm-esp-nn | B1 − B0 | 2 609 156 | 252 936 |
| rust-equivalente | B2 − B1 | 142 620 | 0 |
| rust-optimizado | B3 − B2 | 151 220 | 0 |


## Limitaciones

- La «fría» es la primera invocación de cada lote de k, no la primera tras el arranque.
- Los criterios piden 2 arranques: solo se informan los directorios entregados.
- Nada de lo marcado SIMULADO es medición de hardware.
