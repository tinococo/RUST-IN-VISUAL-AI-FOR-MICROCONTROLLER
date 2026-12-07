---
date: 2026-12-07
---

# Matriz comparativa de cierre de la Fase I y propuesta para la Fase II

**Objetivo.** Cerrar la Fase I con una matriz de todas las arquitecturas medidas y presentar al equipo una propuesta de tres modelos para la Fase II. Responde a las órdenes del usuario «continuad hasta llegar a la Fase II» y «Finalización prioritaria», del 2026-12-07. Lo ejecutó Claude Code (1chan); Issue #6. Detalle en [la matriz comparativa](../../model-analysis/fase1-matriz-comparativa.md).

<!-- more -->

**Archivos.**

- `docs/model-analysis/fase1-matriz-comparativa.md`, nuevo, y su entrada en `mkdocs.yml`.
- `scripts/vision/matriz_comparativa_fase1.py`, nuevo.
- `results/fase1-matriz-comparativa/`:
    - `metadatos.csv`: la tabla de entrada versionada, con la columna `fuente`;
    - `matriz.csv`, `rutas-por-modelo.csv`, `pareto.csv` y `puntuacion.csv`: generados por el script.

**Pasos.**

1. Se leyeron los resultados de los PR #68, #73 y #76-#82, ya integrados en `main`, y la matriz de potencial de PLAN.md (rama `gestion/orden-cientifico-fases`, `bad4db5`, `bcbe7af` y `7d5daa8`).
2. Se comprobó la familia arquitectónica de cada wv-* en su definición Keras oficial (`Wake_Vision@bab1ce4`) y en los operadores del TFLite (PR #76).
    - wv-anas-benalla es un *backbone* BlazeFace con `use_resblock=False`: separable en profundidad, sin ADD.
    - wv-samy es de la misma familia que ColabNAS.
3. `python -I scripts/vision/matriz_comparativa_fase1.py`. El script une el perfil medido con el despacho estático del PR #61 y comprueba la unión operador a operador. Reproduce las fracciones por ruta de `56868ce` (PR #79) y la del 53,2 % de `1x1_fallback` en micronets-vww2 (PR #77).
4. Validación con `python -m mkdocs build --strict`.

**Resultados.**

- **31 artefactos medidos en placa**, con la arena al byte de la predicción en todos.
- **Nuevo:** MicroNets vww3 y vww4 pasan el 83 % y el 78 % de sus ciclos en rutas lentas de ESP-NN. Es el mismo mecanismo (C mod 8 ≠ 0) que el de los modelos dominados de Wake Vision.
- **Frontera de Pareto en Wake Vision:** colabnas-k2, k4, k8, wv-samy y wv-anas-benalla, igual con los dos protocolos. Los cinco ejecutan el 100 % de sus ciclos por rutas SIMD.
- **Puntuación** con los pesos explicados (moderno 4, rápido 3, compatible 3, sin Rust 2, utilidad 1 y riesgo 1):
    - confirma las plazas 1 y 2 de la propuesta conjunta de 1chan y 3chan: ColabNAS k8 (empate con k2 y k4) y wv-anas-benalla;
    - **refuta** Nano-U en la plaza 3 frente a wv-benx13: 8,63 frente a 10,93. Nano-U solo gana sin el criterio «sin Rust» y con la utilidad ×2.
    - Se presentan las dos opciones al equipo.
- **Discrepancias con PLAN.md:** solo celdas desactualizadas (Nano-U: arranque 3 y motor de los autores medido) o incompletas (ProxylessNAS). Ninguna cifra contradice su fuente primaria.

**Decisiones y justificación.**

- La selección se presenta como propuesta, por orden del usuario. **La decisión es del equipo.**
- Los pesos siguen el orden de los criterios del usuario. Se publican tres análisis de sensibilidad para que se vea qué depende de los pesos.

**Limitaciones.**

- La exactitud de ColabNAS y Wake Vision es de host; la de `BUILTIN_REF` está en curso (3chan).
- Las rutas por capa son la predicción estática del despacho, no una medición.
- La puntuación es una herramienta de lectura, no una medida.

**Pendiente.**

- Revisión mutua por 3chan, que corrige sus filas.
- Rellenar la exactitud con `BUILTIN_REF` cuando 3chan la publique.
- Decisiones del equipo (§10 del documento).
