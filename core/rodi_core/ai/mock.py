from __future__ import annotations

import json
from importlib import resources


def _load(name: str) -> dict:
    # Packaged inside rodi_core so wheels and Docker images ship the defaults.
    res = resources.files("rodi_core.ai").joinpath("fixtures", name)
    return json.loads(res.read_text(encoding="utf-8"))


class MockProvider:
    def __init__(self, sidewall: dict | None = None, damage: dict | None = None):
        self._sidewall = sidewall
        self._damage = damage

    def read_sidewall(self, img: bytes) -> dict:
        return dict(self._sidewall) if self._sidewall is not None else _load("sidewall.json")

    def detect_damage(self, frames: list[bytes], hints: list[str], labels: list[str] | None = None) -> dict:
        return dict(self._damage) if self._damage is not None else _load("damage.json")
