"""Prueba mínima: ¿ensambla el LLVM de la toolchain `esp` de Rust las instrucciones PIE `ee.*`?

Uso (Python 3 de la biblioteca estándar; requiere `cargo +esp` y el binutils de ESP-IDF):
    python -I scripts/fase2/probar_asm_pie.py \
        --esp-nn D:/investigacion/NEUROYAMS-LAB/upstream/esp-nn \
        --binutils C:/Espressif/tools/xtensa-esp-elf/esp-14.2.0_20260121/xtensa-esp-elf/bin \
        --trabajo <directorio temporal> --salida results/fases/fase2/toolchain/asm-pie.json

1. Extrae de los .S de ESP-NN una línea de ejemplo por cada mnemónico `ee.*` y añade los cinco
   que solo aparecen en ensamblador en línea de los .c (con operandos de registro fijos).
2. Genera un crate `staticlib` no_std para `xtensa-esp32s3-none-elf` con un `asm!` por
   instrucción y lo compila con `cargo +esp build --release`.
3. Desensambla el objeto con el objdump de GCC (otro ensamblador, el de ESP-IDF) y comprueba
   que cada mnemónico fuente aparece decodificado con el mismo nombre.

Demuestra codificación y decodificación coherentes entre LLVM y binutils. NO demuestra la
semántica en ejecución: QEMU 9.2.2 no emula todas las PIE (ee.vldbc.16; véase
docs/model-analysis/mcu-arena-tflm-esp32s3.md §3), así que eso solo se puede probar en la placa.
"""
import argparse
import json
import re
import subprocess
from pathlib import Path

SOLO_EN_C = ["ee.ld.accx.ip a2, 0", "ee.st.accx.ip a2, 8", "ee.vldbc.16.ip q1, a8, 4",
             "ee.vmulas.s8.accx.ld.xp q0, a2, a3, q0, q1", "ee.zero.accx"]
CLOBBER = ", ".join(f'out("a{r}") _' for r in (2, 3, 5, 6, 8, 9, 11, 12, 13, 14, 15))


def lineas_esp_nn(raiz):
    vistas = {}
    for s in sorted(Path(raiz).rglob("*.S")):
        for linea in s.read_text(errors="replace").splitlines():
            m = re.match(r"^\s*(ee\.[a-z0-9_.]+)\s+([^#/;]*)", linea)
            if m and m.group(1) not in vistas:
                vistas[m.group(1)] = re.sub(r"\s+", " ", f"{m.group(1)} {m.group(2)}".strip())
    for l in SOLO_EN_C:
        vistas.setdefault(l.split()[0], l)
    return [vistas[k] for k in sorted(vistas)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--esp-nn", required=True)
    ap.add_argument("--binutils", required=True, type=Path)
    ap.add_argument("--trabajo", required=True, type=Path)
    ap.add_argument("--salida", required=True, type=Path)
    a = ap.parse_args()

    lineas = lineas_esp_nn(a.esp_nn)
    d = a.trabajo / "prueba-ee"
    (d / "src").mkdir(parents=True, exist_ok=True)
    (d / ".cargo").mkdir(exist_ok=True)
    (d / "Cargo.toml").write_text('[package]\nname = "prueba-ee"\nversion = "0.1.0"\nedition = "2024"\n'
                                  '[workspace]\n[lib]\ncrate-type = ["staticlib"]\n'
                                  '[profile.release]\npanic = "abort"\n')
    (d / ".cargo" / "config.toml").write_text('[build]\ntarget = "xtensa-esp32s3-none-elf"\n'
                                              '[unstable]\nbuild-std = ["core"]\n')
    cuerpo = ["#![no_std]", "#![feature(asm_experimental_arch)]", "use core::arch::asm;",
              "#[panic_handler]\nfn p(_: &core::panic::PanicInfo) -> ! { loop {} }"]
    for i, l in enumerate(lineas):
        cuerpo.append(f'#[unsafe(no_mangle)]\npub unsafe extern "C" fn ny_ee_{i:02d}() '
                      f'{{ unsafe {{ asm!("{l}", {CLOBBER}, options(nostack)); }} }}')
    (d / "src" / "lib.rs").write_text("\n".join(cuerpo) + "\n")

    r = subprocess.run(["cargo", "+esp", "build", "--release"], cwd=d, capture_output=True, text=True)
    errores = [x for x in r.stderr.splitlines() if x.startswith("error")]
    res = {"instrucciones_probadas": len(lineas), "cargo_codigo": r.returncode, "errores": errores}
    if r.returncode == 0:
        lib = d / "target/xtensa-esp32s3-none-elf/release/libprueba_ee.a"
        ar, od = a.binutils / "xtensa-esp32s3-elf-ar", a.binutils / "xtensa-esp32s3-elf-objdump"
        miembro = next(x for x in subprocess.run([str(ar), "t", str(lib)], capture_output=True, text=True)
                       .stdout.split() if "prueba_ee" in x)
        subprocess.run([str(ar), "x", str(lib), miembro], cwd=d, check=True)
        dis = subprocess.run([str(od), "-d", miembro], cwd=d, capture_output=True, text=True).stdout
        decodificados = set(re.findall(r"\s(ee\.[a-z0-9_.]+)", dis))
        fuente = {l.split()[0] for l in lineas}
        res.update(funciones=len(re.findall(r"<ny_ee_\d+>:", dis)), mnemonicos_fuente=len(fuente),
                   no_decodificados=sorted(fuente - decodificados),
                   bytes_invalidos=len(re.findall(r"\.byte|<unknown>", dis)))
    rv = subprocess.run(["rustc", "+esp", "-vV"], capture_output=True, text=True).stdout
    res["rustc_esp"] = {k.strip(): v.strip() for k, v in (x.split(":", 1) for x in rv.splitlines() if ":" in x)}
    res["rustc_esp"]["version"] = rv.splitlines()[0] if rv else ""
    res["lineas"] = lineas
    a.salida.parent.mkdir(parents=True, exist_ok=True)
    a.salida.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "lineas"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
