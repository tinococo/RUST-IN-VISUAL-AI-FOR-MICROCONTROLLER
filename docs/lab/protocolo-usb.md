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

1. Buscar `0x4E 0x59`. Los bytes previos van a la consola. Si el byte siguiente es `,` (`0x2C`), no es una trama sino una línea de texto `NY,…`, como los registros `NY,1` del firmware de medición de 1chan (PR #68). Esos dos bytes van a la consola y se cuentan en `textos_ny`, no en `cabeceras_invalidas`. `0x2C` nunca es una versión válida.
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
| `0x04` | `ACK` | ambos | JSON `{"secuencia_ref": u32}`. El ACK de `CONFIGURAR` añade la descripción del motor preparado (sección 4.5) |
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
| `modelo_desconocido` | `CONFIGURAR` con un `modelo` que el motor no tiene. El motor activo no cambia |
| `modelo_no_preparado` | `INFERIR` con un motor neuronal sin modelo preparado |
| `entrada_incompatible` | El `dtype`, la `forma` o los `bytes` del tensor no coinciden con la entrada del modelo preparado. No hay conversión implícita |
| `error_runtime` | El runtime falló: `AllocateTensors()`, `Invoke()`, esquema o tensores del modelo. El mensaje lo detalla, y los mensajes de TFLM llegan antes como `LOG` |

## 4. Cargas JSON

### 4.1 `IDENTIDAD`

```json
{"protocolo": 1, "origen": "esp32s3" | "simulador", "firmware": "neuroyams-lab-fw" | "neuroyams-lab-fw-idf", "version": "0.2.0",
 "commit": "<git>", "plataforma": "esp-hal" | "esp-idf", "chip": "esp32s3", "revision": "v0.2", "flash_bytes": 16777216,
 "psram_bytes": 8388608, "cpu_mhz": 240, "max_carga": 16384, "max_tensor_bytes": int,
 "componentes": {"esp_idf": str, "esp_tflite_micro": str, "esp_nn": str, "compilador_c": str, "opciones": str, "nucleo_rust": str, "variante_firmware": str},
 "motores": [{"nombre": str, "tipo": "diagnostico" | "neuronal", "modelos": [str]}],
 "modelos": [{"motor": str, "nombre": str, "bytes": int, "sha256": str}]}
```

- `componentes` lleva las versiones de lo que realmente se compiló. Con los motores Rust añade `rustc_esp`, `generador_aot` (versión y SHA-256 del script) y `aot_<modelo>_pesos` (SHA-256 de los pesos estáticos calculado en el dispositivo al arrancar); `variante_firmware` indica el build diferencial (B0 a B3). Un modelo de un motor Rust se anuncia con `sha256` solo si el del `.tflite` generado coincide con el que el firmware calculó sobre el blob embebido del mismo nombre y el de los pesos coincide con el del generador; si no, va a `null` y se emite un `LOG`. El firmware esp-hal solo declara `esp-hal`.
- `modelos[].sha256` lo calcula el dispositivo al arrancar sobre los bytes del modelo embebido en la Flash. El host lo compara con el contrato antes de usar el modelo y, si no coincide, se niega a ejecutarlo.

### 4.2 `TENSOR_INICIO`

```json
{"id_tensor": u32, "nombre": str, "dtype": "uint8" | "int8" | "int16" | "int32" | "float32",
 "forma": [int], "escala": float | null, "punto_cero": int | null, "bytes": int, "crc32": u32, "destino": "sram" | "psram" | "auto"}
```

El dispositivo conserva como máximo `MAX_TENSORES_RETENIDOS` = 4 tensores recibidos. Al llegar uno nuevo con la sesión llena, libera el más antiguo antes de reservar el nuevo. Sin ese límite, cada inferencia dejaba su entrada en la PSRAM hasta el siguiente `HOLA`, porque el host usa un id nuevo por tensor. Se midió el 2026-12-06: la PSRAM libre bajaba en el tamaño de la entrada tras cada inferencia. El simulador aplica el mismo límite.

El receptor reserva `bytes`, copia cada `TENSOR_FRAGMENTO` en su desplazamiento y, en `TENSOR_FIN`, calcula el CRC-32 de todo el tensor. Responde con `TENSOR_RECIBIDO.correcto = (crc32 == esperado)`. Un fragmento fuera de rango produce `ERROR "fragmento_fuera_de_rango"`.

### 4.3 `RESULTADO`

```json
{"secuencia_ref": u32, "id_tensor_entrada": u32, "id_tensor_salida": u32 | null, "motor": str, "modelo": str | null,
 "modo": str, "origen": "esp32s3" | "simulador", "repeticiones": u32,
 "ciclos": [u64], "ciclos_motor": [u64] | null, "tiempo_us": [u64],
 "por_operador": [{"indice": int, "operador": str, "ciclos": u64}] | null,
 "memoria": {"sram_libre": int, "psram_libre": int, "arena_total": int | null, "arena_bytes": int | null,
             "scratch_bytes": int | null, "persistente_bytes": int | null, "pila_bytes": int | null}}
```

- `ciclos`: CCOUNT de la llamada completa al motor, una medida por repetición. En `tflm-esp-nn` incluye la copia de la entrada al tensor de TFLM y el cruce de la interfaz C.
- `ciclos_motor`: CCOUNT de solo `MicroInterpreter::Invoke()`, comparable con las mediciones de 1chan (PR #68); `null` si el motor no lo distingue.
- `por_operador`: lleva `indice` porque varias capas comparten el nombre del operador.
- En `tflm-esp-nn`, `arena_bytes` es `arena_used_bytes()` tras `AllocateTensors()` y `arena_total` el tamaño de la arena estática. `scratch_bytes` y `persistente_bytes` van a `null` porque no se reportan. En los registros `NY,1` de 1chan, `head` corresponde a la parte no persistente e incluye las activaciones, y `tail` a la persistente.

- `pila_bytes` (opcional, añadido en la Fase II, sin cambio de `VERSION`): pila máxima que usó el motor durante `INFERIR`, con el mismo método para todos los motores: antes de las repeticiones, y fuera de la ventana de CCOUNT, el firmware pinta con `0xA5` la pila libre de la tarea; después busca el primer byte modificado y resta el puntero de pila de referencia. Incluye todo lo que se apila por debajo de la llamada al motor (kernels, perfilador). `null` en `CONFIGURAR`, en el firmware esp-hal y en el simulador, porque no lo miden. Los clientes leen la memoria con `.get()` y ignoran las claves que no conocen.
- En los motores Rust (`rust-equivalente`, `rust-optimizado`), `arena_bytes` y `scratch_bytes` son los del plan generado AOT (no una lectura del intérprete), `persistente_bytes` vale 0 porque los multiplicadores y los pesos viven en la flash, y `arena_total` es la arena compartida con TFLM (`g_arena`). `ciclos_motor` envuelve solo la invocación del modelo, igual que `Invoke()` en TFLM (la copia de entrada y salida queda fuera), e incluye los QUANTIZE.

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

**`tflm-esp-nn`** (firmware `neuroyams-lab-fw-idf`, tipo `"neuronal"`) usa TFLite Micro de esp-tflite-micro `131773e` con los kernels de ESP-NN `9f16d67`. Son las mismas versiones, operadores, arena y `sdkconfig` del firmware de medición de 1chan (PR #68). Ofrece `mcunet-in0`, `micronets-vww2-oficial` y `person-detect-tflm`. Por modo:

- **`inspeccion`:** el intérprete se crea con un perfilador de ciclos por operador (`MicroProfilerInterface`). Los ciclos incluyen la sobrecarga del perfilador, entre el 1,3 % y el 2,7 % de `Invoke()` según el modelo (medido el 2026-12-06), y no son comparables con `benchmark`.
- **`observacion` y `benchmark`:** sin perfilador, como la medición «A» de 1chan. En `benchmark` no se envían `LOG`.

### 4.5 ACK de `CONFIGURAR`

```json
{"secuencia_ref": u32, "motor": str, "modelo": str | null, "modo": str,
 "entrada": {"dtype": str, "forma": [int], "escala": float | null, "punto_cero": int | null, "bytes": int} | null,
 "salida": {...} | null, "operadores": int | null, "perfil_por_operador": bool, "memoria": {...}}
```

Con un motor neuronal, `CONFIGURAR` prepara el modelo: crea el intérprete y ejecuta `AllocateTensors()`. El ACK describe la entrada y la salida reales del runtime, y el host las compara con el contrato (forma, dtype, escala y punto cero). Con un motor de diagnóstico, esos campos van a `null`.

### 4.6 Sesión y reinicios del dispositivo

Tras `HOLA`, el dispositivo repite la `sesion` del host en todas sus tramas; antes de `HOLA` usa `0`. Si el host recibe una trama con otra sesión, el dispositivo se ha reiniciado y ha perdido su configuración. Entonces el host falla las peticiones pendientes (`DispositivoReiniciado`), repite `HOLA` e incrementa su contador de conexiones, y `MotorDispositivo` vuelve a enviar `CONFIGURAR`.

Hace falta porque, en el ESP32-S3, **un reinicio del chip no retira el puerto USB-Serial-JTAG** del host. Se observó el 2026-12-06 con un reinicio por RTS: el uptime bajó de 382 s a 70 s y el transporte no vio ninguna desconexión. Un `RESULTADO` cuyo `motor` o `modelo` no coincida con lo configurado también se rechaza.

## 6. Control de flujo (obligatorio de host a dispositivo)

El host envía cada `TENSOR_FRAGMENTO` con `REQUIERE_ACK` y no envía el siguiente hasta recibir el `ACK`. Si no llega en 1 s, reenvía el mismo fragmento, hasta 3 veces. Reenviar es idempotente, porque el fragmento se escribe en su desplazamiento.

**Motivo medido el 2026-12-06 en el ESP32-S3 (COM12, USB-Serial-JTAG):**

- En ráfagas de tramas sin control de flujo, los primeros ~10 bytes de algunas transferencias USB llegaban alterados al dispositivo.
- Si la alteración caía en el `inicio`, la trama entera se perdía sin error de CRC; si caía a mitad de trama, el CRC la rechazaba.
- Se perdió entre el 1 y el 11 % de las tramas de 16 KB.
- Con un ACK por trama no se perdió ninguna de 600, y el caudal fue el mismo (unos 750 kB/s).
- Se descartaron la PSRAM, la RAM *reclaimed* y la reasignación del búfer de recepción (ver el diario del 2026-12-06).

**Causa, investigada el mismo día ([Causa del fallo USB](causa-fallo-usb.md)):**

- 2601 de los 2602 prefijos alterados son paquetes de transferencias de control USB con su CRC16 válido: SETUP de `GET_LINE_CODING`, `SET_LINE_CODING` y `SET_CONTROL_LINE_STATE`, datos de line coding y paquetes de longitud cero.
- Los generaba el host. En Windows, pyserial 3.5 llama a `SetCommState` en cada asignación de `ser.timeout`, y el transporte la hacía en cada lectura.
- Con el firmware esp-hal en ráfaga, las pérdidas aparecen solo con transferencias de control: 0/300 sin ellas frente a 22, 60 y 10 de 300 con ellas.
- Con el firmware ESP-IDF no hubo pérdidas en ninguna condición.

El transporte ya no reconfigura el puerto al leer. El ACK por fragmento y el CRC siguen siendo obligatorios, porque otras transferencias de control (de otro programa, de DTR/RTS o del sistema) pueden seguir llegando.

Los contadores del decodificador del dispositivo (`errores_crc`, `tramas_perdidas`, `cabeceras_invalidas`, `timeouts` y `bytes_consola` en `TELEMETRIA`) permiten detectar el fenómeno.

## 7. Medición del enlace

`SUMIDERO` (H→D) mide el caudal del host al dispositivo en dos modos, `parada_y_espera` (ACK por trama) y `rafaga` (sin control de flujo), con las pérdidas que cuenta el dispositivo. `ECO` mide la latencia de ida y vuelta. La aplicación registra los tamaños, las repeticiones, los bytes y el tiempo del host. Son mediciones **del enlace con el ESP32-S3 real**; las obtenidas con el simulador llevan `SIMULADO` y no se informan como medición.

## 8. Registro crudo

El host guarda **todos** los bytes recibidos y enviados en `comunicacion.bin`, con registros `[u8 sentido (0 = TX, 1 = RX)][u64 timestamp_us del host][u32 n][n bytes]`, y la consola de texto en `consola.log`. Así una sesión se puede reprocesar sin el dispositivo.
