"""Where an Analysis can be looked up on other sites. Each link is made from an identifier, never from a name."""
import re
from pathlib import Path
from urllib.parse import quote

GPMAP = "https://gpmap.opengwas.io/"
GENE = re.compile(r"(ENSG\d{11})(\.\d+)?")
# Every ontology but Orphanet, which has its own site, is read in EMBL-EBI's Ontology Lookup Service.
ONTOLOGY = "https://www.ebi.ac.uk/ols4/ontologies/{ontology}/classes?short_form={prefix}_{term}"
ORPHANET = "https://www.orpha.net/en/disease/detail/{term}"


def source(a: dict) -> dict | None:
    """Its page where it came from: `name` is the site's."""
    id = a["source_analysis_id"] or a["analysis_id"]
    if re.fullmatch(r"GCST\d+", id):
        return {"name": "GWAS Catalog", "url": f"https://www.ebi.ac.uk/gwas/studies/{id}"}
    if m := re.fullmatch(r"finngen-r(\d+)-(.+)", a["analysis_id"]):
        return {"name": f"FinnGen release {m[1]}", "url": f"https://r{m[1]}.finngen.fi/pheno/{quote(m[2], safe='')}"}
    if m := GENE.fullmatch(id):
        return {"name": "Ensembl", "url": f"https://www.ensembl.org/id/{m[1]}"}
    return None


def terms(ids: str) -> list[dict]:
    """Each ontology term in a trait's mapping, which can hold several; `url` is None for an id of another form."""
    out = []
    for id in filter(None, re.split(r"[,|\s]+", ids or "")):
        m = re.fullmatch(r"([A-Za-z]+):(\w+)", id)
        form = ORPHANET if m and m[1] == "Orphanet" else ONTOLOGY
        out.append({"id": id, "url": m and form.format(ontology=m[1].lower(), prefix=m[1], term=m[2])})
    return out


class GPMap:
    """The studies and genes the Genotype-Phenotype Map has a page for, from data/gpmap.tsv."""

    def __init__(self, root: Path):
        rows = (line.split("\t") for line in (Path(root) / "data" / "gpmap.tsv").read_text().splitlines()[1:])
        self.pages = {ours: theirs for ours, theirs in rows}

    def link(self, a: dict) -> dict | None:
        """Its page there; `gene` says that it is the gene's page and not the study's."""
        gene = GENE.fullmatch(a["analysis_id"])
        page = self.pages.get(gene[1] if gene else a["analysis_id"])
        return page and {"url": f"{GPMAP}{'gene' if gene else 'trait'}.html?id={quote(page, safe='')}", "gene": bool(gene)}
