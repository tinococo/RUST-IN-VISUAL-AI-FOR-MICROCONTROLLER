# Monitor basado en nuestra bibliografía

## Fuente y objetivo

El archivo scripts/literature/bibliography.json contiene 40 registros de la tabla bibliográfica compartida el 26 de noviembre de 2026 (Markdown pegado.md). Se conserva el número original, título, apellido del primer autor, año de la columna, DOI o arXiv citado y URL. No se copian asignaciones a integrantes ni justificaciones internas. Son registros para auditoría, no una bibliografía definitiva aprobada. references.bib permanece sin cambios hasta revisión humana. Existen discrepancias entre años, títulos e identificadores/URL; por ejemplo #23, #25–#33 y #35 requieren revisión. #24 y #37 comparten un arXiv, pese a títulos distintos. No se supone que ambos sean correctos.

## Operaciones

- audit: consulta batch de los 40 identificadores en Semantic Scholar. Compara título, primer autor, año e identificador; advierte discrepancias. Para DOI de arXiv se consulta el identificador arXiv y se señala si el DOI no está confirmado por la API. Es una comprobación parcial de metadatos, no verificación de todos los autores ni revisión editorial.
- follow: excluye referencias ya identificadas, rota tres fuentes por día y consulta sus citas y recomendaciones. Selecciona hasta cinco publicaciones con fecha explícita dentro de los últimos 90 días. No es una búsqueda exhaustiva: se recuperan hasta 50 resultados de cada endpoint sin paginación; la recomendación no demuestra una mejora científica.
- references: consulta hasta 50 referencias citadas por una fuente identificada, mediante su número original. Selecciona hasta 20 candidatos.
- query: consulta técnica manual, hasta 20 candidatos; incluye fuentes ya conocidas cuando son pertinentes. No incluir preguntas que revelen resultados inéditos en inputs de un workflow público.

El workflow diario ejecuta follow a las 08:17 de Perú (horario aproximado). La ejecución manual inicia en audit y sin publish. Se mantienen intervalos de 3 segundos y reintentos ante 429; el límite real de la API Key prevalece. El cache conserva hashes de notificaciones de follow, pero no es almacenamiento permanente. Los modos manuales pueden repetir resultados por diseño.

## Uso

1. Integrar el pull request tras revisar la tabla original y el código.
2. Abrir Actions > Monitor bibliográfico > Run workflow > main. Elegir audit, sin publish. Los logs públicos muestran recuentos. El informe de Discord muestra los valores originales y devueltos por la API, títulos, hasta seis autores y número de citas.
3. Después de verificar los términos de autorización de Semantic Scholar y usar un canal privado autorizado, crear LITERATURE_MONITOR_ENABLED=true en Repository variables y ejecutar audit con publish para recibir el informe de inconsistencias en Discord.
4. Probar follow con publish para recibir candidatos recientes. Si no hay candidatos no se envían mensajes. references acepta el número de la fuente; query acepta una pregunta técnica de búsqueda.
5. Para consultar datos completos localmente, sin publicar, configurar SEMANTIC_SCHOLAR_API_KEY localmente y ejecutar desde la raíz:

    py -3 scripts/literature/bibliography_monitor.py --mode audit --local-report .literature-state/audit.json

El informe local contiene los metadatos devueltos y debe mantenerse privado. No se permite --local-report en GitHub Actions. No se publican respuestas completas, abstracts, PDFs ni datos inéditos en GitHub. Los mensajes Discord son candidatos pendientes de revisión. El bot no usa un modelo de lenguaje ni interpreta automáticamente el contenido matemático de los papers.

## Validación pendiente

La primera versión del cliente superó cinco pruebas unitarias y una ejecución real (46318510631, 29 de noviembre de 2026) con reintentos 429. Esta ampliación requiere nuevas pruebas y una ejecución real. Las pruebas unitarias no usan credenciales. No modificar references.bib automáticamente.

Fuentes: [Academic Graph API](https://api.semanticscholar.org/api-docs), [Recommendations API](https://api.semanticscholar.org/api-docs/recommendations), [acuerdo de licencia](https://api.semanticscholar.org/license/).
