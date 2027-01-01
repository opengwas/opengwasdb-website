"""An Analysis's Manhattan silhouette, as an SVG.

The catalogue holds one byte for each slice of the genome: the height of the strongest association there
(opengwasdb-stores, `analysis_catalog.silhouettes`). Its `silhouette_layout` says how many slices each
chromosome has and what a height means. 0 is a slice with nothing below the threshold, or nothing held, so it
is left blank rather than drawn as a weak association. A second byte counts the slice's clumped hits: a bar
with any is marked with one dot, unless most bars would be.
"""
import math
import zlib

from .fmt import join_and

WIDTH = 2      # of a slice
HEIGHT = 100
LINE = 5e-8


def svg(held: tuple[bytes, bytes] | None, layout: dict | None) -> tuple[str, str] | None:
    """The drawing and how it marks clumped hits ("dots", "most" or ""), or None where there is nothing to draw."""
    if not held or not layout:
        return None
    bins, leads = map(zlib.decompress, held)
    slices = [n for _, n in layout["chromosomes"]]
    if not len(bins) == len(leads) == sum(slices):
        raise ValueError(f"a silhouette of {len(bins)} and {len(leads)} slices, where the layout has {sum(slices)}")
    if not any(bins):
        return None
    line = -math.log10(LINE)
    # At least room for the line, so an Analysis with no strong hits looks like one.
    top = max(line * 1.6, max(bins) / layout["steps"] * 1.04)
    paths, past, clumped, start = ["", ""], [], [], 0
    for chromosome, n in enumerate(slices):
        if max(bins[start:start + n]) / layout["steps"] >= line:
            past.append(layout["chromosomes"][chromosome][0])
        if any(leads[start:start + n]):
            clumped.append(layout["chromosomes"][chromosome][0])
        at = start
        while at < start + n:
            end = at
            while end < start + n and bins[end] == bins[at]:
                end += 1
            if bins[at]:
                y = HEIGHT - bins[at] / layout["steps"] / top * HEIGHT
                paths[chromosome % 2] += f"M{at * WIDTH} {HEIGHT}V{y:.1f}H{end * WIDTH}V{HEIGHT}Z"
            at = end
        start += n
    marked = sum(map(bool, leads))
    marks = "most" if marked > len(leads) / 2 else "dots" if marked else ""
    # Lines of no length, which a round cap and a stroke that does not scale make into dots.
    dots = "".join(f"M{at * WIDTH + WIDTH / 2:g} {HEIGHT - bins[at] / layout['steps'] / top * HEIGHT:.1f}h0"
                   for at, n in enumerate(leads) if n and marks == "dots")
    width = sum(slices) * WIDTH
    label = "Manhattan plot outline. " + (
        f"Peaks reach the line on chromosome{'s' if len(past) > 1 else ''} {join_and(past)}." if past
        else "No peak reaches the line.")
    if clumped:
        label += f" Clumped hits are on chromosome{'s' if len(clumped) > 1 else ''} {join_and(clumped)}."
    drawing = (f'<svg class="silhouette" viewBox="0 0 {width} {HEIGHT}" preserveAspectRatio="none" role="img" aria-label="{label}">'
               f'<path d="{paths[0]}"/><path class="even" d="{paths[1]}"/>'
               f'<path class="line" d="M0 {HEIGHT - line / top * HEIGHT:.1f}H{width}"/>'
               + (f'<path class="lead" d="{dots}"/>' if dots else "") + "</svg>")
    return drawing, marks
