---
date: 2026-12-05
---

# Planificador genérico y planificador de TFLM: corrección del desempate

**Objetivo.** Corregir el defecto que detectó el PR #59: `arena_greedy` de `analizar_tflite.py` decía reproducir el `GreedyMemoryPlanner` de TFLM, pero desempataba de otra forma. La corrección debía conservar la distinción entre un planificador genérico y el comportamiento específico de TFLM (Issues #6 y #15). La hizo el agente de apoyo (1chan) el 5 de diciembre de 2026; detalle en [Arena de TFLM con los scratch de ESP-NN, §6.1](../../model-analysis/arena-tflm-esp-nn.md).

<!-- more -->

**Archivos.**

- `scripts/vision/planificador_tflm.py` (nuevo): vidas de `AllocationInfoBuilder`, `greedy_tflm` y `arena_tflm`, con citas a `tflite-micro@c30ea54c`.
- `scripts/vision/test_planificador_tflm.py` (nuevo): 5 pruebas.
- `scripts/vision/analizar_tflite.py`: añade la clave `arena_tflm_B` y documenta `arena_greedy` como genérico. Además añade el directorio del script a `sys.path`, porque `python -I` no lo hace.
- `scripts/vision/arena_tflm_esp_nn.py`: usa el módulo compartido en lugar de su copia; sus CSV no cambian.
- `results/modelos/tinyai-tflite-auditado/`: `comparacion.csv` y los 35 `resumen.json` regenerados.

**Pasos y comandos.**

1. `python -I -m unittest discover -s scripts/vision -p test_planificador_tflm.py`.
2. `analizar_tflite.py --salida <temporal>` sobre los 35 modelos, con las rutas absolutas del manifiesto, como en el análisis original. Después, `diff` contra `results/modelos/tinyai-tflite-auditado/`.
3. Contraste de `arena_tflm_B` con `greedy_memory_planner.cc` compilado en el host.
4. `arena_tflm_esp_nn.py`, para comprobar que sus CSV no cambian.

**Resultados (simulación en host).**

- Las 5 pruebas se superan.
- `arena_tflm_B` coincide con el C++ original en 35 de 35 modelos.
- Solo cambian tres modelos: mcunet-in3 (+18 912 B) y micronets-vww3, en sus versiones oficial y de Wake Vision (+512 B cada una).
- Las demás columnas, incluida la comparación con TinyEngine, quedan idénticas.

**Error y solución.** En la primera ejecución falló el import del módulo nuevo: con `python -I` el directorio del script no entra en `sys.path`. Se añadió explícitamente, como ya hacía `arena_tflm_esp_nn.py`. La lista de modelos tenía además fines de línea `\r\n` y hubo que limpiarla.

**Limitaciones.** Es el *head* sin scratch: no incluye la cola persistente ni el scratch, que estudia el PR #59 para 18 modelos.
