# Protocolo USB de NEUROYAMS LAB (versión 1)

**Estado:** especificación normativa v1 (2026-12-06). La aplicación de escritorio, el simulador y el firmware implementan exactamente este documento. Cualquier cambio incompatible incrementa `VERSION`.

## 1. Transporte

- **Enlace:** USB-Serial-JTAG nativo del ESP32-S3 (puerto CDC, en nuestro equipo `COM12`). La velocidad nominal del puerto serie no limita al USB-Serial-JTAG; el rendimiento real se mide con los mensajes de la sección 7.
- **Apertura del puerto:** el host abre con `dtr=False` y `rts=False`, ya fijados **antes** de `open()`. Las placas con puente USB-UART reinician el chip con esas líneas. En el USB-Serial-JTAG la apertura no suele reiniciarlo, pero el host no debe provocarlo.
- **Texto mezclado:** el ROM bootloader y los mensajes previos al protocolo llegan como texto ASCII. El receptor trata como **consola** todo byte que no forme parte de una trama válida. Lo registra con su timestamp de llegada y nunca lo descarta en silencio.

## 2. Trama

Todos los enteros van en little-endian.

| Desplazamiento | Campo | Tipo | Contenido |
|---|---|---|---|
| 0 | `inicio` | 2 B | `0x4E 0x59` («NY») |
| 2 | `version` | u8 | `1` |
| 3 | `tipo` | u8 | Tipo de mensaje (sección 3) |
| 4 | `banderas` | u8 | Bits de la sección 2.1 |
| 5 | `reservado` | u8 | `0` |
| 6 | `sesion` | u16 | Identificador de sesión. Lo elige el host en `HOLA`; el dispositivo lo repite en todas sus tramas |
| 8 | `secuencia` | u32 | Contador del emisor, empieza en 0 y crece de 1 en 1 por cada trama emitida |
| 12 | `timestamp_us` | u64 | Reloj del emisor en µs. El dispositivo cuenta desde el arranque; el host, desde la época Unix |
| 20 | `longitud` | u32 | Bytes de `carga`, como máximo `MAX_CARGA` = 16 384 |
| 24 | `carga` | `longitud` B | Contenido del mensaje |
| 24 + n | `crc32` | u32 | CRC-32 IEEE 802.3 (polinomio reflejado `0xEDB88320`, valor inicial y XOR final `0xFFFFFFFF`, el de `zlib.crc32`) de los bytes 2 … 24 + n − 1: cabecera sin `inicio`, más la carga |

Una trama ocupa 28 + n bytes. Valor de comprobación: `crc32(b"123456789") = 0xCBF43926`.

### 2.1 Banderas

| Bit | Nombre | Significado |
|---|---|---|
| 0 | `REQUIERE_ACK` | El emisor espera `ACK` o `ERROR` con `secuencia_ref` igual a su secuencia |
| 1 | `RESPUESTA` | La trama responde a otra |
| 2 | `ERROR` | La respuesta indica un fallo; la carga es la de `ERROR` |
| 3 | `SIMULADO` | **Datos producidos por el simulador.** El firmware real nunca activa este bit |
| 4-7 | — | Reservados, a 0 |

### 2.2 Recepción y resincronización

1. Buscar `0x4E 0x59`. Los bytes previos van a la consola.
2. Leer la cabecera. Si `version ≠ 1`, `reservado ≠ 0` o `longitud > MAX_CARGA`, descartar **un byte**, el primero de `inicio`, y volver a 1.
3. Leer la carga y el CRC. Si el CRC no coincide, contar un error de CRC, descartar un byte y volver a 1.
4. Una trama válida se entrega. Un hueco en la `secuencia` del emisor se cuenta como trama perdida, sin abortar.

Un timeout de 250 ms con una trama a medias provoca el mismo descarte de un byte.

## 3. Mensajes

Las cargas de control son **JSON UTF-8** (objeto). Las cargas de datos son **binarias**.

| Código | Nombre | Sentido | Carga |
|---|---|---|---|
| `0x01` | `HOLA` | H→D | JSON `{"protocolo": 1, "host": str}`. Abre la sesión `sesion` |
| `0x81` | `IDENTIDAD` | D→H | JSON (sección 4.1) |
| `0x02` | `PING` | H→D | Bytes arbitrarios, hasta 256 |
| `0x82` | `PONG` | D→H | La misma carga |
| `0x03` | `CONFIGURAR` | H→D | JSON `{"modo": "observacion" \| "inspeccion" \| "benchmark", "motor": str, "modelo": str \| null}` |
| `0x04` | `ACK` | ambos | JSON `{"secuencia_ref": u32}` |
| `0x7F` | `ERROR` | ambos | JSON `{"secuencia_ref": u32, "codigo": str, "mensaje": str}` |
| `0x10` | `TENSOR_INICIO` | ambos | JSON (sección 4.2) |
| `0x11` | `TENSOR_FRAGMENTO` | ambos | `u32 id_tensor`, `u32 desplazamiento` y los datos |
| `0x12` | `TENSOR_FIN` | ambos | `u32 id_tensor` |
| `0x92` | `TENSOR_RECIBIDO` | ambos | JSON `{"id_tensor", "bytes", "crc32", "correcto": bool}` |
| `0x20` | `INFERIR` | H→D | JSON `{"id_tensor": u32, "repeticiones": u32}` |
| `0xA0` | `RESULTADO` | D→H | JSON (sección 4.3). La salida llega antes con `TENSOR_*` |
| `0x30` | `TELEMETRIA_PEDIR` | H→D | Vacía |
| `0xB0` | `TELEMETRIA` | D→H | JSON (sección 4.4) |
| `0x31` | `SUMIDERO` | H→D | Bytes arbitrarios. El dispositivo los cuenta y los descarta, sin responder salvo con `REQUIERE_ACK` |
| `0x32` | `ECO` | H→D | Bytes arbitrarios |
| `0xB2` | `ECO_RESPUESTA` | D→H | La misma carga |
| `0x40` | `LOG` | D→H | Texto UTF-8 |
| `0x05` | `REINICIAR_SESION` | H→D | Vacía. El dispositivo libera tensores y contadores de la sesión |

Las respuestas llevan la bandera `RESPUESTA` y, en su JSON, `secuencia_ref`, salvo `PONG` y `ECO_RESPUESTA`, que repiten la carga.

### 3.1 Códigos de error

| `codigo` | Causa |
|---|---|
| `peticion_invalida` | JSON o carga binaria mal formados, o faltan campos |
| `tipo_desconocido` | Tipo de mensaje no implementado |
| `modo_desconocido`, `motor_desconocido` | `CONFIGURAR` con valores no admitidos |
| `tensor_desconocido`, `tensor_no_valido` | Identificador inexistente, o tensor con CRC incorrecto |
| `tensor_demasiado_grande`, `memoria_insuficiente` | El tensor supera `max_tensor_bytes`, o no cabe en la PSRAM libre (solo en el firmware) |
| `fragmento_fuera_de_rango` | El fragmento excede el tamaño declarado |
| `dtype_no_admitido` | El motor no acepta ese dtype |
| `repeticiones_excesivas` | `INFERIR` con más de 512 repeticiones; el límite garantiza que `RESULTADO` quepa en `MAX_CARGA` |
| `carga_demasiado_grande` | La respuesta no cabe en `MAX_CARGA` (solo en el firmware) |

## 4. Cargas JSON

### 4.1 `IDENTIDAD`

```json
{"protocolo": 1, "origen": "esp32s3" | "simulador", "firmware": "neuroyams-lab-fw", "version": "0.1.0",
 "commit": "<git>", "chip": "esp32s3", "revision": "v0.2", "flash_bytes": 16777216, "psram_bytes": 8388608,
 "cpu_mhz": 240, "max_carga": 16384, "max_tensor_bytes": int, "motores": [{"nombre": str, "tipo": "diagnostico" | "neuronal", "modelos": [str]}]}
```

### 4.2 `TENSOR_INICIO`

```json
{"id_tensor": u32, "nombre": str, "dtype": "uint8" | "int8" | "int16" | "int32" | "float32",
 "forma": [int], "escala": float | null, "punto_cero": int | null, "bytes": int, "crc32": u32, "destino": "sram" | "psram" | "auto"}
```

El receptor reserva `bytes`, copia cada `TENSOR_FRAGMENTO` en su desplazamiento y, en `TENSOR_FIN`, calcula el CRC-32 de todo el tensor. Responde con `TENSOR_RECIBIDO.correcto = (crc32 == esperado)`. Un fragmento fuera de rango produce `ERROR "fragmento_fuera_de_rango"`.

### 4.3 `RESULTADO`

```json
{"secuencia_ref": u32, "id_tensor_entrada": u32, "id_tensor_salida": u32 | null, "motor": str, "modelo": str | null,
 "modo": str, "origen": "esp32s3" | "simulador", "repeticiones": u32,
 "ciclos": [u64], "tiempo_us": [u64], "por_operador": [{"operador": str, "ciclos": u64}] | null,
 "memoria": {"sram_libre": int, "psram_libre": int, "arena_bytes": int | null, "scratch_bytes": int | null, "persistente_bytes": int | null}}
```

Los campos que el motor no puede medir van a `null`; **nunca se rellenan con estimaciones**. En el modo `benchmark`, el dispositivo no envía `LOG` durante la medición y `por_operador` es `null`, salvo que el motor lo mida sin instrumentación adicional.

### 4.4 `TELEMETRIA`

```json
{"origen": str, "uptime_us": u64, "ciclos": u64, "cpu_mhz": int, "sram_libre": int, "sram_minima": int,
 "psram_libre": int, "tramas_rx": int, "tramas_tx": int, "errores_crc": int, "tramas_perdidas": int,
 "cabeceras_invalidas": int, "timeouts": int, "bytes_consola": int, "bytes_rx": int, "bytes_tx": int}
```

## 5. Motores

En v1 el firmware ofrece motores **de diagnóstico**, que no son redes neuronales y se declaran con `"tipo": "diagnostico"`:

- **`identidad`:** la salida es una copia de la entrada. Sirve para comprobar el transporte de ida y vuelta.
- **`estadisticas`:** por canal (último eje), mínimo, máximo, suma y cuenta de saturaciones (0/255 en `uint8`, −128/127 en `int8`). La salida es `int32` de forma `[C, 4]`. Con otro dtype responde `ERROR "dtype_no_admitido"`.

En el `RESULTADO` del simulador, `"sintetico": true` marca que los ciclos y tiempos salen de un modelo de coste fijo (`1000 + 4 · bytes` ciclos a 240 MHz): no son mediciones. El firmware envía `"sintetico": false`.

Los motores neuronales se incorporan a medida que 1chan valida un modelo, sin cambiar el protocolo: solo se añaden entradas a `motores`.

## 6. Control de flujo (obligatorio de host a dispositivo)

El host envía cada `TENSOR_FRAGMENTO` con `REQUIERE_ACK` y no envía el siguiente hasta recibir el `ACK`. Si no llega en 1 s, reenvía el mismo fragmento, hasta 3 veces. Reenviar es idempotente, porque el fragmento se escribe en su desplazamiento.

**Motivo medido el 2026-12-06 en el ESP32-S3 (COM12, USB-Serial-JTAG):**

- En ráfagas de tramas sin control de flujo, los primeros ~10 bytes de algunas transferencias USB llegaban alterados al dispositivo.
- Si la alteración caía en el `inicio`, la trama entera se perdía sin error de CRC; si caía a mitad de trama, el CRC la rechazaba.
- Se perdió entre el 1 y el 11 % de las tramas de 16 KB.
- Con un ACK por trama no se perdió ninguna de 600, y el caudal fue el mismo (unos 750 kB/s).
- La causa no está determinada. Se descartaron la PSRAM, la RAM *reclaimed* y la reasignación del búfer de recepción (ver el diario del 2026-12-06).

Los contadores del decodificador del dispositivo (`errores_crc`, `tramas_perdidas`, `cabeceras_invalidas`, `timeouts` y `bytes_consola` en `TELEMETRIA`) permiten detectar el fenómeno.

## 7. Medición del enlace

`SUMIDERO` (H→D) mide el caudal del host al dispositivo en dos modos, `parada_y_espera` (ACK por trama) y `rafaga` (sin control de flujo), con las pérdidas que cuenta el dispositivo. `ECO` mide la latencia de ida y vuelta. La aplicación registra los tamaños, las repeticiones, los bytes y el tiempo del host. Son mediciones **del enlace con el ESP32-S3 real**; las obtenidas con el simulador llevan `SIMULADO` y no se informan como medición.

## 8. Registro crudo

El host guarda **todos** los bytes recibidos y enviados en `comunicacion.bin`, con registros `[u8 sentido (0 = TX, 1 = RX)][u64 timestamp_us del host][u32 n][n bytes]`, y la consola de texto en `consola.log`. Así una sesión se puede reprocesar sin el dispositivo.
