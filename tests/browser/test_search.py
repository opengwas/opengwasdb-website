"""The Data page's search, in headless Chromium, against the test catalogue.

Each check compares what the page shows with the same question asked of the
catalogue directly, through Python's SQLite.

    pixi run -e browser install-browser   (once)
    pixi run -e browser test-browser
"""
import functools
import http.server
import re
import sqlite3
import threading
from pathlib import Path

import pytest

sync_api = pytest.importorskip("playwright.sync_api")

from sitegen.build import build  # noqa: E402
from sitegen.serve import Handler  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent.parent
FIXTURE = ROOT / "tests" / "fixtures" / "catalog"
BUSY = ("!document.getElementById('search').hasAttribute('aria-busy') && "
        "!/Counting|Searching|Opening/.test(document.querySelector('[data-status]').textContent)")


def ask(sql, *args):
    db = sqlite3.connect(f"file:{(FIXTURE / 'current' / 'catalog.sqlite').resolve()}?mode=ro", uri=True)
    return db.execute(sql, args).fetchall()


@pytest.fixture(scope="module")
def base(tmp_path_factory):
    out = tmp_path_factory.mktemp("browser") / "_site"
    build(FIXTURE, out)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Handler, directory=str(out)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()


@pytest.fixture(scope="module")
def browser():
    with sync_api.sync_playwright() as p:
        b = p.chromium.launch()
        yield b
        b.close()


@pytest.fixture
def page(browser, base):
    ctx = browser.new_context()
    pg = ctx.new_page()
    pg.errors = []
    pg.on("pageerror", lambda e: pg.errors.append(str(e)))
    pg.base = base
    yield pg
    assert pg.errors == []
    ctx.close()


def shown_ids(pg):
    pg.wait_for_function(BUSY, timeout=30000)
    hrefs = pg.locator("[data-rows] td.an a").evaluate_all("as => as.map(a => a.getAttribute('href'))")
    return [":".join(re.match(r"/data/analyses/([^/]+)/([^/]+)/", h).groups()) for h in hrefs]


def status(pg):
    return pg.inner_text("[data-status]")


def test_first_page_is_in_the_html_and_the_controls_come_alive(page):
    page.goto(page.base + "/data/")
    expected = [r[0] for r in ask("select id from listed_analyses order by sample_size desc, id desc limit 25")]
    assert shown_ids(page) == expected
    assert page.is_enabled("#q")
    (total,) = ask("select count(*) from listed_analyses")[0]
    assert f"{total:,} analyses" in status(page)


def test_next_page_continues_the_listing(page):
    page.goto(page.base + "/data/")
    page.click("[data-next]")
    expected = [r[0] for r in ask("select id from listed_analyses order by sample_size desc, id desc limit 25 offset 25")]
    assert shown_ids(page) == expected
    assert "page=2" in page.url


def test_search_matches_the_full_text_index(page):
    (label,) = ask("select analysis_label from listed_analyses where analysis_label glob '[A-Z][a-z][a-z][a-z]*' limit 1")[0]
    word = re.match(r"[A-Za-z]+", label).group(0)
    page.goto(page.base + "/data/")
    page.fill("#q", word)
    page.press("#q", "Enter")
    expected = {r[0] for r in ask(
        "select a.id from analysis_search s join analyses a on a.rowid = s.rowid "
        "where analysis_search match ? and a.listed = 1", f'"{word}"*')}
    assert expected and set(shown_ids(page)) == expected
    assert f"matching “{word}”" in status(page)


def test_filters_sort_and_counts_agree_with_the_catalogue(page):
    (store,) = ask("select store_id from listed_analyses group by store_id order by store_id limit 1")[0]
    page.goto(page.base + f"/data/?store={store}&sort=name")
    expected = [r[0] for r in ask(
        "select id from listed_analyses where store_id = ? order by analysis_label, id", store)]
    assert shown_ids(page) == expected
    assert f"{len(expected):,} analys" in status(page)
    # The other filters' options count only within this Store.
    (n_eur,) = ask("select count(*) from listed_analyses where store_id = ? and ancestry_category = 'EUR'", store)[0]
    option = page.locator("select[name=ancestry] option[value=EUR]").inner_text()
    assert option.endswith(f"({n_eur:,})")


def test_impossible_combinations_say_so(page):
    page.goto(page.base + "/data/?tissue=whole_blood&outcome=binary")
    page.wait_for_function(BUSY)
    assert status(page) == "No analyses match these filters."
    assert shown_ids(page) == []


def test_a_result_leads_to_the_analysis_page(page):
    page.goto(page.base + "/data/")
    (first, *_) = shown_ids(page)
    page.click("[data-rows] tr:first-child td.an a")
    assert page.inner_text(".page-head .lede") == first


def test_a_failed_search_says_so_and_the_next_one_works(page):
    page.goto(page.base + "/data/")
    page.route("**/data/search.json*", lambda r: r.fulfill(status=503, body="<html>"))
    page.click("[data-sort=name]")
    page.wait_for_function(BUSY)
    assert "isn't available" in status(page)
    page.unroute("**/data/search.json*")
    page.reload()
    assert shown_ids(page) == [r[0] for r in ask("select id from listed_analyses order by analysis_label, id limit 25")]


def test_a_page_past_the_end_says_so(page):
    page.goto(page.base + "/data/?page=99999999999")
    assert shown_ids(page) == []
    assert status(page) == "No more analyses."


def test_the_back_button_restores_the_previous_results(page):
    page.goto(page.base + "/data/")
    first = shown_ids(page)
    page.click("[data-sort=name]")
    shown_ids(page)
    page.go_back()
    assert shown_ids(page) == first


def test_a_column_heading_sorts_and_says_so(page):
    page.goto(page.base + "/data/")
    assert page.get_attribute("th:has([data-sort=size])", "aria-sort") == "descending"
    page.click("[data-sort=name]")
    expected = [r[0] for r in ask("select id from listed_analyses order by analysis_label, id limit 25")]
    assert shown_ids(page) == expected
    assert "sort=name" in page.url
    assert page.get_attribute("th:has([data-sort=name])", "aria-sort") == "ascending"
    assert page.get_attribute("th:has([data-sort=size])", "aria-sort") is None


def test_a_search_sorted_by_a_heading_can_go_back_to_best_match(page):
    (label,) = ask("select analysis_label from listed_analyses where analysis_label glob '[A-Z][a-z][a-z][a-z]*' limit 1")[0]
    word = re.match(r"[A-Za-z]+", label).group(0)
    page.goto(page.base + f"/data/?q={word}")
    shown_ids(page)
    assert page.is_hidden("[data-relevance]")
    page.click("[data-sort=size]")
    shown_ids(page)
    assert "largest sample size first" in status(page)
    page.click("[data-relevance]")
    shown_ids(page)
    assert "best match first" in status(page)
    assert page.is_hidden("[data-relevance]")


def test_each_row_has_a_cell_under_each_heading(page):
    page.goto(page.base + "/data/?outcome=binary")
    shown_ids(page)
    headings = page.locator(".results .names th").count()
    cells = page.locator("[data-rows] tr").evaluate_all("rs => rs.map(r => r.cells.length)")
    assert cells and set(cells) == {headings}


def test_without_javascript_the_first_page_still_shows(browser, base):
    ctx = browser.new_context(java_script_enabled=False)
    pg = ctx.new_page()
    pg.goto(base + "/data/")
    assert pg.locator("[data-rows] tr").count() == 25
    assert pg.locator("noscript").count() == 1
    assert not pg.is_enabled("#q")
    headings = pg.locator(".results .names th").count()
    assert set(pg.locator("[data-rows] tr").evaluate_all("rs => rs.map(r => r.cells.length)")) == {headings}
    ctx.close()


# The Data page's tabs

PANELS = ["search", "stores", "ld", "ancestry", "download"]


def visible_panels(pg):
    return [p for p in PANELS if pg.is_visible(f"#{p}")]


def shows(pg, panel):
    """Wait for the tab to switch (it follows the address's #fragment), then list the panels shown."""
    pg.wait_for_function("id => [...document.querySelectorAll('[data-panel]')].every(p => p.hidden === (p.id !== id))", arg=panel)
    return visible_panels(pg)


def test_the_data_page_opens_on_search_and_a_tab_shows_its_panel_alone(page):
    page.goto(page.base + "/data/")
    assert visible_panels(page) == ["search"]
    assert page.get_attribute("[data-tabs] a[href='#search']", "aria-current") == "true"
    page.click("[data-tabs] a[href='#ld']")
    assert shows(page, "ld") == ["ld"]
    assert page.url.endswith("/data/#ld")
    assert page.get_attribute("[data-tabs] a[href='#search']", "aria-current") is None
    page.go_back()
    assert shows(page, "search") == ["search"]


def test_a_link_to_a_tab_opens_it(page):
    page.goto(page.base + "/data/#download")
    assert shows(page, "download") == ["download"]
    page.goto(page.base + "/data/")
    page.click(".page-head a[href='#download']")
    assert shows(page, "download") == ["download"]


def test_the_old_ld_address_opens_the_ld_tab(page):
    page.goto(page.base + "/data/ld/")
    page.wait_for_url("**/data/#ld")
    assert shows(page, "ld") == ["ld"]


def test_without_javascript_every_panel_shows(browser, base):
    ctx = browser.new_context(java_script_enabled=False)
    pg = ctx.new_page()
    pg.goto(base + "/data/")
    assert visible_panels(pg) == PANELS
    ctx.close()
