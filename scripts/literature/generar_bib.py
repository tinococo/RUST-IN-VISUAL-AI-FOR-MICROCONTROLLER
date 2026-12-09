"""Genera references.bib a partir de los metadatos oficiales verificados.

Solo incluye registros sin error de consulta en verificacion.csv (salida de
verificar_seleccion.py). Los campos proceden de Crossref, de la API de arXiv o de
las etiquetas citation_* de la página oficial; nunca de la cita del entregable.
Para arXiv se fija la versión citada en el entregable y se anota la vigente.

Uso: python -I scripts/literature/generar_bib.py --verificacion <csv> --seleccion docs/literature/seleccion-20.csv --salida references.bib
"""
import argparse
import csv
import re
import unicodedata


def ascii_min(t):
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower())


def autores_bib(autores):
    # Crossref y arXiv: «Nombre Apellido»; NeurIPS/MLSys: «Apellido, Nombre». BibTeX acepta ambas con «and».
    return " and ".join(a.strip() for a in autores.split(";") if a.strip())


def apellido(primero):
    return primero.split(",")[0] if "," in primero else primero.split()[-1]


def esc(t):
    return t.replace("&", r"\&").replace("%", r"\%").replace("_", r"\_")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--verificacion", required=True)
    ap.add_argument("--seleccion", required=True)
    ap.add_argument("--salida", required=True)
    a = ap.parse_args()
    sel = {r["numero"]: r for r in csv.DictReader(open(a.seleccion, encoding="utf-8"))}
    entradas = []
    for f in csv.DictReader(open(a.verificacion, encoding="utf-8")):
        if f["error"] or not f["titulo"]:
            continue
        n = f["numero"]
        anio = f["fecha"][:4]
        primera = f["titulo"].split()[0]
        clave = f"{ascii_min(apellido(f['autores'].split(';')[0]))}{anio}{ascii_min(primera)}"
        campos = {"author": autores_bib(f["autores"]), "title": "{" + esc(f["titulo"]) + "}", "year": anio}
        nota = [f"Selección NEUROYAMS n.º {n}. Metadatos verificados el 2026-12-04 en {f['fuente']}."]
        if f["fuente"] == "arXiv API":
            ref = sel[n]["referencia_ieee_entregable"]
            m_v = re.search(r"versi[oó]n (\d+)", ref)
            citada = f"v{m_v.group(1)}" if m_v else None
            ident = f["doi"].split("arXiv.", 1)[1]
            tipo = "misc"
            campos.update(eprint=ident + (citada or ""), archivePrefix="arXiv", doi=f["doi"],
                          url=f"https://arxiv.org/abs/{ident}{citada or ''}")
            if citada and citada != f["version"]:
                nota.append(f"Se cita la {citada}; la versión vigente es la {f['version']} ({f['fecha'].split('última ')[-1]}).")
            elif not citada and f["version"] != "v1":
                nota.append(f"Versión vigente {f['version']} ({f['fecha'].split('última ')[-1]}); v1 del {f['fecha'][:10]}.")
            if n == "18":
                campos["title"] = "{Wake Vision: A Large-scale, Diverse Dataset and Benchmark Suite for TinyML Person Detection}"
                campos["year"] = "2024"
                nota.append("Título de la v1 (página arxiv.org/abs/2405.00892v1); la v6 se titula «" + f["titulo"] + "».")
        elif f["fuente"] == "Crossref":
            tipo = "inproceedings" if f["tipo"] == "proceedings-article" else "article"
            campos["booktitle" if tipo == "inproceedings" else "journal"] = "{" + esc(f["contenedor"]) + "}"
            for k_csv, k_bib in (("volumen", "volume"), ("numero_revista", "number"), ("paginas", "pages")):
                if f[k_csv]:
                    campos[k_bib] = f[k_csv].replace("-", "--")
            campos["doi"] = f["doi"]
            campos["publisher"] = "{" + esc(f["editorial"]) + "}"
            if n == "19":
                nota.append("Crossref fecha la publicación en línea el 2022-12-28; el entregable cita 2023 (volumen 12, número 1).")
            if n == "17":
                nota.append("El entregable cita el art. 41; Crossref no publica número de artículo y da las páginas 1-20.")
        else:
            tipo = "inproceedings"
            campos["booktitle"] = "{" + esc(f["contenedor"]) + "}"
            if f["volumen"]:
                campos["volume"] = f["volumen"]
            if f["paginas"]:
                campos["pages"] = f["paginas"].replace("-", "--")
            campos["url"] = f["url_entregable"]
        campos["note"] = "{" + " ".join(nota) + "}"
        cuerpo = ",\n".join(f"  {k} = {v if v.startswith('{') else '{' + v + '}'}" for k, v in campos.items())
        entradas.append(f"@{tipo}{{{clave},\n{cuerpo}\n}}")
    with open(a.salida, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("% Generado por scripts/literature/generar_bib.py a partir de\n"
                 "% results/referencias/bibliografia-verificacion/verificacion.csv. No editar a mano.\n\n")
        fh.write("\n\n".join(entradas) + "\n")
    print(len(entradas), "entradas")


if __name__ == "__main__":
    main()
