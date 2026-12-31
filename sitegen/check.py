"""Check that every internal link and asset in a built site resolves.

A link resolves if the file it points at exists in the build, and, when it
has a #fragment, that page has an element with that id.

Analysis pages are made on request, so a sample of them is made and checked: the
first and last of each Store and some in between. Making them also shows that the
app starts and the templates work, before a release is published.
"""
import re
from functools import lru_cache
from pathlib import Path
from urllib.parse import unquote, urlsplit

from .app import ANALYSIS, App

REF = re.compile(r'''\b(?:href|src)="([^"]*)"''')
ID = re.compile(r'''\bid="([^"]+)"''')
SAMPLE = 20  # Analysis pages checked in each Store


def check(site: Path) -> list[str]:
    site = Path(site)
    app = App(site) if (site / ".app").is_dir() else None

    def target(path: str) -> Path:
        p = site / unquote(path).lstrip("/")
        return p / "index.html" if path.endswith("/") else p

    def exists(path: str) -> bool:
        if app and path.startswith("/data/analyses/"):
            m = ANALYSIS.fullmatch(unquote(path))
            return bool(m and m[3]) and app.catalog.analysis(f"{m[1]}:{m[2]}") is not None
        return target(path).is_file()

    def pages():
        for page in sorted(site.rglob("*.html")):
            if page.relative_to(site).parts[0] != ".app":
                yield "/" + page.relative_to(site).as_posix(), page, page.read_text(encoding="utf-8")
        for store in app.stores if app else ():
            for a in app.catalog.sample(store, SAMPLE):
                yield f"/data/analyses/{store}/{a}/", None, app.analysis(store, a)

    @lru_cache(maxsize=4096)
    def ids(page: Path) -> frozenset:
        return frozenset(ID.findall(page.read_text(encoding="utf-8")))

    problems = []
    for here, page, html in pages():
        for ref in REF.findall(html):
            ref = ref.replace("&amp;", "&")
            parts = urlsplit(ref)
            if parts.scheme or parts.netloc or ref.startswith(("mailto:", "tel:", "data:")):
                continue
            if parts.path and not parts.path.startswith("/"):
                problems.append(f"{here}: relative link {ref!r} (use a path from the site root)")
                continue
            if parts.path and not exists(parts.path):
                problems.append(f"{here}: {ref} does not exist")
            elif parts.fragment:
                dest = target(parts.path) if parts.path else page
                found = ids(dest) if dest and dest.is_file() else frozenset(ID.findall(html))
                if (dest is None or dest.suffix == ".html") and parts.fragment not in found:
                    problems.append(f"{here}: {ref} has no element with id {parts.fragment!r}")
    return problems
