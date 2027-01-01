"""How well an Analysis's imputed variants are predicted, by allele frequency, as an SVG.

The catalogue has a row for each band of the reference panel's minor allele frequency (opengwasdb-stores,
`analysis_catalog.imputation`): the mean r2_pred, and its percentiles. Bands are near-equal steps of the
logarithm of the frequency, so they are drawn equally wide. Places across are percentages, so the drawing
fits any width while its text keeps its size.
"""
FEWEST = 100            # variants; a band with fewer is left out, as its percentiles say little
TOP, PLOT, BOTTOM = 10, 200, 24
LEFT = 9                # per cent of the width, for the scale


def percent(maf: float) -> str:
    return f"{100 * maf:g}"


def bands(rows: list[dict]) -> list[dict]:
    """The bands to draw, each with its name."""
    return [{**r, "name": f"{percent(r['maf_from'])}–{percent(r['maf_to'])}%" if r["maf_from"] else f"Below {percent(r['maf_to'])}%"}
            for r in rows if r["n"] >= FEWEST]


def svg(drawn: list[dict], starts: list[float]) -> str | None:
    """The plot of what `bands` gave, or None where that is nothing. `starts` is where every band the catalogue
    has starts, so that one left out between two that are drawn keeps its place."""
    if not drawn:
        return None
    first, last = drawn[0], drawn[-1]
    label = f"Mean predicted r² by minor allele frequency: {first['r2_mean']:.2f} at {first['name'].lower()}"
    if last is not first:
        label += f", and {last['r2_mean']:.2f} at {last['name'].lower()}"
    y = lambda r2: f"{TOP + (1 - r2) * PLOT:.1f}"
    held = {r["maf_from"]: r for r in drawn}
    slots = [held.get(s, {"maf_from": s}) for s in starts if first["maf_from"] <= s <= last["maf_from"]]
    bottom, step = TOP + PLOT, (100 - LEFT - 2) / len(slots)
    parts = [f'<svg class="quality" width="100%" height="{bottom + BOTTOM}" role="img" aria-label="{label}.">']
    for tick in (0, 0.2, 0.4, 0.6, 0.8, 1):
        parts.append(f'<line class="grid" x1="{LEFT}%" x2="100%" y1="{y(tick)}" y2="{y(tick)}"/>'
                     f'<text class="scale" x="{LEFT - 2}%" y="{y(tick)}" dy="0.32em">{tick:g}</text>')
    for i, maf in enumerate([s["maf_from"] for s in slots] + [last["maf_to"]]):
        parts.append(f'<text class="edge" x="{LEFT + i * step:.2f}%" y="{bottom + 18}">{percent(maf)}</text>')
    for i, r in enumerate(slots):
        if "n" not in r:
            continue
        x = f"{LEFT + (i + 0.5) * step:.2f}%"
        box = max(2, (r["r2_p75"] - r["r2_p25"]) * PLOT)
        parts.append(
            f'<g><title>{r["name"]}: mean {r["r2_mean"]:.2f}, {r["n"]:,} variants</title>'
            f'<line class="whisker" x1="{x}" x2="{x}" y1="{y(r["r2_p95"])}" y2="{y(r["r2_p5"])}"/>'
            f'<rect class="box" x="{x}" y="{y(r["r2_p75"])}" width="18" height="{box:.1f}" rx="2" transform="translate(-9)"/>'
            f'<circle class="mean" cx="{x}" cy="{y(r["r2_mean"])}" r="4"/></g>')
    return "".join(parts) + "</svg>"
