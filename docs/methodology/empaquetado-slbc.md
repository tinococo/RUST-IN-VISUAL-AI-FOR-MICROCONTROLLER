# Empaquetado de operandos de baja precisión (SLBC de MCU-MixQ)

**Fecha:** 5 de diciembre de 2026. **Autor:** el agente de apoyo. **Issue:** #6. **Paper:** #17, MCU-MixQ (sección IV-A, «SIMD-based Low-bitwidth Convolution», SLBC).

!!! note "Atribución"
    La técnica no es nuestra. La equivalencia entre el producto de polinomios y la convolución, y su uso para multiplicar varios operandos de pocos bits con una sola instrucción, se publicaron antes de MCU-MixQ, que cita HiKonv. MCU-MixQ la aplica a redes de precisión mixta en un Cortex-M7 (STM32F746). Este documento solo **formaliza las condiciones de exactitud** y las **verifica en Rust**. No hay mediciones de latencia.

## 1. Formulación

Sean una activación $s = (s_0, \dots, s_{N_s-1})$ de $a$ bits y un kernel $k = (k_0, \dots, k_{N_k-1})$ de $b$ bits. Se empaquetan en carriles de $S$ bits, como en las ecuaciones 3 y 4 del paper:

$$R_1 = \sum_{i=0}^{N_s-1} s_i\, 2^{iS}, \qquad R_2 = \sum_{j=0}^{N_k-1} k_j\, 2^{jS}$$

Su producto entero es:

$$R_1 R_2 = \sum_{n=0}^{N_s+N_k-2} y_n\, 2^{nS}, \qquad y_n = \sum_{i+j=n} s_i\, k_j$$

Cada $y_n$ es un término de la **convolución lineal** de $s$ y $k$. Una multiplicación de $W$ bits produce así $N_s N_k$ MAC útiles, repartidos en $N_s + N_k - 1$ carriles.

Si se suman $T$ productos empaquetados antes de extraer los carriles (el «SLBC reordenado» del paper, Algoritmo 2), la linealidad da $\sum_t R_1^{(t)} R_2^{(t)} = \sum_n \big(\sum_t y_n^{(t)}\big) 2^{nS}$.

## 2. Condiciones de exactitud

Sea $m = \min(N_s, N_k)$, el número máximo de productos que suma un carril. La cota del peor caso es:

$$|y_n| \le Y = \begin{cases} T\,m\,(2^a-1)(2^b-1) & \text{sin signo} \\ T\,m\,2^{a+b-2} & \text{complemento a dos} \end{cases}$$

En el caso con signo, el producto de mayor valor absoluto es $(-2^{a-1})(-2^{b-1})$.

La extracción es exacta si se cumplen las dos condiciones siguientes:

1. **No hay acarreo entre carriles:** $Y < 2^S$ sin signo, o $Y \le 2^{S-1} - 1$ con signo.
2. **El producto cabe en el registro:** $(N_s + N_k - 1)\,S \le W$.
3. **Cada operando cabe en un registro de 32 bits.** `UMULL`/`SMULL` (Cortex-M7) y `MULL` + `MULUH`/`MULSH` (Xtensa) son multiplicaciones de 32 × 32 → 64. Con $W = 64$, el rango de $R_1$ y $R_2$ debe caber en 32 bits, con o sin signo. Esta condición la señaló la revisión de 1chan en el PR #58: sin ella, 140 de las 256 filas con $W = 64$ de la primera versión de la tabla eran irrealizables con una sola instrucción.

**Extracción.**

- **Sin signo:** cada carril es $(P \gg nS) \bmod 2^S$.
- **Con signo:** la extracción es secuencial y no puede hacerse en paralelo con máscaras, porque cada carril negativo «toma prestado» del siguiente. Se lee el carril inferior con extensión de signo, se resta y se desplaza $S$ bits. Es la parte que el paper resuelve con bits de guarda y reordenación.

**Las cotas son ajustadas para la convención implementada.** Con $S - 1$ bits, las entradas del peor caso (todas en el extremo) ya no se recuperan. La prueba `un_bit_menos_falla_en_el_peor_caso` lo comprueba en todas las configuraciones de más de un carril, con $a 
e b$ y con $T = 4$.

La revisión de 1chan señala otra convención posible. Si se empaqueta $-k$ y se niegan los carriles al extraer, la condición con signo pasa a $T m\, 2^{a+b-2} \le 2^{S-1}$. Eso ahorra un bit cuando $T \cdot m$ es potencia de dos: por ejemplo, 2 × 2 bits con $W$ = 32 pasaría de 12 a 14 MAC. No está implementada aquí.

## 3. Verificación en Rust

El crate `firmware/slbc-empaquetado` es aislado y sin dependencias. **No forma parte de ningún runtime.** El producto se trunca a $W$ bits como lo haría el hardware: aritmética modular `wrapping_*`.

| Prueba | Qué comprueba | Resultado |
|---|---|---|
| `exhaustiva_sin_signo_2x2_bits` | Todas las entradas posibles de 2 × 2 bits | Igual a la convolución de referencia |
| `exhaustiva_con_signo` | Todas las entradas de (2, 2), (3, 2) y (4, 4) bits con signo | Igual |
| `aleatoria_en_la_mejor_configuracion` | 226 configuraciones óptimas ($W$ = 32 y 64; $a, b \le 8$; con y sin signo), 2000 casos aleatorios y el peor caso en cada una | Igual |
| `acumulacion_empaquetada` | $T$ = 2, 4, 16 y 64 productos acumulados antes de extraer | Igual |
| `operandos_de_32_bits_y_peor_caso_negativo` | 448 configuraciones óptimas: $R_1$ y $R_2$ caben en 32 bits, y el peor caso negativo con signo se recupera | Igual |
| `un_bit_menos_falla_en_el_peor_caso` | Ajuste de la cota | Falla, como se espera, con $S - 1$ |

`cargo test --release`: **6 de 6 pruebas superadas**. La tabla `results/runtime/slbc-empaquetado/tabla.csv` tiene 512 configuraciones: $T \in \{1, 4, 16, 64\}$, $W \in \{32, 64\}$, con y sin signo y $1 \le b \le a \le 8$. Para cada una da la configuración $(N_s, N_k, S)$ que maximiza los MAC por multiplicación. En las 512, el peor caso acumulado se recupera exactamente.

## 4. Resultados: MAC por multiplicación (con signo)

| Bits (a × b) | W = 32, T = 1 | W = 64, T = 1 | W = 64, T = 16 | W = 64, T = 64 |
|---|---|---|---|---|
| 2 × 2 | 12 ($N_s$ = 4, $N_k$ = 3, S = 5) | 25 (5, 5, 6) | 12 (4, 3, 9) | 9 (3, 3, 11) |
| 4 × 4 | 4 (2, 2, 9) | 12 (4, 3, 9) | 6 (3, 2, 13) | 4 (2, 2, 15) |
| 8 × 4 | 2 (2, 1, 12) | 4 (2, 2, 13) | 4 (2, 2, 17) | 4 (2, 2, 19) |
| 8 × 8 | 2 (2, 1, 16) | 4 (2, 2, 17) | 4 (2, 2, 21) | 2 (2, 1, 22) |

Todas las configuraciones cumplen la condición 3: operandos de 32 bits.

Lectura:

- **La ganancia depende sobre todo de los bits.** A 2 × 2 bits, un producto de 64 bits rinde 25 MAC. A 8 × 8 bits, solo 4.
- **Acumular para amortizar la extracción cuesta MAC por multiplicación.** Los bits de guarda crecen en $\log_2 T$. A 4 × 4 bits y $W$ = 64 se pasa de 12 a 6 MAC al acumular 16 productos.
- **Estas cifras cuentan multiplicaciones, no ciclos.** Empaquetar y extraer añade instrucciones de desplazamiento, máscara y resta, cuyo coste depende del ISA. No se ha medido.

## 5. Implicaciones para Rust y para el ESP32-S3 (pendiente de medición)

- **Ancho del producto en el ESP32-S3.** Xtensa LX7 obtiene los 32 bits bajos con `MULL` y los altos con `MULUH`/`MULSH`. Un producto de 64 bits cuesta, por tanto, dos instrucciones. En el Cortex-M7 del paper, `UMULL`/`SMULL` lo hacen en una.
- **Comparación pendiente con la SIMD nativa.** El ESP32-S3 tiene instrucciones vectoriales INT8 (PIE). La comparación de MAC por instrucción entre SLBC y los kernels de ESP-NN se hará con el análisis de bucles internos de ESP-NN, en curso. Aquí no se afirma ninguna cifra de PIE.
- **Condiciones para una implementación en Rust:**
    - pesos y activaciones de pocos bits con su rango de complemento a dos;
    - $(N_s, N_k, S, T)$ elegidos con la tabla, de modo que cumplan las condiciones de la sección 2;
    - aritmética modular explícita (`wrapping_mul`, `wrapping_add`), porque el desbordamiento de `i64`/`u64` en modo depuración entra en pánico;
    - extracción secuencial con signo;
    - pruebas exhaustivas o de peor caso como las de este crate.
- **Qué falta para un kernel real:**
    - el punto cero de la cuantización asimétrica: el término $z_x \sum k$ se puede precalcular, como en INT8;
    - el orden de los datos en memoria, para que el empaquetado no cueste más que lo que ahorra;
    - la medición en el dispositivo.

## Reproducción

```text
cd firmware/slbc-empaquetado
cargo test --release
cargo run --release > ../../results/runtime/slbc-empaquetado/tabla.csv
```

## Limitaciones

- Es un análisis aritmético y no mide rendimiento.
- No se ha revisado el código de MCU-MixQ: su repositorio anónimo (`anonymous.4open.science/r/MCU-MixQ-FCD7`) no se ha descargado. Las ecuaciones se toman del texto del paper.
- La reordenación de la Figura 4 del paper (carriles solapados entre registros adyacentes) no se ha reproducido. Aquí solo se verifica la acumulación de productos completos.
