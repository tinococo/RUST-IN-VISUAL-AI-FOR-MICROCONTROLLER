"""Extrae del texto completo, con número de página, las evidencias de cada dimensión de estudio.

Dimensiones: hardware (MCU, núcleos y placas), memoria, cuantización, kernels,
inferencia y benchmarking. Solo cuenta menciones literales; la interpretación se
hace después, en docs/literature/relacion-20.md, citando la página.

Uso: python -I scripts/literature/relacionar_literatura.py --pdf <dir PDF> --salida <csv>
"""
import argparse
import csv
import pathlib
import re
import subprocess

DIM = {
    "hardware": r"ESP32[-‑]?S3|ESP32|STM32[A-Z]\d+\w*|Cortex[-‑ ]M\d+\w*|nRF52\d*|GAP[89]|RP2040|Arduino [A-Z][a-z]+ ?\w*|Raspberry Pi \w+|Xtensa|RISC-V|MAX78000|Jetson \w+|Apollo\d\w*|i\.MX ?RT\d+",
    "memoria": r"peak memory|peak SRAM|SRAM|in-place|memory planner|arena|tensor arena|buffer reuse|lifetime|heap|stack|PSRAM|Flash",
    "cuantizacion": r"int8|INT8|8-bit|4-bit|2-bit|mixed[- ]precision|per-channel|per-tensor|zero[- ]point|post-training quantization|quantization-aware",
    "kernels": r"im2col|SIMD|CMSIS-NN|depthwise|pointwise|loop unrolling|kernel fusion|operator fusion|code generation|im2row|GEMM|Winograd",
    "inferencia": r"patch-based|per-patch|layer-by-layer|interpreter|compiler|code generator|static allocation|dynamic allocation|receptive field",
    "benchmarking": r"latency|throughput|FPS|energy|power consumption|mAP|top-1|accuracy|MLPerf Tiny|benchmark",
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf", required=True)
    ap.add_argument("--salida", required=True)
    a = ap.parse_args()
    filas = []
    for pdf in sorted(pathlib.Path(a.pdf).glob("*.pdf")):
        n = pdf.stem.split("-")[0]
        txt = subprocess.run(["pdftotext", "-enc", "UTF-8", str(pdf), "-"], capture_output=True).stdout.decode("utf-8", "replace")
        # Se descarta la bibliografía para no contar menciones de otros trabajos.
        corte = max(txt.rfind("\nReferences"), txt.rfind("\nREFERENCES"))
        paginas = (txt[:corte] if corte > len(txt) * 0.5 else txt).split("\f")
        fila = {"numero": int(n), "archivo": pdf.name}
        for dim, patron in DIM.items():
            vistos = {}
            for p, pag in enumerate(paginas, 1):
                for m in re.findall(patron, pag, re.I if dim != "hardware" else 0):
                    clave = re.sub(r"\s+", " ", m.strip())
                    clave = clave if dim == "hardware" else clave.lower()
                    vistos.setdefault(clave, set()).add(p)
            orden = sorted(vistos.items(), key=lambda kv: -len(kv[1]))[:8]
            fila[dim] = "; ".join(f"{k} (p. {','.join(map(str, sorted(v)[:4]))})" for k, v in orden)
        filas.append(fila)
    filas.sort(key=lambda f: f["numero"])
    with open(a.salida, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=filas[0])
        w.writeheader()
        w.writerows(filas)
    print(len(filas), "textos")


if __name__ == "__main__":
    main()
