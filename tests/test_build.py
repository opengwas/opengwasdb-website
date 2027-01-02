"""Build the whole site from the small test catalogue and check what comes out."""
import re
import sqlite3
from pathlib import Path

import pytest

from sitegen import content, fmt
from sitegen.build import build
from sitegen.catalog import Catalog
from sitegen.check import check

FIXTURE = Path(__file__).parent / "fixtures" / "catalog"


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    out = tmp_path_factory.mktemp("build") / "_site"
    result = build(FIXTURE, out)
    return out, result


def listed(sql):
    db = sqlite3.connect(f"file:{(FIXTURE / 'current' / 'catalog.sqlite').resolve()}?mode=ro", uri=True)
    return db.execute(sql).fetchall()


def test_every_internal_link_resolves(site):
    out, _ = site
    assert check(out) == []


def test_one_page_per_listed_store(site):
    out, result = site
    ((n,),) = listed("select count(*) from listed_analyses")
    assert result["analyses"] == n
    for (store_id,) in listed("select distinct store_id from listed_analyses"):
        assert (out / "data/stores" / store_id / "index.html").is_file()


def test_main_pages_exist(site):
    out, _ = site
    for path in ["index.html", "data/index.html", "data/stores/index.html", "tools/index.html",
                 "news/index.html", "news/feed.xml", "about/index.html", "licensing/index.html",
                 "transition/index.html", "legal/terms/index.html", "legal/privacy/index.html",
                 "404.html", "503.html", "datasets/404.html", "sitemap.xml", "robots.txt", "favicon.ico"]:
        assert (out / path).is_file(), path


def test_tools_page_keeps_legacy_tools_apart(site):
    out, _ = site
    new, legacy = (out / "tools/index.html").read_text().split('id="legacy"')
    for tools, here, elsewhere in ((new, ("ogquery", "opengwasr", "opengwaspy", "TwoSampleMR", "GenomicSEM"), ("ieugwasr", "ieugwaspy", "gwasvcf", "pygwasvcf")),
                                   (legacy, ("ieugwasr", "ieugwaspy", "gwasvcf", "pygwasvcf"), ("ogquery", "TwoSampleMR"))):
        assert all(f">{t}</a></h" in tools for t in here)
        assert not any(f">{t}</a></h" in tools for t in elsewhere)


def test_home_page_numbers_come_from_the_catalogue(site):
    out, _ = site
    (n,) = listed("select count(*) from listed_analyses")[0]
    html = (out / "index.html").read_text()
    assert f"The catalogue contains {n:,} GWASs" in html
    # the kinds of trait listed under the total add up to it
    kinds = re.search(r'<ul class="parts rows">(.*?)</ul>', html, re.S)[1]
    assert sum(int(k.replace(",", "")) for k in re.findall(r'>([\d,]+) ', kinds)) == n


def test_home_page_associations_add_up_or_are_left_out(site, tmp_path):
    out, _ = site
    html = (out / "index.html").read_text()
    cat = Catalog(FIXTURE)
    counts = cat.associations()
    if counts:
        observed, imputed = listed("select sum(n_observed), sum(completion_n_imputed_total) from listed_analyses")[0]
        assert counts == {"observed": observed, "imputed": imputed or 0}
    assert ('class="split"' in html) == bool(counts)


def test_a_gwas_with_nothing_imputed_is_not_counted_as_imputed():
    cat = Catalog.__new__(Catalog)
    cat.db = sqlite3.connect(":memory:")
    cat.db.row_factory = sqlite3.Row
    cat.db.executescript("""create table stores (store_id, completion_state, association_coverage);
        create table analyses (store_id, completion_n_imputed_total); create view listed_analyses as select * from analyses;
        insert into stores values ('A', 'reference_completed', 'gwas'), ('B', 'observed_only', 'gwas'), ('C', 'reference_completed', 'cis');
        insert into analyses values ('A', 7), ('A', 0), ('A', null), ('B', null), ('C', 7)""")
    assert cat.totals() == {"analyses": 5, "stores": 3, "genome_wide": 4, "imputed": 2}


def test_home_page_shows_the_associations(tmp_path, monkeypatch):
    monkeypatch.setattr(Catalog, "associations", lambda self: {"observed": 273_178_457_776, "imputed": 50_203_492_279})
    build(FIXTURE, tmp_path / "_site")
    html = (tmp_path / "_site/index.html").read_text().replace(fmt.NBSP, " ")
    assert "<strong>323 billion</strong> associations" in html
    assert "273 billion observed" in html and "50 billion imputed" in html
    assert 'class="o" style="width:84.5%"' in html


def test_only_the_page_itself_is_marked_as_current(site):
    out, _ = site
    assert '<a href="/about/" aria-current="page">' in (out / "about/index.html").read_text()
    assert '<a href="/about/" aria-current="true">' in (out / "how-it-works/index.html").read_text()


def test_associations_need_a_count_for_every_analysis():
    def at(rows, columns="n_observed, completion_n_imputed_total"):
        cat = Catalog.__new__(Catalog)
        cat.db = sqlite3.connect(":memory:")
        cat.db.row_factory = sqlite3.Row
        cat.db.executescript(f"create table stores (store_id, completion_state); create table analyses (store_id, {columns});"
                             "create view listed_analyses as select * from analyses;"
                             "insert into stores values ('A', 'reference_completed'), ('B', 'observed_only'), ('C', null)")
        cat.db.executemany(f"insert into analyses values ({', '.join('?' * len(rows[0]))})", rows)
        return cat.associations()
    assert at([("A", 5, 2), ("B", 3, None)]) == {"observed": 8, "imputed": 2}
    assert at([("A", 5, 2), ("B", None, None)]) is None   # not counted yet
    assert at([("C", 5, None)]) is None                   # a store whose state isn't recorded
    assert at([("A", 5, None)]) is None                   # imputed, but not how many
    assert at([("A", 2)], "completion_n_imputed_total") is None   # an older catalogue


@pytest.mark.parametrize("n,text", [(273_178_457_776, "273 billion"), (5_200_000, "5.2 million"), (12_345, "12,345"), (999_960_000, "1.0 billion")])
def test_long_counts_are_shortened(n, text):
    assert fmt.fcount(n).replace(fmt.NBSP, " ") == text


def test_rough_times_and_sizes():
    assert [fmt.fsec(ms).replace(fmt.NBSP, " ") for ms in (45.3, 99.7, 469.8, 8152.7)] == ["45 ms", "0.1 s", "0.5 s", "8.2 s"]
    assert fmt.fbytes(999_838_398_585).replace(fmt.NBSP, " ") == "1.0 TB"


def test_how_it_works_holds_the_query_tour(site):
    out, _ = site
    html = (out / "how-it-works/index.html").read_text()
    assert all(f'id="{i}"' in html for i in ("demo", "imputed", "size"))
    assert 'href="/how-it-works/"' in (out / "index.html").read_text()


def catalogue_versions():
    """Each test catalogue version, and whether it changed any listed analysis.

    A first version has no changes.tsv and lists every analysis it holds; a
    later one's changes.tsv has a row per analysis added, changed or removed.
    """
    changed = {}
    for p in (FIXTURE / "versions").iterdir():
        changes = p / "changes.tsv"
        changed[p.name] = not changes.exists() or len(changes.read_text().splitlines()) > 1
    return changed


def test_every_catalogue_version_that_changed_something_gets_a_news_item(site):
    out, _ = site
    news = (out / "news/index.html").read_text()
    feed = (out / "news/feed.xml").read_text()
    for v, changed in catalogue_versions().items():
        if changed:
            assert f"/news/catalogue-{v}/" in news
            assert f"/news/catalogue-{v}/" in feed


def test_a_catalogue_version_that_changed_nothing_gets_no_news_item(site):
    out, _ = site
    unchanged = [v for v, changed in catalogue_versions().items() if not changed]
    assert unchanged, "expected a test catalogue version that changed no listed analysis"
    news = (out / "news/index.html").read_text()
    feed = (out / "news/feed.xml").read_text()
    for v in unchanged:
        assert f"/news/catalogue-{v}/" not in news
        assert f"/news/catalogue-{v}/" not in feed
        assert not (out / f"news/catalogue-{v}").exists()
    assert "No changes to listed GWASs" not in news


def test_draft_posts_are_left_out_unless_asked_for(site, tmp_path):
    out, _ = site
    drafts = [p for p in (Path(__file__).parent.parent / "content/news").glob("*.md")
              if "draft: true" in p.read_text()]
    assert drafts, "expected the example draft post in content/news/"
    slug = drafts[0].stem
    assert not (out / "news" / slug).exists()
    with_drafts = tmp_path / "_site"
    build(FIXTURE, with_drafts, drafts=True)
    assert (with_drafts / "news" / slug / "index.html").is_file()


def test_sitemap_lists_pages_but_not_error_pages(site):
    out, result = site
    urls = re.findall(r"<loc>([^<]+)</loc>", (out / "sitemap-1.xml").read_text())
    assert len(urls) == result["pages"] + result["analyses"]
    assert not any(u.endswith(".html") for u in urls)


def test_link_checker_finds_broken_links(site, tmp_path):
    out, _ = site
    page = tmp_path / "about" / "index.html"
    page.parent.mkdir()
    page.write_text('<a href="/nowhere/">x</a> <a href="/about/#missing">y</a> <a href="about/">z</a>'
                    '<p id="here"></p><a href="#here">ok</a>')
    problems = check(tmp_path)
    assert len(problems) == 3, problems


def test_markdown_keeps_legal_clause_markers():
    html = content.markdown("See clause (c) and (r).")
    assert "(c)" in html and "©" not in html and "®" not in html


def test_pages_need_a_title(tmp_path):
    (tmp_path / "untitled.md").write_text("---\nlede: no title\n---\nBody\n")
    with pytest.raises(ValueError, match="needs a title"):
        content.load(tmp_path)


def test_catalogue_versions_are_published_with_checksums(site):
    import hashlib, json
    out, _ = site
    current = json.loads((out / "data/catalog/current.json").read_text())
    assert current["version"] == (FIXTURE / "current").resolve().name
    for name, f in current["files"].items():
        local = out / f["url"].split("://", 1)[1].split("/", 1)[1]
        assert hashlib.sha256(local.read_bytes()).hexdigest() == f["sha256"], name
    for v in (FIXTURE / "versions").iterdir():
        assert (out / "data/catalog" / v.name / "catalog.sqlite").is_file()
        assert (out / "data/catalog" / v.name / "SHA256SUMS").is_file()


def test_only_the_beta_asks_not_to_be_indexed(site, tmp_path):
    import shutil

    import yaml
    root = tmp_path / "root"
    shutil.copytree(Path(__file__).parent.parent, root, ignore=shutil.ignore_patterns(".*", "_site", "tests"))
    settings = root / "data" / "site.yaml"
    data = yaml.safe_load(settings.read_text())
    for beta in (True, False):
        settings.write_text(yaml.safe_dump({**data, "beta": beta}))
        out = tmp_path / f"beta-{beta}"
        build(FIXTURE, out, root=root)
        for page in ("index.html", "data/index.html", "legal/terms/index.html"):
            assert ('name="robots" content="noindex"' in (out / page).read_text()) is beta, (page, beta)
