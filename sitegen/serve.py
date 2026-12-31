"""Preview the site locally: build, serve, and rebuild whenever a source file changes.

Behaves like the live server where the site depends on it:
- missing pages get the site's 404 page, and missing pages under /datasets/
  get the legacy-ID page (decision 8);
- Analysis pages and search results are made on request (sitegen/app.py).
"""
import functools
import http.server
import threading
import time
import traceback
from pathlib import Path
from urllib.parse import unquote, urlsplit

from .app import App
from .build import ROOT, build

WATCH = ["content", "data", "static", "templates", "sitegen"]


def snapshot(root: Path) -> dict:
    return {p: p.stat().st_mtime for d in WATCH for p in (root / d).rglob("*") if p.is_file()}


_app = threading.local()  # SQLite connections stay in the thread that opened them


def app(site: Path) -> App:
    """The app for the site as last built."""
    built = site.stat().st_ino
    if getattr(_app, "key", None) != (site, built):
        _app.key, _app.app = (site, built), App(site)
    return _app.app


class Handler(http.server.SimpleHTTPRequestHandler):
    # Keep connections open between requests, as a real server does.
    protocol_version = "HTTP/1.1"
    disable_nagle_algorithm = True

    def do_GET(self):
        url = urlsplit(self.path)
        if not url.path.startswith("/data/analyses/") and url.path != "/data/search.json":
            return self.send_error(404) if url.path.startswith("/.app") else super().do_GET()
        status, headers, body = app(Path(self.directory)).respond("GET", unquote(url.path), url.query)
        self.send_response(int(status[:3]))
        for name, value in {**headers, "Content-Length": len(body)}.items():
            self.send_header(name, str(value))
        self.end_headers()
        self.wfile.write(body)

    def send_error(self, code, message=None, explain=None):
        if code == 404:
            root = Path(self.directory)
            page = root / ("datasets/404.html" if self.path.startswith("/datasets/") else "404.html")
            if page.exists():
                body = page.read_bytes()
                self.send_response(404)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(body)
                return
        super().send_error(code, message, explain)

    def log_message(self, *args):
        pass


def rebuild(catalog: Path, out: Path, drafts: bool) -> None:
    try:
        r = build(catalog, out, drafts=drafts)
        print(f"built {r['pages']:,} pages in {r['seconds']} s (catalogue {r['catalogue']})", flush=True)
    except Exception:
        traceback.print_exc()
        print("build failed; still serving the last good build", flush=True)


def serve(catalog: Path, out: Path, port: int, drafts: bool = True) -> None:
    rebuild(catalog, out, drafts)
    handler = functools.partial(Handler, directory=str(out))
    server = http.server.ThreadingHTTPServer(("", port), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    print(f"serving http://localhost:{port}/ (drafts {'shown' if drafts else 'hidden'}); Ctrl-C to stop", flush=True)
    seen = snapshot(ROOT)
    try:
        while True:
            time.sleep(1)
            now = snapshot(ROOT)
            if now != seen:
                seen = now
                print("change detected, rebuilding…", flush=True)
                rebuild(catalog, out, drafts)
    except KeyboardInterrupt:
        server.shutdown()
