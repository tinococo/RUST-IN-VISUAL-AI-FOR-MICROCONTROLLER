# Guía de contribución

Utiliza una rama temática y un pull request para cada actividad de investigación. Haz referencia a un Issue cuando exista. Registra las fechas reales de las actividades y sus autores en el diario; enlaza las fuentes y la evidencia. Separa las hipótesis, los resultados de la literatura, las mediciones propias y las decisiones.

Redacta en español los mensajes de commits, pull requests, documentación, explicaciones y registros de trabajo. Mantén los Issues, sus comentarios y plantillas en inglés. Conserva los términos técnicos originales, el código, las funciones, los identificadores, los comandos y las fuentes originales. Explica los conceptos en español. Describe los procedimientos, problemas, soluciones, resultados y limitaciones con suficiente detalle para reproducirlos y comprenderlos.

Para previsualizar la documentación localmente en Windows PowerShell:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-docs.txt
.\.venv\Scripts\python.exe -m mkdocs serve
.\.venv\Scripts\python.exe -m mkdocs build --strict
```

Antes de enviar cambios, comprueba los enlaces, las licencias de los datos y si el equipo ha aprobado la divulgación pública. Este repositorio es público, incluidas sus ramas y pull requests. No incluyas borradores confidenciales, datasets identificables, credenciales ni hallazgos inéditos cuya divulgación no haya sido aprobada. Mantén los archivos generados del sitio y los entornos virtuales en local.
