from __future__ import annotations

import json
from pathlib import Path

_FIXTURES = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "mock_ai"


def _load(name: str) -> dict:
    return json.loads((_FIXTURES / name).read_text(encoding="utf-8"))


class MockProvider:
    def __init__(self, sidewall: dict | None = None, damage: dict | None = None):
        self._sidewall = sidewall
        self._damage = damage

    def read_sidewall(self, img: bytes) -> dict:
        return dict(self._sidewall) if self._sidewall is not None else _load("sidewall.json")

    def detect_damage(self, frames: list[bytes], hints: list[str]) -> dict:
        return dict(self._damage) if self._damage is not None else _load("damage.json")
