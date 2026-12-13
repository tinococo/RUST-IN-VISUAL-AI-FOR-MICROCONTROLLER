# Conteo por ventana deslizante con los modelos del artículo, evaluado en MOT17

## Resumen

Con ventana deslizante, los tres clasificadores del artículo **no cuentan personas** en MOT17. Su conteo no sigue el número real de personas: la correlación de rangos con la referencia está entre −0,26 y −0,01 en las secuencias de prueba. Predecir siempre la misma cifra da un MAE igual o menor.

En el video del puente, el conteo con estos modelos daba cifras plausibles. Esta evaluación muestra que esas cifras no indican que los modelos sepan contar.

## Método

`lab/herramientas/evaluar_ventanas_mot17.py` sigue el mismo protocolo que el barrido de los detectores en `results/fases/fase1/detector-personas/conteo-host-2026-12-12`:

- Datos: MOT17 train, variante FRCNN, siete secuencias, uno de cada 10 cuadros (533 cuadros).
- Calibración: MOT17-02, 04 y 05 (249 cuadros, 29,3 personas por cuadro en promedio).
- Prueba: MOT17-09, 10, 11 y 13 (284 cuadros, 13,9 personas por cuadro).
- Referencia de conteo: personas con clase 1 y `consider` distinto de 0 en `gt.txt`.
- Ventanas: cuadradas, con lados de 2/3, 4/9, 8/27, 2/9 y, como opción, 4/27 de la altura del cuadro, todas con solape 0,5. En 1080p son 224 ventanas por cuadro sin la escala 4/27 y 523 con ella.
- Agrupado: el mismo de `contar_ventanas_modelos_paper.py`.
- Rejilla de búsqueda: dos juegos de escalas, umbral de 0,5 a 0,98, IoU de 0,1 a 0,5 y contención de 0,2 a sin límite. Son 280 combinaciones por modelo, más los parámetros del puente (umbral 0,8, IoU 0,2, contención 0,4).
- Inferencia: TFLite `BUILTIN_REF` en el PC, 836 000 ventanas en total. En la placa, TFLM + ESP-NN, Rust equivalente y Rust optimizado v2 dieron salidas idénticas byte a byte a esa referencia en las 6048 ventanas de `2026-12-13-conteo-modelos-paper`. Por eso estas cifras valen igual para los tres motores.

## Resultados en las secuencias de prueba

ρ es la correlación de Spearman entre el conteo predicho y la referencia. «Pred. media» es el promedio de personas contadas por cuadro; la referencia es 13,9.

| Método | MAE | Pred. media | ρ |
|---|---:|---:|---:|
| ColabNAS-k2-c3, parámetros elegidos en calibración | 36,32 | 50,2 | −0,19 |
| WV-Anas-Benalla, parámetros elegidos en calibración | 34,73 | 48,6 | −0,05 |
| WV-Benx13, parámetros elegidos en calibración | 53,85 | 67,7 | −0,06 |
| ColabNAS-k2-c3, parámetros del puente | 8,80 | 5,1 | −0,26 |
| WV-Anas-Benalla, parámetros del puente | 6,68 | 8,2 | −0,02 |
| WV-Benx13, parámetros del puente | 6,46 | 8,6 | −0,01 |
| Swift-YOLO 192, despliegue | 11,65 | — | −0,25 |
| tinyengine detection, despliegue | 8,15 | — | 0,33 |
| tinyengine detection, variante `tinyengine-c` | 6,16 | — | 0,55 |
| Constante: mediana de calibración (34) | 20,11 | 34 | — |
| Constante: mediana de prueba (12), solo como cota | 5,14 | 12 | — |

Las filas de los detectores salen de `conteo-por-fotograma.csv` de la referencia host, en los mismos cuadros (uno de cada 10). Las del barrido de umbral de ese README (MAE 10,7 y 11,1) usan otro umbral.

## Lectura

- **No hay señal de conteo.** Con cualquier combinación de parámetros, ρ queda cerca de 0 o es negativa. Ejemplo: MOT17-04 tiene 45 personas por cuadro y los modelos cuentan de 2 a 6 con los parámetros del puente. MOT17-09 tiene 10 personas y cuentan de 5 a 12.
- **El MAE engaña.** Con los parámetros del puente, el MAE de prueba (6,5 a 8,8) es menor que el de los detectores. Pero solo refleja que el conteo cae cerca de la media de prueba: una constante de 12 personas lo mejora (5,14). La mejor combinación de toda la rejilla elegida mirando la prueba tampoco la supera (5,28 a 6,15).
- **Calibrar empeora las cosas.** La calibración tiene el doble de densidad que la prueba. Por eso elige la combinación más permisiva, sin límite de contención, y en la prueba sobrecuenta entre 35 y 54 personas por cuadro. Los detectores sufren el mismo cambio de densidad.
- **Por qué no funciona.** Los modelos son clasificadores entrenados con Wake Vision: responden a «hay una persona en la imagen». Una ventana grande con muchas personas cuenta como una sola, y una persona sale en varias ventanas solapadas. Ningún agrupado de ventanas cuadradas separa bien personas de 50 a 300 px de alto juntas en una multitud.
- **Los detectores tampoco cuentan bien.** Solo la variante `tinyengine-c` de tinyengine muestra una correlación moderada en prueba (0,55).

## Implicación

Para contar personas en la ESP32-S3 hace falta un detector. Los clasificadores del artículo sirven para presencia y no para conteo. La evidencia de presencia está en `2026-12-13-video-modelos-paper`: 5580 inferencias, idénticas entre motores. La comparación de motores en Rust frente a C++ sigue siendo válida para estos modelos, porque las salidas son idénticas. Lo que no se sostiene es usarlos como contadores.

## Reproducir

```powershell
cd lab
..\..\.lab-venv\Scripts\python.exe herramientas\evaluar_ventanas_mot17.py inferir `
  --zip ..\..\datasets\mot17\MOT17.zip --cache ..\..\datasets\mot17\cache-ventanas --procesos 18
..\..\.lab-venv\Scripts\python.exe herramientas\evaluar_ventanas_mot17.py evaluar `
  --cache ..\..\datasets\mot17\cache-ventanas `
  --salida ..\results\laboratorio\neuroyams-lab\2026-12-13-ventanas-mot17
```

La inferencia tardó unos 50 minutos con 18 procesos. La caché de probabilidades por ventana queda fuera del repositorio; sus SHA-256 están en `resumen.json`. El repositorio no incluye ninguna imagen de MOT17, que es de uso académico.

Archivos:

- `barrido.csv`: todas las combinaciones, por modelo y por partición.
- `resumen.json`: parámetros elegidos, filas de los parámetros del puente, mejor combinación posible en prueba, constantes de referencia, detectores en los mismos cuadros y referencia por secuencia.
