"""L3 zones: map grooves to inner / centre / outer thirds of the tread span."""

from __future__ import annotations

import math
from collections.abc import Sequence

from rodi_core.contract.v1 import Zone
from rodi_core.tread.grooves import Groove

ZONES: tuple[Zone, ...] = ("inner", "centre", "outer")
ORIENTATIONS = ("inner_left", "inner_right", "unknown")
ORIENTATION_WARNING = "orientation unknown: inner/outer may be swapped"


def zones_left_to_right(orientation: str) -> tuple[Zone, Zone, Zone]:
    """Zone of the left, middle and right third (left = smaller card x).
    ``inner_left`` and ``unknown`` put inner on the left."""
    if orientation not in ORIENTATIONS:
        raise ValueError(f"orientation must be one of {ORIENTATIONS}, got {orientation!r}")
    return ("outer", "centre", "inner") if orientation == "inner_right" else ("inner", "centre", "outer")


def assign_zones(
    grooves: Sequence[Groove], span: tuple[float, float], orientation: str = "unknown"
) -> tuple[dict[Zone, float | None], list[str]]:
    """Per-zone depth (mm) and warnings.

    The span is split into thirds; a zone takes the deepest groove whose
    centre falls in its third (centres outside the span go to the nearest end
    third). A third without a groove borrows the groove nearest to its centre,
    with a warning. ``unknown`` orientation reports the left third as inner
    and adds ORIENTATION_WARNING.
    """
    values, _, warnings = _assign_zones_detail(grooves, span, orientation)
    return values, warnings


def _assign_zones_detail(
    grooves: Sequence[Groove], span: tuple[float, float], orientation: str = "unknown"
) -> tuple[dict[Zone, float | None], set[Zone], list[str]]:
    """``assign_zones`` plus the set of zones that borrowed a neighbour's groove."""
    order = zones_left_to_right(orientation)
    out: dict[Zone, float | None] = {z: None for z in ZONES}
    borrowed: set[Zone] = set()
    warnings: list[str] = [ORIENTATION_WARNING] if orientation == "unknown" else []
    xl, xr = span
    gs = [g for g in grooves if math.isfinite(g.x_center_mm) and math.isfinite(g.depth_mm)]
    if not gs or not (math.isfinite(xl) and math.isfinite(xr)) or xr <= xl:
        return out, borrowed, warnings
    w = (xr - xl) / 3
    buckets: list[list[Groove]] = [[], [], []]
    for g in gs:
        buckets[min(2, max(0, int((g.x_center_mm - xl) // w)))].append(g)
    for k, zone in enumerate(order):
        if buckets[k]:
            out[zone] = max(g.depth_mm for g in buckets[k])
        else:
            mid = xl + (k + 0.5) * w
            out[zone] = min(gs, key=lambda g: abs(g.x_center_mm - mid)).depth_mm
            borrowed.add(zone)
            warnings.append(f"no groove in the {zone} third; nearest groove used")
    return out, borrowed, warnings
