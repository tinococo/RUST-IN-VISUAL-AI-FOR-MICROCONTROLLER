"""Equivalencia numérica en host del motor Rust de los autores de Nano-U.

Ejecuta, sin modificarlo, el fork de MicroFlow de los autores
(`federico-pizz/microflow-rs@a468308`, rama `buffer-reuse`, característica
`buffer-reuse`, la misma que fija `firmware/Cargo.lock` de Nano-U `db997ca`)
sobre las entradas INT8 de TinyAgri que guardó el PR #80
(`<dir>/<imagen>/entrada.bin`) y compara la salida INT8 con la de TFLite
`BUILTIN_REF` (`salida_nanou-tinyagri.bin`) y con la del resolvedor por defecto
(`salida_nanou-tinyagri_defecto.bin`).

El script genera fuera del repositorio un crate consumidor mínimo (`--trabajo`)
que aplica `#[microflow::model("<tflite>")]` igual que `firmware/src/bin/analysis.rs:17`
y llama a `predict_quantized`. Esa función devuelve la salida descuantizada en f32
(`microflow-macros/src/lib.rs`, `predict_quantized`); el arnés la reconvierte a
INT8 con `round(y / escala) + zp`, que es exacta porque `y = escala * (q - zp)`
con `q - zp` entero pequeño.

Uso:
    ../.tflite-venv/Scripts/python.exe -I scripts/vision/equivalencia_microflow_nanou.py \
        --microflow <LAB>/upstream/microflow-rs-nanou --modelo <tflite> \
        --tensores <LAB>/datasets/nano-u/tensores-tinyagri-test \
        --trabajo <temporal> --salida results/fases/fase1/fase1-nanou-motor-autores
"""
import argparse
import csv
import hashlib
import json
import subprocess
from pathlib import Path

import numpy as np

CARGO = """[package]
name = "arnes_microflow_nanou"
version = "0.0.0"
edition = "2021"
publish = false

[dependencies]
microflow = {{ path = "{microflow}", features = ["buffer-reuse"] }}
nalgebra = {{ version = "0.32", default-features = false, features = ["macros"] }}

[profile.release]
opt-level = 3
"""

MAIN = """use std::io::BufRead;
use microflow::buffer::Buffer2D;
use microflow::model;

#[model("{modelo}")]
struct NanoU;

fn main() {{
    let args: Vec<String> = std::env::args().collect();
    let salida = std::path::PathBuf::from(&args[1]);
    let escala: f32 = {escala}_f32;
    let zp: i32 = {zp};
    for linea in std::io::stdin().lock().lines() {{
        let linea = linea.unwrap();
        let (nombre, ruta) = linea.split_once('\\t').unwrap();
        let x = std::fs::read(ruta).unwrap();
        assert_eq!(x.len(), {h} * {w} * 3);
        let img = Buffer2D::<[i8; 3], {h}, {w}>::from_fn(|r, c| {{
            let k = (r * {w} + c) * 3;
            [x[k] as i8, x[k + 1] as i8, x[k + 2] as i8]
        }});
        let y = NanoU::predict_quantized([img]);
        let mut q = vec![0u8; {h} * {w}];
        for r in 0..{h} {{
            for c in 0..{w} {{
                let v = (y[0][(r, c)][0] / escala).round() as i32 + zp;
                q[r * {w} + c] = (v.clamp(-128, 127) as i8) as u8;
            }}
        }}
        std::fs::write(salida.join(format!("{{nombre}}.bin")), &q).unwrap();
    }}
}}
"""


def sha256(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--microflow", required=True)
    ap.add_argument("--modelo", required=True)
    ap.add_argument("--tensores", required=True)
    ap.add_argument("--trabajo", required=True)
    ap.add_argument("--salida", required=True)
    ap.add_argument("--nombre-salida", default="nanou-tinyagri")
    a = ap.parse_args()

    import tensorflow as tf

    it = tf.lite.Interpreter(model_path=a.modelo)
    od = it.get_output_details()[0]
    escala = float(od["quantization_parameters"]["scales"][0])
    zp = int(od["quantization_parameters"]["zero_points"][0])
    _, h, w, _ = (int(s) for s in it.get_input_details()[0]["shape"])

    trabajo = Path(a.trabajo)
    (trabajo / "src").mkdir(parents=True, exist_ok=True)
    (trabajo / "Cargo.toml").write_text(
        CARGO.format(microflow=Path(a.microflow).resolve().as_posix()), encoding="utf-8")
    (trabajo / "src" / "main.rs").write_text(
        MAIN.format(modelo=Path(a.modelo).resolve().as_posix(), escala=repr(float(np.float32(escala))),
                    zp=zp, h=h, w=w), encoding="utf-8")
    subprocess.run(["cargo", "+stable", "build", "--release"], cwd=trabajo, check=True)
    exe = trabajo / "target" / "release" / "arnes_microflow_nanou.exe"
    salidas = trabajo / "salidas"
    salidas.mkdir(exist_ok=True)

    dirs = sorted(d for d in Path(a.tensores).iterdir() if (d / "entrada.bin").exists())
    entrada = "".join(f"{d.name}\t{(d / 'entrada.bin').as_posix()}\n" for d in dirs)
    subprocess.run([str(exe), str(salidas)], input=entrada.encode(), check=True)

    filas, tot = [], dict(imagenes=0, iguales_ref=0, iguales_def=0, valores_dist_ref=0,
                          valores_dist_def=0, dif_max_ref=0, dif_max_def=0,
                          pix_mascara_dist_ref=0, pix_mascara_dist_def=0)
    for d in dirs:
        mf = np.frombuffer((salidas / f"{d.name}.bin").read_bytes(), np.int8).astype(np.int32)
        ref = np.frombuffer((d / f"salida_{a.nombre_salida}.bin").read_bytes(), np.int8).astype(np.int32)
        dfe = np.frombuffer((d / f"salida_{a.nombre_salida}_defecto.bin").read_bytes(), np.int8).astype(np.int32)
        fila = dict(imagen=d.name)
        for suf, otro in (("ref", ref), ("def", dfe)):
            dif = np.abs(mf - otro)
            fila[f"iguales_{suf}"] = int(not dif.any())
            fila[f"valores_dist_{suf}"] = int((dif > 0).sum())
            fila[f"dif_max_{suf}"] = int(dif.max())
            # Máscara binaria como en el PR #80: salida > zp (umbral 0,5 tras la sigmoide del host).
            fila[f"pix_mascara_dist_{suf}"] = int(((mf > zp) != (otro > zp)).sum())
            tot[f"iguales_{suf}"] += fila[f"iguales_{suf}"]
            tot[f"valores_dist_{suf}"] += fila[f"valores_dist_{suf}"]
            tot[f"dif_max_{suf}"] = max(tot[f"dif_max_{suf}"], fila[f"dif_max_{suf}"])
            tot[f"pix_mascara_dist_{suf}"] += fila[f"pix_mascara_dist_{suf}"]
        tot["imagenes"] += 1
        filas.append(fila)

    out = Path(a.salida)
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "equivalencia-microflow-tinyagri-por-imagen.csv", "w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=list(filas[0]))
        wr.writeheader()
        wr.writerows(filas)
    tot.update(valores_por_imagen=h * w, escala_salida=escala, zp_salida=zp,
               sha256_modelo=sha256(a.modelo),
               sha256_main_rs=sha256(trabajo / "src" / "main.rs"),
               sha256_cargo_lock_arnes=sha256(trabajo / "Cargo.lock"))
    (out / "equivalencia-microflow-tinyagri.json").write_text(
        json.dumps(tot, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(tot, indent=2))


if __name__ == "__main__":
    main()
