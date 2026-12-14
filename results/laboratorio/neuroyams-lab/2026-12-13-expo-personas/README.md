# Modo expo: ¿hay una persona en el video?

La demo de la expo reproduce una secuencia de videos. Cada cuadro que alcanza a procesar se clasifica en la ESP32-S3. Al terminar cada video, la pantalla muestra en grande **HAY PERSONA** o **NO HAY PERSONA**.

![Veredicto en la placa](captura-veredicto.png)

## Cómo usarla

```powershell
cd lab
.\lanzar.ps1 -Expo
```

- **Empezar / Detener**: es el único botón grande. También responde a la barra espaciadora.
- **Ajustes**:
  - carpeta de videos;
  - puerto, que por defecto detecta la placa solo;
  - modelo y motor;
  - umbral;
  - segundos que se muestra el resultado;
  - repetir la secuencia;
  - marcar aciertos.

  Se guardan entre sesiones.
- **F11**: pantalla completa. **Esc**: salir de pantalla completa.
- Los videos se reproducen en orden alfabético. Para usar videos propios, basta con ponerlos en una carpeta (mp4, avi, mov, mkv, webm u ogv) y elegirla en Ajustes.
- Si la carpeta tiene un `manifiesto.json` y se activa «Marcar aciertos», la lista de resultados muestra ✓ o ✗.

**Regla de decisión:** «HAY PERSONA» si al menos el 50 % de los cuadros procesados salieron con persona.

**Configuración por defecto:** modelo WV-Anas-Benalla y motor Rust optimizado en la ESP32-S3 (firmware LAB B3-v2).

## Secuencia de videos

`herramientas/preparar_videos_expo.py` descarga 18 videos de Wikimedia Commons con licencia libre (CC0, dominio público, CC BY o CC BY-SA), los recorta a 12 s y los reescala a 1280 px de ancho como máximo. La secuencia alterna 8 videos con personas y 10 sin personas:

- Con personas: calles peatonales, bailes, un parque y un corredor.
- Sin personas: mar, ríos, nubes, un gato con un acuario, peces, caballos y aves.

Los videos quedan fuera del repositorio, en `datasets/expo-videos`. Aquí solo están los créditos (`CREDITOS.txt`) y el manifiesto con lo que muestra cada clip (`manifiesto.json`). Para mostrar la demo en público hay que mantener visible la atribución de los clips CC BY y CC BY-SA, por ejemplo con `CREDITOS.txt` en una diapositiva o en un cartel.

El campo `esperado` se fijó revisando cuatro cuadros de cada clip. Se reemplazaron dos clips:

- El 13 original (una plaza comercial) no mostraba personas en los cuadros revisados.
- El 15 original (un parque) tenía personas tan pequeñas y lejanas que ningún modelo las veía; se cambió **después** de ver ese fallo. El 18/18 de abajo, por tanto, corresponde a una secuencia elegida para la demo y no a una muestra al azar.

## Resultados

### Elección del modelo

Se midió en el PC con TFLite `BUILTIN_REF` sobre todos los cuadros de cada clip (`fracciones.json`). Esa referencia da salidas idénticas a los tres motores de la placa.

| Modelo | Aciertos con umbral 0,5 | Errores |
|---|---:|---|
| WV-Anas-Benalla | 18/18 | — |
| WV-Benx13 | 17/18 | caballo pastando (95 % de los cuadros con persona) |
| ColabNAS-k2-c3 | 14/18 | peces (96 %), caballo (75 %), corredor (31 %), baile en el parque (24 %) |

WV-Anas-Benalla separa con margen amplio. Los clips con personas dan entre el 80 % y el 100 % de cuadros con persona, y los clips sin personas, como máximo el 11 %. Por eso acierta los 18 clips con cualquier umbral entre 0,2 y 0,7.

### En la ESP32-S3, con la ventana del modo expo

- Configuración: WV-Anas-Benalla, Rust optimizado, COM12, firmware B3-v2. Solo inferencia, sin escribir la flash.
- **18/18 aciertos.**
- Unos **19 cuadros por segundo** de extremo a extremo (mediana de la media móvil). Incluye el preprocesado en el PC, el USB y la inferencia.
- Los videos de 25 a 30 fps se procesan en tiempo real, descartando los cuadros que no alcanzan a procesarse.
- La secuencia completa duró 254 s, con 2 s de veredicto por clip.

| Clip | Esperado | Cuadros con persona | Veredicto |
|---|---|---:|---|
| 01 calle peatonal | persona | 100 % | HAY ✓ |
| 02 mar | sin persona | 0 % | NO HAY ✓ |
| 03 baile swing | persona | 100 % | HAY ✓ |
| 04 arroyo | sin persona | 0 % | NO HAY ✓ |
| 05 baile en el parque | persona | 92 % | HAY ✓ |
| 06 gato y acuario | sin persona | 0 % | NO HAY ✓ |
| 07 zona peatonal | persona | 100 % | HAY ✓ |
| 08 nubes | sin persona | 0 % | NO HAY ✓ |
| 09 danza masái | persona | 85 % | HAY ✓ |
| 10 peces | sin persona | 1 % | NO HAY ✓ |
| 11 corredor | persona | 80 % | HAY ✓ |
| 12 caballos corriendo | sin persona | 9 % | NO HAY ✓ |
| 13 baile en la plaza | persona | 100 % | HAY ✓ |
| 14 cascada | sin persona | 6 % | NO HAY ✓ |
| 15 danza de Liberia | persona | 100 % | HAY ✓ |
| 16 aves | sin persona | 1 % | NO HAY ✓ |
| 17 bosque | sin persona | 0 % | NO HAY ✓ |
| 18 caballo pastando | sin persona | 6 % | NO HAY ✓ |

## Limitaciones

- El modelo responde a «hay una persona en la imagen completa». Las personas muy pequeñas o lejanas pueden pasar inadvertidas, como en el clip 15 original.
- Con videos propios conviene probar antes la secuencia. La herramienta del PC no necesita la placa:

  ```powershell
  ..\..\.lab-venv\Scripts\python.exe herramientas\probar_videos_expo.py --videos <carpeta> --salida <dir>
  ```

  Requiere un `manifiesto.json` con `clip` y `esperado`.

## C++ y Rust lado a lado

Es el modo por defecto. Cada cuadro se clasifica dos veces en la misma placa: primero con `tflm-esp-nn` (C++) y luego con `rust-optimizado`. Antes de cada inferencia se reenvía CONFIGURAR con el motor que toca.

La ventana muestra dos videos. En la esquina inferior izquierda de cada uno aparece lo que ve la red: la imagen de entrada del modelo, la probabilidad de «persona» y el tiempo del `Invoke()` medido por la placa con CCOUNT, sin el USB. Al terminar cada video, una tarjeta por lenguaje da su veredicto (`captura-c-vs-rust.png`).

Medición del 2026-12-13 en COM12 con B3-v2. Es la mediana del `Invoke()` sobre una entrada aleatoria, alternando los motores. La salida fue idéntica en todos los casos.

| Modelo | C++ (TFLM + ESP-NN) | Rust optimizado | Más rápido |
|---|---|---|---|
| WV-Anas-Benalla | 20.2 ms | 30.9 ms | C++ 1.5× |
| WV-Benx13 | 31.9 ms | 18.9 ms | Rust 1.7× |
| ColabNAS-k2-c3 | 4.6 ms | 4.1 ms | Rust 1.1× |

Prueba de la ventana con los clips 01 y 02 y WV-Anas-Benalla: C++ y Rust coincidieron en 106 de 106 cuadros del clip 01, con 2/2 aciertos. La ventana analizó unos 9 pares de cuadros por segundo.
