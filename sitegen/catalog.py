"""Read-only access to the Analysis Catalog.

The catalogue root holds one directory per version and a `current` link:

    <root>/current -> versions/<version>
    <root>/versions/<version>/catalog.sqlite
    <root>/versions/<version>/changes.tsv   (absent for the first version)

Only listed Analyses and the Store Releases that hold them are exposed.
"""
import json
import re
import sqlite3
from pathlib import Path


def _open(path: Path) -> sqlite3.Connection:
    db = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    return db


class Catalog:
    def __init__(self, root: Path):
        self.root = Path(root)
        current = self.root / "current"
        if not current.exists():
            raise FileNotFoundError(f"no Analysis Catalog at {self.root} (expected {current})")
        self.dir = current.resolve()
        self.db = _open(self.dir / "catalog.sqlite")

    @classmethod
    def at(cls, version: Path) -> "Catalog":
        """One version's folder, without the rest of the catalogue root."""
        self = cls.__new__(cls)
        self.root, self.dir = None, Path(version)
        self.db = _open(self.dir / "catalog.sqlite")
        return self

    def _rows(self, sql: str, *args) -> list[dict]:
        return [dict(r) for r in self.db.execute(sql, args)]

    def meta(self) -> dict:
        m = {r["key"]: r["value"] for r in self._rows("select key, value from catalog_meta")}
        return {"version": m["version"], "built_at": m["built_at"]}

    def stores(self) -> list[dict]:
        """Listed Store Releases, with their Analysis counts taken from the listing itself."""
        return self._rows(
            """select s.store_id as id, s.label, s.layout, s.completion_state, s.association_coverage,
                      s.reference_assembly, s.n_variants, s.n_associations, s.store_bytes,
                      s.format_version, s.source_snapshot_id, s.validated_at, count(a.id) as n_analyses
               from stores s join listed_analyses a using (store_id)
               group by s.store_id order by s.store_id""")

    def ld_resources(self) -> list[dict] | None:
        """The LD resources (ld_resources), one row each in the catalogue's order, or None when
        this catalogue has no such table, as one built before opengwasdb-stores#537 doesn't."""
        has = self._rows("select 1 from sqlite_master where type = 'table' and name = 'ld_resources'")
        if not has:
            return None
        return self._rows('select * from ld_resources order by ld_id')

    def store_archives(self) -> dict[str, dict]:
        """Each Store Archive (store_archives) that can be offered, keyed by the OGS or OGL id of the
        Store it holds: a public Store's, and a Store Release's only while it is of the release the
        catalogue lists, so an archive a newer release has replaced is never shown as that release's.
        Empty when this catalogue has no such table, as none built before the archives exist has."""
        has = self._rows("select 1 from sqlite_master where type = 'table' and name = 'store_archives'")
        if not has:
            return {}
        return {r["id"]: r for r in self._rows(
            """select a.* from store_archives a join stores s on s.store_id = a.id
               where s.access_posture = 'public' and s.release_id = a.release_id
               union all
               select a.* from store_archives a join ld_resources l on l.ld_id = a.id
               where l.access_posture = 'public'""")}

    def totals(self) -> dict:
        """`imputed` counts the genome-wide Analyses with imputed associations. One whose
        total isn't recorded counts when its Store is a completed one."""
        counted = any(c["name"] == "completion_n_imputed_total" for c in self._rows("pragma table_info(analyses)"))
        r = self._rows(
            f"""select count(*) as analyses,
                      count(distinct a.store_id) as stores,
                      sum(s.association_coverage = 'gwas') as genome_wide,
                      sum(s.association_coverage = 'gwas' and s.completion_state = 'reference_completed'
                          {'and coalesce(a.completion_n_imputed_total, 1) > 0' if counted else ''}) as imputed
               from listed_analyses a join stores s using (store_id)""")[0]
        return {k: r[k] or 0 for k in r}

    def associations(self) -> dict | None:
        """How many associations were observed and how many imputed, or None unless every analysis has its count."""
        if not any(c["name"] == "n_observed" for c in self._rows("pragma table_info(analyses)")):
            return None
        r = self._rows("""select sum(n_observed) as observed, coalesce(sum(completion_n_imputed_total), 0) as imputed,
                                 sum(n_observed is null or (completion_n_imputed_total is null and completion_state is not 'observed_only')) as unknown
                          from listed_analyses a join stores using (store_id)""")[0]
        return None if r["unknown"] or not r["observed"] else {"observed": r["observed"], "imputed": r["imputed"]}

    def ancestry(self, store_id: str | None = None) -> list[dict]:
        where, args = ("where store_id = ?", (store_id,)) if store_id else ("", ())
        return self._rows(
            f"""select coalesce(ancestry_category, 'unassigned') as code, count(*) as n
                from listed_analyses {where} group by 1 order by n desc""", *args)

    def licences(self, store_id: str) -> list[dict]:
        return self._rows(
            """select license as licence, count(*) as n from listed_analyses
               where store_id = ? group by 1 order by n desc""", store_id)

    def exclusions(self, store_id: str) -> list[dict]:
        """How many studies a Store left out, by reason, most first; none in an older catalogue."""
        if not self._rows("select 1 from sqlite_master where type = 'table' and name = 'exclusions'"):
            return []
        return self._rows(
            """select case when reason like 'removed\\_in\\_increment\\_%' escape '\\' then 'removed_on_review' else reason end as reason,
                      sum(n_analyses) as n
               from exclusions where store_id = ? group by 1 order by n desc, 1""", store_id)

    def analysis(self, id: str) -> dict | None:
        rows = self._rows("select * from listed_analyses where id = ?", id)
        return rows[0] if rows else None

    def silhouette_layout(self) -> dict | None:
        """How to draw the catalogue's silhouettes, or None for a catalogue from before it had any."""
        rows = self._rows("select value from catalog_meta where key = 'silhouette_layout'")
        return json.loads(rows[0]["value"]) if rows else None

    def silhouette(self, id: str) -> tuple[bytes, bytes] | None:
        """Its heights and its clumped hits, a byte of each for every slice, or None when it has none."""
        rows = self._rows("select bins, leads from silhouettes where id = ?", id)
        return (rows[0]["bins"], rows[0]["leads"]) if rows else None

    def imputation_bands(self) -> list[float]:
        """Every edge of a band of allele frequency, or nothing in a catalogue from before it had any."""
        if not self._rows("select 1 from sqlite_master where type = 'table' and name = 'imputation_quality'"):
            return []
        return [r["maf_from"] for r in self._rows("select maf_from from imputation_quality union select maf_to from imputation_quality order by 1")]

    def imputation(self, id: str) -> list[dict]:
        """Its imputed associations by band of allele frequency, rarest first; none where nothing was imputed."""
        return self._rows("select * from imputation_quality where id = ? order by maf_from", id)

    def coverage(self, id: str) -> dict | None:
        """What the check for regions with almost no observed variants found, with its gaps in genomic order; None
        where it was not made, as for cis-only studies, or in a catalogue from before it. `checked` is the share of the
        regions checked in any study that hold enough expected variants to tell in this one."""
        if not self._rows("select 1 from sqlite_master where type = 'table' and name = 'coverage_gaps'"):
            return None
        rows = self._rows("select *, 1.0 * blocks_checked / max(1, (select max(blocks_checked) from coverage)) checked from coverage where id = ?", id)
        return {**rows[0], "gaps": self._rows("select chromosome, start_mb, end_mb from coverage_gaps where id = ? "
                                              "order by cast(chromosome as integer), start_mb", id)} if rows else None

    def completion_panels(self) -> dict[str, dict]:
        """The LD panel each Store's imputed associations came from, by store id; none in an older catalogue.
        `name` is the panel's sources without the ids and citations in brackets."""
        if not any(c["name"] == "completion_panel" for c in self._rows("pragma table_info(stores)")):
            return {}
        rows = self._rows("""select s.store_id, l.ld_id, l.source_panel, l.ancestry from stores s
                             join ld_resources l on l.ld_id = s.completion_panel where l.source_panel is not null""")
        return {r["store_id"]: {"id": r["ld_id"], "name": re.sub(r" \([^)]*\)", "", r["source_panel"]),
                                "ancestry": r["ancestry"]} for r in rows}

    def analysis_ids(self):
        """Every listed Analysis as (store_id, analysis_id), one at a time."""
        return self.db.execute("select store_id, analysis_id from listed_analyses order by id")

    def sample(self, store_id: str, n: int) -> list[str]:
        """About n of a Store's analysis_ids: the first, the last and some evenly between."""
        ids = [r[0] for r in self.db.execute(
            "select analysis_id from listed_analyses where store_id = ? order by id", (store_id,))]
        return sorted({ids[round(i * (len(ids) - 1) / (n - 1))] for i in range(n)}) if ids else []

    def analyses(self, store_id: str | None = None, limit: int | None = None) -> list[dict]:
        where, args = ("where store_id = ?", [store_id]) if store_id else ("", [])
        order = "order by analysis_label collate nocase, id" if store_id else "order by id"
        lim = f"limit {int(limit)}" if limit else ""
        return self._rows(f"select * from listed_analyses {where} {order} {lim}", *args)

    # The columns the Data page filters on, in the order facets() reports them.
    FACETS = ("ancestry_category", "trait_class", "outcome_type", "tissue", "store_id")

    def facets(self) -> list[list]:
        """How many listed Analyses have each combination of filter values.

        The Data page uses these to show exact counts and to choose an index for
        each query without asking the catalogue first. There are only a few
        dozen combinations.
        """
        cols = ", ".join(self.FACETS)
        return [list(r) for r in self.db.execute(
            f"select {cols}, count(*) from listed_analyses group by {cols} order by {cols}")]

    def browse(self, limit: int) -> list[dict]:
        """The first page of the Data page's default listing: largest sample size first."""
        return self._rows(
            """select id, store_id, analysis_id, analysis_label, ancestry_category, sample_size,
                      trait_class, outcome_type, tissue
               from listed_analyses order by sample_size desc, id desc limit ?""", limit)

    def versions(self) -> list[dict]:
        """Every catalogue version, newest first, with what it added, changed and removed per Store."""
        out = []
        for vdir in sorted((self.root / "versions").iterdir()):
            if not (vdir / "catalog.sqlite").exists():
                continue
            vdb = _open(vdir / "catalog.sqlite")
            meta = dict(vdb.execute("select key, value from catalog_meta").fetchall())
            changes = {"added": {}, "changed": {}, "removed": {}}
            first = not (vdir / "changes.tsv").exists()
            if first:
                for sid, n in vdb.execute("select store_id, count(*) from listed_analyses group by 1"):
                    changes["added"][sid] = n
            else:
                for line in (vdir / "changes.tsv").read_text().splitlines()[1:]:
                    analysis, kind = line.split("\t")[:2]
                    bucket = changes[kind]
                    sid = analysis.split(":")[0]
                    bucket[sid] = bucket.get(sid, 0) + 1
            vdb.close()
            out.append({"version": meta["version"], "built_at": meta["built_at"], "first": first, **changes})
        return sorted(out, key=lambda v: v["built_at"], reverse=True)
