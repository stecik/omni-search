import os
import re
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from functools import lru_cache
from time import monotonic
from urllib.parse import quote, unquote, urlsplit
from pathlib import Path

import requests
from flask import Flask, jsonify, render_template, request, url_for
from xml.etree.ElementTree import ParseError

from library import Library
from providers import (
    CONTENT_KINDS, EBOOKS, FILE_EXTENSIONS, NAMES, PREVIEW_ORIGINS, UpstreamError,
    direct_webshare, normalize, provider_suggestions, search_provider, video_details,
)

PORT = int(os.getenv("PORT", "8094"))
CALIBRE = Path(os.getenv("CALIBRE_DB", "/books/metadata.db"))
CATALOG = Path(os.getenv("BOOK_SEARCH_CATALOG", "/data/catalog.db"))
MAX_PAGE = 10
app = Flask(__name__)
app.config.update(TRUSTED_HOSTS=["localhost", "127.0.0.1", "[::1]"], MAX_CONTENT_LENGTH=8192)
pool = ThreadPoolExecutor(max_workers=8)
LANGUAGES = {"all": "Všechny jazyky", "cs": "Čeština", "en": "Angličtina", "es": "Španělština"}
MEDIA_LANGUAGES = {**LANGUAGES, "sk": "Slovenština", "de": "Němčina", "pl": "Polština",
                   "fr": "Francouzština", "ru": "Ruština", "it": "Italština"}
MEDIA_SOURCES = {"fastshare": r"[0-9]{1,15}", "webshare": r"[A-Za-z0-9]{1,64}", "youtube": r"[A-Za-z0-9_-]{11}"}
SUGGESTION_SOURCES = ("fastshare", "youtube")
KINDS = {"all": "Všechny typy", "ebook": "E-knihy", "audio": "Audio", "video": "Video"}
SOURCES = {"all": "Všechny zdroje", **NAMES}
EXTENSIONS = {"all": "Všechny přípony", **{
    extension: "YouTube" if extension == "youtube" else extension.upper() for extension in sorted(FILE_EXTENSIONS)
}}
DEFAULT_SORT = "size_desc"
SORTS = {"size_desc": "Od největšího", "size_asc": "Od nejmenšího", "format": "Formát a název",
         "name_asc": "Název A–Z", "name_desc": "Název Z–A"}
FILTERS = {
    "kind": ("Typ souboru", KINDS, "ebook"),
    "language": ("Jazyk", LANGUAGES, "all"),
    "source": ("Zdroje", SOURCES, "all"),
    "ext": ("Přípony", EXTENSIONS, "all"),
}


def save_results(rows):
    if not rows:
        return
    with closing(sqlite3.connect(CATALOG, timeout=1)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS files (
            source TEXT, id TEXT, name TEXT, url TEXT, size_bytes INTEGER,
            extension TEXT, kind TEXT, language TEXT, last_seen TEXT NOT NULL,
            PRIMARY KEY (source, id)
        )""")
        db.executemany("""INSERT INTO files VALUES (
            :source, :id, :name, :url, :size_bytes, :extension, :kind, :language, CURRENT_TIMESTAMP
        ) ON CONFLICT(source, id) DO UPDATE SET
            name=excluded.name, url=excluded.url, size_bytes=excluded.size_bytes,
            extension=excluded.extension, kind=excluded.kind, language=excluded.language,
            last_seen=excluded.last_seen""", rows)


def selected_options(values, options, default):
    choices = tuple(dict.fromkeys(values))
    if not choices:
        return (default,)
    if any(choice not in options for choice in choices):
        raise ValueError("Zadej platné filtry hledání.")
    explicit = tuple(choice for choice in choices if choice != "all")
    return explicit or ("all",)


def search_options():
    query = request.args.get("q", "").strip()
    try:
        page = int(request.args.get("page", "1"))
    except ValueError:
        page = 0
    sort = request.args.get("sort", DEFAULT_SORT)
    if (not 2 <= len(query) <= 180 or not normalize(query)
            or not 1 <= page <= MAX_PAGE or sort not in SORTS):
        raise ValueError("Zadej 2 až 180 znaků a platné filtry hledání.")
    selected = {
        name: selected_options(request.args.getlist(name), {*options, "cs-en"} if name == "language" else options, default)
        for name, (_, options, default) in FILTERS.items()
    }
    return query, selected, sort, page


def filter_languages(languages):
    return tuple(dict.fromkeys(
        code for language in languages for code in (("cs", "en") if language == "cs-en" else (language,))
    ))


def sort_results(rows, sort):
    order = {extension: rank for rank, extension in enumerate(EBOOKS)}
    name_key = lambda row: (normalize(row["name"]), row["source"])
    if sort.startswith("size_"):
        direction = -1 if sort == "size_desc" else 1
        rows.sort(key=lambda row: (
            row["size_bytes"] is None, direction * (row["size_bytes"] or 0), name_key(row),
        ))
    elif sort.startswith("name_"):
        rows.sort(key=name_key, reverse=sort == "name_desc")
    else:
        rows.sort(key=lambda row: (order.get(row["extension"], len(order)), name_key(row)))


def search(query, selected, sort, page):
    kinds = CONTENT_KINDS if selected["kind"] == ("all",) else selected["kind"]
    sources = tuple(NAMES) if selected["source"] == ("all",) else selected["source"]
    if selected["source"] == ("all",) and kinds == ("ebook",):
        sources = tuple(source for source in sources if source != "youtube")
    futures = [pool.submit(search_provider, source, query, kinds, page) for source in sources]
    try:
        library = Library(CALIBRE)
        library_status = {"status": "ok", "count": library.count}
    except (sqlite3.Error, OSError):
        library = None
        library_status = {"status": "unavailable"}
    rows, statuses = [], []
    for future in futures:
        batch, status = future.result()
        rows.extend(batch)
        statuses.append(status)
    try:
        save_results(rows)
        catalog_status = "ok"
    except sqlite3.Error:
        catalog_status = "unavailable"
        app.logger.warning("Lokální katalog není dostupný.")
    languages = filter_languages(selected["language"])
    if languages != ("all",):
        rows = [row for row in rows if row["language"] in languages]
    if selected["ext"] != ("all",):
        rows = [row for row in rows if row["extension"] in selected["ext"]]
    sort_results(rows, sort)
    for row in rows:
        if row["kind"] == "video" and row["source"] == "fastshare":
            row["detail_slug"] = unquote(urlsplit(row["url"]).path.rstrip("/").rsplit("/", 1)[-1])
        row["library"] = library.match(row) if library else {"status": "unavailable", "books": []}
    values = {name: choices[0] if len(choices) == 1 else choices for name, choices in selected.items()}
    return {
        **values, "query": query, "sort": sort, "page": page,
        "has_next": page < MAX_PAGE and any(status["more"] for status in statuses),
        "results": rows, "sources": statuses, "calibre": library_status, "catalog": catalog_status,
    }


@app.get("/")
def index():
    result = None
    error = None
    selected = {name: (default,) for name, (_, _, default) in FILTERS.items()}
    sort = DEFAULT_SORT
    if "q" in request.args:
        try:
            query, selected, sort, page = search_options()
            result = search(query, selected, sort, page)
        except ValueError as invalid:
            error = str(invalid)
    next_url = None
    previous_url = None
    if result:
        args = {**selected, "q": result["query"], "sort": sort}
        if result["has_next"]:
            next_url = url_for("index", **args, page=page + 1)
        if page > 1:
            previous_url = url_for("index", **args, page=page - 1)
    visible = {**selected, "language": filter_languages(selected["language"])}
    return render_template("index.html", result=result, error=error, next_url=next_url, previous_url=previous_url,
                           providers=NAMES, filters=FILTERS, selected=visible, sorts=SORTS, sort=sort,
                           media_sources=MEDIA_SOURCES, media_languages=MEDIA_LANGUAGES), 400 if error else 200


@app.get("/api/search")
def api_search():
    try:
        options = search_options()
    except ValueError as error:
        return jsonify(error=str(error)), 400
    return jsonify(search(*options))


@app.get("/api/suggestions")
def api_suggestions():
    query = request.args.get("q", "").strip()
    if not 2 <= len(query) <= 180 or not normalize(query):
        return jsonify(suggestions=[])
    try:
        sources = selected_options(request.args.getlist("source"), SOURCES, "all")
        kinds = selected_options(request.args.getlist("kind"), KINDS, "ebook")
    except ValueError as error:
        return jsonify(error=str(error)), 400
    if sources == ("all",) and kinds == ("ebook",):
        sources = ("fastshare",)
    enabled = SUGGESTION_SOURCES if sources == ("all",) else [source for source in SUGGESTION_SOURCES if source in sources]
    futures = [pool.submit(provider_suggestions, source, query) for source in enabled]
    batches = []
    for future in futures:
        try:
            batches.append(future.result()[:8])
        except (requests.RequestException, ValueError, TypeError, IndexError):
            batches.append([])
    suggestions = {}
    query_key = normalize(query)
    for index in range(8):
        for batch in batches:
            if index < len(batch) and isinstance(batch[index], str):
                value = batch[index].strip()
                key = normalize(value) if 2 <= len(value) <= 180 else ""
                if key and key != query_key:
                    suggestions.setdefault(key, value)
    return jsonify(suggestions=list(suggestions.values())[:8])


@lru_cache(maxsize=512)
def cached_video_details(source, ident, slug, _cache_period):
    return video_details(source, ident, slug)


@app.get("/api/media/<source>/<ident>")
def api_media(source, ident):
    pattern = MEDIA_SOURCES.get(source)
    slug = request.args.get("slug", "")
    if (not pattern or not re.fullmatch(pattern, ident)
            or (source == "fastshare" and not re.fullmatch(r"[^/\\\x00-\x1f\x7f%]{1,350}", slug))
            or (source == "fastshare" and slug in (".", ".."))):
        return jsonify(error="Neplatný identifikátor videa."), 400
    safe_slug = quote(slug, safe="") if source == "fastshare" else ""
    try:
        return jsonify(cached_video_details(source, ident, safe_slug, int(monotonic() // 900)))
    except (UpstreamError, requests.RequestException, ParseError, ValueError, KeyError, TypeError, AttributeError):
        return jsonify(error="Zdroj podrobnosti neposkytl."), 502


@app.post("/api/direct/webshare")
def api_direct():
    body = request.get_json(silent=True)
    ident = body.get("id") if isinstance(body, dict) else None
    if not isinstance(ident, str) or not re.fullmatch(r"[A-Za-z0-9]{1,64}", ident):
        return jsonify(error="Zadej platný identifikátor souboru Webshare."), 400
    try:
        return jsonify(url=direct_webshare(ident))
    except (UpstreamError, requests.RequestException, ParseError, ValueError):
        return jsonify(error="Webshare přímý odkaz neposkytl. Pro JDownloader můžeš použít odkaz na soubor."), 502


@app.get("/health")
def health():
    return jsonify(status="ok")


@app.template_filter("filesize")
def filesize(size):
    if size is None:
        return "—"
    for suffix in ("B", "KB", "MB", "GB"):
        if size < 1024 or suffix == "GB":
            return f"{size:.3g} {suffix}"
        size /= 1024


@app.after_request
def headers(response):
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; "
        f"img-src 'self' {PREVIEW_ORIGINS}; frame-src 'none'; "
        "form-action 'self'; frame-ancestors 'none'"
    )
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Content-Type-Options"] = "nosniff"
    if request.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


if __name__ == "__main__":
    from waitress import serve

    serve(app, host=os.getenv("LISTEN_HOST", "127.0.0.1"), port=PORT, threads=6)
