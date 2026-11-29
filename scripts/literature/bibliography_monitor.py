"""Seguimiento bibliográfico basado en las fuentes del equipo."""
import argparse
from datetime import date, timedelta
from difflib import SequenceMatcher
import json
import os
from pathlib import Path
import re
import time
import unicodedata
from urllib.parse import urlencode, quote

from monitor import (
    MonitorError, request_json, paper_key, select_papers,
    load_state, save_state, validate_webhook, embed,
)

GRAPH = "https://api.semanticscholar.org/graph/v1"
RECOMMEND = "https://api.semanticscholar.org/recommendations/v1/papers/forpaper/"
SEEDS = Path(__file__).with_name("bibliography.json")
FIELDS = "paperId,title,year,publicationDate,externalIds,authors,citationCount,referenceCount"
INTERVAL = 3
LIMIT = 50


def normalized(value):
    value = unicodedata.normalize("NFKD", value or "").casefold()
    return " ".join(re.findall(r"[a-z0-9]+", "".join(c for c in value if not unicodedata.combining(c))))


def similarity(a, b):
    return SequenceMatcher(None, normalized(a), normalized(b)).ratio()


def api(url, key, params, payload=None):
    data = request_json(url + "?" + urlencode(params),
                        {"x-api-key": key, "Content-Type": "application/json"},
                        payload=payload, service="Semantic Scholar")
    time.sleep(INTERVAL)
    return data


def resolve(seeds, key):
    identifiers = [re.sub(r"^DOI:10\.48550/arxiv\.", "ARXIV:", seed["identifier"], flags=re.I) for seed in seeds]
    records = api(GRAPH + "/paper/batch", key, {"fields": FIELDS}, {"ids": identifiers})
    if not isinstance(records, list) or len(records) != len(seeds):
        raise MonitorError("Respuesta batch inesperada; no se puede vincular la bibliografía.")
    return records


def audit(seed, record):
    if not record:
        return {"source": seed, "match": False, "issues": ["Sin coincidencia por identificador"], "record": None}
    problems = []
    title_ok = similarity(seed["title"], record.get("title")) >= 0.93
    if not title_ok:
        problems.append("Título diferente")
    authors = record.get("authors") or []
    author_name = normalized(authors[0].get("name")) if authors else ""
    expected_author = normalized(seed["first_author"])
    author_ok = bool(expected_author and (" " + expected_author + " ") in (" " + author_name + " "))
    if not author_ok:
        problems.append("Primer autor diferente o ausente")
    if seed["year"] != record.get("year"):
        problems.append("Año diferente o ausente")
    ext = record.get("externalIds") or {}
    expected = seed["identifier"].split(":", 1)
    actual = ext.get("DOI" if expected[0] == "DOI" else "ArXiv")
    id_ok = bool(actual and actual.casefold() == expected[1].casefold())
    if not id_ok:
        arxiv_id = re.match(r"^10\.48550/arxiv\.(\d{4}\.\d{4,5})$", expected[1], re.I) if expected[0] == "DOI" else None
        if arxiv_id and ext.get("ArXiv") == arxiv_id.group(1):
            problems.append("arXiv coincide; DOI no confirmado por Semantic Scholar")
            id_ok = True
        else:
            problems.append("Identificador no confirmado en externalIds")
    source_url = seed["source_url"]
    # Detecta discrepancias explícitas de DOI/arXiv; otras URL requieren revisión editorial.
    from urllib.parse import urlsplit, unquote
    link = urlsplit(source_url)
    if link.hostname in ("doi.org", "dx.doi.org"):
        if expected[0] == "DOI" and unquote(link.path.lstrip("/")).casefold() != expected[1].casefold():
            problems.append("DOI de URL diferente al DOI citado")
    arxiv = re.search(r"arxiv\.org/(?:abs|pdf|html)/(\d{4}\.\d{4,5})", source_url)
    if arxiv:
        cited_arxiv = expected[1] if expected[0] == "ARXIV" else expected[1].split("arxiv.")[-1] if "arxiv." in expected[1].lower() else ext.get("ArXiv")
        if cited_arxiv and arxiv.group(1) != cited_arxiv:
            problems.append("arXiv de URL diferente al identificador citado")
    if seed["number"] in {23, 25, 26, 27, 28, 29, 30, 31, 32, 33, 35}:
        problems.append("URL/año original requiere revisión editorial")
    return {"source": seed, "match": title_ok and author_ok and id_ok, "issues": problems, "record": record}


def related(seed, key, mode):
    pid = seed["record"]["paperId"]
    if not re.fullmatch(r"[0-9a-fA-F]{40}", pid):
        raise MonitorError("paperId inesperado.")
    if mode == "recommendations":
        data = api(RECOMMEND + pid, key, {"from": "recent", "limit": LIMIT, "fields": FIELDS})
        items = data.get("recommendedPapers", [])
    else:
        data = api(GRAPH + "/paper/" + pid + "/" + mode, key,
                   {"limit": LIMIT, "fields": FIELDS})
        field = "citingPaper" if mode == "citations" else "citedPaper"
        items = [edge.get(field) for edge in data.get("data", [])]
    return [dict(p, relation=mode, seed_number=seed["source"]["number"])
            for p in items if p and p.get("paperId") and p.get("title")]


def recent(paper, cutoff):
    # Una fecha desconocida no permite afirmar que se publicó recientemente.
    try:
        return cutoff <= date.fromisoformat(paper.get("publicationDate") or "") <= date.today()
    except ValueError:
        return False


def eligible(audits):
    unique = {}
    for item in audits:
        if item["match"] and item["record"].get("paperId"):
            unique.setdefault(item["record"]["paperId"], item)
    return list(unique.values())


def rotate(items, today, count=3):
    if not items:
        return []
    n = min(count, len(items))
    offset = (today.toordinal() * count) % len(items)
    return [items[(offset + i) % len(items)] for i in range(n)]


def notify(webhook, payload):
    request_json(webhook, {"Content-Type": "application/json"},
                 {"username": "NEUROYAMS Research Bot", "allowed_mentions": {"parse": []}, **payload})
    time.sleep(1.2)


def audit_lines(audits):
    # Solo se envía al canal autorizado; los logs públicos contienen recuentos.
    lines = ["**Auditoría bibliográfica — Semantic Scholar**",
             "Coincidencia de metadatos, no validación editorial ni revisión por pares.",
             "Fuente: https://www.semanticscholar.org/?utm_source=api"]
    for item in audits:
        seed, record = item["source"], item["record"] or {}
        flags = "; ".join(item["issues"]) or "Coincidencia de campos comprobados"
        pid = record.get("paperId", "")
        link = f"https://www.semanticscholar.org/paper/{pid}?utm_source=api" if re.fullmatch(r"[0-9a-fA-F]{40}", pid) else ""
        title = str(record.get("title") or seed["title"])[:220].replace("\n", " ")
        authors = ", ".join(str(a.get("name", "")) for a in (record.get("authors") or [])[:6])
        if len(record.get("authors") or []) > 6:
            authors += ", et al."
        ext = record.get("externalIds") or {}
        found_id = ext.get("DOI") or ext.get("ArXiv") or "No registrado"
        lines.append(f"#{seed['number']} | {title} | {flags}\n"
                     f"Año original/API: {seed['year']}/{record.get('year') or '—'}; "
                     f"Autor original/API: {seed['first_author']}/{authors or '—'}; "
                     f"ID original/API: {seed['identifier']}/{found_id}; "
                     f"Citas: {record.get('citationCount', '—')} | {link}")
    return lines


def send_lines(webhook, lines):
    chunk = ""
    for line in lines:
        line = line[:1700]
        if len(chunk) + len(line) + 1 > 1850:
            notify(webhook, {"content": chunk})
            chunk = ""
        chunk += line + "\n"
    if chunk:
        notify(webhook, {"content": chunk})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["audit", "follow", "references", "query"], default="audit")
    parser.add_argument("--seed", type=int, default=16)
    parser.add_argument("--query", default="")
    parser.add_argument("--publish", action="store_true")
    parser.add_argument("--local-report", type=Path)
    args = parser.parse_args()
    if args.local_report and os.environ.get("GITHUB_ACTIONS") == "true":
        raise MonitorError("Los informes detallados no se guardan en el runner público.")
    key = os.environ.get("SEMANTIC_SCHOLAR_API_KEY", "").strip()
    if not key:
        raise MonitorError("Falta SEMANTIC_SCHOLAR_API_KEY.")
    webhook = validate_webhook(os.environ.get("DISCORD_WEBHOOK_URL", "")) if args.publish else None
    seeds = json.loads(SEEDS.read_text(encoding="utf-8"))["records"]
    audits = [audit(s, r) for s, r in zip(seeds, resolve(seeds, key))]
    matched = eligible(audits)
    print(f"Registros originales: {len(seeds)}; coincidencias aptas: {len(matched)}; registros con observaciones: {sum(bool(a['issues']) for a in audits)}.", flush=True)
    groups = []
    seen = load_state() if args.mode == "follow" else set()
    # Nunca volver a notificar los papers de la bibliografía ya identificados.
    existing = {paper_key(a["record"]) for a in matched}
    existing_ids = {a["record"]["paperId"] for a in matched}
    if args.mode == "follow":
        if not matched:
            raise MonitorError("Ninguna fuente identificada con suficiente confianza; ejecuta audit.")
        cutoff = date.today() - timedelta(days=90)
        for seed in rotate(matched, date.today()):
            for relation in ("citations", "recommendations"):
                group = related(seed, key, relation)
                groups.append([p for p in group if recent(p, cutoff)])
    elif args.mode == "references":
        seed = next((a for a in audits if a["source"]["number"] == args.seed and a["match"]), None)
        if not seed:
            raise MonitorError("La referencia solicitada no está identificada con suficiente confianza.")
        groups.append(related(seed, key, "references"))
    elif args.mode == "query":
        if not args.query.strip() or len(args.query) > 250:
            raise MonitorError("Indica una consulta científica de 1 a 250 caracteres.")
        result = api(GRAPH + "/paper/search", key,
                     {"query": args.query, "limit": 20, "fields": FIELDS})
        groups.append([dict(p, relation="query") for p in result.get("data", []) if p and p.get("paperId") and p.get("title")])
    if args.mode != "query":
        groups = [[p for p in g if p["paperId"] not in existing_ids] for g in groups]
    selected = select_papers(groups, seen | (set() if args.mode == "query" else existing), 5 if args.mode == "follow" else 20)
    print(f"Modo: {args.mode}; candidatos seleccionados: {len(selected)}.", flush=True)
    if args.local_report:
        args.local_report.parent.mkdir(parents=True, exist_ok=True)
        args.local_report.write_text(json.dumps({"audit": audits, "candidates": selected}, ensure_ascii=False, indent=2), encoding="utf-8")
    if not webhook:
        print("Modo de prueba: no se enviaron datos ni se modificó el estado.")
        return
    if args.mode == "audit":
        send_lines(webhook, audit_lines(audits))
        print("Informe de auditoría enviado.")
        return
    labels = {"citations": "Cita una fuente del equipo", "recommendations": "Recomendación de Semantic Scholar",
              "references": "Referencia citada por una fuente del equipo", "query": "Consulta técnica manual"}
    for paper in selected:
        message = embed(paper)
        relation = labels[paper["relation"]]
        if paper.get("seed_number"):
            relation += f" (referencia #{paper['seed_number']})"
        if paper["paperId"] in existing_ids:
            relation += " — ya incluida en la bibliografía del equipo"
        message["fields"].append({"name": "Relación", "value": relation})
        message["fields"].append({"name": "Citas reportadas", "value": str(paper.get("citationCount") if paper.get("citationCount") is not None else "No registrado")})
        notify(webhook, {"embeds": [message]})
        if args.mode == "follow":
            seen.add(paper_key(paper))
            save_state(seen)
    print(f"Notificaciones confirmadas: {len(selected)}.")


if __name__ == "__main__":
    try:
        main()
    except MonitorError as exc:
        print(f"Error del monitor: {exc}", flush=True)
        raise SystemExit(1) from None
    except (RuntimeError, ValueError, KeyError, TypeError, OSError):
        print("Error inesperado del monitor; no se muestran datos ni credenciales.")
        raise SystemExit(1) from None
