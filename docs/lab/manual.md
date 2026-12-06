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
- **Centro:** las pestañas *Vistas*, *Inspección*, *Métricas*, *Historial* y *Monitor USB*.
- **Abajo, «Consola de registros»:** la pestaña *Aplicación* recoge los registros de la aplicación; la pestaña *Dispositivo* recoge el texto de arranque y los mensajes `LOG` de la placa.

Cada resultado lleva una **etiqueta de origen**: **HOST** en azul, **SIMULADO** en naranja y **ESP32-S3** en verde. Las métricas del simulador son sintéticas y nunca se presentan como medición.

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

- **Modelo:** se elige del registro `lab/modelos/*.json`. Cada contrato indica su estado de validación. Hoy, los tres modelos están **«pendiente de validación por 1chan»**: la aplicación no selecciona arquitecturas.
    - La forma, el dtype, la escala y el punto cero de la entrada y la salida se leyeron del propio modelo.
    - La normalización de MCUNet VWW y de person_detect, `(x−127,5)/127,5`, está **inferida** de su escala de 2/255 y su punto cero de −1, y marcada como no verificada.
    - La normalización de MicroNet VWW-2 no se pudo deducir. Solo se ejecuta si se marca *Permitir normalización supuesta (x/255)*, y el supuesto queda registrado.
- **Motor:**
    - *TFLite host (proceso aparte)*: `tf.lite.Interpreter` 2.15.1 con kernels de referencia y un hilo. Sus tiempos son del PC y **no se extrapolan al ESP32-S3**.
    - *Simulador*: motores de diagnóstico, con datos marcados como SIMULADO.
    - *ESP32-S3 por COM*: hay que conectar antes en *Monitor USB*.
- **Modo:**
    - `observacion`: visualización interactiva.
    - `inspeccion`: activaciones de todas las capas, si el motor las expone.
    - `benchmark`: mediciones con el número de *Repeticiones* indicado y sin capturar activaciones.

    Las ejecuciones de modos distintos se guardan y se grafican por separado.

`person_detect` aparece en el registro, pero **no se ejecuta en el host**: TF 2.15.1 rechaza sus parámetros de cuantización (`quantized_dimension must be in range [0, 1). Was 3`). Su contrato lo registra como limitación.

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

Cada sesión USB guarda `comunicacion.bin` (todos los bytes, con timestamp y sentido), `consola.log` y `tramas.jsonl`. El formato está en la sección 7 del [protocolo](protocolo-usb.md).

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
3. Para el ESP32-S3, el motor se añade al firmware implementando el trait `Motor` de `firmware/neuroyams-lab-fw/dispositivo/src/motor.rs` y declarándolo en `IDENTIDAD.motores`. El protocolo no cambia.

## 10. Limitaciones actuales

- **Sin pruebas en hardware:**
    - el firmware no se ha flasheado ni medido;
    - el rendimiento USB está **pendiente de medir** en la placa;
    - la webcam real no se ha probado.
- **Sin activaciones ni modelos neuronales en el dispositivo:** el firmware solo ofrece los motores de diagnóstico `identidad` y `estadisticas`.
- **Contratos sin validar:** los modelos del registro están pendientes de validación, y la normalización de entrada es inferida o supuesta.
