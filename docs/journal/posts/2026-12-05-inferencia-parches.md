---
date: 2026-12-05
---

# Inferencia por parches de MCUNetV2: diagnóstico, cifras del paper y contraste con TinyEngine

**Objetivo.** Diagnosticar y corregir la simulación de la inferencia por parches de MCUNetV2/TinyEngine (etapa E, memoria). La técnica no es nuestra. Había que reproducir las cifras de MobileNetV2 del paper y clasificar las discrepancias con el planificador real de TinyEngine. Detalle en [Inferencia por parches](../../model-analysis/inferencia-por-parches.md).

<!-- more -->

## Qué se hizo

- Se copió a la rama `investigacion/inferencia-parches` el trabajo anterior, que estaba sin commit en otro árbol de trabajo: los dos scripts, los CSV y el documento. Se trabajó sobre las copias.
- Se volvió a ejecutar el planificador real de TinyEngine (`getPatchParams` → `patchResize` → `allocateMemory`) sobre los 17 modelos que admite. Sus 2928 filas coinciden con las anteriores, y se añadieron los bytes vivos de la etapa y del resto.
- Se leyó el paper #16:
    - Figura 1 (p. 2).
    - §2 (p. 3).
    - Tabla 1 y patrón de 75×75 (p. 4).
    - Perfilado analítico del §4 (p. 5).

    Las barras de la Figura 1 se midieron sobre la página rasterizada a 600 ppp.
- Se leyó el perfilador público `count_peak_activation_size` de `mit-han-lab/mcunet`.
- Se volcaron los rectángulos del asignador de TinyEngine en casos concretos de `wv-benx13` para confirmar cada convención.

## Resultados

- **Causa del fallo con MbV2.** La etapa por parches ya estaba bien: 162 288 B. El error tenía dos partes:
    - El corte del paper es el paso 15 (el stem y los bloques 1-4), no el 23. El script anterior numeraba los bloques sin contar el stem.
    - El pico de 196 kB era el atajo residual en la proyección del bloque 5, que el perfilado del paper no cuenta.
- **Cifras reproducidas.** Con la política `analitica_mcunetv2` (`PAD` fusionados, depthwise in situ y `ADD` fusionado con la proyección) se obtienen 1 404 928 B = **1372 kB** capa a capa y 175 616 B = **171,5 kB → 172 kB** con 4×4 (Fig. 1 y Tabla 1). También se reproducen el parche de entrada de 75×75 y los 130 M de MAC de la etapa, un +42 %.
- **Contraste con TinyEngine.** Se compararon 2288 casos. Con la simulación de la memoria necesaria coinciden con la arena 95. Con seis convenciones de TinyEngine emuladas por separado, coinciden **2206 con los bytes vivos y 1927 con la arena**. Las convenciones son: el temporal fuera de la arena, el parche uniforme sin recorte del halo, el búfer completo y el parche de salida vivos hasta el final de la red, los atajos de cruce con tamaño de parche, la salida del `ADD` sin redimensionar y la alineación a 4 B. Quedan 82 casos sin explicar: 54 con `MAX_POOL_2D` en la etapa, 25 con salida no cuadrada y 3 sin rasgo identificado.
- **Separación de la memoria.** En los 2288 casos, la arena de TinyEngine es 1,75 veces la memoria arquitectónica necesaria (mediana). El aporte dominante es el halo uniforme: en los cortes profundos supera los 10 MB; por ejemplo, 10 222 112 B en `proxyless-w03-r176` con $n=3$ y corte en el paso 117, frente a 257 024 B de memoria arquitectónica.

## Decisiones

- Las convenciones de TinyEngine son opciones de emulación aparte. El modelo base de la simulación no se ajustó para que cuadre con TinyEngine.
- La política `arquitectonica` es una cota de planificación y una propuesta de runtime, no una medición.

## Limitaciones y pendientes

- Todo es planificación en host; no hay medición en un MCU.
- **No demostrado:**
    - Los MAC totales de la Tabla 1 (330 M, +10 %).
    - Las barras amarillas de la Figura 1.
    - La causa de los 82 casos restantes.
    - El comportamiento del código C que genera TinyEngine. No se comprobó, por ejemplo, la falta de cobertura cuando $D \bmod n\neq 0$, ni si un atajo de cruce con tamaño de parche produce resultados erróneos.
- TinyEngine no pudo parsear el TFLite de MbV2 de Keras (`TypeError`), así que no hay cifra de TinyEngine para el caso del paper.
