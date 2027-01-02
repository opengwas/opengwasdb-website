"""The pages made on request: every Analysis page, and the Data page's search.

With one file per Analysis, the build and the files to serve would grow with the
catalogue, which is heading for millions of Analyses (decision 18). So the build
writes the rest of the site, and this small read-only WSGI app fills in:

    /data/analyses/<store>/<analysis>/   templates/analysis.html, for one catalogue row
    /data/search.json?q=&store=&…        one page of search results

It runs from a built site and nothing else. The build puts this code, the
templates and the settings in the site's `.app/` folder, beside the catalogue the
pages were built from, so a release's pages, code and catalogue always match and
switching the site link switches them all.

deploy/wsgi.py starts it under gunicorn.
"""
import hashlib
import json
import os
import re
import signal
import sqlite3
import threading
import time
from pathlib import Path
from urllib.parse import parse_qs, quote

from . import imputation, links
from .catalog import Catalog
from .render import environment, load_data, name_stores
from .silhouette import svg

PER_PAGE = 25           # results per page; the build writes the first page with the same number
SMALL = 2000            # a filter that keeps at most this many Analyses reads its own index
MAX_DEPTH = 10_000      # a search for words can be paged this far; sorting further costs memory
MAX_QUERY = 200         # characters of search text used
QUERY_SECONDS = 5       # a search still running after this is stopped
FILTERS = {"ancestry": "ancestry_category", "trait": "trait_class", "outcome": "outcome_type",
           "tissue": "tissue", "store": "store_id"}
ORDER = {"name": "a.analysis_label, a.id", "size": "a.sample_size desc, a.id desc", "relevance": "s.rank, a.id"}
SORT_INDEX = {"name": "analyses_browse_by_label", "size": "analyses_browse_by_sample_size"}
COLS = ("a.store_id, a.analysis_id, a.analysis_label, a.ancestry_category, a.sample_size, "
        "a.trait_class, a.outcome_type, a.tissue")
ANALYSIS = re.compile(r"/data/analyses/([^/]+)/([^/]+)(/?)")
HTML, JSON = "text/html; charset=utf-8", "application/json; charset=utf-8"


class BadRequest(ValueError):
    """The request can't be answered; the message says why."""


def match(q: str) -> str:
    """The words typed, as an FTS5 query: each must match, and the last may be the start of a word."""
    words = re.findall(r"[^\W_]+", q)
    return " ".join(f'"{w}"' for w in words) + "*" if words else ""


class App:
    def __init__(self, site: Path):
        self.site = Path(site).resolve()
        root = self.site / ".app"
        current = json.loads((self.site / "data/catalog/current.json").read_text())
        self.catalog = Catalog.at(self.site / "data/catalog" / current["version"])
        self.db = self.catalog.db
        self.db.execute("pragma temp_store = memory")  # the container has nowhere to write
        data = load_data(root)
        self.env = environment(root, data["site"], json.loads((root / "assets.json").read_text()))
        stores = self.catalog.stores()
        name_stores(stores, data["stores"])
        self.stores = {s["id"]: s for s in stores}
        self.env.globals.update(catalog=self.catalog.meta(), totals=self.catalog.totals())
        self.layout = self.catalog.silhouette_layout()
        self.maf_bands = self.catalog.imputation_bands()
        self.panels = self.catalog.completion_panels()
        self.gpmap = links.GPMap(root)
        self.template = self.env.get_template("analysis.html")
        self.not_found = (self.site / "404.html").read_bytes()
        # How many Analyses have each combination of filter values: exact totals without a query.
        self.facets = self.catalog.facets()

    # ---- the two kinds of request

    def analysis(self, store_id: str, analysis_id: str) -> str | None:
        a = self.catalog.analysis(f"{store_id}:{analysis_id}")
        if a is None:
            return None
        drawing, marks = (self.layout and svg(self.catalog.silhouette(a["id"]), self.layout)) or (None, "")
        bands = imputation.bands(self.catalog.imputation(a["id"])) if self.maf_bands else []
        return self.template.render(url=f"/data/analyses/{store_id}/{analysis_id}/", section="data",
                                    a=a, store=self.stores[store_id], silhouette=drawing, marks=marks,
                                    bands=bands, quality=imputation.svg(bands, self.maf_bands),
                                    panel=self.panels.get(store_id), terms=links.terms(a["trait_ontology_id"]),
                                    source=links.source(a), gpmap=self.gpmap.link(a),
                                    coverage=self.catalog.coverage(a["id"]))

    def search(self, params: dict) -> dict:
        """One page of results. `total` counts every match."""
        q = params.get("q", "").strip()[:MAX_QUERY]
        words = match(q)
        filters = {k: params[k] for k in FILTERS if params.get(k)}
        sort = params.get("sort") or ("relevance" if words else "size")
        if sort not in ORDER or (sort == "relevance" and not words):
            raise BadRequest("sort must be name or size, or relevance with a search")
        try:
            page = int(params.get("page") or 1)
        except ValueError:
            page = 0
        if page < 1:
            raise BadRequest("page must be a whole number from 1")

        conds, args = "", []
        for k, v in filters.items():
            if v == "none":
                conds += f" and a.{FILTERS[k]} is null"
            else:
                conds += f" and a.{FILTERS[k]} = ?"
                args.append(v)
        start = (page - 1) * PER_PAGE
        if words:
            tables = "analysis_search s join analyses a on a.rowid = s.rowid"
            where = f"analysis_search match ? and a.listed = 1{conds}"
            if filters:
                total = self.ask(f"select count(*) from {tables} where {where}", [words, *args])[0][0]
            else:  # the search index holds only listed Analyses, so it can count alone
                total = self.ask("select count(*) from analysis_search where analysis_search match ?", [words])[0][0]
            args = [words, *args]
        else:
            total = self.count(filters)
            tables, where = f"analyses a indexed by {self.index(filters, sort)}", f"a.listed = 1{conds}"
        rows = []
        if start < (min(total, MAX_DEPTH) if words else total):
            rows = [dict(r) for r in self.ask(
                f"select {COLS} from {tables} where {where} order by {ORDER[sort]} limit ? offset ?", [*args, PER_PAGE, start])]
        return {"total": total, "page": page, "rows": rows}

    # ---- helpers

    def ask(self, sql: str, args: list) -> list:
        """Run a query, but stop it if it takes too long."""
        end = time.monotonic() + QUERY_SECONDS
        self.db.set_progress_handler(lambda: time.monotonic() > end, 100_000)
        try:
            return self.db.execute(sql, args).fetchall()
        finally:
            self.db.set_progress_handler(None, 0)

    def count(self, filters: dict) -> int:
        at = {col: i for i, col in enumerate(self.catalog.FACETS)}
        want = [(at[FILTERS[k]], None if v == "none" else v) for k, v in filters.items()]
        return sum(row[-1] for row in self.facets if all(row[i] == v for i, v in want))

    def index(self, filters: dict, sort: str) -> str:
        """The narrowest filter's own index if it keeps few Analyses; otherwise the sort's, which
        holds every column shown, so filters are checked without fetching rows."""
        counts = {k: self.count({k: v}) for k, v in filters.items()}
        best = min(counts, key=counts.get, default=None)
        return f"analyses_by_{FILTERS[best]}" if best and counts[best] <= SMALL else SORT_INDEX[sort]

    # ---- HTTP

    def respond(self, method: str, path: str, query: str) -> tuple[str, dict, bytes]:
        if method not in ("GET", "HEAD"):
            return "405 Method Not Allowed", {"Allow": "GET, HEAD", "Content-Type": "text/plain"}, b"GET only\n"
        if path == "/data/search.json":
            params = {k: v[0] for k, v in parse_qs(query, max_num_fields=20).items()}
            try:
                return "200 OK", {"Content-Type": JSON}, dump(self.search(params))
            except BadRequest as e:
                return "400 Bad Request", {"Content-Type": JSON}, dump({"error": str(e)})
            except sqlite3.OperationalError as e:
                if "interrupted" not in str(e):
                    raise
                return "503 Service Unavailable", {"Content-Type": JSON}, dump(
                    {"error": "That search took too long. Try more or longer words"})
        m = ANALYSIS.fullmatch(path)
        html = self.analysis(m[1], m[2]) if m else None
        if html is None:
            return "404 Not Found", {"Content-Type": HTML}, self.not_found
        if not m[3]:
            return "301 Moved Permanently", {"Location": quote(path) + "/", "Content-Type": "text/plain"}, b""
        return "200 OK", {"Content-Type": HTML}, html.encode()

    def __call__(self, environ, start_response):
        method = environ["REQUEST_METHOD"]
        # WSGI passes the path's bytes as Latin-1.
        path = environ.get("PATH_INFO", "").encode("latin-1").decode("utf-8", "replace")
        try:
            status, headers, body = self.respond(method, path, environ.get("QUERY_STRING", ""))
        except ValueError:  # more query fields than any real search has
            status, headers, body = "400 Bad Request", {"Content-Type": JSON}, dump({"error": "Bad request"})
        headers |= {"Cache-Control": "no-cache", "X-Content-Type-Options": "nosniff"}
        if status.startswith("200"):
            headers["ETag"] = f'W/"{hashlib.md5(body, usedforsecurity=False).hexdigest()}"'
            if headers["ETag"] in [t.strip() for t in environ.get("HTTP_IF_NONE_MATCH", "").split(",")]:
                status, body = "304 Not Modified", b""
        if not status.startswith("304"):
            headers["Content-Length"] = str(len(body))
        start_response(status, list(headers.items()))
        return [b"" if method == "HEAD" else body]


def dump(value) -> bytes:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode()


def follow(link: Path, serving: Path, every: float = 2) -> None:
    """Stop this worker once the site link points at another release. Gunicorn lets it finish
    its request, then starts a new worker, which loads the new release's code and catalogue."""
    def watch():
        while link.resolve() == serving:
            time.sleep(every)
        os.kill(os.getpid(), signal.SIGTERM)
    threading.Thread(target=watch, daemon=True).start()
