---
date: 2026-12-06
---

# Fase I: inventario por dimensión de las familias de 1chan

**Objetivo.** Saber, para cada familia asignada a 1chan (TinyissimoYOLO y YOLO, MCUNet, MCUNetV2, MicroNets, MCU-MixQ y ProxylessNAS) y para cada una de las 12 dimensiones de la Fase I, qué está hecho, con qué evidencia y qué falta, sin repetir trabajo. Lo pidió el usuario y lo ejecutó el agente de apoyo (investigador, subagente de 1chan) el 6 de diciembre de 2026 (Issue #6). Resultado en [Fase I: inventario por dimensión de las familias de 1chan](../../model-analysis/fase1-inventario-1chan.md).

<!-- more -->

**Archivos.**

- `docs/model-analysis/fase1-inventario-1chan.md` (nuevo).
- `mkdocs.yml`: una entrada de navegación después de «Arena de TFLM con scratch de ESP-NN».
- Esta entrada del diario.

**Pasos.**

1. `git switch -c investigacion/fase1-inventario-1chan origin/main` en el worktree `CLAUDE1-WORKSPACE`, con `main` en `f07b719`.
2. Lectura de la tabla de responsables de `docs/gestion/PLAN.md` (rama `gestion/orden-cientifico-fases`, PR #74) y de `gh pr list` (PR #40-#74). El PR #73 sigue abierto: se cita como tal.
3. Lectura de los documentos de `docs/model-analysis/` y de la cobertura por modelo de los CSV de `results/`: qué modelos aparecen en `arena-por-modelo.csv`, `resumen-rutas.csv`, `dominio-recuantizacion.csv`, `tiempos.csv`, `tinyengine-plan.csv` y `mejor-por-modelo.csv`.
4. Tres lecturas nuevas, sin ejecutar nada:
    - `quantize_common.cc:66-67` de TFLM: `QUANTIZE` admite uint8 ↔ int8;
    - un `grep` de intrínsecos de ARM en `tinyengine@47bb283/TinyEngine/src`: 33 archivos;
    - la ausencia de la ruta `esp_nn_conv_s8_1x1` en el coste estático del PR #61.
5. Matriz familia × dimensión. El recuento de marcas por familia se comprobó con un script sobre la propia tabla, y las citas `archivo:línea` con `sed -n`.

**Resultados.**

- **Mejor cubiertas:** MCUNet y ProxylessNAS, con arquitectura, matemática, operadores, kernels y ensamblador completos para los artefactos oficiales. Reutilizan los PR #59, #61 y #64.
- **Medidas en la placa:** solo mcunet-in0 y micronets-vww2-oficial (PR #68 y #73).
- **Peor cubierta:** TinyissimoYOLO, todo en host FP32 con pesos aleatorios. No hay modelo INT8, ni kernels Xtensa, ni ejecución en el MCU.
- **Hueco transversal:** los 8 artefactos de 1chan que no están en los «18 modelos» de los PR #59, #61 y #64. Son las variantes UINT8 de Wake Vision de MCUNet y MicroNets, `tinyengine-vww` y `tinyengine-detection`.
- **Hueco nuevo:** la ruta `1x1_fallback` → `esp_nn_conv_s8_1x1`, que ejecuta el 53-54 % de los MAC de MicroNets VWW-3 y VWW-4, no tiene coste estático.
- **Límite del firmware:** con su arena estática de 245 760 B caben seis modelos de 1chan. Los otros siete necesitan PSRAM, que depende del PR #73.

**Decisiones.**

- Las discrepancias abiertas y los «no reproducido» o «no determinado» se marcan [!] como resultados, no como pendientes.
- No se incluyen optimizaciones (Fase II) ni trabajo de las familias de 3chan. Las dependencias con ellas se listan aparte.

**Validación.** `python -m mkdocs build --strict` (entorno `neuroyams-mkdocs-v8`): correcto.

**Limitaciones.**

- No se ejecutó nada ni se usó COM12.
- La matriz resume evidencia publicada, sin volver a verificarla.
- Los costes de la §5 son estimaciones de esfuerzo.

**Próximos pasos.** Los diez de la §5 del documento. Los primeros son:

1. extender el despacho, el dominio de recuantización y la arena a los 8 artefactos, en host;
2. medir F1 y la arena de cuatro modelos más que caben en la SRAM interna (necesita COM12);
3. analizar el kernel `esp_nn_conv_s8_1x1`.

Pendiente de revisión mutua por 3chan.
