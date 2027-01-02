"""The pages made on request, asked of a site built from the small test catalogue."""
import json
import re
import shutil
import sqlite3
import zlib
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree

import pytest

from sitegen import app as app_module
from sitegen.app import App, match
from sitegen.build import build
from sitegen.fmt import MIXTURE, mixture, sig
from sitegen.check import check

FIXTURE = Path(__file__).parent / "fixtures" / "catalog"


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    out = tmp_path_factory.mktemp("app") / "_site"
    build(FIXTURE, out)
    return out


@pytest.fixture(scope="module")
def app(site):
    return App(site)


def ask(sql, *args):
    db = sqlite3.connect(f"file:{(FIXTURE / 'current' / 'catalog.sqlite').resolve()}?mode=ro", uri=True)
    return db.execute(sql, args).fetchall()


def get(app, url, method="GET", **headers):
    path, _, query = url.partition("?")
    seen = {}
    environ = {"REQUEST_METHOD": method, "PATH_INFO": path, "QUERY_STRING": query, "wsgi.input": BytesIO(), **headers}
    body = b"".join(app(environ, lambda status, hs: seen.update(status=int(status[:3]), headers=dict(hs))))
    return seen["status"], seen["headers"], body


def found(app, query):
    status, _, body = get(app, "/data/search.json?" + query)
    assert status == 200, body
    r = json.loads(body)
    return [f"{a['store_id']}:{a['analysis_id']}" for a in r["rows"]], r["total"]


def test_every_listed_analysis_has_a_page_and_is_in_the_sitemap(app, site):
    analyses = ask("select store_id, analysis_id from listed_analyses")
    sitemap = (site / "sitemap-1.xml").read_text()
    for store, analysis in analyses:
        status, headers, body = get(app, f"/data/analyses/{store}/{analysis}/")
        assert status == 200 and headers["Content-Type"].startswith("text/html")
        assert f"<code>{store}:{analysis}</code>" in body.decode()
        assert f"/data/analyses/{store}/{analysis}/</loc>" in sitemap
    assert not (site / "data/analyses").exists()


def test_a_page_says_what_its_year_is(app, tmp_path):
    """The year's columns (opengwasdb-stores #424) are optional, and added to a copy of a fixture without them."""
    ids = [r[0] for r in ask("select id from listed_analyses order by id limit 4")]

    def source(app, id):
        body = get(app, f"/data/analyses/{id.replace(':', '/')}/")[2].decode()
        return re.search(r"<h2>Source</h2>.*?</dl>", body, re.S)[0]

    kinds = {"published": "Published", "released": "Released by source", "recorded": "Year given by source"}
    shutil.copytree(FIXTURE, tmp_path / "catalog", symlinks=True)
    with sqlite3.connect(tmp_path / "catalog" / "current" / "catalog.sqlite") as db:
        has = {r[1] for r in db.execute("pragma table_info(analyses)")}
        for column in {"year", "year_kind"} - has:
            db.execute(f"alter table analyses add column {column}")
        db.execute("update analyses set year = null, year_kind = null")
        db.executemany("update analyses set year = 2022, year_kind = ? where id = ?", zip(kinds, ids))
    build(tmp_path / "catalog", tmp_path / "_site")
    dated = App(tmp_path / "_site")
    for id, name in zip(ids, kinds.values()):
        assert f"<dt>{name}</dt><dd>2022</dd>" in source(dated, id)
    assert not any(f"<dt>{name}</dt>" in source(dated, ids[3]) for name in kinds.values())


def test_a_page_shows_its_hit_counts_and_silhouette_when_the_catalogue_has_them(app, tmp_path):
    """Both are newer than the fixture (opengwasdb-stores #424), so they are added to a copy of it."""
    a, b, c, d = [r[0] for r in ask("select id from listed_analyses order by id limit 4")]
    page = lambda app, id: get(app, f"/data/analyses/{id.replace(':', '/')}/")[2].decode()
    layout = {"chromosomes": [["1", 2], ["2", 3]], "steps": 6, "linear_to": 10.0, "threshold": 5e-4}
    shutil.copytree(FIXTURE, tmp_path / "catalog", symlinks=True)
    with sqlite3.connect(tmp_path / "catalog" / "current" / "catalog.sqlite") as db:
        has = {r[1] for r in db.execute("pragma table_info(analyses)")}
        for column in {"n_hits_5e8", "n_hits_5e6", "n_hits_5e4", "n_loci_5e8", "completion_n_imputed_total"} - has:
            db.execute(f"alter table analyses add column {column}")
        db.execute("update analyses set n_hits_5e8 = null")
        db.execute("""update analyses set n_hits_5e8 = 1200, n_hits_5e6 = 3400, n_hits_5e4 = 56000, n_loci_5e8 = 7,
                      completion_n_imputed_total = 8900000 where id = ?""", (a,))
        if "n_observed" not in has:
            db.execute("alter table analyses add column n_observed")
        if "eaf_source" not in has:
            db.execute("alter table analyses add column eaf_source")
        if not any(r[1] == "completion_panel" for r in db.execute("pragma table_info(stores)")):
            db.execute("alter table stores add column completion_panel")
        db.execute("update stores set completion_panel = (select min(ld_id) from ld_resources where kind = 'ld_panel')")
        db.execute("update ld_resources set source_panel = 'Panel A (Store X) and B (ref)' where kind = 'ld_panel'")
        db.execute("update analyses set n_observed = 7600000, original_sd = 23530.3, "
                   "original_sd_method = 'estimated_from_source_maf' where id = ?", (a,))
        db.execute("drop table if exists silhouettes")
        db.execute("create table silhouettes (id text primary key, bins blob not null, leads blob not null)")
        db.execute("insert or replace into catalog_meta values ('silhouette_layout', ?)", (json.dumps(layout),))
        db.executemany("insert into silhouettes values (?, ?, ?)",
                       [(a, zlib.compress(bytes([60, 60, 0, 24, 0])), zlib.compress(bytes([0, 3, 0, 0, 0]))),
                        (b, zlib.compress(bytes(5)), zlib.compress(bytes(5))),
                        (d, zlib.compress(bytes([60] * 5)), zlib.compress(bytes([1, 1, 1, 0, 0])))])
    build(tmp_path / "catalog", tmp_path / "_site")
    new = App(tmp_path / "_site")
    html = page(new, a)
    assert "<dd>7,600,000 " in html and "<dd>8,900,000 " in html and "summary statistics imputation" in html and "7 at p" in html
    assert re.search(r'<a href="/data/ld/OGL-\d+/">Panel A and B</a>', html) and "Imputed variants use the imputation panel's" in html
    assert "<dd>23,500 " in html and "divided by this SD" in html
    assert "<dt>Observed variants</dt>" not in page(new, b)
    assert re.search(r"1,200 at p.*3,400 at p.*56,000 at p", html)
    # Chromosome 1's two equal slices are one bar; chromosome 2's is in the other shade, with gaps either side.
    top = 60 / 6 * 1.04 if 60 / 6 * 1.04 > 7.30103 * 1.6 else 7.30103 * 1.6
    assert f'<path d="M0 100V{100 - 1000 / top:.1f}H4V100Z"/><path class="even" d="M6 100V{100 - 400 / top:.1f}H8V100Z"/>' in html
    # One dot on the second slice, however many clumped hits it has.
    assert f'<path class="lead" d="M3 {100 - 1000 / top:.1f}h0"/></svg>' in html and "Dots: clumped hits" in html
    assert 'class="lead"' not in page(new, d) and "Most parts have a clumped hit" in page(new, d)
    for id in (b, c):  # one with nothing below the threshold, one with no silhouette
        assert "<svg class=\"silhouette\"" not in page(new, id) and "<dt>All hits</dt>" not in page(new, id)
    assert 'aria-label="Manhattan plot outline. Peaks reach the line on chromosome 1. Clumped hits are on chromosome 1."' in html


def test_a_frequency_source_shows_in_a_catalogue_without_counts(tmp_path):
    shutil.copytree(FIXTURE, tmp_path / "catalog", symlinks=True)
    with sqlite3.connect(tmp_path / "catalog" / "current" / "catalog.sqlite") as db:
        has = {r[1] for r in db.execute("pragma table_info(analyses)")}
        for column in ("n_hits_5e8", "completion_n_imputed_total"):
            if column in has:
                db.execute(f"alter table analyses drop column {column}")
        if "eaf_source" not in has:
            db.execute("alter table analyses add column eaf_source")
        ids = [r[0] for r in db.execute("select id from listed_analyses order by id limit 2")]
        db.executemany("update analyses set eaf_source = ? where id = ?", zip(("study", "reference_panel"), ids))
    build(tmp_path / "catalog", tmp_path / "_site")
    new = App(tmp_path / "_site")
    pages = [get(new, f"/data/analyses/{id.replace(':', '/')}/")[2].decode() for id in ids]
    assert "<dd>From the study. Imputed variants use the imputation panel's.</dd>" in pages[0] and "<dd>From a reference panel" in pages[1]


def test_an_sd_has_three_significant_figures():
    assert [sig(x) for x in (0.14831, 0.00389251, 0.99999, 12.813, 23530.3)] == ["0.148", "0.00389", "1.00", "12.8", "23,500"]


def test_an_sd_far_from_one_contradicts_an_original_scale_in_sd_units(tmp_path):
    shutil.copytree(FIXTURE, tmp_path / "catalog", symlinks=True)
    cases = ((0.49, "estimated_from_source_maf", "sd", "Not recorded"), (12.8, "source_provided", "sd", "Not recorded"),
             (0.5, "estimated_from_source_maf", "sd", "Standard deviation units"),
             (2, "estimated_from_reference_maf", "sd", "Standard deviation units"),
             (12.8, "declared_standardised", "sd", "Standard deviation units"),
             (None, "estimated_from_source_maf", "sd", "Standard deviation units"),
             (12.8, "estimated_from_source_maf", "metres", "Metres"))
    with sqlite3.connect(tmp_path / "catalog" / "current" / "catalog.sqlite") as db:
        ((id,),) = db.execute("select id from listed_analyses limit 1")
    for n, (sd, method, scale, shown) in enumerate(cases):
        with sqlite3.connect(tmp_path / "catalog" / "current" / "catalog.sqlite") as db:
            db.execute("update analyses set original_sd = ?, original_sd_method = ?, original_effect_scale = ? where id = ?",
                       (sd, method, scale, id))
        build(tmp_path / "catalog", tmp_path / f"_site{n}")
        html = get(App(tmp_path / f"_site{n}"), f"/data/analyses/{id.replace(':', '/')}/")[2].decode()
        assert f"<dt>Original scale</dt><dd>{shown}</dd>" in html, (sd, method, scale)


def test_an_ancestry_breakdown_shows_when_the_catalogue_has_one(tmp_path, app):
    shutil.copytree(FIXTURE, tmp_path / "catalog", symlinks=True)
    shares = {"AFR": 0.8074, "AMR": 0.0027, "EAS": 0.0, "EUR": 0.1535, "MID": 0.0, "NAF": 0.0264, "SAS": 0.0100}
    with sqlite3.connect(tmp_path / "catalog" / "current" / "catalog.sqlite") as db:
        have = {r[1] for r in db.execute("pragma table_info(analyses)")}
        for code in shares:
            if f"ancestry_prop_{code}" not in have:
                db.execute(f"alter table analyses add column ancestry_prop_{code}")
        ids = [r[0] for r in db.execute("select id from listed_analyses order by id limit 2")]
        db.execute("update analyses set " + ", ".join(f"ancestry_prop_{c} = {v}" for c, v in shares.items()) + " where id = ?", ids[:1])
        db.execute("update analyses set " + ", ".join(f"ancestry_prop_{c} = null" for c in shares) + " where id = ?", ids[1:])
    build(tmp_path / "catalog", tmp_path / "_site")
    new = App(tmp_path / "_site")
    pages = [get(new, f"/data/analyses/{id.replace(':', '/')}/")[2].decode() for id in ids]
    assert re.findall(r'aria-hidden="true"></span>([A-Z][^<]+%)</li>', pages[0]) == [
        "African 81%", "European 15%", "North African 3%", "South Asian 1%"]
    assert "Ancestry breakdown" not in pages[1]


def test_pages_link_to_what_their_layout_means(app, site):
    rows = ask("select s.layout, s.store_id, min(a.analysis_id) from stores s join listed_analyses a using (store_id) group by s.store_id")
    help_page = (site / "data" / "analysis-pages" / "index.html").read_text()
    assert 'id="layout"' in help_page and {layout for layout, _, _ in rows} == {"dense", "ragged", "hybrid"}
    for layout, store, analysis in rows:
        assert f"<strong>{layout.capitalize()}:</strong>" in help_page
        said = (f'<dt>Layout</dt><dd>{layout.capitalize()}<p class="dd-note">'
                f'<a href="/data/analysis-pages/#layout">What {layout} means</a></p></dd>')
        assert said in get(app, f"/data/analyses/{store}/{analysis}/")[2].decode()
        assert said in (site / f"data/stores/{store}/index.html").read_text()


def test_checks_and_corrections_show_when_the_catalogue_has_them(app, site, tmp_path):
    """They are newer than the fixture (opengwasdb-stores #424), so they are added to a copy of it."""
    columns = ("eaf_orientation", "effect_consistency", "effect_consistency_reason", "completion_median_pearson_r",
               "corrections", "lifted_from")
    values = [("passed", "passed", None, 0.926, "reverse_effects correct_sd", "GRCh37"),
              ("unverified", "skipped", "no_source_p_value", None, "a_new_code", None), (None,) * 6,
              ("passed", "passed", None, None, "linear_0_1", None)]
    shutil.copytree(FIXTURE, tmp_path / "catalog", symlinks=True)
    with sqlite3.connect(tmp_path / "catalog" / "current" / "catalog.sqlite") as db:
        has = {r[1] for r in db.execute("pragma table_info(analyses)")}
        for column in columns:
            if column not in has:
                db.execute(f"alter table analyses add column {column}")
        ids = [r[0] for r in db.execute("select id from listed_analyses join stores using (store_id) "
                                        "where completion_state = 'reference_completed' order by id limit 4")]
        db.executemany(f"update analyses set {', '.join(c + ' = ?' for c in columns)} where id = ?",
                       [(*v, id) for v, id in zip(values, ids)])
        db.execute("update analyses set stored_effect_scale = 'log_or', original_effect_scale = 'log_or', "
                   "original_sd = null, original_sd_method = 'binary_trait' where id = ?", ids[3:])
        db.execute("drop table if exists exclusions")
        db.execute("create table exclusions (store_id text, reason text, n_analyses integer)")
        store = ids[0].split(":")[0]
        db.executemany("insert into exclusions values (?, ?, ?)", [
            (store, "mis_scaled_z", 4), (store, "removed_in_increment_0001", 2), (store, "removed_in_increment_0002", 1100)])
    build(tmp_path / "catalog", tmp_path / "_site")
    new = App(tmp_path / "_site")
    section = lambda html: html.split("<h2>Checks</h2>")[1]
    done, unable, blank = (section(get(new, f"/data/analyses/{id.replace(':', '/')}/")[2].decode()) for id in ids[:3])
    assert done.count("Passed") == 2 and "Could not be checked" not in done
    assert "Converted from GRCh37 to GRCh38" in done
    assert "so they were reversed.</p><p>An earlier release divided" in done
    assert "Passed" not in unable and unable.count("Could not be checked") == 2 and "no usable p-values from the study" in unable
    assert "Another correction (a new code)." in unable and "Genome build" not in unable
    assert "Passed" not in blank and blank.count("Not recorded") == 2 and "None recorded" in blank
    # The catalogue's original scale is the one after a conversion, which the page must not call the source's.
    converted = get(new, f"/data/analyses/{ids[3].replace(':', '/')}/")[2].decode()
    assert "<dt>Original scale</dt><dd>Difference in risk, from a linear model" in converted
    assert "<dt>Rescaling</dt><dd>Converted to log odds ratios per allele</dd>" in converted and "<dd>None</dd>" not in converted
    page = (tmp_path / "_site" / f"data/stores/{store}/index.html").read_text()
    assert "1,106 GWASs are not in this release" in page
    assert page.index("Removed after a later review: 1,102") < page.index("Implausible Z-scores: 4")
    # A catalogue from before them says nothing of them.
    if "corrections" not in has:
        assert "<h2>Checks</h2>" not in get(app, f"/data/analyses/{ids[0].replace(':', '/')}/")[2].decode()
        assert "GWASs left out" not in (site / f"data/stores/{store}/index.html").read_text()


def test_imputation_quality_is_drawn_by_allele_frequency(app, tmp_path):
    """It is newer than the fixture (opengwasdb-stores #424), so it is added to a copy of it."""
    shutil.copytree(FIXTURE, tmp_path / "catalog", symlinks=True)
    bands = ((0.002, 0.005, 1234, 0.5), (0.005, 0.01, 99, 0.5), (0.02, 0.05, 100, 0.75), (0.05, 0.1, 100, 0.875))
    with sqlite3.connect(tmp_path / "catalog" / "current" / "catalog.sqlite") as db:
        drawn, few = (r[0] for r in db.execute("select id from listed_analyses order by id limit 2"))
        db.execute("drop table if exists imputation_quality")
        db.execute("create table imputation_quality (id, maf_from, maf_to, n, r2_mean, r2_p5, r2_p25, r2_p50, r2_p75, r2_p95)")
        db.executemany("insert into imputation_quality values (?, ?, ?, ?, ?, 0.05, 0.25, 0.5, 0.75, 0.95)",
                       [(drawn, *b) for b in bands] + [(few, 0.01, 0.02, 99, 0.5)])
    build(tmp_path / "catalog", tmp_path / "_site")
    new = App(tmp_path / "_site")
    page = get(new, f"/data/analyses/{drawn.replace(':', '/')}/")[2].decode()
    svg = ElementTree.fromstring(re.search(r'<svg class="quality".*?</svg>', page)[0])
    assert svg.get("aria-label") == ("Mean predicted r² by minor allele frequency: 0.50 at 0.2–0.5%, and 0.88 at 5–10%.")
    assert [g.find("title").text for g in svg.iter("g")] == [
        "0.2–0.5%: mean 0.50, 1,234 variants", "2–5%: mean 0.75, 100 variants", "5–10%: mean 0.88, 100 variants"]
    # The two bands left out keep their places: one has too few variants, and this analysis has none in the other.
    assert [t.text for t in svg.iter("text") if t.get("class") == "edge"] == ["0.2", "0.5", "1", "2", "5", "10"]
    at = [float(c.get("cx")[:-1]) for c in svg.iter("circle")]
    assert at[1] - at[0] == pytest.approx(3 * (at[2] - at[1]), abs=0.02)
    assert "Values may be too high for this reference panel" in page  # no panel recorded
    assert "<h2>Post GWAS summary imputation</h2>" in page
    assert page.count('<th scope="row">') == 3 and "<td class=\"num\">1,234</td>" in page
    assert "Post GWAS summary imputation" not in get(new, f"/data/analyses/{few.replace(':', '/')}/")[2].decode()


def test_gaps_in_coverage_are_named_on_the_page(app, tmp_path):
    """They are newer than the fixture (opengwasdb-stores #424), so they are added to a copy of it."""
    shutil.copytree(FIXTURE, tmp_path / "catalog", symlinks=True)
    gaps = ([("12", 38, 134), ("12", 0, 33), ("2", 214, 243)], [("6", 25, 34)], [("1", s, s + 3) for s in range(0, 70, 10)],
            [], [], [("11", 48, 51)], [], [], [], [])
    uneven = (0, 0, 0, 0, 1, 1, None, 0, 0, 0)  # None was not checked
    checked = (2634,) * 7 + (0, 44, 1800)
    with sqlite3.connect(tmp_path / "catalog" / "current" / "catalog.sqlite") as db:
        has = {r[1] for r in db.execute("pragma table_info(analyses)")}
        for column in ("eaf_orientation", "effect_consistency", "effect_consistency_reason", "corrections", "lifted_from",
                       "completion_n_imputed_total"):
            if column not in has:
                db.execute(f"alter table analyses add column {column}")
        ids = [r[0] for r in db.execute("select id from listed_analyses order by id limit 10")]
        db.execute("update analyses set completion_n_imputed_total = 5 where id = ?", ids[:1])
        db.execute("update analyses set completion_n_imputed_total = null where id = ?", ids[2:3])
        db.execute("drop table if exists coverage")
        db.execute("drop table if exists coverage_gaps")
        db.execute("create table coverage (id, blocks_checked, blocks_in_gaps, uneven)")
        db.execute("create table coverage_gaps (id, chromosome, start_mb, end_mb)")
        for id, found, flag, n in zip(ids, gaps, uneven, checked):
            if flag is not None:
                db.execute("insert into coverage values (?, ?, ?, ?)", (id, n, sum(b - a for _, a, b in found), flag))
            db.executemany("insert into coverage_gaps values (?, ?, ?, ?)", [(id, *g) for g in found])
    build(tmp_path / "catalog", tmp_path / "_site")
    new = App(tmp_path / "_site")
    page = lambda id: get(new, f"/data/analyses/{id.replace(':', '/')}/")[2].decode()
    some, mhc, many, none, sparse, both, unmeasured, nowhere, little, most = map(page, ids)
    said = lambda html: html.split("<dt>Genome coverage</dt><dd>")[1].split("</dd>")[0]
    assert said(some).startswith("Almost no observed variants in chr2: 214–243 Mb; chr12: 0–33 and 38–134 Mb. Finding no association there "
                                 "is not evidence that there is none. Any imputed values there are less certain, and")
    assert said(mhc).startswith("No or almost no observed variants around the MHC (chr6: 25–34 Mb), a region often left out on purpose.")
    assert "in 7 regions, 1% of the genome we checked." in said(many) and "<summary>Show the regions</summary>" in said(many)
    assert "imputed values" not in said(many)
    assert "Passed" in said(none) and "regions" not in said(none)
    assert "Passed" not in said(sparse) and "concentrated in some regions" in said(sparse)
    assert "chr11: 48–51 Mb" in said(both) and "concentrated in some regions" in said(both)
    assert "Genome coverage" not in unmeasured
    for html in (nowhere, little):
        assert "Could not be checked" in said(html) and "too few observed variants to tell in most" in said(html) and "Passed" not in said(html)
    assert "Passed" in said(most) and "In 68% of the regions we look at." in said(most) and "In 100%" not in said(none)


def test_an_analysis_page_links_to_other_sites(app):
    links = {"GCST000998": ["https://www.ebi.ac.uk/gwas/studies/GCST000998", "https://gpmap.opengwas.io/trait.html?id=ebi-a-GCST000998"],
             "ENSG00000000419": ["https://www.ensembl.org/id/ENSG00000000419", "https://gpmap.opengwas.io/gene.html?id=DPM1"],
             "finngen-r13-AB1_AMOEBIASIS": ["https://r13.finngen.fi/pheno/AB1_AMOEBIASIS"],
             "GCST90475091": ["https://www.ebi.ac.uk/gwas/studies/GCST90475091"]}
    for id, urls in links.items():
        (store,), = ask("select store_id from listed_analyses where analysis_id = ?", id)
        page = get(app, f"/data/analyses/{store}/{id}/")[2].decode()
        assert all(f'<a href="{url}">' in page for url in urls), id
        assert ("<dt>Colocalisation</dt>" in page) == (len(urls) == 2), id


def test_every_explanation_an_analysis_page_links_to_is_there(site):
    anchors = set(re.findall(r'm\.meaning\("([^"]+)"', (Path(__file__).parents[1] / "templates" / "analysis.html").read_text()))
    page = (site / "data" / "analysis-pages" / "index.html").read_text()
    assert len(anchors) == 4 and all(f'id="{a}"' in page for a in anchors)


def test_a_breakdown_gathers_the_small_groups():
    def of(**shares):
        return [(g["name"], round(g["share"], 4)) for g in mixture({f"ancestry_prop_{c}": shares.get(c, 0) for c in MIXTURE})]
    assert of(EUR=1.0) == [("European", 1.0)]
    assert of(EUR=0.995, AFR=0.005) == [("European", 0.995)]
    assert of(EUR=0.9960, AFR=0.0040) == [("European", 0.996)]
    assert of(EUR=0.97, AFR=0.0099, AMR=0.0099, EAS=0.0102) == [("European", 0.97), ("East Asian", 0.0102), ("Other", 0.0198)]
    assert mixture({"id": "an older catalogue"}) == []


def test_unknown_addresses_get_the_sites_404_page(app, site):
    ((store, analysis),) = ask("select store_id, analysis_id from listed_analyses limit 1")
    for path in ("/data/analyses/OGS-99999/x/", f"/data/analyses/{store}/nope/", f"/data/analyses/{store}/", "/data/analyses/",
                 f"/data/analyses/{store}/{analysis}/more/", "/data/analyses/%/'/"):
        status, _, body = get(app, path)
        assert (status, body) == (404, (site / "404.html").read_bytes()), path


def test_a_missing_slash_redirects_and_other_methods_are_refused(app):
    ((store, analysis),) = ask("select store_id, analysis_id from listed_analyses limit 1")
    url = f"/data/analyses/{store}/{analysis}/"
    status, headers, _ = get(app, url[:-1])
    assert (status, headers["Location"]) == (301, url)
    assert get(app, url, "POST")[0] == 405
    status, headers, body = get(app, url, "HEAD")
    assert status == 200 and int(headers["Content-Length"]) > 1000 and body == b""


def test_an_unchanged_page_is_not_sent_again(app):
    ((store, analysis),) = ask("select store_id, analysis_id from listed_analyses limit 1")
    url = f"/data/analyses/{store}/{analysis}/"
    etag = get(app, url)[1]["ETag"]
    assert get(app, url, HTTP_IF_NONE_MATCH=etag)[::2] == (304, b"")
    assert get(app, url, HTTP_IF_NONE_MATCH='W/"other"')[0] == 200


def test_every_filter_and_sort_agrees_with_the_catalogue(app):
    orders = {"size": "sample_size desc, id desc", "name": "analysis_label, id"}
    for key, col in app_module.FILTERS.items():
        for (value,) in ask(f"select distinct {col} from listed_analyses"):
            for sort, order in orders.items():
                ids = [r[0] for r in ask(f"select id from listed_analyses where {col} is ? order by {order}", value)]
                assert found(app, f"{key}={'none' if value is None else value}&sort={sort}") == (ids[:25], len(ids))


def test_pages_join_up(app):
    ids = [r[0] for r in ask("select id from listed_analyses order by sample_size desc, id desc")]
    pages = [found(app, f"page={p}")[0] for p in (1, 2, 3, 4)]
    assert sum(pages, []) == ids and pages[3] == []


def test_words_are_searched_with_and_without_filters(app):
    ((label, store),) = ask("select analysis_label, store_id from listed_analyses where analysis_label glob '[A-Z][a-z][a-z][a-z]*' limit 1")
    word = re.match(r"[A-Za-z]+", label).group(0)
    sql = "select a.id from analysis_search s join analyses a on a.rowid = s.rowid where analysis_search match ? and a.listed = 1"
    everywhere = {r[0] for r in ask(sql, f'"{word}"*')}
    in_store = {r[0] for r in ask(sql + " and a.store_id = ?", f'"{word}"*', store)}
    assert everywhere and in_store
    for sort in ("", "&sort=name", "&sort=size", "&sort=relevance"):
        ids, total = found(app, f"q={word}{sort}")
        assert (set(ids), total) == (everywhere, len(everywhere))
        ids, total = found(app, f"q={word}&store={store}{sort}")
        assert (set(ids), total) == (in_store, len(in_store))


def test_nothing_typed_reaches_sqlite_as_syntax(app):
    assert match('a "b" OR c*') == '"a" "b" "OR" "c"*'
    assert match(" -_\"' ") == ""
    for q in ('%22', "NEAR(a+b)", "analysis_label:x", "'; drop table analyses; --", "a%00b", "*", "%F0%9F%A7%AC"):
        assert get(app, f"/data/search.json?q={q}")[0] == 200, q


def test_bad_requests_say_so(app):
    for query in ("page=0", "page=x", "page=-1", "sort=nope", "sort=relevance", "&".join(f"a{i}=1" for i in range(50))):
        status, headers, body = get(app, "/data/search.json?" + query)
        assert status == 400 and json.loads(body)["error"], query
    assert found(app, "tissue=nowhere") == ([], 0)
    assert found(app, "page=99999999999") == ([], 52)


def test_a_search_for_words_is_paged_only_so_far(app, monkeypatch):
    ids, total = found(app, "q=a&page=2")
    assert ids and total > 25
    monkeypatch.setattr(app_module, "MAX_DEPTH", 25)
    assert found(app, "q=a&page=2") == ([], total)
    assert found(app, "page=2")[0]


def test_a_search_that_takes_too_long_is_stopped(app, monkeypatch):
    monkeypatch.setattr(app_module, "QUERY_SECONDS", -1)
    slow = "with recursive n(i) as (select 1 union all select i + 1 from n where i < 10000000) select count(*) from n"
    monkeypatch.setattr(app, "search", lambda params: app.ask(slow, []))
    status, _, body = get(app, "/data/search.json?q=a")
    assert status == 503 and "too long" in json.loads(body)["error"]


def test_the_link_check_covers_pages_made_on_request(site, tmp_path):
    copy = tmp_path / "_site"
    shutil.copytree(site, copy)
    assert check(copy) == []
    template = copy / ".app/templates/analysis.html"
    template.write_text(template.read_text().replace('href="/data/"', 'href="/nowhere/"'))
    assert any("/data/analyses/" in p and "/nowhere/" in p for p in check(copy))
