"""The links from an Analysis to other sites."""
from pathlib import Path

import pytest

from sitegen.links import GPMap, source, terms


def analysis(id, source_id=None):
    return {"analysis_id": id, "source_analysis_id": source_id}


@pytest.mark.parametrize("a, url", [
    (analysis("GCST000998", "GCST000998"), "https://www.ebi.ac.uk/gwas/studies/GCST000998"),
    (analysis("GCST000998"), "https://www.ebi.ac.uk/gwas/studies/GCST000998"),
    (analysis("finngen-r13-AB1_ACTINOMYCOSIS", "AB1_ACTINOMYCOSIS"), "https://r13.finngen.fi/pheno/AB1_ACTINOMYCOSIS"),
    (analysis("ENSG00000203438.1", "ENSG00000203438.1"), "https://www.ensembl.org/id/ENSG00000203438"),
    (analysis("ukb-b-19953", "ukb-b-19953"), None),
    (analysis("ieu-a-100", "ieu-a-100"), None)])
def test_an_analysis_links_to_its_page_at_the_source(a, url):
    assert (source(a) or {}).get("url") == url


def test_each_ontology_term_has_its_own_link():
    ols = "https://www.ebi.ac.uk/ols4/ontologies/"
    assert [t["url"] for t in terms("NCIT:C117245, OBA:2045261")] == [
        f"{ols}ncit/classes?short_form=NCIT_C117245", f"{ols}oba/classes?short_form=OBA_2045261"]
    assert terms("Orphanet:101960")[0]["url"] == "https://www.orpha.net/en/disease/detail/101960"
    assert terms("something else:1/2")[-1] == {"id": "else:1/2", "url": None}
    assert terms(None) == []


def test_gpmap_links_only_to_pages_it_has(tmp_path):
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "gpmap.tsv").write_text(
        "id\tgpmap_id\nENSG00000000460\tFIRRM\nGCST000998\tebi-a-GCST000998\nukb-b-19953\tukb-b-19953\n")
    gpmap = GPMap(tmp_path)
    assert gpmap.link(analysis("GCST000998")) == {"url": "https://gpmap.opengwas.io/trait.html?id=ebi-a-GCST000998", "gene": False}
    assert gpmap.link(analysis("ukb-b-19953"))["url"].endswith("trait.html?id=ukb-b-19953")
    # Its own symbol for the gene, which can be newer than ours.
    assert gpmap.link(analysis("ENSG00000000460.17")) == {"url": "https://gpmap.opengwas.io/gene.html?id=FIRRM", "gene": True}
    assert gpmap.link(analysis("GCST1")) is None


def test_the_committed_list_is_whole():
    pages = GPMap(Path(__file__).parents[1]).pages
    assert len(pages) > 40_000 and all(pages.values())
    assert sum(id.startswith("ENSG") for id in pages) > 10_000 and sum(not id.startswith("ENSG") for id in pages) > 1000
    assert pages["GCST000998"] == "ebi-a-GCST000998" and pages["ENSG00000000419"] == "DPM1"
