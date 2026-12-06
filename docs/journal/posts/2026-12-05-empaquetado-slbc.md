---
date: 2026-12-05
categories:
  - Rust
  - Ingeniería inversa
---

# Condiciones de exactitud del empaquetado SLBC (MCU-MixQ, #17)

**Objetivo:** formalizar y verificar en Rust las condiciones que permiten multiplicar varios operandos de pocos bits con una sola multiplicación entera, la técnica SLBC de MCU-MixQ.

<!-- more -->

## Qué se hizo

- **Formulación:**
    - El producto de polinomios en $2^S$ es la convolución lineal.
    - Es exacto si la cota del peor caso cabe en el carril de $S$ bits y $(N_s + N_k - 1)\,S \le W$.
    - Si se acumulan $T$ productos, la cota se multiplica por $T$.
- **Crate aislado** `firmware/slbc-empaquetado`, sin dependencias: 5 de 5 pruebas superadas.
    - Exhaustivas, con y sin signo.
    - Aleatorias en 226 configuraciones óptimas.
    - Acumulación con $T$ hasta 64.
    - Prueba de que la cota es ajustada: con un bit menos, el peor caso falla.
- **Tabla de 512 configuraciones** en `results/slbc-empaquetado/tabla.csv`.

## Resultados

- Un producto de 64 bits rinde 30 MAC a 2 × 2 bits, 15 a 4 × 4 bits y 4 a 8 × 8 bits.
- Acumular 16 productos baja de 15 a 6 MAC a 4 × 4 bits.
- No se midió el rendimiento.

## Próximos pasos

- Comparar con los MAC por instrucción de los kernels PIE de ESP-NN cuando termine su análisis.
- Revisar el repositorio de MCU-MixQ.
