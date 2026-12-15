# Resultados y evidencia original

`results/` conserva registros originales, tablas y artefactos derivados. La interpretación y las conclusiones se documentan en `docs/`, enlazando a la evidencia que las respalda. Las carpetas se agrupan por fase o naturaleza del trabajo; no se cambian los nombres ni contenidos de los archivos de evidencia.

## Mapa actual

| Área | Ubicación |
|---|---|
| Fase I | `fases/fase1/`: `detector-personas/`, `fase1-1chan/`, `fase1-3chan/`, `fase1-3chan-placa/`, `fase1-matriz-comparativa/`, `fase1-nanou/`, `fase1-nanou-motor-autores/`, `fase1-rutas-dw/`, `mcu-fase1-1chan/`. |
| Fase II | `fases/fase2/`: fixtures, inventario, motor optimizado, toolchain y v2. |
| Fase III | `fases/fase3/`: sesiones de placa, predicciones e informes. El informe final de la v5 está en `fases/fase3/2026-12-14-v5/`. |
| Figuras | `graficas-matlab/`: figuras en español (`graficas_neuroyams.m`) y figuras del artículo en inglés con la v5 (`graficas_neuroyams_en.m` → `articulo/`). |
| NEUROYAMS LAB | `laboratorio/neuroyams-lab/`: validaciones y sesiones del laboratorio. |
| Modelos y arquitecturas | `modelos/`: `ingenieria-tinyissimo-v8/`, `inventario-modelos/`, `reconstruccion-arquitecturas/`, `tinyai-tflite-auditado/`, `universo-arquitecturas/`, `variantes-tinyissimo/`. |
| Runtime, memoria y kernels | `runtime/`: `arena-intervalos-v8/`, `arena-tflm-esp-nn/`, `arena-tflm-persistente/`, `auditoria-politicas/`, `inferencia-parches/`, `kernels-esp-nn/`, `mcu-arena-tflm-esp32s3/`, `perfil-muestreo/`, `runtime-v8/`, `slbc-empaquetado/`. |
| Referencias | `referencias/bibliografia-verificacion/`. |
| Protocolos | `protocolos/protocolo-experimentos-fisicos/`. |
| Validaciones | `validaciones/rust-tflite/`. |

## Rutas anteriores

La siguiente tabla permite resolver las rutas de documentación o registros creados antes de esta organización:

| Ruta anterior | Ruta actual |
|---|---|
| `results/arena-intervalos-v8/` | `results/runtime/arena-intervalos-v8/` |
| `results/arena-tflm-esp-nn/` | `results/runtime/arena-tflm-esp-nn/` |
| `results/arena-tflm-persistente/` | `results/runtime/arena-tflm-persistente/` |
| `results/auditoria-politicas/` | `results/runtime/auditoria-politicas/` |
| `results/bibliografia-verificacion/` | `results/referencias/bibliografia-verificacion/` |
| `results/detector-personas/` | `results/fases/fase1/detector-personas/` |
| `results/fase1-1chan/` | `results/fases/fase1/fase1-1chan/` |
| `results/fase1-3chan/` | `results/fases/fase1/fase1-3chan/` |
| `results/fase1-3chan-placa/` | `results/fases/fase1/fase1-3chan-placa/` |
| `results/fase1-matriz-comparativa/` | `results/fases/fase1/fase1-matriz-comparativa/` |
| `results/fase1-nanou/` | `results/fases/fase1/fase1-nanou/` |
| `results/fase1-nanou-motor-autores/` | `results/fases/fase1/fase1-nanou-motor-autores/` |
| `results/fase1-rutas-dw/` | `results/fases/fase1/fase1-rutas-dw/` |
| `results/fase2/` | `results/fases/fase2/` |
| `results/fase3/` | `results/fases/fase3/` |
| `results/inferencia-parches/` | `results/runtime/inferencia-parches/` |
| `results/ingenieria-tinyissimo-v8/` | `results/modelos/ingenieria-tinyissimo-v8/` |
| `results/inventario-modelos/` | `results/modelos/inventario-modelos/` |
| `results/kernels-esp-nn/` | `results/runtime/kernels-esp-nn/` |
| `results/mcu-arena-tflm-esp32s3/` | `results/runtime/mcu-arena-tflm-esp32s3/` |
| `results/mcu-fase1-1chan/` | `results/fases/fase1/mcu-fase1-1chan/` |
| `results/neuroyams-lab/` | `results/laboratorio/neuroyams-lab/` |
| `results/perfil-muestreo/` | `results/runtime/perfil-muestreo/` |
| `results/protocolo-experimentos-fisicos/` | `results/protocolos/protocolo-experimentos-fisicos/` |
| `results/reconstruccion-arquitecturas/` | `results/modelos/reconstruccion-arquitecturas/` |
| `results/runtime-v8/` | `results/runtime/runtime-v8/` |
| `results/slbc-empaquetado/` | `results/runtime/slbc-empaquetado/` |
| `results/tinyai-tflite-auditado/` | `results/modelos/tinyai-tflite-auditado/` |
| `results/universo-arquitecturas/` | `results/modelos/universo-arquitecturas/` |
| `results/validacion-rust-tflite/` | `results/validaciones/rust-tflite/` |
| `results/variantes-tinyissimo/` | `results/modelos/variantes-tinyissimo/` |

Las rutas que aparecen dentro de registros históricos de procedencia y de commits anteriores describen el estado en que se generaron. Para resolverlas, usa este mapa; no edites esos registros como si fueran salidas nuevas.

## Añadir evidencia

1. Guarda cada registro junto a los artefactos derivados de la misma sesión o serie.
2. Incluye fecha y tema en el nombre cuando ayuden a distinguir mediciones; no reemplaces una salida anterior al repetir un experimento.
3. Enlaza el archivo desde el informe o diario correspondiente e identifica el commit de código, configuración, modelo, protocolo y dataset/split cuando estén disponibles.
4. Separa mediciones físicas, mediciones host, predicciones y resultados sintéticos. Registra fallos y datos faltantes; no completes valores ausentes por inferencia.
5. No añadas pesos, datasets restringidos, credenciales ni artefactos locales que el proyecto excluye.

Informes explicativos: [`docs/results.md`](../docs/results.md), [análisis de modelos](../docs/model-analysis/index.md), [NEUROYAMS LAB](../docs/lab/index.md) y [plan de actividades](../docs/gestion/PLAN.md).
