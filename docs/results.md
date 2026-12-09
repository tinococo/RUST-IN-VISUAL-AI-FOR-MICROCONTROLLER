# Resultados y evidencia

Esta página orienta hacia los resultados interpretados. Los registros originales, tablas y artefactos reproducibles se conservan en el directorio `results/` del repositorio; cada informe debe indicar qué se midió, en qué entorno y cuáles son sus límites.

## Resultados por tema

- [Fase I y análisis de arquitecturas](model-analysis/index.md): análisis comparativos, reconstrucciones, mediciones físicas y validaciones de operadores.
- [Fases II y III](fase2/estado-fase2-fase3.md): estado de implementación, equivalencia y evaluación documentada.
- [Selección de detector de personas](model-analysis/detector-personas.md): evidencia de selección y artefactos asociados.
- [NEUROYAMS LAB](lab/index.md): validación de la infraestructura y registros de las sesiones físicas.
- [Hardware ESP32-S3](hardware.md): diagnóstico inicial de la plataforma y límites de esas mediciones.

## Cómo leer la evidencia

Las mediciones de placa, las ejecuciones en host, las predicciones estáticas y los modelos sintéticos son tipos de evidencia distintos. Cada informe debe mantener esa distinción y enlazar al protocolo, código, configuración y archivos originales disponibles. Las ejecuciones fallidas y las discrepancias se conservan junto con los resultados satisfactorios.

Para localizar los archivos por experimento y conocer las reglas de nombres, abre `results/README.md` en el repositorio.
