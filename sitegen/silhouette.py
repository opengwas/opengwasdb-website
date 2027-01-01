"""An Analysis's Manhattan silhouette, as an SVG.

The catalogue holds one byte for each slice of the genome: the height of the strongest association there
(opengwasdb-stores, `analysis_catalog.silhouettes`). Its `silhouette_layout` says how many slices each
chromosome has and what a height means. 0 is a slice with nothing below the threshold, or nothing held, so it
is left blank rather than drawn as a weak association.
"""
import math
import zlib

from .fmt import join_and

WIDTH = 2      # of a slice
HEIGHT = 100
LINE = 5e-8


def svg(blob: bytes | None, layout: dict | None) -> str | None:
    """The drawing, or None where there is nothing to draw."""
    if not blob or not layout:
        return None
    bins = zlib.decompress(blob)
    slices = [n for _, n in layout["chromosomes"]]
    if len(bins) != sum(slices):
        raise ValueError(f"a silhouette of {len(bins)} slices, where the layout has {sum(slices)}")
    if not any(bins):
        return None
    line = -math.log10(LINE)
    # At least room for the line, so an Analysis with no strong hits looks like one.
    top = max(line * 1.6, max(bins) / layout["steps"] * 1.04)
    paths, past, start = ["", ""], [], 0
    for chromosome, n in enumerate(slices):
        if max(bins[start:start + n]) >= round(line * layout["steps"]):
            past.append(layout["chromosomes"][chromosome][0])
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
    width = sum(slices) * WIDTH
    label = "Manhattan plot outline. " + (
        f"Peaks reach the line on chromosome{'s' if len(past) > 1 else ''} {join_and(past)}." if past
        else "No peak reaches the line.")
    return (f'<svg class="silhouette" viewBox="0 0 {width} {HEIGHT}" preserveAspectRatio="none" role="img" aria-label="{label}">'
            f'<path d="{paths[0]}"/><path class="even" d="{paths[1]}"/>'
            f'<path class="line" d="M0 {HEIGHT - line / top * HEIGHT:.1f}H{width}"/></svg>')
