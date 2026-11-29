# Monitor bibliográfico de Semantic Scholar

## Objetivo

Detectar papers candidatos de TinyML, Visual AI, Rust y ESP32-S3 con una búsqueda diaria y enviar enlaces al canal privado del equipo mediante un Discord webhook. No utiliza Codex ni OpenAI API. No representa una revisión científica ni añade referencias automáticamente a references.bib.

## Arquitectura

GitHub Actions ejecuta Python 3.12, que consulta la Academic Graph API mediante el header x-api-key. Las consultas y el máximo de cinco papers por ejecución están en scripts/literature/config.json. El endpoint bulk recupera una página por consulta; se alternan las líneas temáticas y se deduplican los resultados por DOI o paperId mediante hashes SHA-256. El cache de Actions conserva los hashes entre ejecuciones, pero puede caducar, perderse o fallar; en ese caso pueden aparecer duplicados. No se almacena la respuesta completa de la API en GitHub.

## Configuración y seguridad

1. Revisar las condiciones particulares de la API Key y el [acuerdo de Semantic Scholar](https://api.semanticscholar.org/license/). Confirmar que el uso y la entrega a Discord están permitidos y limitar el canal a usuarios autorizados.
2. En Discord, crear un canal de texto privado, abrir Integrations > Webhooks > New Webhook, asignar nombre y copiar la URL.
3. En Settings > Secrets and variables > Actions crear los secrets SEMANTIC_SCHOLAR_API_KEY y DISCORD_WEBHOOK_URL. No publicar credenciales en archivos, Issues, capturas o logs.
4. Tras integrar el pull request a main, abrir Actions > Monitor bibliográfico > Run workflow, sin marcar publish. Verificar que las consultas y pruebas terminen correctamente.
5. Solo después de confirmar autorización, crear una Repository variable (no secret) LITERATURE_MONITOR_ENABLED con valor true. Ejecutar manualmente con publish marcado y comprobar el canal.
6. La programación propuesta es 08:17 hora de Perú todos los días (13:17 UTC). El horario puede sufrir retrasos. Cambiar la variable a false o eliminarla detiene los envíos programados; también se puede deshabilitar el workflow.

El workflow no ejecuta código de pull requests con secrets, requiere main y tiene permissions contents: read. Revisar cuidadosamente cambios futuros al workflow; quienes pueden modificar código ejecutado con secrets son de confianza. No imprimir URLs privadas ni tokens. El webhook no lee mensajes ni responde a comandos.

## Pruebas y limitaciones

En PowerShell, desde la raíz:

    py -3 -m unittest discover -s scripts/literature -p "test_*.py"

Las pruebas usan datos ficticios y no hacen solicitudes de red. La validación real necesita la API Key y el webhook del equipo. Las consultas buscan publicaciones con fecha reciente, no garantizan exhaustividad ni relevancia. El DOI se reporta sin verificación externa. No se descargan abstracts ni PDFs. La deduplicación es de mejor esfuerzo; un fallo tras el envío o pérdida de cache puede causar repeticiones. Los límites se deben ajustar a la autorización concedida.

Documentación oficial: [Semantic Scholar API](https://api.semanticscholar.org/api-docs), [Discord Webhooks](https://support.discord.com/hc/en-us/articles/228383668-Intro-to-Webhooks), [GitHub Actions](https://docs.github.com/en/actions).

## Diagnóstico de la primera ejecución

La primera ejecución manual (run 46318040367) completó las cuatro pruebas unitarias, pero falló al consultar Semantic Scholar. El mensaje inicial era genérico, por lo que no se puede confirmar la causa. La revisión añade códigos HTTP, número de consulta y reintentos con espera progresiva, sin imprimir credenciales, URL privadas ni cuerpos de respuesta. Una nueva ejecución en modo de prueba es necesaria para determinar la causa real. HTTP 401/403 indica un problema de autorización o acceso; 429 indica un límite de solicitudes; 5xx indica un problema del servicio. No se ha confirmado todavía la conectividad con Discord.


## Actualización

El flujo actual se describe en [Monitor basado en nuestra bibliografía](bibliography-monitor.md). Esta página conserva el procedimiento y el incidente de la versión inicial como registro histórico.
