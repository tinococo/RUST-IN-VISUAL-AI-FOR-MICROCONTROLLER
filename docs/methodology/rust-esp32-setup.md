# Rust y ESP32-S3: guía de aprendizaje y puesta en marcha

**Sesión:** 28 de noviembre de 2026, hora de Perú. Issues #9 y #16. Esta guía explica el firmware de diagnóstico realmente probado, no un motor de inferencia terminado.

## 1. Qué instalamos y por qué

Rust es un lenguaje compilado: transformamos el código fuente en instrucciones que el procesador entiende. Nuestro PC ejecuta Windows en x86-64; el ESP32-S3 utiliza Xtensa LX7. La compilación cruzada genera instrucciones para ese destino, no para el PC.

| Herramienta | Función | Versión observada |
|---|---|---|
| rustup | Administra toolchains | No registrada |
| rustc / toolchain esp | Compilación cruzada Xtensa | Rust 1.97.0 |
| Cargo | Dependencias, compilación y ejecución | No registrada |
| espup | Instala el toolchain ESP | No registrada |
| Xtensa GCC | Enlaza el ejecutable con el soporte necesario | 16.1.0 |
| esp-generate | Crea el proyecto y su configuración | 2.0.0 |
| esp-config | Configuración de crates ESP | 0.8.0 |
| espflash | Escribe y monitoriza el firmware | 4.7.0 |
| esp-hal | Abstracción de periféricos | 1.2.3 |
| esp-alloc | Asignador de memoria dinámica | 0.11.0 |
| esp-backtrace | Diagnóstico de fallos | 0.20.0 |
| esp-println | Salida de registros | 0.18.0 |

VS Code es el editor; PowerShell ejecuta herramientas. ESP-IDF es un SDK distinto que podrá servir de referencia en C/C++; este firmware usa esp-hal, no la API de aplicación ESP-IDF, aunque utiliza un bootloader compatible con ESP-IDF.

## 2. Cómo se construye el firmware

Código Rust → Cargo/rustc → código objeto → enlazador GCC/ld → ELF → espflash → memoria Flash → bootloader → función principal.

El ELF contiene código y metadatos; espflash prepara la imagen de aplicación y escribe las regiones correspondientes. El bootloader carga o mapea segmentos para comenzar la ejecución. No confundir tamaño del ELF en Windows, imagen de aplicación y RAM en ejecución.

Comandos usados durante la sesión (PowerShell, sin WSL):

```powershell
winget install --id Rustlang.Rustup --exact
cargo install espup --locked
espup install
cargo install espflash --locked
cargo install esp-generate --locked
rustc +esp --version
espflash board-info
cd "$HOME\NEUROYAMS-LAB"
esp-generate
cd NEUROYAM
cargo build --release
cargo run --release -- --port COM12
```

La lista resume el procedimiento; no todos los comandos de instalación tienen salida conservada. El puerto COM12 es específico del equipo de prueba. No ejecutar una carga si se necesita preservar el firmware anterior.

### Problemas encontrados

1. Al inicio Windows no reconocía rustc, cargo, rustup y herramientas ESP. Se instaló/configuró el entorno.
2. El toolchain esp no estaba disponible; posteriormente esp-generate confirmó Rust ESP 1.97.0.
3. Se instaló esp-config 0.8.0 a petición de esp-generate.
4. El build falló con linker `xtensa-esp32s3-elf-gcc` no encontrado. Después se comprobó GCC 16.1.0 y el build terminó. La causa exacta del problema de PATH no quedó aislada.
5. Advertencias por nombre NEUROYAM en mayúsculas y segmento LOAD RWX: no bloquearon el build; revisar antes de una versión final.
6. Tras cargar Hello World, el chip quedó en modo DOWNLOAD. Se indicó pulsar RESET/EN sin BOOT; el operador confirmó ejecución. El log siguiente arrancó en SPI_FAST_FLASH_BOOT.
7. El archivo principal estaba en src/bin/main.rs, no src/main.rs.

## 3. Anatomía del proyecto

- Cargo.toml: nombre, edición 2024, dependencias, binario y perfiles. rust-version = "1.95" es el mínimo declarado, no la versión instalada.
- Cargo.lock: versiones efectivamente resueltas; conservarlo para repetir el experimento.
- .cargo/config.toml: destino xtensa-esp32s3-none-elf, runner espflash flash --monitor --chip esp32s3, flags del enlazador y build-std para core/alloc.
- esp-config.toml: configuración incluida desde .cargo/config.toml; su contenido completo no se recibió.
- src/bin/main.rs: punto de entrada real; src/lib.rs permite separar módulos reutilizables.
- target/: productos de compilación, no fuente de investigación.

Opciones del generador registradas: esp32s3, esp32s3-wroom-1-octal-psram, alloc, stack-smashing-protection, vscode, esp, unstable-hal, log, esp-backtrace, ci, agents. El perfil release utiliza opt-level = "s", lto = "fat", codegen-units = 1 y debug = 2. Optimizar tamaño no equivale a optimizar velocidad; no cambiar estas variables entre benchmarks sin documentarlo.

## 4. Entender el código Rust original

`#![no_std]`: no enlaza la biblioteca estándar std; no significa que no podamos usar colecciones. core ofrece tipos básicos, iteradores y otras operaciones, mientras alloc añade Vec y Box si existe un asignador.

`#![no_main]`: no usa el main convencional del runtime de escritorio. `#[main]` de esp-hal proporciona la entrada al programa embebido. `fn main() -> !` indica que la función no retorna normalmente.

`use esp_hal::clock::CpuClock;` importa un nombre de un módulo. `use esp_backtrace as _;` mantiene el crate enlazado para su manejador de pánico.

```rust
esp_println::logger::init_logger_from_env();
let config = esp_hal::Config::default().with_cpu_clock(CpuClock::max());
let peripherals = esp_hal::init(config);
```

La primera línea inicializa el registro de mensajes. let crea una variable inmutable por defecto; el constructor Config::default() produce una configuración y with_cpu_clock modifica su valor. Se solicita la frecuencia máxima soportada por el chip; no se ha medido su frecuencia efectiva. El HAL devuelve los periféricos para controlar su uso de manera estructurada. Los pines reservados por el módulo no deben reutilizarse sin comprobar el pinout.

`info!("Hello world!");` es una macro de logging, no una llamada ordinaria: el signo ! identifica la invocación de macro. El loop original imprimía cada 500 ms mediante Instant y Duration, usando espera activa; no es una técnica eficiente para un sistema de bajo consumo.

## 5. Memoria: stack, heap, SRAM, PSRAM y Flash

Flash conserva el firmware y puede almacenar pesos. SRAM interna y PSRAM son memoria de trabajo volátil. El stack contiene variables locales y marcos de llamadas; el heap proporciona memoria dinámica. Stack/heap describen usos de memoria, no chips físicos distintos. Los pesos, activaciones y buffers pueden residir en regiones diferentes según el diseño; no toda memoria es adecuada para DMA.

```rust
esp_alloc::heap_allocator!(#[esp_hal::ram(reclaimed)] size: 73744);
info!("Internal heap: {} bytes", esp_alloc::HEAP.free());
esp_alloc::psram_allocator!(peripherals.PSRAM, esp_hal::psram);
info!("Total free heap: {} bytes", esp_alloc::HEAP.free());
info!("{}", esp_alloc::HEAP.stats());
```

heap_allocator! registra una región de 73,744 bytes en SRAM interna; no mide toda la SRAM. psram_allocator! inicializa/registra PSRAM como región de heap. HEAP.free() informa bytes libres del asignador y stats() muestra su distribución. Se observaron 8,388,608 bytes externos libres y 8,462,352 bytes libres totales, antes de reservar el vector.

## 6. Entender la prueba de memoria

Fragmento de diagnóstico indicado durante la sesión, insertado antes del loop original; los resultados PASS y tamaño fueron aportados por el operador. No se recibió el archivo final completo.

```rust
let size = 1024 * 1024;
let mut buffer = alloc::vec::Vec::<u8>::new();
if buffer.try_reserve_exact(size).is_ok() {
    buffer.resize(size, 0);
    for (i, value) in buffer.iter_mut().enumerate() {
        *value = (i % 251) as u8;
    }
    core::hint::black_box(&mut buffer);
    let valid = buffer.iter().enumerate()
        .all(|(i, &value)| value == (i % 251) as u8);
    info!("Memory test: {}", if valid { "PASS" } else { "FAIL" });
    info!("Tested bytes: {}", buffer.len());
} else {
    info!("Memory allocation FAILED");
}
drop(buffer);
```

- Vec<u8> es un vector dinámico de enteros sin signo de 8 bits (0–255). El descriptor se mantiene como valor local y el almacenamiento de sus elementos vive en el heap.
- mut permite modificar el vector. try_reserve_exact intenta reservar capacidad y devuelve Result; is_ok comprueba si tuvo éxito. resize crea los elementos inicializados (reservar capacidad no cambia la longitud).
- iter_mut presta cada elemento de forma mutable; enumerate añade su índice. *value desreferencia la referencia y modifica el byte.
- i % 251 genera un patrón repetitivo entre 0 y 250. as u8 convierte el resultado al tipo de un byte.
- &mut buffer crea un préstamo mutable temporal. black_box dificulta ciertas optimizaciones del compilador, pero no garantiza una prueba física exhaustiva.
- iter presta elementos sin mutarlos; all devuelve true si todos cumplen la condición. |(i, &value)| es una clausura que compara cada elemento con su valor esperado.
- drop consume el vector, finaliza su vida útil y devuelve su almacenamiento al asignador. Rust utiliza ownership y borrowing: un valor tiene un propietario; las referencias permiten acceder sin transferir propiedad; el compilador limita préstamos incompatibles. Esto ayuda a evitar accesos a memoria liberada, pero no sustituye validación de hardware.

Resultado: PASS, 1,048,576 bytes (1 MiB). Como el heap interno es menor que la asignación, el resultado demuestra que se pudo usar memoria externa. No demuestra que los 8 MiB completos estén libres de defectos. Aún falta una prueba de capacidad, rendimiento y estabilidad con múltiples patrones y repeticiones.

## 7. Aplicación futura a redes neuronales

Un tensor de 224 × 224 × 3 elementos INT8 ocupa 150,528 bytes si es contiguo y no tiene padding; en FP32 ocupa 602,112 bytes. Es un cálculo ilustrativo, no un modelo seleccionado. Los pesos, activaciones intermedias, buffers temporales, alineamiento y código también consumen recursos.

Siguiente secuencia propuesta: conservar firmware exacto y lockfile; caracterizar SRAM/PSRAM; validar operadores con resultados conocidos (multiplicación de matrices, convolución, ReLU y cuantización); medir latencia con condiciones controladas; seleccionar e integrar un modelo. No hay resultados de inferencia todavía.

## 8. Fuentes de aprendizaje

- [The Rust Programming Language](https://doc.rust-lang.org/book/) — tipos, funciones, ownership y borrowing.
- [The Rust on ESP Book — toolchain](https://docs.espressif.com/projects/rust/book/getting-started/toolchain.html).
- [Generación de proyectos](https://docs.espressif.com/projects/rust/book/getting-started/using-esp-generate.html).
- [Alloc en ESP](https://docs.espressif.com/projects/rust/book/application-development/alloc.html).
- [esp-alloc 0.11.0](https://docs.rs/esp-alloc/0.11.0/esp_alloc/).
- [Cargo profiles](https://doc.rust-lang.org/cargo/reference/profiles.html).

Los valores experimentales proceden de los logs suministrados por el operador, no de las fuentes de aprendizaje.
