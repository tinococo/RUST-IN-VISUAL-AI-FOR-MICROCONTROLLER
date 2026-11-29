"""Monitor bibliográfico para NEUROYAMS; solo usa la biblioteca estándar."""
import argparse
import hashlib
import json
import os
from datetime import date, timedelta
from pathlib import Path
import re
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen, build_opener, HTTPRedirectHandler

BASE = "https://api.semanticscholar.org/graph/v1/paper/search/bulk"
CONFIG = Path(__file__).with_name("config.json")
STATE = Path(".literature-state/seen.json")


class NoRedirect(HTTPRedirectHandler):
    # Evita reenviar credenciales a otro destino.
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


OPENER = build_opener(NoRedirect())


class MonitorError(RuntimeError):
    """Mensaje de diagnóstico construido localmente, sin datos de la respuesta."""


def request_json(url, headers, payload=None, retries=4, service=None):
    service = service or ("Semantic Scholar" if payload is None else "Discord")
    retry_safe = payload is None or service == "Semantic Scholar"
    headers = {"User-Agent": "NEUROYAMS-Literature-Monitor/1.1", **headers}
    body = None if payload is None else json.dumps(payload).encode()
    request = Request(url, data=body, headers=headers)
    for attempt in range(retries):
        try:
            with OPENER.open(request, timeout=30) as response:
                data = response.read()
                return json.loads(data) if data else None
        except HTTPError as exc:
            # No imprimir URL, cuerpo de respuesta ni credenciales.
            if exc.code == 429 or (retry_safe and 500 <= exc.code < 600):
                if attempt + 1 < retries:
                    delay = exc.headers.get("Retry-After", "")
                    seconds = max(10 * 2 ** attempt, float(delay)) if delay.replace(".", "", 1).isdigit() else 10 * 2 ** attempt
                    if seconds > 120:
                        raise MonitorError(f"{service}: HTTP {exc.code}; Retry-After demasiado largo para esta ejecución.") from None
                    print(f"{service}: HTTP {exc.code}; reintento en {seconds:g} segundos.", flush=True)
                    time.sleep(seconds)
                    continue
            raise MonitorError(f"{service}: HTTP {exc.code}; consulta no completada.") from None
        except (URLError, TimeoutError, OSError):
            # No repetir automáticamente POST de resultado ambiguo.
            if retry_safe and attempt + 1 < retries:
                seconds = 10 * 2 ** attempt
                print(f"{service}: error de red; reintento en {seconds} segundos.", flush=True)
                time.sleep(seconds)
                continue
            raise MonitorError(f"{service}: error de red o timeout.") from None
    raise MonitorError(f"{service}: no se pudo completar la solicitud.")


def search(query, start, key):
    params = {
        "query": query,
        "publicationDateOrYear": f"{start}:",
        "sort": "publicationDate:desc",
        "fields": "paperId,title,year,publicationDate,externalIds,url",
    }
    data = request_json(BASE + "?" + urlencode(params), {"x-api-key": key})
    return data.get("data", [])


def paper_key(paper):
    doi = (paper.get("externalIds") or {}).get("DOI")
    identifier = "doi:" + doi.strip().lower() if doi else "s2:" + paper["paperId"]
    return hashlib.sha256(identifier.encode()).hexdigest()


def select_papers(groups, seen, limit):
    # Alterna líneas temáticas para que una sola búsqueda no domine el envío.
    queues = [iter(group) for group in groups]
    chosen = []
    known = set(seen)
    while queues and len(chosen) < limit:
        for queue in list(queues):
            if len(chosen) >= limit:
                break
            paper = next(queue, None)
            if paper is None:
                queues.remove(queue)
                continue
            if not paper.get("paperId") or not paper.get("title"):
                continue
            key = paper_key(paper)
            if key not in known:
                known.add(key)
                chosen.append(paper)
    return chosen


def load_state():
    if not STATE.exists():
        return set()
    values = json.loads(STATE.read_text(encoding="utf-8"))
    if not isinstance(values, list) or not all(isinstance(x, str) and re.fullmatch(r"[0-9a-f]{64}", x) for x in values):
        raise RuntimeError("Estado de deduplicación inválido.")
    return set(values)


def save_state(seen):
    STATE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE.with_suffix(".tmp")
    tmp.write_text(json.dumps(sorted(seen)), encoding="utf-8")
    tmp.replace(STATE)


def validate_webhook(url):
    parsed = urlsplit(url)
    if parsed.scheme != "https" or parsed.netloc != "discord.com" or not re.fullmatch(r"/api/webhooks/\d+/[A-Za-z0-9_.-]+", parsed.path) or parsed.query or parsed.fragment:
        raise MonitorError("DISCORD_WEBHOOK_URL ausente o inválida; comprueba el Repository secret.")
    return url + "?wait=true"


def embed(paper):
    # Enlazar a la fuente; no reproducir abstracts ni afirmar revisión científica.
    paper_id = paper["paperId"]
    if not re.fullmatch(r"[0-9a-fA-F]{40}", paper_id):
        raise RuntimeError("Identificador de Semantic Scholar inesperado.")
    doi = (paper.get("externalIds") or {}).get("DOI")
    fields = [
        {"name": "Año", "value": str(paper.get("year") or "No registrado"), "inline": True},
        {"name": "Estado", "value": "Pendiente de revisión científica", "inline": True},
    ]
    if doi:
        fields.append({"name": "DOI reportado (sin verificar)", "value": str(doi)[:300]})
    return {
        "title": paper["title"][:250],
        "url": f"https://www.semanticscholar.org/paper/{paper_id}?utm_source=api",
        "color": 0x5865F2,
        "fields": fields,
        "footer": {"text": "Fuente: Semantic Scholar API | NEUROYAMS"},
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--publish", action="store_true")
    args = parser.parse_args()
    key = os.environ.get("SEMANTIC_SCHOLAR_API_KEY", "").strip()
    if not key:
        raise MonitorError("Falta SEMANTIC_SCHOLAR_API_KEY; comprueba el Repository secret.")
    print("SEMANTIC_SCHOLAR_API_KEY configurada (valor oculto).", flush=True)
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    webhook = validate_webhook(os.environ.get("DISCORD_WEBHOOK_URL", "")) if args.publish else None
    seen = load_state()
    groups = []
    start = date.today() - timedelta(days=config["lookback_days"])
    for index, query in enumerate(config["queries"], 1):
        print(f"Semantic Scholar: consulta {index}/{len(config['queries'])}.", flush=True)
        group = search(query, start, key)
        groups.append(group)
        print(f"Consulta {index}: HTTP exitoso; {len(group)} candidatos.", flush=True)
        time.sleep(2)
    selected = select_papers(groups, seen, config["max_papers"])
    print(f"Consultas completadas: {len(groups)}; candidatos seleccionados: {len(selected)}.")
    if not webhook:
        print("Modo de prueba: no se enviaron mensajes ni se alteró el estado.")
        return
    for paper in selected:
        request_json(webhook, {"Content-Type": "application/json"}, {
            "username": "NEUROYAMS Research Bot",
            "embeds": [embed(paper)],
            "allowed_mentions": {"parse": []},
        })
        seen.add(paper_key(paper))
        save_state(seen)
        time.sleep(1.2)
    print(f"Notificaciones confirmadas: {len(selected)}.")


if __name__ == "__main__":
    try:
        main()
    except MonitorError as exc:
        print(f"Error del monitor: {exc}", flush=True)
        raise SystemExit(1) from None
    except (RuntimeError, ValueError, KeyError, TypeError, OSError):
        # Nunca imprimir excepciones inesperadas que puedan contener URL o datos.
        print("Error del monitor; revisa credenciales, configuración y límites del servicio.")
        raise SystemExit(1) from None
