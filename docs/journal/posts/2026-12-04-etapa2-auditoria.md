---
date: 2026-12-04
---

# Etapa 2: inventario físico, verificación bibliográfica y auditoría de políticas de memoria

**Objetivo.** Primera actividad de la segunda etapa: recuperar la evidencia del PR #48 (revertido en el PR #50) sin restaurarlo, auditar qué modelos están realmente en el laboratorio, verificar las 20 referencias del PR #49 y corregir el estado científico de cada arquitectura. Lo hizo el agente de apoyo el 4 de diciembre de 2026 en la rama `investigacion/auditoria-tinyai-etapa2`.

<!-- more -->

**Pasos y resultados.**

1. **MkDocs.** La reversión del PR #48 dejó en `mkdocs.yml` una entrada a una página inexistente, y `mkdocs build --strict` abortaba. Se retiró solo esa línea.
2. **Evidencia del PR #48.** Se extrajo con `git archive a19021f` a `NEUROYAMS-LAB/evidencia/pr48-a19021f`, fuera del repositorio.
3. **[Inventario](../../model-analysis/inventario-modelos.md).**
    - 39 archivos reales y 2 familias sin artefacto.
    - Los 35 TFLite coinciden en SHA-256 con el PR #48.
    - La adquisición desde fuentes oficiales es reproducible (35 de 35).
    - ML-zoo se trasladó a `Arm-Examples`.
    - TinyissimoYOLO no tiene `LICENSE`.
4. **[Bibliografía](../../literature/verificacion-20.md).**
    - Las 20 referencias existen. Las discrepancias son de versión o fecha en #5, #10, #17, #18, #19 y #20.
    - `references.bib` se generó desde metadatos oficiales.
    - Hay 14 textos completos indexados por página.
5. **[Auditoría de políticas](../../model-analysis/auditoria-politicas-memoria.md).**
    - Se ejecutó el planificador real de TinyEngine.
    - Su «kB» publicado es KiB del total arena + im2col + kernel.
    - La simulación corregida coincide byte a byte con su arena en 17 de 17 modelos.
    - Se documentaron los supuestos implícitos de TinyEngine y nueve casos numéricos.
6. **[Estado de los modelos](../../model-analysis/estado-modelos.md).** Matriz por modelo con cinco estados e HTML interactivo.

**Errores y soluciones.**

- **API LFS:** respondía 307 por el traslado de ML-zoo; se usa la URL nueva.
- **MDPI:** responde 403 a la descarga automatizada; no se intenta evitarlo.
- **Python aislado:** `python -I` ignora `PYTHONIOENCODING`; se usa `sys.stdout.reconfigure`.
- **Datos derivados:** una tabla derivada escrita a mano tenía 5 valores de scratch aproximados; se regeneró desde el CSV.
- **Comparador de autores:** daba falsos positivos con el formato «Apellido, Nombre» de NeurIPS; corregido.
- **Simulación frente a TinyEngine:** discrepaba en 2 modelos por el `QUANTIZE` de la entrada float, que TinyEngine omite (`SKIP_OPs`).

**Decisiones.**

- No restaurar los resultados del PR #48. Se regeneran en `results/modelos/tinyai-tflite-auditado` con el analizador auditado.
- Crear `.tinyengine-venv` aislado en lugar de modificar `.reverse-venv`.
- No ejecutar modificaciones de runtime: el diseño de los experimentos A-E queda para revisión del equipo.

**Limitaciones.** Todo es planificación y análisis en host; no hay mediciones en ningún MCU.

**Próximos pasos.**

1. Validación numérica en Rust de los TFLite (`tract-tflite` o MicroFlow).
2. Pruebas pendientes de V8 y de las variantes.
3. MCUNetV2 por parches.
