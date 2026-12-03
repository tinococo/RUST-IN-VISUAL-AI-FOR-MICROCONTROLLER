"""Compila la lectura local con Markdown, dependencia del entorno MkDocs."""
from html import escape
from pathlib import Path

import markdown


def principal():
    destino = Path(__file__).resolve().parent
    documentos = destino.parents[1] / "docs" / "model-analysis"
    partes = [
        '<!doctype html><html lang="es"><meta charset="utf-8"><title>TinyissimoYOLO V8 · NEUROYAMS</title>',
        '<style>body{max-width:1150px;margin:3rem auto;padding:0 1rem;font:17px/1.55 system-ui;color:#192a32}table{border-collapse:collapse;display:block;overflow:auto}td,th{padding:.5rem;border:1px solid #bbb;text-align:left}pre{overflow:auto;background:#f1f4f5;padding:.7rem}a{color:#07567c}</style>',
        '<h1>Ingeniería inversa de TinyissimoYOLO V8</h1>',
        '<nav><a href="grafo.html">Explorar el grafo, las dimensiones y la memoria paso a paso</a></nav>',
    ]
    for ruta in [documentos / "tinyissimo-v8-reconstruccion.md",
                 *sorted(destino.glob("*.md")),
                 documentos / "tinyissimo-v8-diagnostico.md"]:
        partes.append(markdown.markdown(ruta.read_text(encoding="utf-8"),
                                       extensions=["tables", "fenced_code"]))
    partes.append("<h2>Evidencia y reproducción</h2><ul>")
    for ruta in sorted(destino.iterdir()):
        if ruta.suffix in {".csv", ".json", ".txt", ".py", ".svg", ".ps1"}:
            nombre = escape(ruta.name)
            partes.append(f'<li><a href="{nombre}">{nombre}</a></li>')
    partes.append("</ul></html>")
    (destino / "informe.html").write_text("\n".join(partes), encoding="utf-8")


if __name__ == "__main__":
    principal()
