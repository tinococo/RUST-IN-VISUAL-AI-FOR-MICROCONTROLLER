"""Verificación de metadatos de las 20 referencias seleccionadas (Issue #13, PR #49).

Para cada fila de docs/literature/seleccion-20.csv consulta la fuente oficial:
- DOI editorial: API REST de Crossref (https://api.crossref.org/works/<doi>).
- arXiv (DOI 10.48550 o URL arxiv.org): API de arXiv (export.arxiv.org), que da
  la versión vigente, la fecha de la v1 y la de la última versión.
- NeurIPS / MLSys (sin DOI): etiquetas <meta name="citation_*"> de la página oficial.

Guarda la respuesta cruda de cada fuente en <salida>/crudo/ (evidencia) y escribe
verificacion.csv con los metadatos oficiales y las discrepancias detectadas frente
a la referencia del entregable. No modifica la referencia original.

Uso: python -I scripts/literature/verificar_seleccion.py --csv docs/literature/seleccion-20.csv --salida <dir>
"""
import argparse
import csv
import html
import json
import pathlib
import re
import time
import unicodedata
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

AGENTE = {"User-Agent": "neuroyams-verificacion-bibliografica/1.0 (script de investigacion)"}
ATOM = "{http://www.w3.org/2005/Atom}"
ARXIV = "{http://arxiv.org/schemas/atom}"


def bajar(url, destino):
    req = urllib.request.Request(url, headers=AGENTE)
    for intento in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                datos = r.read()
            destino.write_bytes(datos)
            return datos.decode("utf-8", "replace")
        except Exception as e:  # se reintenta: arXiv y Crossref limitan la tasa
            ultimo = e
            time.sleep(5 * (intento + 1))
    raise ultimo


def normal(t):
    t = unicodedata.normalize("NFKD", html.unescape(t or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def titulo_entregable(ref):
    m = re.search(r"«(.+?)»", ref)
    return m.group(1) if m else ""


def crossref(doi, crudo):
    d = json.loads(bajar("https://api.crossref.org/works/" + urllib.parse.quote(doi), crudo))["message"]
    fecha = (d.get("published-print") or d.get("published-online") or d.get("issued"))["date-parts"][0]
    return dict(
        fuente="Crossref",
        titulo=" ".join(d.get("title", [""])),
        autores="; ".join(f"{a.get('given', '')} {a.get('family', '')}".strip() for a in d.get("author", [])),
        contenedor=" ".join(d.get("container-title", [""])),
        volumen=d.get("volume", ""),
        numero=d.get("issue", ""),
        paginas=d.get("page", "") or d.get("article-number", ""),
        fecha="-".join(str(x) for x in fecha),
        tipo=d.get("type", ""),
        editorial=d.get("publisher", ""),
        version="",
        doi=d.get("DOI", doi),
    )


def arxiv(ident, crudo):
    base = re.sub(r"v\d+$", "", ident)
    xml = bajar("http://export.arxiv.org/api/query?id_list=" + base, crudo)
    e = ET.fromstring(xml).find(ATOM + "entry")
    id_ver = e.find(ATOM + "id").text.rsplit("/", 1)[-1]
    return dict(
        fuente="arXiv API",
        titulo=" ".join(e.find(ATOM + "title").text.split()),
        autores="; ".join(a.find(ATOM + "name").text for a in e.findall(ATOM + "author")),
        contenedor="arXiv",
        volumen="", numero="", paginas="",
        fecha=e.find(ATOM + "published").text[:10] + " (v1); última " + e.find(ATOM + "updated").text[:10],
        tipo="preprint",
        editorial="arXiv",
        version=re.search(r"v\d+$", id_ver).group(0),
        doi="10.48550/arXiv." + base,
        doi_revista=(e.find(ARXIV + "doi").text if e.find(ARXIV + "doi") is not None else ""),
        publicado_en=(" ".join(e.find(ARXIV + "journal_ref").text.split()) if e.find(ARXIV + "journal_ref") is not None else ""),
    )


def citation_meta(url, crudo):
    pag = bajar(url, crudo)
    meta = {}
    for nombre, valor in re.findall(r'<meta\s+name="(citation_[a-z_]+)"\s+content="([^"]*)"', pag):
        meta.setdefault(nombre, []).append(html.unescape(valor))
    g = lambda k: (meta.get(k) or [""])[0]
    return dict(
        fuente="citation_* de la página oficial",
        titulo=g("citation_title"),
        autores="; ".join(meta.get("citation_author", [])),
        contenedor=g("citation_journal_title") or g("citation_conference_title") or g("citation_book_title"),
        volumen=g("citation_volume"), numero=g("citation_issue"),
        paginas="-".join(x for x in (g("citation_firstpage"), g("citation_lastpage")) if x),
        fecha=g("citation_publication_date") or g("citation_date"),
        tipo="artículo de congreso", editorial=g("citation_publisher"), version="", doi=g("citation_doi"),
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True)
    ap.add_argument("--salida", required=True)
    a = ap.parse_args()
    sal = pathlib.Path(a.salida)
    (sal / "crudo").mkdir(parents=True, exist_ok=True)
    filas = []
    for r in csv.DictReader(open(a.csv, encoding="utf-8")):
        n, url, ref = r["numero"], r["doi_o_url"], r["referencia_ieee_entregable"]
        try:
            m_ax = re.search(r"(?:arXiv\.|arxiv\.org/abs/)(\d{4}\.\d{4,5}(?:v\d+)?)", url)
            if m_ax:
                o = arxiv(m_ax.group(1), sal / "crudo" / f"{n:0>2}-arxiv.xml")
                time.sleep(3)  # pauta de uso de la API de arXiv
            elif "doi.org/" in url:
                o = crossref(url.split("doi.org/", 1)[1], sal / "crudo" / f"{n:0>2}-crossref.json")
            else:
                o = citation_meta(url, sal / "crudo" / f"{n:0>2}-pagina.html")
            error = ""
        except Exception as e:
            o, error = {}, f"{type(e).__name__}: {e}"
        f = dict(numero=n, url_entregable=url, anio_entregable=r["anio"], titulo_entregable=titulo_entregable(ref), error=error)
        f.update({k: o.get(k, "") for k in ("fuente", "titulo", "autores", "contenedor", "volumen", "numero",
                                            "paginas", "fecha", "tipo", "editorial", "version", "doi",
                                            "doi_revista", "publicado_en")})
        f["numero_revista"] = f.pop("numero")
        f["numero"] = n
        # Discrepancias mecánicas: título, año, versión citada y número de autores con «et al.».
        dif = []
        if o:
            if normal(f["titulo_entregable"]) != normal(f["titulo"]):
                dif.append("título")
            if r["anio"] not in f["fecha"][:4] and r["anio"] not in f["fecha"]:
                dif.append(f"año ({r['anio']} frente a {f['fecha'][:10]})")
            m_v = re.search(r"versi[oó]n (\d+)", ref)
            if f["version"] and m_v and f"v{m_v.group(1)}" != f["version"]:
                dif.append(f"versión citada v{m_v.group(1)}, vigente {f['version']}")
            elif f["version"] and f["version"] != "v1":
                dif.append(f"existe {f['version']}")
            if f.get("publicado_en") or f.get("doi_revista"):
                dif.append("arXiv indica versión publicada")
            if "et al." not in ref:
                apellidos = [(x.split(",")[0] if "," in x else x.split()[-1]) for x in f["autores"].split("; ") if x]  # NeurIPS: «Apellido, Nombre»
                faltan = [x for x in apellidos if normal(x) not in normal(ref)]
                if faltan:
                    dif.append("autores no encontrados en la cita: " + ", ".join(faltan))
        f["discrepancias"] = "; ".join(dif) if o else "no verificado"
        filas.append(f)
        print(n, f["fuente"] or "ERROR", "|", f["discrepancias"] or "sin discrepancias", error[:80])
    campos = ["numero", "url_entregable", "anio_entregable", "titulo_entregable", "fuente", "titulo", "autores",
              "contenedor", "volumen", "numero_revista", "paginas", "fecha", "tipo", "editorial", "version", "doi",
              "doi_revista", "publicado_en", "discrepancias", "error"]
    with open(sal / "verificacion.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=campos)
        w.writeheader()
        w.writerows(filas)


if __name__ == "__main__":
    main()
