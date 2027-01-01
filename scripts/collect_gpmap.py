"""Write data/gpmap.tsv: the studies and genes the Genotype-Phenotype Map (GPMap) has a page for.

Makes two requests to GPMap's public API. Re-run it when GPMap adds studies, and
commit the result, so the change shows up in review.

Studies are matched by identifier: GPMap names a GWAS Catalog study `ebi-a-GCST…`,
and other OpenGWAS studies as we do. Studies it has only from exome sequencing
are left out, because they are other analyses than ours. Its own numbers for
studies are not used, because they could change when GPMap is rebuilt.

    pixi run collect-gpmap
"""
import json
import urllib.request
from pathlib import Path

API = "https://gpmap.opengwas.io/api/v1/"
OUT = Path(__file__).resolve().parent.parent / "data" / "gpmap.tsv"


def get(what: str) -> list[dict]:
    with urllib.request.urlopen(API + what, timeout=120) as r:
        return json.load(r)[what]


def main() -> None:
    studies = {t["pipeline_id"].removeprefix("ebi-a-"): t["pipeline_id"] for t in get("traits") if t["variant_type"] == "Common"}
    genes = {g["ensembl_id"]: g["gene"] for g in get("genes") if g["ensembl_id"] and g["gene"]}
    if len(studies) < 1000 or len(genes) < 10_000:
        raise SystemExit(f"GPMap gave only {len(studies)} studies and {len(genes)} genes; data/gpmap.tsv is unchanged")
    OUT.write_text("id\tgpmap_id\n" + "".join(f"{k}\t{v}\n" for k, v in sorted({**studies, **genes}.items())))
    print(f"{OUT}: {len(studies)} studies and {len(genes)} genes")


if __name__ == "__main__":
    main()
