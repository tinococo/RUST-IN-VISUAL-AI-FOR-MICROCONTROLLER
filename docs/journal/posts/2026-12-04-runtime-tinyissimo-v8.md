---
date: 2026-12-04
---

# Runtime medido de TinyissimoYOLO V8 y transferencia de Codex al agente de apoyo

**Objetivo.** Completar los nueve puntos pendientes tras el PR #44 (Issues #14, #15 y #18) sin repetir la reconstrucción. Astra (Codex) había dejado sin confirmar, en la rama `investigacion/tinyissimo-v8-runtime-medido`, los binarios instrumentados y las mediciones del 3 y 4 de diciembre. El agente de apoyo continuó el trabajo el 4 de diciembre de 2026. El resultado está en [Runtime medido de TinyissimoYOLO V8](../../model-analysis/tinyissimo-v8-runtime.md).

<!-- more -->

## Qué hizo cada agente

- **Astra:** `src/bin/{perfil_runtime,memoria_runtime,validar_intermedios,medir_paneles}.rs`, los scripts `comparar_grafo_tract.py`, `contrastar_intermedios.py` y `perfilar_ort.py`, y toda la evidencia de `results/runtime/runtime-v8/{tract,onnx,memoria,kernels}`. También las tres compilaciones de Cargo y `informar.py`.
- **El agente de apoyo:** la auditoría de la evidencia y `informar.py`, que verificó sus invariantes (300 latencias por motor, 128 validaciones intermedias y una suma de clases de memoria que reproduce el pico). Además, `compilacion/comparar_pe.py`, `memoria/vivos_en_pico.py`, `compilacion/sanear_logs.py`, esta entrada y la página de análisis.

## Explicación técnica en Rust

`memoria_runtime.rs` instala un `#[global_allocator]` que envuelve a `System`. Cada `alloc`, `dealloc` y `realloc` pasa por él y actualiza contadores atómicos, de modo que se mide lo que Tract **solicita** al asignador. En Rust, una `Vec` o un `ndarray::ArrayD` liberan su memoria al salir de ámbito (`Drop`). Por eso el log permite saber en qué nodo nace y muere cada reserva.

`Pad::eval_t` construye un `ArrayD<T>` con `from_elem`. Después, `into_tensor()` llama a `Tensor::from_datum`, que reserva un `Tensor` con la alineación propia de Tract y copia los datos con `std::ptr::copy_nonoverlapping`. El `ArrayD` se destruye al terminar la función. Entre ambos instantes conviven dos copias del tensor con padding. Ese es el pico medido del heap en la inferencia: 822 004 B sobre la base, en `/model.1/conv/Conv.pad`.

## Comandos ejecutados (desde la raíz de investigación)

```powershell
$py = '../.reverse-venv/Scripts/python.exe'
& $py -I results/runtime/runtime-v8/compilacion/comparar_pe.py ../tinyissimo-tract/target/release/tinyissimo-tract.exe "$env:TEMP/neuroyams-runtime-historico/release/tinyissimo-tract.exe" results/runtime/runtime-v8/compilacion/comparacion-pe.txt
python -I results/runtime/runtime-v8/memoria/vivos_en_pico.py > results/runtime/runtime-v8/memoria/vivos_en_pico.txt
python -I results/runtime/runtime-v8/compilacion/sanear_logs.py
& $py -I results/runtime/runtime-v8/informar.py
& "$env:TEMP/neuroyams-mkdocs-v8/Scripts/python.exe" -m mkdocs build --strict --site-dir "$env:TEMP/neuroyams-site-runtime"
```

Las mediciones de Astra se reproducen con los comandos de `results/runtime/runtime-v8/memoria/LEEME.md` y `results/runtime/runtime-v8/kernels/metodo.md`.

## Decisiones

- **Logs de Cargo.** El repositorio es público y los logs originales (unos 7 MB) contenían el `PATH` completo del equipo. Se publican comprimidos y sin ese valor. Los originales quedan en local, ignorados por Git, y `logs-sha256.csv` enlaza ambos.
- **Simulación contrafactual.** Se presenta como simulación sobre la traza (543 252 B), no como ahorro medido. La confirmación requiere un `Pad` parcheado en un cambio de runtime separado de la arquitectura.
- **Arquitectura.** No se modificó la arquitectura ni el runtime de Tract.

## Errores y soluciones

- La primera versión del saneador omitía el `PATH` en la invocación de `rustc`, pero no en la salida de los build scripts (`[stacker] PATH = Some(...)`). Se añadió el segundo patrón y se comprobó que no quedaran restos.
- La identidad de Git no está configurada en el equipo. Los commits usan la identidad noreply de la cuenta propietaria, pasada en cada comando como hacía Astra.

## Limitaciones y próximos pasos

Todo corresponde a x86-64 con una entrada sintética y pesos sin entrenar. El perfil instrumentado sobreestima el tiempo total. Pendientes:

1. `Pad` parcheado mediante `[patch.crates-io]` y nueva medición de memoria.
2. Muestreo con WPR del `Softmax` y los `Resize`.
3. ELF Xtensa y medición física en ESP32-S3.
4. Pesos entrenados y mAP.
5. Repetir esta metodología con V1, V1-small y V5. Astra tiene trabajo sin confirmar en `investigacion/variantes-tinyissimo-v1-v5`.
