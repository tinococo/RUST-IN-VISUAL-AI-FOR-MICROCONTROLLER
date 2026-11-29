# Resultados

Todavía no se han reportado benchmarks de inferencia de IA. Mantén las mediciones originales vinculadas a un protocolo, commit de código, versión del modelo y split del dataset. Reporta las ejecuciones fallidas y las desviaciones junto con las exitosas.

## Diagnóstico inicial de hardware (2026-11-28)

| Métrica | Resultado reportado |
|---|---|
| Flash | 16 MB |
| PSRAM inicializada | 8 388 608 bytes |
| Heap interno libre al inicio | 73 744 bytes |
| Heap total libre al inicio | 8 462 352 bytes |
| Prueba de memoria | PASS (1 048 576 bytes) |

Estos son hallazgos preliminares de diagnóstico, no resultados de rendimiento de inferencia. Consulta el [diario de puesta en marcha](journal/posts/2026-11-28-esp32s3-bringup.md) y la [guía de configuración](methodology/rust-esp32-setup.md). El directorio de resultados del repositorio contiene la transcripción seleccionada de terminal y el CSV. La revisión exacta del código fuente local sigue sin registrarse.
