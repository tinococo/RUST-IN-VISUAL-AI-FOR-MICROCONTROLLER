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

## Orden científico de NEUROYAMS

Aprobado por el equipo el 2026-12-06. El reparto por familias y el estado de cada arquitectura se mantienen en `docs/gestion/PLAN.md`.

- Fase I: ingeniería inversa completa de todas las arquitecturas relevantes de los 20 papers. La responsabilidad es compartida entre 1chan y 3chan.
- Fase II: implementación equivalente y optimización en Rust, únicamente después de concluir la Fase I y obtener la aprobación del equipo.
- Fase III: validación funcional, compatibilidad y comparación experimental mediante NEUROYAMS LAB.

## Reglas de investigación

- No anticipar la optimización.
- No seleccionar definitivamente modelos sin aprobación.
- No modificar las implementaciones originales de referencia.
- No duplicar el análisis de kernels compartidos.
- Revisar mutuamente los resultados.
- Diferenciar predicciones, simulaciones y mediciones físicas.
- Mantener los resultados negativos y las discrepancias.
- Coordinar el uso exclusivo de COM12.
- Mantener main como única rama permanente.
- Registrar todos los resultados y procedimientos reproducibles.

## Trabajo inmediato (actualizado el 2026-12-07)

El estado de cada tarea se actualiza en `docs/gestion/PLAN.md`. No se interrumpen los experimentos en curso por tareas administrativas. Seguimos exclusivamente en la Fase I.

Prioridades del 2026-12-07:

- Priorizar las arquitecturas de Visual TinyAI de 2024–2026: Nano-U, MCU-MixQ, ColabNAS y las arquitecturas modernas disponibles en Wake Vision. Se levanta la instrucción anterior de estudiar Nano-U al final.
- Dejar temporalmente en espera los modelos que ya cuentan con implementaciones o investigaciones avanzadas en Rust, especialmente TinyissimoYOLO V8.
- Conservar MobileNet, MCUNet y MicroNets como referencias experimentales y controles comparativos.
- Finalizar ordenadamente los experimentos físicos en ejecución.
- Identificar qué arquitecturas modernas tienen mayor potencial en latencia, memoria, exactitud, compatibilidad y oportunidades de optimización.
- Respetar la disponibilidad y la licencia de los modelos. No confundir las reconstrucciones sintéticas con los modelos entrenados originales.

1chan:

- Análisis completo de Nano-U (con BU-Net como referencia) y de MCU-MixQ.
- MCUNet, MicroNets y ProxylessNAS como controles.

3chan:

- ColabNAS y las arquitecturas modernas de Wake Vision, con la evaluación de exactitud según ambos protocolos (réplica del código oficial y réplica del artículo).
- Medición física de Nano-U, que entrega a 1chan.
- MobileNet como control.
- Mantener NEUROYAMS LAB actualizado.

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
