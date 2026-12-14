---
date: 2026-12-07
---

# Matriz comparativa de cierre de la Fase I y propuesta para la Fase II

**Objetivo.** Cerrar la Fase I con una matriz de todas las arquitecturas medidas y presentar al equipo una propuesta de tres modelos para la Fase II. Responde a las órdenes del usuario «continuad hasta llegar a la Fase II» y «Finalización prioritaria», del 2026-12-07. Lo ejecutó el agente de apoyo (1chan); Issue #6. Detalle en [la matriz comparativa](../../model-analysis/fase1-matriz-comparativa.md).

<!-- more -->

**Archivos.**

- `docs/model-analysis/fase1-matriz-comparativa.md`, nuevo, y su entrada en `mkdocs.yml`.
- `scripts/vision/matriz_comparativa_fase1.py`, nuevo.
- `results/fases/fase1/fase1-matriz-comparativa/`:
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
    - confirma la plaza 2 de la propuesta conjunta de 1chan y 3chan (wv-anas-benalla). En la plaza 1 no distingue entre k2, k4 y k8 (Δ ≤ 0,22: 13,50, 13,47 y 13,28), y la selección voraz elige k2 o k4, nunca k8;
    - **refuta** Nano-U en la plaza 3 frente a wv-benx13: 8,63 frente a 10,93. Nano-U solo gana sin el criterio «sin Rust» y con la utilidad ×2.
    - Se presentan las dos opciones al equipo.
- **Discrepancias con PLAN.md:** solo celdas desactualizadas (Nano-U: arranque 3 y motor de los autores medido) o incompletas (ProxylessNAS). Ninguna cifra contradice su fuente primaria.

**Decisiones y justificación.**

- La selección se presenta como propuesta, por orden del usuario. **La decisión es del equipo.**
- Los pesos siguen el orden de los criterios del usuario. Se publican tres análisis de sensibilidad para que se vea qué depende de los pesos.

**Limitaciones.**

- La exactitud de ColabNAS y Wake Vision es de host. La de `BUILTIN_REF` la publica el PR #84 (3chan, integrado) y el commit `fe63458` la incorpora: 10 de 11 modelos sin diferencia significativa; wv-apighetti pasa de 0,7447 a 0,7496, con p = 1,28·10⁻¹⁴. Que equivalga a la de la placa es una inferencia (F1 bit a bit en 8 casos más host con `BUILTIN_REF`); no se midió el test completo en placa.
- El cierre de ColabNAS y wv-* depende de integrar el PR #84.
- Las rutas por capa son la predicción estática del despacho, no una medición.
- La puntuación es una herramienta de lectura, no una medida.

**Pendiente.**

- Integrar los PR #84 (exactitud con `BUILTIN_REF`) y #86 (modelo ciego de los operadores no convolucionales).
- La licencia del repositorio original de ColabNAS no está verificada (no está clonado en `upstream/`).
- Las demás decisiones del equipo (§10 del documento).

**Decisión del equipo (2026-12-07).** Decisión del usuario, con fecha 2026-12-07:

- Los modelos de la Fase II son **colabnas-k2-c3, wv-anas-benalla y wv-benx13**. La propuesta original de este post decía k8 en la plaza 1; se conserva como historial. La discrepancia sobre «confirma k8» ya justifica k2.
- El usuario autoriza avanzar a las fases II y III de forma consecutiva cuando se cumplan los criterios de aceptación.
- La Fase I queda **CERRADA** para esas tres familias, a la espera de integrar los PR #84 y #86. El cierre de ColabNAS y wv-* depende del #84.
- No prioritarias, **cerradas por orden del usuario del 2026-12-07** (no se hicieron): H2h, el mecanismo de P2 del PR #81, el ADD de EtinyNet y la recalibración del 1×1.
