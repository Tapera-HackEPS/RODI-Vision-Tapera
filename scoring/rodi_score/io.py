"""Input readers and the crash barrier for the scoring CLI."""
from __future__ import annotations

import csv
import json
import sys
from collections.abc import Callable, Iterator
from pathlib import Path

from rodi_core.contract.v1 import Envelope


def _warn(msg: str) -> None:
    print(f"warning: {msg}", file=sys.stderr)


def iter_l1_inputs(directory: Path) -> Iterator[tuple[str, str]]:
    """Yield (element_id, text) from *.txt (stem = id), *.csv (id,text) and *.jsonl."""
    directory = Path(directory)
    for path in sorted(directory.iterdir()):
        if not path.is_file():
            continue
        suffix = path.suffix.lower()
        if suffix == ".txt":
            yield path.stem, path.read_text(encoding="utf-8", errors="replace").strip()
        elif suffix == ".csv":
            with path.open(newline="", encoding="utf-8", errors="replace") as fh:
                for n, row in enumerate(csv.DictReader(fh), start=2):
                    eid = (row.get("id") or "").strip()
                    if not eid:
                        _warn(f"{path.name} line {n}: missing id, skipped")
                        continue
                    yield eid, row.get("text") or ""
        elif suffix == ".jsonl":
            with path.open(encoding="utf-8", errors="replace") as fh:
                for n, line in enumerate(fh, start=1):
                    if not line.strip():
                        continue
                    try:
                        obj = json.loads(line)
                        eid, text = str(obj["id"]), obj.get("text") or ""
                    except (ValueError, KeyError, TypeError, AttributeError):
                        _warn(f"{path.name} line {n}: invalid record, skipped")
                        continue
                    yield eid, str(text)


def run_safely(
    element_id: str, fn: Callable[[], Envelope], level: int = 1, engine: str = "none"
) -> Envelope:
    """Run `fn`; any exception becomes a failed envelope instead of a crash."""
    try:
        return fn().model_copy(update={"element_id": element_id})
    except Exception as e:  # noqa: BLE001 - the CLI must never crash on bad input
        return Envelope(
            level=level,
            element_id=element_id,
            status="failed",
            result=None,
            confidence=0.0,
            warnings=[f"internal_error: {type(e).__name__}"],
            engine=engine,
            processing_ms=0,
        )
