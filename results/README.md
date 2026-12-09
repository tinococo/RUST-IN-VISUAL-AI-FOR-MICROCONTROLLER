# Resultados y evidencia original

`results/` conserva registros originales, tablas y artefactos derivados de los experimentos. La interpretación y las conclusiones se documentan en `docs/`, enlazando a la evidencia que las respalda.

## Mapa por tema

| Tema | Ubicaciones principales |
|---|---|
| Análisis y reconstrucción de arquitecturas | `ingenieria-tinyissimo-v8/`, `reconstruccion-arquitecturas/`, `universo-arquitecturas/`, `variantes-tinyissimo/`, `tinyai-tflite-auditado/` |
| Fase I: modelos y mediciones por grupo | `fase1-1chan/`, `fase1-3chan/`, `fase1-3chan-placa/`, `fase1-matriz-comparativa/`, `fase1-nanou/`, `fase1-nanou-motor-autores/`, `fase1-rutas-dw/`, `mcu-fase1-1chan/` |
| Fases II y III | `fase2/`, `fase3/`, `detector-personas/`, `neuroyams-lab/` |
| Laboratorio y placa | `neuroyams-lab/`; el bring-up del 28 de noviembre y el control de visión del 29 de noviembre están separados por sesión |
| Runtime, kernels y memoria | `runtime-v8/`, `kernels-esp-nn/`, `arena-intervalos-v8/`, `arena-tflm-esp-nn/`, `arena-tflm-persistente/`, `mcu-arena-tflm-esp32s3/`, `auditoria-politicas/`, `perfil-muestreo/` |
| Validación y protocolos | `validacion-rust-tflite/`, `protocolo-experimentos-fisicos/`, `inferencia-parches/`, `slbc-empaquetado/`, `bibliografia-verificacion/` |

Los archivos se agrupan por línea de trabajo y, cuando hay varias sesiones, por fecha dentro de esa carpeta. Se conservan los nombres y contenidos de los registros; al cambiar una ruta, actualiza sus enlaces en documentación y código.

## Añadir evidencia

1. Guarda el registro original junto a los artefactos derivados de la misma sesión o serie.
2. Incluye fecha y tema en el nombre cuando ayuden a distinguir mediciones; no reemplaces una salida anterior al repetir un experimento.
3. Enlaza el archivo desde el informe o diario correspondiente e identifica el commit de código, configuración, modelo, protocolo y dataset/split cuando estén disponibles.
4. Separa mediciones físicas, mediciones host, predicciones y resultados sintéticos. Registra fallos y datos faltantes; no completes valores ausentes por inferencia.
5. No añadas pesos, datasets restringidos, credenciales ni artefactos locales que el proyecto excluye.

Los registros fechados que estaban sueltos en la raíz se agruparon así:

- `neuroyams-lab/2026-11-28-bringup/`: diagnóstico inicial del ESP32-S3.
- `neuroyams-lab/2026-11-29-vision-control/`: pruebas host y de placa del control lineal.
- `ingenieria-tinyissimo-v8/benchmark-2026-12-02/`: benchmark y escalabilidad host de TinyissimoYOLO V8.

Los informes explicativos se encuentran en [`docs/results.md`](../docs/results.md), [análisis de modelos](../docs/model-analysis/index.md), [NEUROYAMS LAB](../docs/lab/index.md) y [plan de actividades](../docs/gestion/PLAN.md).
