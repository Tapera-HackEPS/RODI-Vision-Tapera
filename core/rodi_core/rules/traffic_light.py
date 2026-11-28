"""Tread-depth traffic light (deterministic)."""
from __future__ import annotations

import math

from rodi_core.contract.v1 import TrafficLight


def traffic_light(mm: float) -> TrafficLight:
    """Light for a depth in mm. Raises ValueError on NaN/inf: a missing
    measurement must be ``None`` upstream, never silently "OK"."""
    if not math.isfinite(mm):
        raise ValueError(f"traffic_light needs a finite depth, got {mm!r}")
    if mm < 1.6:
        return "ILLEGAL"
    if mm < 3.0:
        return "REPLACE"
    if mm < 4.0:
        return "PLAN"
    return "OK"
