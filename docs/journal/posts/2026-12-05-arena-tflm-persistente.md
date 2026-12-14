---
date: 2026-12-05
---

# Cola persistente y memoria temporal del arena de TFLM

**Objetivo.** Completar la etapa E (Issue #15) con lo que faltaba del arena de TFLM en el ESP32-S3: la cola persistente y la memoria temporal de `Prepare` y de la planificación. Con eso se obtiene una arena mínima estimada para los 18 modelos. Lo ejecutó el agente de apoyo (1chan) entre el 5 y el 6 de diciembre de 2026. Es una simulación en host, no una medición. Detalle en [Cola persistente y memoria temporal del arena de TFLM](../../model-analysis/arena-tflm-persistente.md).

<!-- more -->

**Archivos.**

- `scripts/vision/arena_tflm_persistente_sizeof.cc`: sonda con `sizeof` y `alignof` de las estructuras de TFLM y del glue de ESP-NN.
- `scripts/vision/arena_tflm_persistente.py`: compila la sonda con el toolchain de Xtensa, lee los tamaños del objeto y simula la cola y el *head*/temp en el orden del código.
- `results/runtime/arena-tflm-persistente/`: tres CSV y `procedencia.json`.
- `docs/model-analysis/arena-tflm-persistente.md` y una entrada en `mkdocs.yml`.

**Pasos y comandos.**

1. Se leyó el flujo de `MicroInterpreter::AllocateTensors()` en `tflite-micro@c30ea54c`: `MicroAllocator::Create`, `StartModelAllocation`, Parse, `InitSubgraphs`, `PrepareSubgraphs`, `FinishPrepareNodeAllocations`, `FinishModelAllocation` y `CommitStaticMemoryPlan`. También se leyó cada `Init` y `Prepare` del glue de `esp-tflite-micro@131773e6` y de los kernels de referencia que se compilan.
2. Se compararon los blobs de 29 archivos entre los dos repositorios: 27 coinciden. Los dos restantes (`micro_interpreter.cc` y `micro_interpreter_graph.cc`) no cambian ninguna reserva.
3. Se clonaron las cabeceras de flatbuffers `v25.9.23`, la versión que exige `schema_generated.h`, en un directorio temporal.
4. Se ejecutó `../.tflite-venv/Scripts/python.exe -I scripts/vision/arena_tflm_persistente.py --flatbuffers <tmp>/flatbuffers-src/include --compilacion <tmp>/obj`. Se repitió con `--reutilizar-tamanos` y dio el mismo CSV.

**Explicación técnica.**

- La cola crece hacia abajo con `AlignPointerDown(tail - n, a)`. Las reservas que pasan por `context->AllocatePersistentBuffer` se alinean a 16 B; las internas del allocator, a `alignof`.
- Los temporales de `Prepare` no se liberan hasta el final del nodo: `DeallocateTemp` solo descuenta. Por eso una conv con ESP-NN acumula 7 `TfLiteTensor` temporales: 3 del glue y 4 de `CalculateOpDataConv`.
- Durante la planificación, el greedy toma todo el hueco libre y necesita 40 B por búfer.
- Los tamaños se compilaron con `xtensa-esp32s3-elf-g++` 16.1.0. Por ejemplo, `TfLiteTensor` ocupa 40 B, `TfLiteEvalTensor` 12 B, `NodeAndRegistration` 32 B y `AllocationInfo` 24 B.
- Este trabajo no incluye código Rust.

**Resultados.**

- En los 18 modelos, la fase que fija la arena es la final: arena mínima estimada = *head* de la etapa E + cola persistente. Las tablas temporales (de 5,8 kB a 28 kB) caben en el hueco que después ocupa el *head*.
- La cola persistente va de 7 900 B (Nano-U) a 151 000 B (TinyEngine MCUNetV2-large). Es del 4,3 % al 46,9 % de la arena estimada.
- Los multiplicadores y desplazamientos por canal son del 30 % al 85 % de la cola.
- Casos extremos:
    - mcunet-in0: 87 040 B de *head* y 164 048 B de arena (×1,88);
    - micronets-vww2: de 68 624 B a 107 424 B;
    - person-detect: de 73 904 B a 101 024 B;
    - mobilenetv2-wv: solo +4,5 %.

**Limitaciones.** No hay medición en el ESP32-S3: la arena mínima está NO DEMOSTRADA en el dispositivo. Cinco estructuras locales de `.cc` se replicaron a mano para compilarlas. No se cuenta la RAM fuera del arena.

**Próximos pasos.**

1. Medir `arena_used_bytes()` tras `AllocateTensors()` en el ESP32-S3 con mcunet-in0, micronets-vww2 y person-detect, y contrastarlo con `requisito_final_B`.
2. Revisión científica por 3chan.
