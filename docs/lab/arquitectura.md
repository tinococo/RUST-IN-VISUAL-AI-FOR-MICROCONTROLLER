# Arquitectura de NEUROYAMS LAB

**Estado:** contrato de módulos v1 (2026-12-06). Los módulos se comunican solo a través de estas interfaces, para que los modelos, motores y fuentes nuevos se incorporen sin reescribir la aplicación.

## 1. Principios científicos

1. **Procedencia obligatoria.** Todo resultado lleva `origen`, uno de `host`, `simulador` o `esp32s3`. Los resultados se guardan separados por origen y por modo. La interfaz muestra el origen en cada vista con una etiqueta de color fija: host en azul, simulador en naranja con el texto «SIMULADO», ESP32-S3 en verde.
2. **Tres modos que no se mezclan.** `observacion`, `inspeccion` y `benchmark`. Una ejecución pertenece a un solo modo. Las tablas y gráficas nunca combinan modos, ni orígenes, salvo en la vista de comparación, que los etiqueta.
3. **No se inventan datos.** Si un motor no expone activaciones intermedias, ciclos por operador o memoria, el campo vale `None` y la interfaz muestra «no disponible en este motor».
4. **Reproducibilidad.** Cada ejecución guarda en `manifiesto.json`:
    - el commit de Git y si el árbol estaba sucio;
    - las versiones de Python y de los paquetes;
    - la fuente, con su ruta y el SHA-256 de la imagen;
    - la cadena de estímulos, con sus parámetros y la semilla;
    - el preprocesado;
    - el modelo, con su ruta y su SHA-256;
    - el motor, el modo y la identidad del dispositivo.
5. **Sin pesos en el repositorio.** El registro de modelos apunta a rutas locales (`upstream/`) y guarda su SHA-256. No copia los archivos.

## 2. Módulos (`lab/neuroyams_lab/`)

| Módulo | Responsabilidad | API principal |
|---|---|---|
| `protocolo` | Tramas v1, CRC, decodificador con resincronización y registro crudo | `Trama`, `codificar`, `Decodificador`, `Emisor`, `registro_crudo` |
| `transporte` | Puerto serie (pyserial) y transporte simulado en proceso | `detectar_puertos()`, `TransporteSerie(puerto)`, `TransporteSimulado(fallos=Fallos(...))` |
| `simulador` | Lado del dispositivo, ejecutable. Es la referencia del firmware | `DispositivoSimulado.recibir(bytes) -> bytes` |
| `cliente` | Sesión, peticiones síncronas, tensores y reconexión | `Cliente.conectar()`, `ping`, `configurar`, `enviar_tensor`, `inferir`, `telemetria`, `medir_enlace` |
| `fuentes` | Fuentes de imágenes y tensores | Sección 3 |
| `estimulos` | Laboratorio de estímulos reproducibles | Sección 4 |
| `preprocesado` | Conversión de imagen a tensor de entrada según el contrato del modelo | `preprocesar(img, contrato) -> (tensor, pasos)` |
| `modelos` | Registro de modelos (JSON en `lab/modelos/`) | `cargar_registro() -> list[ContratoModelo]` |
| `motores` | Motores de inferencia intercambiables | Sección 5 |
| `inspeccion` | Análisis por capa | Sección 6 |
| `experimentos` | Ejecuciones, almacenamiento y exportación | Sección 7 |
| `gui` | Interfaz PySide6 | Solo consume las API anteriores |

## 3. Fuentes

```python
class Fuente(Protocol):
    tipo: str                      # "imagen" | "carpeta" | "dataset" | "video" | "webcam" | "tensor" | "ov2640"
    descripcion: str
    def __len__(self) -> int | None  # None si la fuente es en vivo
    def leer(self, i: int | None = None) -> Muestra

@dataclass
class Muestra:
    imagen: np.ndarray | None      # HxWx3 uint8 RGB, o None si es un tensor
    tensor: np.ndarray | None      # tensor de referencia (.npy)
    etiqueta: int | str | None
    meta: dict                     # ruta, sha256, índice, fotograma, timestamp
```

Implementaciones:

- `FuenteImagen`: JPG, PNG y BMP.
- `FuenteCarpeta`.
- `FuenteDataset`: una carpeta por clase, o un CSV `ruta,etiqueta`.
- `FuenteVideo`.
- `FuenteWebcam(indice)`.
- `FuenteTensor`: `.npy` y `.npz`.
- `FuenteOV2640`: declara `disponible = False`, y `leer()` lanza `NotImplementedError("OV2640 no adquirida")`.

## 4. Estímulos

Cada transformación es una función pura `T(img, params, rng) -> img`. Una cadena es una lista de `{"nombre", "params"}`, más la semilla.

| Transformación | Parámetros |
|---|---|
| `resolucion` | `ancho`, `alto`, `interpolacion` |
| `brillo` | `delta` |
| `contraste` | `factor` |
| `ruido` | `tipo` (`gaussiano` \| `sal_pimienta`), `sigma` o `proporcion` |
| `rotacion` | `grados` |
| `desplazamiento` | `dx`, `dy` |
| `oclusion` | `x`, `y`, `ancho`, `alto`, `valor` |
| `desenfoque` | `sigma` |
| `canales` | `orden` (por ejemplo `"BGR"`), `anular` (lista), `gris` (bool) |

Las secuencias se generan con `generar_secuencia(img, cadena, variaciones, n_fotogramas, semilla) -> list[(img, params_efectivos)]`. `variaciones` interpola parámetros en el tiempo (por ejemplo `dx` de 0 a 20). Con la misma imagen, la misma cadena y la misma semilla, la secuencia es idéntica bit a bit.

## 5. Motores

```python
class Motor(Protocol):
    nombre: str
    origen: str                       # "host" | "simulador" | "esp32s3"
    capacidades: set[str]             # {"salida", "activaciones", "tiempo_total", "ciclos", "por_operador", "memoria"}
    def cargar(self, contrato: ContratoModelo | None) -> dict   # descripción del grafo, si existe
    def inferir(self, x: np.ndarray, modo: str, repeticiones: int = 1) -> ResultadoMotor

@dataclass
class ResultadoMotor:
    salida: np.ndarray | None
    activaciones: dict[int, np.ndarray] | None   # índice de tensor -> valor, solo en modo inspección
    tiempos_us: list[float] | None
    ciclos: list[int] | None
    por_operador: list[dict] | None
    memoria: dict | None
    origen: str
    sintetico: bool                   # True en todo dato del simulador
    extra: dict
```

- **`MotorTFLiteHost`:** ejecuta `tf.lite.Interpreter` en un proceso aparte, con el intérprete de `.tflite-venv`, que se usa sin modificarlo. El modo `inspeccion` pasa `experimental_preserve_all_tensors=True`; el modo `benchmark`, no. Los tiempos se miden en el host y **no se extrapolan al ESP32-S3**.
- **`MotorDispositivo`:** usa `Cliente`, ya sea sobre el ESP32-S3 o sobre el simulador. El origen lo determinan la identidad y la bandera `SIMULADO`, no el usuario.
    - Con un motor neuronal, `cargar()` exige que el SHA-256 publicado por el dispositivo coincida con el del contrato.
    - La primera inferencia envía `CONFIGURAR` y compara con el contrato la entrada y la salida del ACK.
    - Solo reconfigura cuando cambian el modo, el motor, el modelo o el número de conexiones (`Cliente.conexiones`, que aumenta con cada `HOLA`; por ejemplo, tras un reinicio del dispositivo).
    - Rechaza un `RESULTADO` de otro motor o modelo.
- **`comparacion.py`:** `clasificar()` (top-k con etiquetas; softmax en el host si el modelo da logits) y `comparar()` (byte a byte sobre el tensor cuantizado: elementos distintos, diferencia máxima y top-1).
- **`presentacion.py`:** lógica de la interfaz sin Qt: modelos que ofrece el dispositivo, métricas, filas por operador y comparación con el host.
- **`validacion_modelos.py`, `validacion_f4.py` y `prueba_reconexion.py`:** herramientas de línea de órdenes para la validación física (ver el [manual](manual.md) y los [resultados](tflm-esp32s3.md)).
- **`experimento_usb.py`:** experimento controlado de pérdidas host → dispositivo con y sin transferencias de control USB, y clasificador CRC16-USB de bytes alterados (ver [Causa del fallo USB](causa-fallo-usb.md)).
- **`transporte.py`:** `TransporteSerie` no reconfigura el puerto al leer: en Windows, cada asignación de `timeout` genera transferencias de control USB. `reiniciar_chip_rts()` reinicia el ESP32-S3 con la secuencia RTS de esptool para usbser.sys.
- **`registros_ny.py`:** lector de los registros de texto `NY,1` del firmware de medición de 1chan (PR #68).

**Firmware.** El protocolo y la sesión del dispositivo están en el crate Rust `no_std` `firmware/neuroyams-lab-fw/nucleo`. Lo comparten el firmware esp-hal (`dispositivo/`, motores de diagnóstico) y el firmware ESP-IDF (`idf/`, que añade el motor `tflm-esp-nn` a través de una interfaz C aislada). Detalles en [inferencia física con TFLM](tflm-esp32s3.md).

## 6. Inspección

`inspeccionar(grafo, activaciones, contrato) -> list[InfoCapa]`. Por cada operador devuelve:

- el tipo y los tensores de entrada y salida, con su forma, dtype, `scale` y `zero_point`, por canal si aplica;
- el histograma de la salida;
- el mínimo, el máximo, la media y la desviación por canal;
- la fracción de valores en `qmin` y en `qmax`, que mide la saturación;
- el error de recuantización, cuando hay referencia en coma flotante o un segundo motor: `|dequant(q) − ref|`, con su máximo, su media y su número de LSB;
- el campo receptivo acumulado, derivado del kernel, el stride, la dilatación y el padding. Las opciones se leen del flatbuffer con `scripts/vision/analizar_tflite.py` (`opciones`).

`comparar_motores(res_a, res_b, contrato)` devuelve la diferencia por elemento en unidades de cuantización, el número de discrepancias y el máximo.

## 7. Experimentos y almacenamiento

Cada ejecución se guarda en `NEUROYAMS-LAB/lab-ejecuciones/<origen>/<modo>/<AAAAMMDD-HHMMSS>-<id>/`, fuera del repositorio. Contiene:

- `manifiesto.json`;
- `resultados.csv`;
- `salidas.npz`;
- `activaciones.npz`, solo en modo inspección;
- `comunicacion.bin`, `consola.log` y `tramas.jsonl`, si intervino el USB.

El historial se reconstruye leyendo los manifiestos. La exportación copia una ejecución a una carpeta elegida, con CSV y JSON.

## 8. Contrato de modelo (`lab/modelos/*.json`)

```json
{"id": "mcunet-vww0", "nombre": "MCUNet VWW 10fps", "familia": "MCUNet", "paper": "#2",
 "ruta": "upstream/mcunet-release/mcunet-10fps_vww.tflite", "sha256": "...",
 "entrada": {"forma": [1, 64, 64, 3], "dtype": "int8", "escala": 0.0, "punto_cero": 0,
             "color": "RGB", "normalizacion": "q = round(x/255/escala) + punto_cero", "redimension": "bilineal"},
 "salida": {"tipo": "clasificacion", "etiquetas": ["no_persona", "persona"]},
 "validacion": {"estado": "pendiente" | "validado", "por": "1chan", "referencia": "PR #", "motor": "...", "tolerancia": "..."}}
```

Cuando 1chan valida un modelo, añade o actualiza su JSON. **La aplicación no decide qué arquitecturas se seleccionan:** solo carga las que figuran en el registro.
