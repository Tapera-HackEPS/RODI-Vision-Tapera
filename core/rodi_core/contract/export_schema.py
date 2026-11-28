"""Write JSON Schemas for the three level envelopes to docs/contract/."""
from __future__ import annotations

import json
from pathlib import Path

from .v1 import Envelope, L1Result, L2Result, L3Result

OUT_DIR = Path(__file__).resolve().parents[3] / "docs" / "contract"


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for name, model in (("l1", L1Result), ("l2", L2Result), ("l3", L3Result)):
        schema = Envelope[model].model_json_schema(by_alias=True)
        (OUT_DIR / f"{name}.json").write_text(json.dumps(schema, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {OUT_DIR / f'{name}.json'}")


if __name__ == "__main__":
    main()
