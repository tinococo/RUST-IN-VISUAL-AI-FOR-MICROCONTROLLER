"""Prepara los logs de Cargo para un repositorio público sin alterar los originales.

Uso desde la raíz: python results/runtime/runtime-v8/compilacion/sanear_logs.py

Para cada `cargo-*.log` (original, local e ignorado por Git) escribe `cargo-*.log.gz`
sustituyendo únicamente el valor de la variable PATH (invocaciones de `rustc` y
salida de build scripts) por `<PATH local omitido>`. El resto del texto (flags de rustc, rutas del
crate, versiones, metadatos) se conserva literalmente. `logs-sha256.csv` enlaza
el SHA-256 del original con el del texto publicado y cuenta las sustituciones.
"""
import csv
import gzip
import hashlib
import re
from pathlib import Path

DIR = Path(__file__).resolve().parent
# PATH aparece en dos formas: `set PATH="..."` (o sin comillas, hasta `&&`) en la
# invocación de rustc y `[crate x.y.z] PATH = Some(...)` en la salida de build scripts.
PATRONES = [
    (re.compile(r'set PATH=(?:"[^"]*"|[^&\r\n]*)'), 'set PATH="<PATH local omitido>"'),
    (re.compile(r'\] PATH = Some\([^\r\n]*\)'), '] PATH = Some(<PATH local omitido>)'),
]


def principal():
    filas = []
    for log in sorted(DIR.glob("cargo-*.log")):
        original = log.read_bytes()
        texto, n = original.decode("utf-8"), 0
        for patron, reemplazo in PATRONES:
            texto, k = patron.subn(reemplazo, texto)
            n += k
        publicado = texto.encode("utf-8")
        # mtime=0 hace que el .gz sea determinista para el mismo contenido.
        with open(log.with_suffix(".log.gz"), "wb") as crudo:
            with gzip.GzipFile(filename=log.name, mode="wb", fileobj=crudo, compresslevel=9, mtime=0) as gz:
                gz.write(publicado)
        filas.append(dict(log=log.name, bytes_original=len(original),
                          sha256_original=hashlib.sha256(original).hexdigest(),
                          sustituciones_path=n, bytes_publicado=len(publicado),
                          sha256_publicado=hashlib.sha256(publicado).hexdigest()))
    with (DIR / "logs-sha256.csv").open("w", encoding="utf-8", newline="") as f:
        escritor = csv.DictWriter(f, fieldnames=filas[0])
        escritor.writeheader()
        escritor.writerows(filas)
    for fila in filas:
        print(fila["log"], fila["sustituciones_path"], fila["sha256_original"][:16])


if __name__ == "__main__":
    principal()
