# Manual de utilización de NEUROYAMS LAB

## 1. Instalación y arranque

Requisitos: Windows, Python 3.11 (`py -3.11`) y, para el motor TFLite del host, el entorno existente `NEUROYAMS-LAB\.tflite-venv`. Ese entorno se usa sin modificarlo.

```powershell
cd D:\investigacion\NEUROYAMS-LAB\neuroyams-lab-app\lab
.\instalar.ps1            # crea NEUROYAMS-LAB\.lab-venv si no existe e instala requirements.txt
.\lanzar.ps1              # abre la aplicación
.\lanzar.ps1 -Pruebas     # pruebas automatizadas (pytest)
```

Variables de entorno opcionales:

| Variable | Efecto |
|---|---|
| `NEUROYAMS_LAB_RAIZ` | Raíz de `NEUROYAMS-LAB`. Por defecto se busca hacia arriba un directorio con `upstream/` |
| `NEUROYAMS_LAB_EJECUCIONES` | Almacén de ejecuciones. Por defecto, `NEUROYAMS-LAB\lab-ejecuciones` |
| `NEUROYAMS_LAB_AUTOCIERRE_MS` | Cierra la aplicación tras N ms. Sirve para comprobar el arranque en pruebas |

La aplicación arranca y funciona **sin el ESP32-S3 conectado**: el simulador y el motor TFLite del host cubren todo el flujo.

## 2. La ventana

- **Columna izquierda, «Controles»:**
    - pestaña *Fuente y ejecución*: fuentes, modelo, motor, modo y botones de ejecución;
    - pestaña *Estímulos*: el laboratorio de estímulos.
- **Centro:** las pestañas *Comparación C++ vs Rust* (la que se abre al arrancar), *Proceso del modelo*, *Monitor USB* y *Avanzado*. Dentro de *Avanzado* siguen las vistas de siempre: *Vistas* (Original, Con estímulos, Preprocesada…), *Inspección*, *Métricas* e *Historial*.
- **Abajo, «Consola de registros»:** la pestaña *Aplicación* recoge los registros de la aplicación; la pestaña *Dispositivo* recoge el texto de arranque y los mensajes `LOG` de la placa.

Cada resultado lleva una **etiqueta de origen**: **HOST** en azul, **SIMULADO** en naranja y **ESP32-S3** en verde. Las métricas del simulador son sintéticas y nunca se presentan como medición.

## 2b. Comparación C++ contra Rust (vista simple)

Sirve para ver cuánto tarda el modelo con **C++** (TFLM + ESP-NN, motor `tflm-esp-nn`) y con **Rust optimizado** (`rust-optimizado`) en la placa, y cómo "corre" cada uno sobre el mismo video.

1. En *Monitor USB* conecte la placa. Los modelos que aparecen son solo los que la placa tiene con **los dos motores** (hoy `colabnas-k2-c3`, `wv-anas-benalla` y `wv-benx13`). Si falta un motor, la pestaña lo dice y no se puede correr la carrera.
2. En *Fuente y ejecución* (panel izquierdo) abra una imagen, un video o la webcam.
3. En *Comparación C++ vs Rust* elija el modelo y pulse **Iniciar carrera**. Con un video se miden hasta N cuadros; con una imagen, esa misma imagen N veces.
4. Se ven dos paneles con el mismo video: a la izquierda C++, a la derecha Rust. Arriba, en grande, el tiempo y los FPS de cada uno; sobre el cuadro, el resultado (por ejemplo «persona 97,3 %»); abajo, «Rust ×N más rápido/lento que C++» y «salidas idénticas: k/n».

Qué significan los números:

- **Tiempo en placa** = ciclos que la placa midió en el `Invoke()` dividido entre la frecuencia de la CPU (240 MHz). Es la métrica principal.
- **Ritmo de cada panel** = ese tiempo medido en placa. Los paneles se reproducen **después** de medir: el que tarda menos avanza más rápido y llega antes. Si la carrera dura menos de unos 10 s, la reproducción va en cámara lenta (se indica el factor); se puede cambiar en *Velocidad*.
- **Tiempo total con USB** se muestra aparte: es del reloj del PC e incluye enviar el tensor y recibir la salida. No es inferencia ni se usa para el ritmo.
- La placa ejecuta **un motor a la vez**: cada cuadro se envía primero a uno y luego al otro (el orden se alterna), siempre con el mismo tensor de entrada. Las dos salidas se comparan byte a byte.
- Con el simulador los tiempos son sintéticos y se marcan como SIMULADO. Un tiempo que la placa no informa se muestra «no disponible»; nunca se inventa.

Si marca *Guardar la carrera*, se escribe `carrera.csv` (una fila por cuadro: ciclos y ms de cada motor, tiempo USB, salidas en hexadecimal, si son idénticas y el resultado) y `manifiesto-carrera.json` en `<almacén>/<origen>/carrera/<fecha>/`. No se guarda ninguna imagen.

### Proceso del modelo

La pestaña *Proceso del modelo* muestra, para un cuadro, las etapas de punta a punta: **1.** imagen original → **2.** lo que ve el modelo (la entrada ya preprocesada, p. ej. 48×48, ampliada sin suavizado) → **3.** barras con el tiempo de cada capa en C++ y en Rust, lado a lado (modo `inspeccion`, ciclos por paso) → **4.** resultado final. En un video, *Cuadro* elige cuál analizar. Los pasos de Rust pueden ser menos que los de C++ si fusiona operadores; no se emparejan a la fuerza. El perfilador por paso añade coste: sus tiempos no son comparables con los de la carrera.

### Carrera sin interfaz (CLI)

```powershell
python -m neuroyams_lab.carrera --puerto COM12 --video <ruta> --modelo colabnas-k2-c3 --salida <carpeta>
```

Imprime un resumen por consola y escribe `carrera.csv` y `manifiesto-carrera.json`. Opciones: `--imagen` o `--webcam INDICE` en lugar de `--video`, `--max-cuadros` (100), `--cada N` y `--permitir-supuesto`. Código de salida: 0 si todas las salidas son idénticas, 3 si alguna difiere, 1 si falta un motor o falla la carrera. Pendiente de probar en la placa.

## 3. Fuentes de imagen

| Fuente | Cómo |
|---|---|
| Imagen JPG, PNG o BMP | Botón *Imagen…*, o arrastrar y soltar el archivo sobre la ventana |
| Carpeta | *Carpeta…*, o soltar una carpeta. Se recorre con ◀ y ▶ |
| Dataset con etiquetas | *Dataset…*: una subcarpeta por clase, o un CSV `ruta,etiqueta` |
| Video | *Video…*. Se recorre por fotogramas |
| Webcam | *Webcam (índice)* con el índice del dispositivo, y *Capturar* |
| Tensor de referencia | *Tensor…* con `.npy` o `.npz`. El tensor pasa directo al motor, sin preprocesado |
| OV2640 | Aparece desactivada: «no adquirida». Su interfaz `FuenteOV2640` queda preparada para cuando llegue la cámara |

De cada archivo se registra su SHA-256 en el manifiesto de la ejecución.

## 4. Modelo, motor y modo

- **Modelo:** se elige del registro `lab/modelos/*.json`. Cada contrato separa su validación **numérica** (tensores de referencia, byte a byte) de la **semántica** (imágenes reales).
    - `mcunet-in0`, `micronets-vww2-oficial` y `person-detect-tflm` tienen validación numérica en el ESP32-S3: la de 1chan (PR #68) y la de 3chan a través de la aplicación ([resultados](tflm-esp32s3.md)).
    - El preprocesado de cada contrato sale del código o la documentación del autor del modelo, con su nivel de evidencia ([preprocesado de los modelos](preprocesado-modelos.md)). No se deduce de los parámetros de cuantización. El de `micronets-vww2-oficial` es una **hipótesis**: la interfaz lo avisa con una banda amarilla.
    - `mcunet-vww-10fps` sigue pendiente de validación.
    - **ColabNAS, Wake Vision y Nano-U (11 contratos nuevos).** Su validación numérica es bit a bit en la placa, pero con el firmware de **medición** `firmware/tflm-esp-nn-arena` (PR #79, integrado en `5d1a5c6`, `results/fases/fase1/fase1-3chan-placa/`; Nano-U con las 181 imágenes de TinyAgri, `e827eae` y `29a0e61`). Con el firmware del **LAB** está **pendiente**, y la semántica también. Preprocesado y evidencia en [preprocesado de los modelos](preprocesado-modelos.md#4-wake-vision-colabnas-y-nano-u-2026-12-07).
    - **Tipos de salida:** `clasificacion` (2 clases con etiquetas), `binaria_umbral` (`wv-apighetti`: `p = q/255` y umbral 0,5) y `segmentacion` (Nano-U: máscara 60×80 sobre la imagen original reescalada, pestaña «Segmentación», y porcentaje de primer plano).
- **Motor:**
    - *TFLite host (proceso aparte)*: `tf.lite.Interpreter` 2.15.1 con kernels de referencia y un hilo. Sus tiempos son del PC y **no se extrapolan al ESP32-S3**.
    - *Simulador*: motores de diagnóstico, con datos marcados como SIMULADO.
    - *ESP32-S3 por COM*: hay que conectar antes en *Monitor USB*. En *Motor del dispositivo* se elige un motor de diagnóstico (`identidad`, `estadisticas`) o el motor neuronal `tflm-esp-nn` (firmware `neuroyams-lab-fw-idf`).
        - Con `tflm-esp-nn`, la lista de modelos se limita a los que el dispositivo tiene embebidos e indica si su SHA-256, calculado por la placa, coincide con el contrato.
        - Si no coincide, o si la entrada o la salida que prepara TFLM difieren del contrato, la aplicación se niega a ejecutar y lo explica.
    - **Comparar con el host:** ejecuta el mismo tensor preprocesado en TFLite del host y muestra si la salida es idéntica byte a byte, cuántos elementos difieren y el top-1 de ambos. Los tiempos del host no se muestran junto a los del dispositivo.
- **Modo:**
    - `observacion`: visualización interactiva.
    - `inspeccion`: activaciones de todas las capas, si el motor las expone.
    - `benchmark`: mediciones con el número de *Repeticiones* indicado y sin capturar activaciones.

    Las ejecuciones de modos distintos se guardan y se grafican por separado.

TF 2.15.1 rechaza el `person_detect.tflite` original (`quantized_dimension must be in range [0, 1). Was 3`). Por eso el host usa la copia reparada, declarada en `ruta_host` y `sha256_host` del contrato, mientras el dispositivo ejecuta el original. Las dos copias dan salidas idénticas en todas las entradas probadas.

**Resultado de cada ejecución** (panel bajo las vistas):

- **Clasificación:** top-5 con etiqueta, probabilidad y valor `q`. La columna de origen indica si la probabilidad es el softmax del modelo o un softmax calculado en el host sobre los logits.
- **Métricas del dispositivo:** `Invoke()` en ciclos y µs, medido con CCOUNT; llamada completa; mediana, mínimo y máximo en `benchmark`; arena usada y total; SRAM y PSRAM libres; número de operadores. Lo que el dispositivo no mide aparece como «no disponible».
- **Por operador:** solo en `inspeccion`, con perfilador. No es comparable con `benchmark`.

### Modo continuo (webcam y video)

- El botón **Continuo** (grupo «Modo continuo») solo se habilita con una fuente Webcam o Video ya abierta. Un hilo lee y otro infiere; no bloquea la interfaz y se detiene con el mismo botón.
- **Una sola inferencia en vuelo.** Si llegan cuadros mientras se procesa, solo se conserva el más reciente y los demás se descartan y se cuentan (leídos = procesados + descartados). El video avanza al ritmo de su `fps`. Mientras corre se desactivan *Monitor USB* y los botones de ejecución, de modo que el cliente USB sigue con su control de flujo habitual (ACK por fragmento, sin ráfagas ni reconfigurar el puerto; ver [causa del fallo USB](causa-fallo-usb.md)).
- **Métricas en vivo:** FPS de extremo a extremo (instantáneo, media móvil de 20 cuadros y global), latencia captura→resultado, `Invoke()` del dispositivo en ciclos y ms, tiempo de envío del tensor y de la petición `INFERIR` (relojes del PC), la espera USB derivada (petición − `Invoke()`, informada aparte) y los cuadros descartados. Con el motor host, el tiempo se marca «host (no extrapolable)» y no hay `Invoke()`. El simulador da valores sintéticos y no informa de `Invoke()`.
- **CSV opcional** (`<almacén>/<origen>/continuo/<fecha>/cuadros.csv` y `manifiesto-continuo.json`): solo métricas y resultados; **nunca imágenes**.
- No aplica estímulos ni repeticiones: el modo `benchmark` se ejecuta como `observacion`.

## 5. Laboratorio de estímulos

En la pestaña *Estímulos*, cada transformación se activa con su casilla:

- resolución;
- brillo;
- contraste;
- ruido gaussiano o sal y pimienta;
- rotación;
- desplazamiento;
- oclusión;
- desenfoque;
- canales: orden, anulación o escala de grises.

Se aplican en un orden fijo. La **semilla** es visible y editable; *Aleatoria* genera una nueva.

Para estudiar cambios temporales sin cámara:

1. Indica para un parámetro un valor final en *variar hasta* (por ejemplo, desplazamiento de 0 a 20 px).
2. Elige los *Fotogramas*.
3. Pulsa *Generar secuencia* y luego *▶ Reproducir*.

*Ejecutar secuencia de estímulos* pasa cada fotograma por el motor. Con la misma imagen, la misma cadena y la misma semilla, la secuencia es idéntica bit a bit; una prueba automatizada lo comprueba. Los parámetros efectivos de cada fotograma se guardan en el manifiesto.

## 6. Inspección de capas

Ejecuta con el modo `inspeccion` y el motor TFLite host. La pestaña *Inspección* lista los operadores, por ejemplo los 94 de MCUNet VWW. Al elegir uno muestra:

- **Tensores de entrada y salida**, con su forma, dtype y escala y punto cero (por canal si los hay).
- **Valores en los extremos y saturación.** Si el punto cero coincide con un extremo, por ejemplo `zp = −128 = qmin` tras una ReLU, ese extremo es **el 0 real** y no se cuenta como saturación. La cifra de saturación es una cota superior, porque sin la activación fusionada no se distingue el recorte de ReLU6 del desbordamiento.
- **Estadísticas por canal y campo receptivo acumulado.** El campo receptivo se calcula con el kernel, el stride, la dilatación y el padding del flatbuffer.
- **Histograma de la salida.**
- **Mapas de características:** una rejilla de canales; el número a mostrar es ajustable.
- **Diferencia entre motores:** *Fijar resultado actual como referencia A*, ejecutar otro motor y comparar en unidades de cuantización.

Con un motor que no expone activaciones, como el simulador o el firmware actual, la inspección muestra «no disponible en este motor». **Nunca se generan activaciones aproximadas.**

## 7. Monitor USB y ESP32-S3

!!! danger "Antes de usar la placa"
    - **Conectar no flashea.** Abrir el puerto solo lee y escribe por USB, con DTR y RTS desactivados antes de abrir, para no reiniciar la placa.
    - **Flashear el firmware requiere la autorización del equipo**, y la placa no debe estar reservada por otro experimento. Ver `firmware/neuroyams-lab-fw/README.md`.

1. *Actualizar puertos* lista los COM. El ESP32-S3 se marca por VID `0x303A` y PID `0x1001`; en nuestro equipo es `COM12`. También aparece la entrada **SIMULADOR**.
2. *Conectar* abre la sesión: un mensaje `HOLA` y la respuesta `IDENTIDAD`. *Identidad del dispositivo* muestra:
    - el firmware y su commit;
    - la PSRAM;
    - los motores disponibles;
    - si es simulado.
3. *Tramas (últimas)* y la línea del decodificador muestran el tráfico:
    - tramas;
    - errores de CRC;
    - cabeceras inválidas;
    - pérdidas de secuencia;
    - bytes de consola.
4. *Telemetría* pide el estado: tiempo encendido, ciclos, heap libre y mínimo, PSRAM libre y contadores.
5. *Medir enlace* mide el caudal del PC a la placa (mensajes `SUMIDERO`) y la latencia de ida y vuelta (`ECO`) para varios tamaños.
    - Con el ESP32-S3 real es una **medición del enlace**.
    - Con el simulador, solo prueba el software.
6. Si la placa se desconecta, el cliente reintenta abrir el puerto cada segundo y vuelve a enviar `HOLA`.
7. **Firmware sin el protocolo.** Si la placa tiene cargado otro firmware que no lee el puerto, *Conectar* falla con «escritura bloqueada: el dispositivo no consume datos». No es una desconexión, y la aplicación no intenta reconectar.

    Se observó el 2026-12-06 en COM12 con `vision_bench.rs`: el USB-Serial-JTAG deja de aceptar datos cuando el firmware no vacía su FIFO de recepción, y la escritura del `HOLA` agota el timeout de 2 s.

Cada sesión USB guarda `comunicacion.bin` (todos los bytes, con timestamp y sentido), `consola.log` y `tramas.jsonl`. El formato está en la sección 8 del [protocolo](protocolo-usb.md).

## 8. Métricas, historial y exportación

- **Métricas:** latencia por ejecución y caudal del enlace. Hay una gráfica por pareja de origen y modo; nunca se combinan.
- **Historial:** lee los manifiestos de `lab-ejecuciones/<origen>/<modo>/`. *Abrir carpeta* abre una ejecución; *Exportar…* la copia con su CSV y su JSON.

Cada ejecución guarda:

- `manifiesto.json`: commit, árbol sucio o limpio, versiones, fuente con su SHA-256, estímulos con la semilla, preprocesado, modelo con su SHA-256, motor, modo e identidad;
- `resultados.csv` y `salidas.npz`;
- `activaciones.npz`, en el modo de inspección.

## 9. Incorporar un modelo validado por 1chan

1. 1chan manda la especificación: ruta del TFLite, contrato de entrada (forma, tipo, escala, punto cero y preprocesado), interpretación de la salida, motor validado y tolerancia.
2. Se crea o actualiza `lab/modelos/<id>.json` con `validacion.estado = "validado"`, `por` y `referencia` (el PR o el Issue).
3. Para el ESP32-S3, el modelo se embebe en `firmware/neuroyams-lab-fw/idf/main/modelos.S` y se añade a la tabla de `main/ny_tflm.cc`, con el nombre igual al `id` del contrato o a `nombre_dispositivo`. Si necesita otro operador, también va al resolver. Un motor nuevo implementa el trait `Motor` de `firmware/neuroyams-lab-fw/nucleo/src/motor.rs`. El protocolo no cambia.
4. Se valida con `python -m neuroyams_lab.validacion_modelos --puerto COM12 --salida <dir>` (sección 10).

## 10. Validación de modelos y recuperación en la placa

Con la placa reservada para el experimento, desde `lab/`:

- `python -m neuroyams_lab.validacion_modelos --puerto COM12 --salida <dir> [--webcam 3] [--repeticiones 20]` hace, por modelo, cuatro comprobaciones y escribe `modelos.csv`, `numerica.csv`, `semantica.csv`, `prueba_upstream.csv`, `operadores_<modelo>.csv` y `manifiesto.json`:
    - identidad: SHA-256 y tensores preparados;
    - validación numérica con la fixture del contrato;
    - benchmark e inspección;
    - validación semántica con las imágenes de `lab/datos/imagenes-validacion.json` y la webcam, siempre frente al host.
- `python -m neuroyams_lab.validacion_f4 --puerto COM12 --tensores <tensores del PR #71> --salida <dir>` ejecuta F4 del protocolo de 1chan: los 96 casos de referencia, 3 inferencias por caso y 2 ciclos separados por un reinicio. Comprueba cada salida y el SHA-256 de cada lote frente a `procedencia.json` y F1 (ver [Inferencia física con TFLM y ESP-NN](tflm-esp32s3.md)).
- `python -m neuroyams_lab.prueba_reconexion --puerto COM12 --salida <dir> --modo rts|manual` comprueba que, tras un reinicio por RTS o una desconexión física del cable, la aplicación recupera la sesión, reconfigura el modelo y obtiene la misma salida.
- `python -m neuroyams_lab.experimento_usb --puerto COM12 --salida <dir> [--rondas 6]` mide las pérdidas de tramas host → dispositivo con y sin transferencias de control USB (ver [Causa del fallo USB](causa-fallo-usb.md)). Con el firmware actual, todas las condiciones deben dar `no recibidas 0`.

## 11. Limitaciones actuales

- **Motores Rust (desde el 2026-12-09):** la imagen de referencia del LAB es el build B3-v5 (`82436cf0…`, desde el 2026-12-14), que sustituye a B3-v2 (`e27b6bd2…`). Para `colabnas-k2-c3`, `wv-anas-benalla` y `wv-benx13` ofrece `tflm-esp-nn`, `rust-equivalente` y `rust-optimizado` (v5), validados en la placa (ver [B3-v5](validacion-lab-b3v5.md) y [B3-v2](validacion-lab-b3v2.md)). La GUI se probó en vivo con los motores Rust el 2026-12-14.
- **Modelos nuevos (ColabNAS, Wake Vision, Nano-U):** el firmware de la rama `infraestructura/neuroyams-lab-modelos-a` ya los embebe, pero está solo compilado. Hasta validarlo en la placa, la app únicamente se ha probado con el motor host. Los modelos no están validados semánticamente. `bilineal_tf` solo se verificó con TF 2.15.1 y RGB. Nano-U reproduce el protocolo original (Pillow BILINEAR a 80×60 y luego normalización): en las 181 imágenes de test de TinyAgri da tensores idénticos a la evaluación oficial (`preprocesado-modelos.md` §4.2). La regla `p/255` de `wv-apighetti` usa el valor crudo, sin descuantizar.
- **Modo continuo:** probado con el simulador y un video sintético, sin placa ni webcam real; el ritmo real de FPS con el ESP32-S3 está sin medir. Los FPS con el host no se extrapolan.

- **Desconexión física del cable:** no se ha probado todavía (`prueba_reconexion --modo manual`). El reinicio por RTS sí está probado: 5/5 y, con el transporte corregido, 3/3.
- **Validación semántica:** solo usa 3 imágenes etiquetadas por modelo, así que no mide exactitud. `mcunet-in0` no tiene imágenes con etiqueta ImageNet. La validación numérica sí es amplia: F4, 96 casos.
- **Activaciones intermedias:** el dispositivo no las expone; solo la salida, los ciclos y la memoria.
- **Preprocesado de `micronets-vww2-oficial`:** sigue en hipótesis.
