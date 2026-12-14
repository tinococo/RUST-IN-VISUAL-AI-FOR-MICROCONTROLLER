# Inferencia por parches: simulación, contraste con TinyEngine y validación con MCUNetV2

**Fecha:** 5 de diciembre de 2026. **Autor:** el agente de apoyo. **Estado:** simulación y planificación en host. No se midió ni se ejecutó código C en ningún MCU.

## 1. Técnica y atribución

La técnica **no es nuestra**. Es la inferencia por parches de MCUNetV2 (Lin et al., «MCUNetV2: Memory-Efficient Patch-based Inference for Tiny Deep Learning», NeurIPS 2021; paper #16 de [la verificación de los 20 papers](../literature/verificacion-20.md)). La implementación de referencia es TinyEngine (`mit-han-lab/tinyengine@47bb283`).

La etapa inicial de la red, formada por los operadores hasta un corte `split`, se ejecuta parche a parche sobre una rejilla $n\times n$ de la salida de esa etapa. En memoria solo se guardan la activación de un parche y el búfer completo de salida de la etapa. El resto de la red se ejecuta capa a capa. El precio es la **recomputación**: los parches vecinos comparten un halo, el solapamiento de sus campos receptivos, que se calcula varias veces.

TinyEngine implementa la técnica en `examples/vww_patchbased.py` con tres funciones: `getPatchParams` (`code_generator/PatchBasedUtil.py`), `PatchResizer.patchResize` (`InputResizer.py`) y `GeneralMemoryScheduler.allocateMemory`. Este documento hace tres cosas:

1. Ejecuta ese planificador real sin generar código C.
2. Lo contrasta con una simulación independiente construida desde el grafo TFLite.
3. Valida la simulación con las cifras de MobileNetV2 que publica el paper.

## 2. Diagnóstico del trabajo anterior

El trabajo anterior quedó sin commit en otro árbol de trabajo. Su simulación sin parches era correcta: 70 de 70 en la regresión y 1372 kB para MbV2 con los `PAD` fusionados. Con parches tenía dos problemas. Ninguno estaba en la propagación de intervalos.

**A. MbV2 4×4 daba entre 196 y 309 kB en lugar de 172 kB.** Había dos causas:

1. **Etiqueta del corte.** El script anterior llamaba a los pasos TFLite 15, 19 y 23 «fin de los bloques 3, 4 y 5», contando solo los bloques invertidos (`simular_parches.py:589` de esa copia). Sin embargo, la Figura 1 del paper (p. 2) numera los bloques del 0 al 17 y el bloque 0 es el stem: su barra mide unos 537 kB, la convolución inicial de 539 kB que calcula el §2 (p. 3). Por tanto, los «5 primeros bloques» son el stem y los bloques invertidos 1 a 4, y el corte del paper es el **paso 15** (salida 28×28×32). Los MAC lo confirman (sección 4). El documento anterior tomó como corte del paper el paso 23 y obtuvo 309 kB.
2. **Convención del residuo.** En el paso 15, la etapa ya daba 162 288 B, igual que la derivación de 3chan. El pico de 196 kB (200 704 B) estaba **después** de la etapa: en la proyección del primer bloque residual de 28×28 (paso 18) conviven la expansión (150 528 B), la salida (25 088 B) y el atajo (25 088 B). El perfilado del paper no cuenta ese atajo (sección 4).

**B. El contraste con TinyEngine coincidía solo en 95 de 2288 casos.** La simulación modela la memoria **necesaria**. TinyEngine, en cambio, aplica seis convenciones de planificación propias que no estaban emuladas. El diagnóstico anterior solo emulaba una, el parche uniforme, con la que llegaba a 785 coincidencias. Además, suponía que el parche de salida duplicado vivía solo durante la última capa de la etapa. Los rectángulos del asignador muestran que vive hasta el final de la red (sección 5).

**Cambios en la copia de esta rama** (`scripts/vision/simular_parches.py`):

- Se añaden la tabla de políticas `POLITICAS_DEF`, con la política `arquitectonica` y la `analitica_mcunetv2`, y la fusión del `ADD` residual con la convolución de proyección.
- Las convenciones de TinyEngine pasan a ser opciones de emulación separadas (`emul`), que no forman parte del modelo base.
- `corte_valido` comprueba explícitamente el límite del primer operador no soportado. Antes se aplicaba de forma implícita a través de `simulacion.csv`.
- Las columnas de MAC se calculan con el reparto exacto y con el uniforme.

El planificador de TinyEngine (`planificar_parches_tinyengine.py`) solo gana dos columnas, `pico_vivos_etapa_B` y `pico_vivos_resto_B`. Al reejecutarlo, sus 2928 filas coinciden en todas las columnas anteriores con las del trabajo previo.

## 3. Formulación

Un corte es el operador TFLite $s\in\{1,\dots,N-1\}$ (índice desde 1) anterior al primer operador global (`MEAN`, `FULLY_CONNECTED`, `RESHAPE`, `RESIZE_*`…). La etapa son los operadores $1..s$. El conjunto $C_s$ contiene los tensores producidos en la etapa, o las entradas del modelo, que se consumen después de $s$ o son salidas del modelo. El tensor del paso $s$ es el principal. Se descartan los cortes cuyo tensor principal no cruza o cuyos tensores de cruce tienen menos de $n$ filas o columnas.

**Reparto exacto (modelo base).** Cada eje $e$ de cada $t\in C_s$ se divide en $[a_i,b_i)=[\lfloor iD_e/n\rfloor,\lfloor (i+1)D_e/n\rfloor)$. La propagación hacia atrás, por eje y por parche, da:

- **Convolución, depthwise y pooling:**
$$[a',b')=\big[\max(0,\ a\,s_e-p),\ \min(D_x,\ (b-1)s_e-p+(k-1)d+1)\big)$$
donde $p$ es el relleno anterior de TFLite: $0$ con `VALID` y $\lfloor\max((D_y-1)s_e+(k-1)d+1-D_x,0)/2\rfloor$ con `SAME`.
- **`PAD`:** desplaza el intervalo.
- **Operadores elemento a elemento y `CONCATENATION` por canales:** conservan el intervalo.
- **Varios consumidores:** se toma la unión.

**Memoria por parche.** Se usa la liveness de la etapa con los bytes del parche. Los tensores de $C_s$ ocupan su búfer completo desde el paso 0. Con la entrada `por_parche`, la imagen cuenta solo el parche, como en la Figura 3 del paper (p. 3). El pico total es
$$\hat M=\max\big(\max_{p,\,j\le s}M_j^{(p)},\ \max_{j>s}M_j\big).$$

**Políticas de alias** (`POLITICAS_DEF`):

| Política | `PAD` fusionados | Depthwise in situ | Temporal de un canal | `ADD` residual fusionado | Uso |
|---|---|---|---|---|---|
| `ninguna` | no | no | — | no | Regresión |
| `convencion_tinyengine` | solo los compatibles con TinyEngine | sí | sí | no | Regresión (17 de 17 frente a la arena sin parches) |
| `arquitectonica` | todos los espaciales | sí | sí | sí | **Memoria arquitectónica necesaria** |
| `analitica_mcunetv2` | todos los espaciales | sí | no | sí | Perfilado analítico del paper |
| `emulacion_tinyengine` | solo los compatibles | sí | no (TinyEngine lo reserva en im2col) | no | Base de la emulación |

Las tres últimas políticas, y la `convencion_tinyengine`, omiten `QUANTIZE`, `DEQUANTIZE` y `RESHAPE`.

**`ADD` residual fusionado.** La convolución que produce un operando $u$ escribe $u+x$ sobre el búfer del atajo $x$, que queda como salida del `ADD`. Se exige que:

- el productor de $u$ sea un `CONV_2D` y $u$ solo lo lea el `ADD`;
- el `ADD` sea el último lector de $x$;
- $x$ no sea la entrada del modelo y las tres formas coincidan.

Es legal porque cada posición de la salida solo lee el atajo en esa misma posición. Es una propuesta de runtime: TinyEngine no la implementa.

**MAC.** Para cada operador $o$ de la etapa se calcula $\mathrm{MAC}_o\,S_H(y_o)S_W(y_o)/(H_{y_o}W_{y_o})$, donde $S_e$ es la suma de las longitudes requeridas por los parches. Hay dos variantes:

- **Exacta:** el cómputo redundante mínimo del halo.
- **Uniforme:** la de TinyEngine, con parches $D//n$ que incluyen el relleno.

Con $D$ divisible entre $n$, la uniforme con $n$ parches suma lo mismo que la exacta con $n+1$, porque recalcula también el halo del borde de la imagen. Si $D$ no es divisible entre $n$, la uniforme no cubre las últimas $D-n\lfloor D/n\rfloor$ filas o columnas. Por eso puede dar menos MAC que la ejecución sin parches. Esto se dedujo de la planificación; no se verificó el código C generado.

## 4. Validación con MobileNetV2 frente al paper

**Modelo.** MobileNetV2 1.0 a 224×224 (`tf.keras.applications.MobileNetV2(weights=None)`), convertido a INT8 con datos representativos aleatorios. Solo importa la estructura; no se suben pesos ni modelo.

**Cifras del paper.** La Figura 1 (p. 2) y la Tabla 1 (p. 4) dan 1372 kB capa a capa y 172 kB con 4×4 (kB = 1024 B, como confirma 3·224² + 32·112² = 551 936 B = 539 kB en p. 3). Según el §4 (p. 5), el perfilado es analítico: la memoria de una capa es entrada más salida, y con varias ramas se suman.

| Magnitud | Simulación | Paper |
|---|---|---|
| Capa a capa, política `analitica_mcunetv2` o `arquitectonica` | **1 404 928 B = 1372,0 kB** (expansión del bloque 2: 16·112² + 96·112²) | 1372 kB (Fig. 1 y Tabla 1) |
| Capa a capa, política `convencion_tinyengine` | 2 430 048 B (el `PAD` asimétrico de Keras de 113×113×96 no se fusiona) | — |
| 4×4, corte en el paso 15 (stem y bloques 1-4; salida 28×28×32), `analitica_mcunetv2` | **175 616 B = 171,5 kB → 172 kB**. Etapa: 162 288 B; resto: 175 616 B (bloque 5: 25 088 + 150 528) | 172 kB (Fig. 1 y Tabla 1) |
| Ídem con `arquitectonica` (temporal de un canal de 784 B en la depthwise del bloque 5) | 176 400 B = 172,3 kB | — |
| Ídem con la convención de TinyEngine y `PAD` espaciales fusionados (atajo contado en la proyección) | 200 704 B = 196,0 kB | — |
| Mejor corte 4×4 con cualquiera de las cuatro políticas | paso 15 | «5 primeros bloques» (p. 3) |
| Parche de entrada (reparto uniforme) | 75×75 | 75² (Tabla 1; p. 4) |
| MAC de la etapa por parches: uniforme / exacto | 129 517 568 (+41,9 %) / 119 202 032 (+30,6 %) sobre 91 282 688 | 130 M (+42 %) (Tabla 1) |
| MAC totales con parches: uniforme / exacto | 339,0 M (+12,7 %) / 328,7 M (+9,3 %) sobre 300,8 M | 330 M (+10 %) (Tabla 1) |

**Por qué el paper no cuenta el atajo en la proyección.** Hay dos indicios independientes:

1. **Las barras azules de la Figura 1.** Se midieron sobre la página rasterizada a 600 ppp, con una resolución de unos 2,4 kB por píxel. Dan 537, 587, 1368, 510, 510, 172, 172, 172, 83, 83, 83, 90, 129, 129, 129, 52, 52 y 59 kB. Con la regla «entrada + salida, depthwise in situ, sin atajo en la proyección», las cifras esperadas son 539, 588, 1372, 514,5, 514,5, 171,5 (×3), 85,8 (×3), 91,9, 128,6 (×3), 53,6 (×2) y 61,3 kB. Con el atajo en la proyección, los bloques 3 y 5-6 serían 588 y 196 kB. Sin depthwise in situ, el bloque 1 sería 784 kB y el 2, 1470 kB.
2. **El perfilador público de los mismos autores.** `count_peak_activation_size` (`mit-han-lab/mcunet@9c164f8`, `mcunet/utils/pytorch_utils.py:78-97`) suma el atajo en la depthwise, pero lo deja comentado en la proyección (`# TODO: can we omit the residual here? reuse the output?`). Ese perfilador no hace la depthwise in situ, así que con él MbV2 daría 1470 kB. La Figura 1 implica, por tanto, una variante con depthwise in situ, que no está publicada.

**Conclusión verificada.** Las cifras de 1372 kB y 172 kB se reproducen. Para ello hacen falta la fusión de los `PAD` y el `ADD` residual fusionado o no contado en la proyección, que es lo que hace la política `analitica_mcunetv2`. La etapa por parches (162 288 B) no fija el pico; lo fija la red posterior al corte.

**Sin reproducir:**

- Los MAC totales de la Tabla 1 (330 M, +10 %) no coinciden con la variante uniforme (339,0 M, +12,7 %), aunque los MAC de la etapa sí coinciden (130 M, +42 %). La variante exacta da 328,7 M (+9,3 %), cerca de la tabla, pero combinar las dos variantes sería forzar la cifra. La causa no está identificada.
- Las barras amarillas de la Figura 1 no se ajustan a una sola regla. Por ejemplo, el bloque 2 por parches mide unos 158 kB, compatible con 35²·(16 + 96) + 25 088 = 162 288 B, pero el bloque 4 mide unos 38 kB.
- TinyEngine no pudo planificar este TFLite de Keras: `TfliteConvertor` falla con `TypeError: bad number … for type uint32`. Por tanto, no hay cifra de TinyEngine para el caso del paper.

## 5. Contraste con la planificación de TinyEngine

**Mapeo.** El `split_index` $m$ de TinyEngine cuenta capas de su lista `layer`, que fusiona los `PAD` compatibles y omite las conversiones (`TfliteConvertor.py:159-169`, `constant.py:29`). La capa $m-1$ produce el tensor TFLite `tflite_tensor_corte`, y el operador que lo produce es el corte de la simulación.

**Qué se compara.** Las variantes se comparan con dos cifras de TinyEngine:

- `pico_vivos_B`: los bytes vivos según los rectángulos del asignador.
- `arena_B`: el pico del asignador `FirstFit`.

Las variantes son acumulativas y cada una añade una convención leída en el código de TinyEngine. Cada regla se confirmó volcando los rectángulos de casos concretos de `wv-benx13`. Ninguna modifica el modelo base:

| Variante | Convención añadida | Código de TinyEngine | Coinciden con `pico_vivos_B` |
|---|---|---|---|
| `v0_convencion` | Modelo base con la política `convencion_tinyengine` y reparto exacto | — | 107 (95 con `arena_B`) |
| `v1_sin_temporal` | El temporal de la depthwise va al búfer im2col, no a la arena | `depthwiseConv2d.py:115-118`, `GeneralMemoryScheduler.py:248` | 107 |
| `v2_uniforme` | Parche de tamaño $D//n$ sin recorte del halo | `PatchBasedUtil.py:28-39`, `InputResizer.py:151-158` | 785 |
| `v3_renombrado` | Desliga la entrada de la capa `split`. Sus lectores se buscan desde la capa siguiente, así que, sin lectores, el búfer completo **vive hasta el final de la red**. El parche de salida conserva su propio búfer, también hasta el final. Si la capa `split` es una depthwise, pierde el in situ | `InputResizer.py:173-178`; `GeneralMemoryScheduler.py:79-97, 199-226, 230` | 1183 |
| `v4_cruce_parche` | Los demás tensores que cruzan el corte (atajos residuales) conservan el tamaño del parche | `InputResizer.py:173-178`: solo renombra una entrada | 2076 |
| `v5_add_completo` | La salida de un `ADD` de la etapa no se redimensiona | `InputResizer.py:159-165` | 2149 |
| `v6_alineacion` | Tamaños redondeados a múltiplos de 4 B | `basic_utils.py:229-233` | **2206 de 2288** |

**Universo del contraste.** De las 2928 planificaciones de TinyEngine, 267 fallan (sección 8) y 373 caen en cortes no válidos en la simulación. Quedan **2288 comparables**.

**Clasificación por causa** (`clasificacion-discrepancias.csv`). Cada fila se asigna a la primera variante acumulada que reproduce `pico_vivos_B`:

| Causa | Filas | Modelos | Tipo |
|---|---|---|---|
| Coincide sin emulación | 107 | 15 | — |
| Parche uniforme sin recorte del halo | 678 | 15 | Convención de TinyEngine (sobrecoste; además deja sin cubrir las filas sobrantes si $D \bmod n\neq 0$) |
| Búfer completo y parche de salida vivos hasta el final | 398 | 17 | Convención de TinyEngine (sobrecoste) |
| Tensor de cruce no principal con tamaño de parche | 918 | 15 | Convención de TinyEngine: asigna con tamaño de parche el atajo que cruza el corte. No se ha comprobado si produce un solapamiento real en el plan, ni una lectura fuera de búfer en el código C |
| Salida de `ADD` de la etapa sin redimensionar | 48 | 13 | Convención de TinyEngine (sobrecoste) |
| Alineación a 4 B | 57 | 1 | Convención de TinyEngine (≤ 3 B por tensor) |
| Sin explicar: `MAX_POOL_2D` en la etapa | 54 | 2 | Rasgo no emulado. `patchResize` no redimensiona el pooling, y la capa siguiente recibe el tamaño completo |
| Sin explicar: salida de la etapa no cuadrada | 25 | 1 | Rasgo no emulado. `grain_rf` usa $\max(H,W)$ (`PatchBasedUtil.py:28`) |
| Sin explicar, sin rasgo identificado | 3 | 1 | `tinyengine-mcunetv2-large`, corte en la depthwise del paso 14 que alimenta un bloque SE |

**Asignador.** `arena_B` coincide con `pico_vivos_B` en 2009 filas, lo supera en 215 (fragmentación de `FirstFit`) y queda por debajo en 64. Las dos reglas que permiten una arena menor son la reutilización de 3/4 del búfer tras una depthwise in situ de paso 2 (`firstFit.py:51-52`) y el test de solape con desigualdades estrictas, que no detecta dos rectángulos con la misma vida (`firstFit.py:43-48`). No se separó la contribución de cada regla. Con la emulación completa coinciden con `arena_B` **1927 de 2288** filas (antes, 95).

**Ninguna de estas convenciones es una necesidad arquitectónica.** Tres aumentan la memoria: el halo uniforme, la vida de los búferes hasta el final y la salida del `ADD` sin redimensionar. La de los tensores de cruce la reduce, pero a costa de reservar menos de lo que necesita el resto de la red. Solo 838 de los 2288 cortes son **limpios**, es decir, tienen un único tensor de cruce y un único lector posterior. En ellos, la emulación reproduce los bytes vivos en 784 casos.

## 6. Memoria necesaria, sobrecoste de TinyEngine y cómputo de los halos

Columnas `arquitectonica_B`, `sobrecoste_tinyengine_B` y `aporte_*_B` de `contraste-tinyengine.csv`. Los aportes son marginales en el orden de la tabla anterior: diferencias de picos, no sumas exactas de bytes. El residuo no emulado y el asignador cierran la cuenta hasta `arena_B`.

- **En las 2288 filas, la arena de TinyEngine dividida por la memoria arquitectónica tiene una mediana de 1,75** (1,50 en los cortes limpios). El aporte dominante es el halo uniforme: positivo en 1518 filas, con una mediana de 91 808 B. En los cortes profundos el halo sin recortar desborda la imagen. Por ejemplo, en `proxyless-w03-r176` con $n=3$ y corte en el paso 117, la simulación arquitectónica da 257 024 B y TinyEngine, 10 222 112 B, cifra que la emulación completa reproduce exactamente. Esto explica también los 129 fallos por «memory exceed MAX SRAM» (límite de 10 MiB).
- **Cortes limpios por modelo** (`separacion-por-modelo.csv`). Con $n=4$, el mínimo arquitectónico y el mínimo de la arena de TinyEngine son:

| Modelo | Mínimo arquitectónico | Mínimo de TinyEngine |
|---|---|---|
| `mcunet-vww1-oficial` y `tinyengine-vww` | 26 000 B | 32 000 B |
| `mcunet-in2` | 108 832 B | 121 452 B |
| `mbv2-w035-r144` | 56 376 B | 62 208 B |
| `tinyengine-mcunetv2-large` | 407 920 B | 457 856 B |
| `tinyengine-detection` | 41 456 B | 59 840 B |

- **Cómputo redundante de los halos.** Se informan `sobrecarga_mac_total` (exacta) y `sobrecarga_mac_total_uniforme` (la de TinyEngine) en `simulacion.csv.gz`, y `mac_sim_exacto`/`mac_sim_uniforme` en el contraste. Los MAC de `op.get_macs()` de TinyEngine usan otra definición: sin parches coinciden con los de TFLite en solo 66 de 2288 filas. Por eso solo se comparan sobrecargas, y la de TinyEngine coincide exactamente con la uniforme de la simulación en 495 filas. No se investigó la diferencia de definición.

## 7. Resultados por modelo (simulación, entrada `por_parche`)

Tabla de `mejor-por-modelo.csv` con la política `arquitectonica`. Para cada $n$ se indica el corte de pico mínimo, el pico en bytes y la reducción frente a la ejecución capa a capa con la misma política. La penúltima columna es la sobrecarga de MAC del modelo completo con $n=4$, exacta y uniforme. La última es el mínimo con la política `convencion_tinyengine` y reparto exacto.

| Modelo | Capa a capa (B) | n=2: corte / pico (B) / reducción | n=3 | n=4 | MAC del halo con n=4 (exacta / uniforme) | n=4, convención TE (B) |
|---|---|---|---|---|---|---|
| colabnas-k2-c3 | 12 500 | 5 / 4 667 / 62,7 % | 5 / 2 828 / 77,4 % | 5 / 2 060 / 83,5 % | 30,5 % / 36,5 % | 2 060 |
| colabnas-k4-c5 | 17 500 | 5 / 6 811 / 61,1 % | 5 / 4 204 / 76,0 % | 5 / 3 148 / 82,0 % | 20,0 % / 24,1 % | 3 148 |
| colabnas-k8-c5 | 27 500 | 5 / 11 099 / 59,6 % | 5 / 6 956 / 74,7 % | 5 / 5 760 / 79,1 % | 11,2 % / 13,8 % | 5 760 |
| mbv2-w035-r144 | 290 304 | 12 / 87 032 / 70,0 % | 25 / 59 000 / 79,7 % | 25 / 46 008 / 84,2 % | 23,0 % / 20,9 % | 46 008 |
| mcunet-10fps-vww | 57 344 | 13 / 24 576 / 57,1 % | 11 / 24 576 / 57,1 % | 26 / 17 720 / 69,1 % | 73,9 % / 107,6 % | 17 720 |
| mcunet-320kb-1mb-vww | 165 888 | 40 / 91 008 / 45,1 % | 40 / 91 008 / 45,1 % | 40 / 78 464 / 52,7 % | 89,6 % / 114,2 % | 78 464 |
| mcunet-5fps-vww | 89 600 | 13 / 31 096 / 65,3 % | 13 / 26 000 / 71,0 % | 11 / 26 000 / 71,0 % | 4,4 % / 6,0 % | 26 616 |
| mcunet-in0 | 46 080 | 12 / 17 984 / 61,0 % | 12 / 13 824 / 70,0 % | 12 / 13 824 / 70,0 % | 22,7 % / 32,2 % | 13 824 |
| mcunet-in1 | 92 160 | 12 / 37 440 / 59,4 % | 18 / 36 864 / 60,0 % | 25 / 32 616 / 64,6 % | 83,8 % / 123,3 % | 32 616 |
| mcunet-in2 | 204 800 | 39 / 109 952 / 46,3 % | 39 / 113 568 / 44,5 % | 39 / 86 432 / 57,8 % | 79,6 % / 116,2 % | 86 432 |
| mcunet-in3 | 247 808 | 39 / 138 624 / 44,1 % | 39 / 138 624 / 44,1 % | 39 / 123 008 / 50,4 % | 95,8 % / 124,3 % | 123 008 |
| mcunet-in4 | 409 600 | 32 / 209 600 / 48,8 % | 32 / 209 600 / 48,8 % | 32 / 157 376 / 61,6 % | 80,9 % / 118,5 % | 157 376 |
| mcunet-vww0-oficial | 57 344 | 12 / 24 576 / 57,1 % | 10 / 24 576 / 57,1 % | 25 / 17 720 / 69,1 % | 73,9 % / 107,6 % | 17 720 |
| mcunet-vww1-oficial | 89 600 | 12 / 31 096 / 65,3 % | 12 / 26 000 / 71,0 % | 10 / 26 000 / 71,0 % | 4,4 % / 6,0 % | 26 616 |
| mcunet-vww2-oficial | 165 888 | 39 / 91 008 / 45,1 % | 39 / 91 008 / 45,1 % | 39 / 78 464 / 52,7 % | 89,6 % / 114,2 % | 78 464 |
| micronets-vww2-50 | 25 688 | 16 / 13 036 / 49,3 % | 16 / 9 604 / 62,6 % | 16 / 9 604 / 62,6 % | 49,1 % / 26,2 % | 10 192 |
| micronets-vww2-oficial | 25 688 | 15 / 13 036 / 49,3 % | 15 / 9 604 / 62,6 % | 15 / 9 604 / 62,6 % | 49,1 % / 26,2 % | 10 192 |
| micronets-vww3-128 | 61 440 | 28 / 39 279 / 36,1 % | 28 / 42 279 / 31,2 % | 28 / 30 999 / 49,5 % | 75,2 % / 111,5 % | 30 999 |
| micronets-vww3-oficial | 61 440 | 27 / 39 279 / 36,1 % | 27 / 42 279 / 31,2 % | 27 / 30 999 / 49,5 % | 75,2 % / 111,5 % | 30 999 |
| micronets-vww4-128 | 49 152 | 29 / 33 017 / 32,8 % | 29 / 36 737 / 25,3 % | 29 / 27 297 / 44,5 % | 71,6 % / 106,2 % | 27 297 |
| micronets-vww4-oficial | 49 152 | 28 / 33 017 / 32,8 % | 28 / 36 737 / 25,3 % | 28 / 27 297 / 44,5 % | 71,6 % / 106,2 % | 27 297 |
| mobilenetv2-wv | 702 464 | 9 / 207 952 / 70,4 % | 17 / 111 224 / 84,2 % | 17 / 76 024 / 89,2 % | 16,3 % / 22,4 % | 123 872 |
| nanou-botanicgarden | 57 600 | 1 / 57 600 / 0,0 % | 1 / 57 600 / 0,0 % | 1 / 57 600 / 0,0 % | 0,0 % / 0,0 % | 57 600 |
| nanou-tinyagri | 57 600 | 1 / 57 600 / 0,0 % | 1 / 57 600 / 0,0 % | 1 / 57 600 / 0,0 % | 0,0 % / 0,0 % | 57 600 |
| proxyless-w03-r176 | 247 808 | 25 / 101 056 / 59,2 % | 25 / 72 544 / 70,7 % | 25 / 61 536 / 75,2 % | 47,4 % / 56,1 % | 61 536 |
| tinyengine-detection | 245 760 | 13 / 77 360 / 68,5 % | 13 / 45 296 / 81,6 % | 13 / 39 360 / 84,0 % | 14,7 % / 20,1 % | 39 360 |
| tinyengine-mcunetv2-large | 1 404 928 | 12 / 421 232 / 70,0 % | 8 / 407 920 / 71,0 % | 7 / 407 920 / 71,0 % | 0,7 % / 0,9 % | 407 920 |
| tinyengine-vww | 89 600 | 9 / 31 096 / 65,3 % | 9 / 26 000 / 71,0 % | 8 / 26 000 / 71,0 % | 4,4 % / 6,0 % | 26 616 |
| wv-anas-benalla | 30 000 | 7 / 19 656 / 34,5 % | 7 / 18 120 / 39,6 % | 7 / 16 224 / 45,9 % | 149,7 % / 213,4 % | 16 224 |
| wv-apighetti | 45 000 | 9 / 14 259 / 68,3 % | 9 / 8 451 / 81,2 % | 9 / 6 411 / 85,8 % | -3,6 % / -3,6 % | 6 411 |
| wv-benx13 | 27 648 | 10 / 10 416 / 62,3 % | 9 / 9 360 / 66,1 % | 15 / 9 216 / 66,7 % | 84,6 % / 122,2 % | 9 216 |
| wv-cezar | 240 000 | 13 / 122 624 / 48,9 % | 9 / 120 000 / 50,0 % | 18 / 113 568 / 52,7 % | 157,0 % / 214,8 % | 113 568 |
| wv-mohammad-hallaq | 76 800 | 6 / 23 744 / 69,1 % | 6 / 14 123 / 81,6 % | 6 / 12 000 / 84,4 % | 23,7 % / 32,4 % | 14 923 |
| wv-samy | 70 400 | 7 / 25 955 / 63,1 % | 5 / 18 060 / 74,3 % | 5 / 16 000 / 77,3 % | 8,0 % / 10,9 % | 16 000 |
| wv-ymac | 27 500 | 7 / 10 928 / 60,3 % | 7 / 6 704 / 75,6 % | 7 / 5 760 / 79,1 % | 15,4 % / 18,7 % | 5 760 |

**Observaciones** (simulación):

- **`mobilenetv2-wv` es el modelo que más se beneficia.** Baja de 702 464 B a 76 024 B con 4×4 y +16,3 % de MAC. Con la convención de TinyEngine se queda en 123 872 B, porque sus `PAD` asimétricos no se fusionan.
- **Los MCUNet de ImageNet apenas ganan.** Reducen solo un 50-62 %, con +80-96 % de MAC: los cortes que bajan el pico están dentro de la red.
- **`nanou-*` no mejora.** El pico está después del primer `RESIZE_NEAREST_NEIGHBOR` (paso 20), que no se puede incluir en la etapa.
- **`wv-apighetti` tiene una sobrecarga negativa (−3,6 %).** Como causa probable, no verificada, el paso del `MAX_POOL_2D` es mayor que su ventana, así que los parches no necesitan toda la salida del operador anterior.
- **El reparto uniforme puede dar menos MAC que el exacto.** Ocurre, por ejemplo, en `mbv2-w035-r144` y MicroNets, porque no cubre el resto de $D/n$ (sección 3).

## 8. Errores de TinyEngine

Fallan 267 de las 2928 planificaciones (columna `error` de `tinyengine-parches.csv`):

| Error | Casos | Modelos |
|---|---|---|
| `AssertionError` sin mensaje (`assert max_rectangle is not None`, `base_allocator.py:102`) | 132 | 14 |
| `AssertionError: no available slot, memory exceed MAX SRAM setting` | 129 | `tinyengine-mcunetv2-large`, `mcunet-in4`, `proxyless-w03-r176` |
| `TypeError` por un `NoneType` en una división | 6 | `wv-samy`, `wv-ymac` |

Los fallos por «memory exceed» son coherentes con los halos uniformes de los cortes profundos, que superan 10 MiB (sección 6). Los otros dos tipos no se investigaron.

## 9. Limitaciones y aspectos no demostrados

- Todo es **planificación en host**. No se ejecutó código C generado ni se midió RAM en un MCU.
- La política `arquitectonica` es una **cota de planificación**. Supone kernels con padding asimétrico implícito, depthwise in situ con un temporal de un canal y la fusión del `ADD` con la proyección. No se ha implementado ni medido ningún kernel con esas propiedades, ni se ha validado la corrección numérica de ejecutar la etapa por parches.
- La emulación de TinyEngine se construyó iterativamente sobre las discrepancias. Cada regla procede de una lectura del código citada y se comprobó en rectángulos de `wv-benx13`, pero cabe un sobreajuste parcial. Quedan 82 filas sin explicar (sección 5).
- Que TinyEngine asigne con tamaño de parche los tensores de cruce, y la posible falta de cobertura cuando $D \bmod n\neq 0$, se deducen del plan de memoria, no del código C. No se ha comprobado si producen un solapamiento real o un resultado erróneo.
- MAC: son estimaciones por áreas de intervalos. No incluyen copias, im2col ni la lectura repetida de la entrada. La definición de `get_macs()` de TinyEngine difiere y no se investigó.
- Del paper no se reproducen los MAC totales de la Tabla 1 ni las barras amarillas de la Figura 1 (sección 4). La lectura de la Figura 1 tiene una resolución de unos ±3 kB.
- Los pesos son los de cada artefacto. Para la MbV2 de validación son aleatorios y no se publican.

## 10. Reproducción

Desde la raíz del repositorio. Las rutas de los modelos están en `results/modelos/inventario-modelos/manifiesto.csv`, y `<raíz>` es `D:/investigacion/NEUROYAMS-LAB`.

```text
# 1. Planificación real de TinyEngine (17 modelos con error vacío e inplace=True en results/runtime/auditoria-politicas/tinyengine-plan.csv)
<raíz>/.tinyengine-venv/Scripts/python.exe -I scripts/vision/planificar_parches_tinyengine.py --tinyengine <raíz>/upstream/tinyengine --salida results/runtime/inferencia-parches/tinyengine-parches.csv <nombre=ruta.tflite ...>
# 2. Regresión sin parches (70/70)
<raíz>/.tflite-venv/Scripts/python.exe -I scripts/vision/simular_parches.py regresion --salida results/runtime/inferencia-parches --raiz <raíz> --manifiesto results/modelos/inventario-modelos/manifiesto.csv --comparacion results/modelos/tinyai-tflite-auditado/comparacion.csv
# 3. Simulación completa (35 modelos; simulacion.csv.gz, mejor-por-modelo.csv, limites-por-modelo.csv)
<raíz>/.tflite-venv/Scripts/python.exe -I scripts/vision/simular_parches.py simular --salida results/runtime/inferencia-parches --raiz <raíz> --manifiesto results/modelos/inventario-modelos/manifiesto.csv
# 4. Contraste y clasificación (contraste-tinyengine.csv, clasificacion-discrepancias.csv, separacion-por-modelo.csv)
<raíz>/.tflite-venv/Scripts/python.exe -I scripts/vision/simular_parches.py contraste --salida results/runtime/inferencia-parches --raiz <raíz> --manifiesto results/modelos/inventario-modelos/manifiesto.csv --tinyengine results/runtime/inferencia-parches/tinyengine-parches.csv
# 5. Validación con la MobileNetV2 del paper (validacion-mobilenetv2.csv; --modelo reutiliza un TFLite ya convertido)
<raíz>/.tflite-venv/Scripts/python.exe -I scripts/vision/simular_parches.py mbv2-paper --salida results/runtime/inferencia-parches [--modelo <ruta temporal>.tflite]
```
