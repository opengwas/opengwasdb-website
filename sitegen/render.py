"""What the build and the pages made on request share: settings, templates and Store names."""
import sys
from datetime import datetime, timezone
from pathlib import Path

import jinja2
import yaml
from markupsafe import Markup

from . import content, fmt


def load_data(root: Path) -> dict:
    return {name: yaml.safe_load((root / "data" / f"{name}.yaml").read_text())
            for name in ("site", "home", "how", "stores", "tools", "ld")}


def environment(root: Path, site: dict, assets: dict) -> jinja2.Environment:
    """The templates, with the filters and settings every page uses."""
    env = jinja2.Environment(
        loader=jinja2.FileSystemLoader(root / "templates"),
        autoescape=jinja2.select_autoescape(["html", "xml"]),
        undefined=jinja2.StrictUndefined, trim_blocks=True, lstrip_blocks=True)
    env.filters.update(
        nf=fmt.nf, sig=fmt.sig, fdate=fmt.fdate, isodate=fmt.isodate, fms=fmt.fms, fbytes=fmt.fbytes, fsize=fmt.fsize,
        label=lambda code, kind: fmt.label(kind, code), ancestry=fmt.ancestry, mixture=fmt.mixture,
        corrections=fmt.corrections,
        regions=fmt.regions,
        mhc_only=fmt.mhc_only,
        converted_from=fmt.converted_from,
        recorded=fmt.recorded, nf_rec=lambda v: fmt.recorded(v, fmt.nf),
        bytes_rec=lambda v: fmt.recorded(v, fmt.fbytes), date_rec=lambda v: fmt.recorded(v, fmt.fdate),
        real_rec=lambda v: fmt.recorded(v, repr),
        label_rec=lambda v, kind: fmt.recorded(v, lambda x: fmt.label(kind, x)),
        bp_rec=lambda v: fmt.recorded(v, lambda x: f"{fmt.nf(x)} bp"),
        ancestry_rec=lambda v: fmt.recorded(v, fmt.ancestry),
        md=lambda s: Markup(content.markdown(s)), md_inline=lambda s: Markup(content.markdown_inline(s)))
    env.globals.update(
        site=site,
        asset=lambda path: f"/assets/{path}?v={assets[path]}",
        absolute=lambda url: site["base_url"].rstrip("/") + url,
        now=datetime.now(timezone.utc))
    return env


def name_stores(stores: list[dict], names: dict) -> None:
    """Give each Store the name, source and colour data/stores.yaml has for it."""
    for s in stores:
        n = names["stores"].get(s["id"])
        if n is None:
            print(f"warning: {s['id']} is not in data/stores.yaml; using its catalogue label", file=sys.stderr)
            n = {"title": s["label"], "short": s["label"], "source": "Other"}
        s.update(title=n["title"], short=n["short"], source=n["source"],
                 colour=names["sources"].get(n["source"], "sand"))
