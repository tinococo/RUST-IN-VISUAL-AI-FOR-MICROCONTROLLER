# NEUROYAMS: herramientas y versiones

Auditoría del 2026-12-04 (log completo en `handoff/auditoria-herramientas-2026-12-04.txt`). No se instaló ni actualizó nada: todas las capacidades requeridas estaban disponibles.

| Capacidad | Herramienta y versión | Ubicación o nota |
|---|---|---|
| Control de versiones y GitHub | git 2.53.0, gh 2.106.0 (cuenta `tinococo`) | La identidad Git **no está configurada**. Confirmar con `git -c user.name=tinococo -c user.email=<noreply de tinococo, el mismo del commit f809794> commit ...` |
| Shell | PowerShell 7.7.0; Git Bash | |
| Rust host | rustc/cargo 1.100.1 (LLVM 23.1.5), rustup 1.29.3 | `stable-x86_64-pc-windows-msvc` |
| Rust ESP32-S3 | toolchain `esp` (rustc 1.97.0-nightly), espup 0.19.0, espflash 4.7.0 | targets `xtensa-esp32s3-none-elf` y `xtensa-esp32s3-espidf`; sin `cargo-espflash` ni `ldproxy` (solo los necesita `std`/esp-idf) |
| Binutils Xtensa | `xtensa-esp32s3-elf-{objdump,nm,size,readelf,gcc}` 2.46 / GCC 16.1.0 | `~/.rustup/toolchains/esp/xtensa-esp-elf/bin` |
| Inferencia Rust | `tract-onnx` 0.21.18 (`tract-core` y `tract-linalg` 0.21.20) | `firmware/tinyissimo-tract/Cargo.lock` (SHA-256 `4ee5e36f…`) |
| C/C++ | clang/clang-cl/lld 23.1.7, CMake 4.4.4, Ninja 1.13.2 | `cl.exe` no está en el PATH (MSVC solo para enlazar Rust) |
| Ensamblador e ingeniería inversa | llvm-objdump, llvm-mca, LLDB 23.1.7, Ghidra 12.1.4, Capstone 5.0.9 | Ghidra en `~/ghidra_12.1.4_PUBLIC` (fuera del PATH; Java 25.0.4 en `~/OpenJDK25U-…`) |
| Profiling de CPU | WPR 10.0.26100, WPA/xperf | samply y cargo-flamegraph ausentes (no necesarios por ahora) |
| Profiling de memoria | `#[global_allocator]` instrumentado propio (`memoria_runtime.rs`), psutil 7.2.2 | |
| Grafos | Graphviz 16.1.2, NetworkX 3.6.1, netron 9.3.8 | |
| Optimización y matemáticas | OR-Tools 9.11 (`.reverse-venv`) / 9.14 (venv temporal de arena), SymPy 1.14, SciPy 1.13.1 | |
| Python del sistema | 3.14.3 (`python`), 3.11.9 (`py -3.11`) | Los entornos del proyecto usan 3.11.9 |

## Entornos Python (no actualizar: los usó Astra)

| Entorno | Paquetes clave | Uso |
|---|---|---|
| `.reverse-venv` | onnx 1.16.2, onnxruntime 1.18.1, numpy 1.26.4, ortools 9.11, capstone, networkx, plotly | Ingeniería inversa, perfiles de ORT, `informar.py` |
| `.tflite-venv` | tensorflow 2.15.1, keras 2.15.0 | **Comprobado**: `tf.lite.Interpreter` importa correctamente |
| `upstream/TinyissimoYOLO/.venv` | torch 2.0.1+cu118, torchvision 0.15.2, onnx, onnxruntime, opencv | Exportación y reconstrucción de TinyissimoYOLO |
| `RUST-IN-…/.vision-venv` | tensorflow 2.15.1 | Controles BloodMNIST y MobileNet |
| `%TEMP%\neuroyams-mkdocs-v8` | mkdocs 1.6.1 + material (Python 3.14) | `python -m mkdocs build --strict`. **Temporal**: si desaparece, recrearlo con `requirements-docs.txt` |
| `%TEMP%\neuroyams-arena-py311` | ortools 9.14 | Simulación de arena (Astra) |

Extracción de PDF: `pdftotext` (Poppler, incluido en Git for Windows, `/mingw64/bin`). `.reverse-venv` incluye el paquete `tflite` (parser del flatbuffer), que usan `inventariar_modelos.py` y `auditar_politicas.py`. Ojo: `python -I` ignora `PYTHONIOENCODING`.

Descargas del 2026-12-04: `upstream/mcunet-release/` y `upstream/mlzoo-micronets/` (con `procedencia.csv`). Worktree nuevo: `neuroyams-tinyai`. Herramienta TFLite: `scripts/vision/analizar_tflite.py` en `.tflite-venv` (usa `BUILTIN_REF`).

Directorios de compilación temporales: `%TEMP%\neuroyams-runtime-target` (binarios instrumentados) y `%TEMP%\neuroyams-runtime-historico` (reconstrucción aislada).

## MCP (`claude mcp list`)

Claude Docs (conectado), blender (conectado, no relevante) y claude-peers (falla con CONNECTION_CLOSED; no es necesario). No se añadieron integraciones: `gh`, las herramientas locales y los entornos cubren todas las capacidades requeridas.

## Añadido el 2026-12-05 (Claude Code), en `NEUROYAMS-LAB/herramientas/` (aislado, fuera del repositorio)

| Herramienta | Versión y origen | Uso |
|---|---|---|
| Node.js portátil | 24.23.0, `nodejs.org/dist`, SHA-256 verificado con `SHASUMS256.txt` | Solo para REA (pide Node ≥ 24.22.1; el Node global 24.14.0 no se tocó) |
| REA («Reverse Engineer Anything», `rea-agents`) | 7.0.0, npm, MIT, `github.com/morluto/rea`; tarball SHA-256 `a416261d…55d5ea` revisado antes de usar | `herramientas/rea.sh <comando>` (CLI de un solo uso; no se registró como MCP: `npx rea-agents setup` modifica la configuración del agente y requiere reiniciarlo, lo decide el usuario) |
| Ghidra 12.2 | Release oficial `NationalSecurityAgency/ghidra`, SHA-256 `2c2cd776…a7be67` | Proveedor de REA (exige ≥ 12.2). Ghidra 12.1.4 sigue en `~/ghidra_12.1.4_PUBLIC` |
| PDB públicos de Microsoft | `msdl.microsoft.com/download/symbols` (GUID+edad del registro CodeView) | `herramientas/simbolos-ms/<dll>/` con copia de la DLL: ntdll.dll y vcruntime140.dll del sistema actual. Si Windows se actualiza, volver a descargarlos |
| Muestreador propio | `firmware/muestreador-cpu` (rama `investigacion/v8-ingenieria-inversa-profunda`) | Muestreo de CPU sin administrador; `CARGO_TARGET_DIR=%TEMP%/neuroyams-muestreador-target` |

WPR/xperf requieren una consola elevada (administrador) para el muestreo del kernel.

### Lecciones de medición del 2026-12-05 (PR #55)

- **xperf frente a WPR:** el xperf instalado (WPT 10.0.19041) no lee las trazas de WPR 10.0.26100 (error `0x80070032`). Hay que grabar con el registrador del kernel de xperf: `xperf -setprofint 2500 cached`, `xperf -on PROC_THREAD+LOADER+PROFILE+VIRT_ALLOC -stackwalk Profile`, `xperf -d` y `xperf -i ... -a dumper -stacktimeshifting`. Todo lo encadena `scripts/vision/perfilar_modelo.sh`.
- **Afinidad:** la i7-13650HX es híbrida (procesadores lógicos 0–11 = núcleos P, 12–19 = núcleos E). Toda latencia se mide con `NEUROYAMS_AFINIDAD=0xFFF`.
- **LLDB:** bajo el depurador, Windows activa el *debug heap*. Usar `_NO_DEBUG_HEAP=1`, y no contar con LLDB para recuentos de memoria por inferencia: ETW `VIRT_ALLOC` es exacto.
- **REA y Ghidra:** el binario de perfil (16 MB, PDB grande) necesita `REA_GHIDRA_STARTUP_TIMEOUT_MS` alto. Con el heap de Java por defecto de REA (2 GB) se queda sin memoria. **Funciona con `GHIDRA_HEADLESS_MAXMEM=8G`** (~9 min por comando; `--snapshot` guarda el análisis). Para los kernels sin `.pdata`, usar `decompile` y no `instructions`. Resultados en `%TEMP%\neuroyams-rea\`.
- **Capstone 5.0.7** (en `.reverse-venv`, ya instalado) para el desensamblado por recorrido recursivo: el barrido lineal de `llvm-objdump` se desalinea en los kernels de `tract-linalg`.
- **Directorios de compilación temporales:**
    - `%TEMP%\neuroyams-perfil-target` (`bucle_inferencia`).
    - `%TEMP%\neuroyams-perfil-mimalloc` (`--features mimalloc`).
    - `%TEMP%\neuroyams-grafo-target` (`volcar_grafo`).
    - `%TEMP%\neuroyams-muestreador-target`.
    - Copias fijadas por modelo: `%TEMP%\neuroyams-perfil-<modelo>`.
- **Python del sistema:** no tiene mkdocs. Compilar con `%TEMP%\neuroyams-mkdocs-v8\Scripts\python.exe -m mkdocs build --strict`.

## Añadido el 2026-12-05 por 1chan (verificado, no instalado)

- **ESP-IDF v5.5.4** en `C:\esp\v5.5.4\esp-idf` (`git describe`: `v5.5.4`). Ya estaba instalado. `scripts/vision/compilar_kernels_esp_nn.sh` usa solo sus cabeceras, y con él los desensamblados de ESP-NN se reproducen byte a byte.
- `emular_recuantizacion_esp_nn.py` usa el Python del sistema (3.14.3, numpy 2.5.3 en el site-packages de usuario) y por eso se ejecuta **sin** `-I`.
- clang/clang++ 23.1.7 compilan en el host los getters de scratch de ESP-NN y `greedy_memory_planner.cc` de TFLM (`arena_tflm_esp_nn.py`).
