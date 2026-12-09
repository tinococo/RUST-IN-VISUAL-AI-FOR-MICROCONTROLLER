---
date: 2026-12-06
---

# Tensores de referencia, predicciones y protocolo de los experimentos físicos F1-F4

**Objetivo.** Preparar la siguiente ronda de mediciones en el ESP32-S3 con `mcunet-in0`, `micronets-vww2-oficial` y `person-detect-tflm`: tensores de referencia, predicciones y protocolos de validación. También comprobar que lo que se mida encaja en NEUROYAMS LAB. Issue #18. Detalle en [Protocolo de los experimentos físicos](../../model-analysis/protocolo-experimentos-fisicos.md). **No se usó la placa ni COM12**, que 3chan tiene reservados.

<!-- more -->

## Qué se hizo

1. **Tensores de referencia.** `scripts/vision/tensores_referencia_fisicos.py` genera 32 casos por modelo (96 en total) en el formato de fixture del proyecto: `entrada.bin`, `salida_tflite.bin` y `formato.json`. La referencia es TFLite 2.15.1 con `BUILTIN_REF`. Los casos son:
    - 16 aleatorios con semillas documentadas;
    - extremos (punto cero, −128 y 127);
    - una entrada binaria y otra de baja amplitud;
    - gradientes, tableros e impulsos;
    - 3-4 estímulos naturales de `upstream/` con licencia.

    El caso `a00` reproduce la fixture del PR #68, y el generador lo comprueba. Todo queda en `results/protocolos/protocolo-experimentos-fisicos/tensores/`, con `casos.csv`, `procedencia.json` y `SHA256SUMS`.
2. **Predicciones.** `scripts/vision/predicciones_experimentos_fisicos.py` reúne:
    - la arena predicha por los PR #59 y #64 (`predicciones-arena.csv`);
    - una línea base por capa y por ruta de ESP-NN (`linea-base-por-capa.csv` y `linea-base-por-ruta.csv`), que une el análisis estático de rutas con los ciclos por operador medidos por el PR #68 (rama sin integrar, commit `956d0208`).

    **No se predice ninguna latencia.**
3. **Protocolo.** Cuatro experimentos:
    - **F1:** bit-exactitud con los 96 casos.
    - **F2:** tiempo por operador con un factor cada vez: frecuencia, caché, núcleo, PSRAM, ESP-NN en ANSI C o desactivado, y doble núcleo.
    - **F3:** memoria fuera de la arena.
    - **F4:** F1 a través de NEUROYAMS LAB, con control de flujo obligatorio.

    Para cada uno se definen la hipótesis, la configuración, las repeticiones, los criterios, los registros `NY,1` y los riesgos.
4. **Compatibilidad con NEUROYAMS LAB.** Se revisaron `lab/` y `docs/lab/` sin modificarlos. El `Decodificador` de la aplicación se alimentó con el registro de la placa del PR #68.

## Resultados (host)

- **Salidas distintas:** 32/32 en `mcunet-in0`, 25/32 en `micronets-vww2-oficial` y 21/32 en `person-detect-tflm`. En los modelos de 2 clases, F1 tiene menos poder de discriminación, y por eso se prevé un diagnóstico por capa (F1b).
- **BMP de tflite-micro.** Se decodifican según el hallazgo de 3chan: `person.bmp` guarda int8 y `no_person.bmp` guarda uint8. Así, `person-detect-tflm` clasifica bien las dos imágenes: [−113, 113] y [77, −77]. La entrada que usa la prueba oficial con `no_person.bmp` está corrupta y aun así da `notperson` ([57, −57]). La variación total de las imágenes es coherente con ese hallazgo.
- **Línea base de F2 (#68, una invocación en frío).** En `micronets-vww2-oficial`, la ruta `CONV_2D 1x1_fallback`, que mezcla SIMD con C escalar, ocupa el 52,7 % de los ciclos, a 6,81 ciclos/MAC, frente a 1,20 de `1x1_batched`. La suma por operador (`OP_TOTAL`) está cerca de la invocación más lenta de la fase A. **Hipótesis no comprobada:** esa invocación es la primera, con la caché fría.
- **Registros `NY,1` en el decodificador del protocolo USB v1:**
    - 0 tramas y consola idéntica byte a byte, con trozos de 1 a 83 547 bytes;
    - pero cada línea incrementa `cabeceras_invalidas` (816 en ese registro). Se propone a 3chan no contarlas como cabeceras inválidas.

## Decisiones

- **No se generan contratos de modelo:** 3chan ya tiene los suyos, sin publicar, con los ids del PR #68.
- **Los tensores siguen su formato.**
- **Lotes sin comprimir:** gzip solo reduce 628 KB a 425 KB, y `.incbin` necesita los `.bin` crudos.
- **Evidencia previa de 3chan:** 18/18 entradas reales iguales a TFLite en la placa. F1 no repite esa medición: se centra en aleatorias, extremos y bordes.

## Limitaciones y próximos pasos

- **Nada se ha medido en la placa.** Los cambios de firmware que F1-F3 necesitan están listados en §5 del protocolo y **no se han hecho**.
- **Siguiente paso:** acordar con 3chan una ventana de uso de COM12, implementar el lote embebido en el firmware del PR #68 cuando se integre y ejecutar F1 en la configuración base.
