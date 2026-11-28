"""Tread-depth traffic light (deterministic)."""
from __future__ import annotations

from rodi_core.contract.v1 import TrafficLight


def traffic_light(mm: float) -> TrafficLight:
    if mm < 1.6:
        return "ILLEGAL"
    if mm < 3.0:
        return "REPLACE"
    if mm < 4.0:
        return "PLAN"
    return "OK"
