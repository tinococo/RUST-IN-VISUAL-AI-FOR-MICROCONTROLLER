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
