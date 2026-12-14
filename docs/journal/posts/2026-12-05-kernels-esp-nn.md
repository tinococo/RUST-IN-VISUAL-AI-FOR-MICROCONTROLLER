---
date: 2026-12-05
---

# Kernels de ESP-NN: despacho, bucles Xtensa y recuantización verificados

**Objetivo.** Recuperar, verificar y publicar el trabajo de las etapas C y D sobre los kernels de ESP-NN en ESP32-S3 (Issues #6 y #15). 3chan y un subagente lo habían dejado sin commit en el worktree `neuroyams-etapa2`. El despacho por capa estaba revisado; los bucles Xtensa y la recuantización estaban a medias y sin revisar. El agente de apoyo (1chan) copió los archivos a una rama propia desde `main`, sin tocar aquel worktree, y los verificó el 5 de diciembre de 2026. Detalle en [Despacho de ESP-NN](../../model-analysis/despacho-esp-nn.md) y [Kernels de ESP-NN](../../model-analysis/kernels-esp-nn.md).

<!-- more -->

**Pasos y comandos.**

1. `bash scripts/vision/compilar_kernels_esp_nn.sh <temporal>`: los 17 desensamblados salen idénticos byte a byte (GCC 16.1, ESP-IDF v5.5.4).
2. `python -I scripts/vision/analizar_bucles_esp_nn.py --desensamblado <temporal>`: CSV idénticos. Recuento manual del bucle de la 1×1 `mult8`: 19 instrucciones, 16 `ee.vsmulas.s16` y 128 MAC.
3. `python scripts/vision/emular_recuantizacion_esp_nn.py` (sin `-I`, por numpy): reproduce el CSV. Se revisaron a mano los Lemas 1-4.
4. `python -I scripts/vision/verificar_dominio_recuantizacion.py` (nuevo): dominio de la recuantización canal a canal en los 18 modelos.
5. `python -I scripts/vision/despacho_esp_nn.py`, con el criterio corregido.

**Hallazgos.**

- **Escalas de peso negativas.** mcunet-in3 tiene 74 canales, en 14 CONV_2D, con escala de peso negativa, así que su multiplicador es negativo. El despacho los contaba como «escala anulada» porque usaba `d < 2⁻³²` sin valor absoluto. Con el criterio corregido son 2150 canales anulados en 126 capas, no 2224 en 137. Las rutas no cambian.
- **Canales anulados.** No son necesariamente muertos: solo 33 tienen los pesos a cero y 747 tienen el sesgo saturado. Pero |x|·d ≤ 9,1·10⁻³ < 0,5, así que su salida es exactamente el punto cero y la anulación es exacta. Esto responde al NO DEMOSTRADO de 3chan.
- **Multiplicadores negativos en la emulación.** No se probaban en las rutas `conv1x1_req4`, `esp_requant_s3` y `fc_requant`. Los lemas no dependen del signo. Con una clase nueva de 1 000 000 de casos con m < 0 y la precondición m > −2³¹ hay 0 discrepancias, y todas las diferencias fuera del dominio quedan explicadas.
- **Veredicto revisado.** La recuantización por defecto de ESP-NN 9f16d67 es bit a bit igual a la de TFLM con doble redondeo en los 117 703 canales de los 18 modelos. Un canal de mcunetv2-large supera la cota 2³⁰, pero no puede desbordar (rs = 21).
- **SLBC frente a PIE (estático).** Con 8 bits, PIE rinde de 4 a 8 veces más MAC por instrucción que SLBC en el núcleo escalar. SLBC solo se acerca a 2 bits.

**Explicación técnica.** No hay código Rust nuevo. Los scripts de Python transcriben la aritmética entera de Xtensa con numpy `int64` y modelan explícitamente el desborde (`envolver32`, `saturar32`).

**Limitaciones.** Nada se ha medido en el ESP32-S3: son recuentos estáticos de instrucciones, no ciclos, y la equivalencia es analítica más emulación.

**Próximos pasos.**

1. Medir ciclos por kernel en el dispositivo cuando esté libre.
2. Inferencia por parches de MCUNetV2.
