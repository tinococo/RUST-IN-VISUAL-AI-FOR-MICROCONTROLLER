---
date: 2026-12-04
---

# Validación en Rust de los TFLite: compatibilidad de motores y redondeo de la recuantización

**Objetivo.** Validar numéricamente en Rust los 35 TFLite entrenados (punto 9 de la etapa 2). Lo hizo el agente de apoyo el 4 de diciembre de 2026 en la rama `investigacion/validacion-rust-tflite`, apilada sobre el PR #52. Detalle en [Validación en Rust de los TFLite](../../model-analysis/validacion-rust-tflite.md).

<!-- more -->

**Pasos.**

1. Compatibilidad de MicroFlow por conjunto de operadores.
2. Crate aislado `firmware/tflite-validacion` con `tract-tflite` 0.21.20 y 0.23.11.
3. Volcado de intermedios de TFLite y comparación capa a capa en Rust.
4. Reproducción entera de la primera capa en NumPy.

**Resultados.**

- **Motores:** MicroFlow no admite ninguno de los 35; `tract-tflite` 0.21.20 no carga ninguno; 0.23.11 carga solo Nano-U.
- **Causas de rechazo:** `ADD` cuantizado con escalas distintas, `QUANTIZE`, y el esquema antiguo de TinyEngine leído como `ADD`.
- **Nano-U:** difiere desde la primera depthwise, en 36 de 14 400 valores (±1 cuanto). El modelo entero de TFLite reproduce TFLite 14 400 de 14 400 veces; el redondeo al más cercano del producto real reproduce Tract 14 400 de 14 400. Todas las diferencias están a menos de 0,0039 de un empate. El error acumulado llega a 48 cuantos.

**Errores y soluciones.**

- `set_output_outlets` no existe en Tract 0.23. Se usa `select_output_outlets`.

**Decisiones.**

- No ajustar tolerancias.
- No escribir kernels propios sin la decisión del equipo.

**Limitaciones.** Solo host x86-64. La fixture original es poco informativa para la clasificación binaria.

**Próximos pasos.**

1. Casos adicionales de entrada.
2. Nano-U TinyAgri capa a capa.
3. Decidir el motor de referencia en Rust.
