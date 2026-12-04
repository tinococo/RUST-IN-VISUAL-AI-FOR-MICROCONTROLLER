"""Descarga los textos completos de acceso abierto de la selección de 20 e indexa su estructura.

Fuentes de PDF, en orden: citation_pdf_url de la página oficial guardada por
verificar_seleccion.py (NeurIPS/MLSys), PDF de arXiv en la versión citada, y
enlaces application/pdf que publica Crossref. Los PDF se guardan fuera del
repositorio (derechos de autor). Con pdftotext (Poppler) se extrae, por página:
títulos de sección numerados, leyendas de tablas y figuras, ecuaciones numeradas
y líneas con términos de memoria, cuantización, kernels y hardware.

Uso: python -I scripts/literature/obtener_textos.py --verificacion <csv> --crudo <dir crudo> \
        --pdf <dir local de PDF> --indice <dir de índices>
"""
import argparse
import csv
import json
import pathlib
import re
import subprocess
import time
import urllib.request

AGENTE = {"User-Agent": "neuroyams-verificacion-bibliografica/1.0 (script de investigacion)"}
TERMINOS = re.compile(r"\b(SRAM|Flash|peak memory|memory|int8|INT8|quantiz\w*|kernel\w*|SIMD|im2col|in-place|"
                      r"patch\w*|receptive field|ESP32\w*|Cortex-M\w*|STM32\w*|latency|MAC\w*|arena|buffer\w*)\b", re.I)
SECCION = re.compile(r"^\s*((?:\d+|[A-Z])(?:\.\d+){0,2})\.?\s{1,3}([A-Z][A-Za-z0-9 ,:;()/&-]{3,80})\s*$")
LEYENDA = re.compile(r"^\s*((?:Table|TABLE|Figure|Fig\.|FIGURE)\s+[0-9IVX]+[.:]?)\s*(.{0,140})")
ECUACION = re.compile(r"\((\d{1,2})\)\s*$")


def bajar(url):
    req = urllib.request.Request(url, headers=AGENTE)
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read(), r.headers.get("Content-Type", "")


def candidatos(f, crudo):
    n = f["numero"].zfill(2)
    pag = crudo / f"{n}-pagina.html"
    if pag.exists():
        m = re.search(r'<meta\s+name="citation_pdf_url"\s+content="([^"]+)"', pag.read_text(encoding="utf-8", errors="replace"))
        if m:
            yield m.group(1)
    if f["fuente"] == "arXiv API":
        m_v = re.search(r"arxiv\.org/abs/(\S+)", f["url_entregable"])
        ident = m_v.group(1) if m_v else f["doi"].split("arXiv.", 1)[1]
        yield "https://arxiv.org/pdf/" + ident
    cr = crudo / f"{n}-crossref.json"
    if cr.exists():
        for enlace in json.loads(cr.read_text(encoding="utf-8"))["message"].get("link", []):
            if "pdf" in enlace.get("content-type", ""):
                yield enlace["URL"]


def indexar(txt):
    paginas = txt.split("\f")
    secciones, leyendas, ecuaciones, terminos = [], [], [], {}
    for p, pagina in enumerate(paginas, 1):
        for linea in pagina.splitlines():
            if (m := SECCION.match(linea)) and len(linea) < 90:
                secciones.append(f"p{p} {m.group(1)} {m.group(2).strip()}")
            if m := LEYENDA.match(linea):
                leyendas.append(f"p{p} {m.group(1)} {m.group(2).strip()}")
            if (m := ECUACION.search(linea)) and re.search(r"[=≤≥∑×]", linea):
                ecuaciones.append(f"p{p} ({m.group(1)})")
            for t in TERMINOS.findall(linea):
                terminos.setdefault(t.lower(), set()).add(p)
    return dict(paginas=len(paginas), secciones=secciones, leyendas=leyendas, ecuaciones=ecuaciones,
                terminos={k: sorted(v) for k, v in sorted(terminos.items())})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--verificacion", required=True)
    ap.add_argument("--crudo", required=True)
    ap.add_argument("--pdf", required=True)
    ap.add_argument("--indice", required=True)
    a = ap.parse_args()
    crudo, dpdf, dind = pathlib.Path(a.crudo), pathlib.Path(a.pdf), pathlib.Path(a.indice)
    dpdf.mkdir(parents=True, exist_ok=True)
    dind.mkdir(parents=True, exist_ok=True)
    estado = []
    for f in csv.DictReader(open(a.verificacion, encoding="utf-8")):
        n = f["numero"].zfill(2)
        destino = dpdf / f"{n}.pdf"
        origen, motivo = "", ""
        if not destino.exists():
            for url in candidatos(f, crudo):
                try:
                    datos, tipo = bajar(url)
                except Exception as e:
                    motivo = f"{type(e).__name__} en {url[:80]}"
                    continue
                if datos[:5] == b"%PDF-":
                    destino.write_bytes(datos)
                    origen = url
                    break
                motivo = f"no es PDF ({tipo[:30]}) en {url[:80]}"
                time.sleep(2)
        else:
            origen = "existente"
        if destino.exists():
            txt = subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", str(destino), "-"],
                                 capture_output=True).stdout.decode("utf-8", "replace")
            ind = indexar(txt)
            (dind / f"{n}.json").write_text(json.dumps(ind, ensure_ascii=False, indent=1), encoding="utf-8")
            estado.append(dict(numero=f["numero"], texto_completo="sí", origen=origen, paginas=ind["paginas"],
                               secciones=len(ind["secciones"]), leyendas=len(ind["leyendas"]), motivo=""))
        else:
            estado.append(dict(numero=f["numero"], texto_completo="no", origen="", paginas="", secciones="",
                               leyendas="", motivo=motivo or "sin enlace PDF abierto"))
        print(estado[-1]["numero"], estado[-1]["texto_completo"], estado[-1]["paginas"], estado[-1]["motivo"][:90])
    with open(dind / "estado.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=estado[0])
        w.writeheader()
        w.writerows(estado)


if __name__ == "__main__":
    main()
