"""The committed docs/contract/*.json must match the contract models.

Regenerate with ``uv run python -m rodi_core.contract.export_schema``.
"""
import json
from pathlib import Path

import pytest

from rodi_core.contract.v1 import Envelope, L1Result, L2Result, L3Result

DOCS = Path(__file__).resolve().parents[2] / "docs" / "contract"


@pytest.mark.parametrize("name, model", [("l1", L1Result), ("l2", L2Result), ("l3", L3Result)])
def test_committed_schema_is_fresh(name, model):
    committed = json.loads((DOCS / f"{name}.json").read_text(encoding="utf-8"))
    assert committed == Envelope[model].model_json_schema(by_alias=True), (
        f"docs/contract/{name}.json is stale: run `uv run python -m rodi_core.contract.export_schema`"
    )
