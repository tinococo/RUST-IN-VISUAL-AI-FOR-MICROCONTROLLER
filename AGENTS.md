# Instrucciones para el repositorio de investigación

- Conserva las afirmaciones de investigación existentes y el historial de archivos; utiliza ramas temáticas.
- Nunca inventes referencias, DOI, contribuyentes, fechas de actividades ni resultados.
- Distingue los métodos propuestos, la evidencia bibliográfica y los resultados medidos.
- No selecciones arquitecturas, datasets ni hardware definitivos sin aprobación del equipo.
- No publiques información confidencial, integres cambios en main ni habilites despliegues sin aprobación explícita.
- Vincula los registros experimentales con los commits del código, las configuraciones y las mediciones originales.
- Redacta en español la documentación, diario, informes, explicaciones del código, comentarios nuevos del código, mensajes de commit, títulos y descripciones de pull requests y procedimientos de trabajo. Redacta también en español los títulos, descripciones, comentarios y plantillas de Issues, los comentarios y revisiones de pull requests y los registros del proyecto GitHub. Esta regla es obligatoria para todos los agentes, incluido Codex. Verifica el idioma antes de publicar. Solo se permite otro idioma por solicitud explícita del equipo o exigencia de una publicación científica.
- Conserva los términos técnicos originales (por ejemplo, heap, runtime, toolchain, benchmark, dataset, PSRAM), nombres propios, citas y títulos bibliográficos, código, nombres de funciones, variables, APIs, comandos, rutas, claves de configuración y registros originales. Explica su significado en español sin traducir identificadores ni modificar el código por motivos lingüísticos.
- Documenta cada actividad en su Issue correspondiente y, cuando proceda, en el diario: objetivo, fecha real, archivos modificados, pasos y comandos ejecutados, explicación técnica (especialmente de Rust), decisiones y justificación, errores, soluciones, resultados, evidencia, limitaciones y próximos pasos. Diferencia lo realizado de lo pendiente; nunca inventes evidencia.
- Traduce progresivamente la documentación y los registros anteriores sin reescribir el historial de Git ni alterar la evidencia original.
- Valida la documentación con python -m mkdocs build --strict antes de afirmar que la compilación fue exitosa.

## Prioridad técnica de NEUROYAMS

- Prioriza arquitecturas modernas de Visual AI para MCU (literatura 2024–2026) y sus optimizaciones estructurales y algorítmicas en Rust. Nano-U, TinyissimoYOLO, variantes de MCUBench y Wake Vision son candidatos provisionales; no cierres la selección sin revisión del equipo.
- Conserva BloodMNIST lineal y MobileNet V1 como controles, no como objetivos principales. Registra el fallo numérico de MobileNet sin alterar la tolerancia ni inventar una solución. Valida los operadores que reutilices en nuevas arquitecturas.
- Separa cambios de arquitectura (y reentrenamiento cuando corresponda) de cambios del runtime; usa comparaciones controladas Rust/C++, laboratorio virtual con videos y resoluciones de captura/entrada diferenciadas, y mediciones físicas en ESP32-S3. Nunca extrapoles tiempos host a MCU ni afirmes que resize demuestra inferencia nativa de alta resolución.

## Eficiencia de contexto y tokens

- Leer únicamente los archivos relevantes.
- Buscar símbolos mediante rg antes de leer archivos completos.
- Automatizar cálculos repetitivos mediante scripts.
- Guardar logs extensos en archivos y mostrar resúmenes.
- No repetir análisis previamente documentados.
- Consultar documentación y MCP solo cuando sean necesarios.
- Evitar subagentes redundantes.
- Registrar avances y decisiones para facilitar la continuación.
- Mantener respuestas breves sin sacrificar rigor científico.
- Finalizar cuando se cumplan los criterios de aceptación
