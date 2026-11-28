"""`rodi-score` command line: images/text in, one JSON per element out."""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import date
from pathlib import Path

from rodi_core.contract.v1 import Envelope, write_envelope
from rodi_core.tyre.decode import parse_sidewall_text

from rodi_score.io import iter_l1_inputs, run_safely, safe_filename


def _iso_date(s: str) -> date:
    try:
        return date.fromisoformat(s)
    except ValueError as e:
        raise argparse.ArgumentTypeError(f"invalid date {s!r}, expected YYYY-MM-DD") from e


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="rodi-score")
    sub = p.add_subparsers(dest="level", required=True)
    for name in ("l1", "l2", "l3"):
        sp = sub.add_parser(name)
        sp.add_argument("--in", dest="in_dir", type=Path, required=True)
        sp.add_argument("--out", dest="out_dir", type=Path, required=True)
        sp.add_argument("--allow-external-ai", action="store_true")
        sp.add_argument("--calib", type=Path, default=None)
        sp.add_argument("--today", type=_iso_date, default=None)
    return p


def _write_sanitised(env: Envelope, safe: str, out_dir: Path) -> None:
    """Write under a sanitised filename while keeping the original element_id."""
    warned = env.model_copy(
        update={
            "element_id": safe,
            "warnings": [*env.warnings, f"element_id sanitised for filename: {safe}"],
        }
    )
    path = write_envelope(warned, out_dir)
    data = json.loads(path.read_text(encoding="utf-8"))
    data["element_id"] = env.element_id
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def _run_l1(in_dir: Path, out_dir: Path, today: date) -> int:
    counts: Counter[str] = Counter()
    for eid, text in iter_l1_inputs(in_dir):
        env = run_safely(eid, lambda t=text: parse_sidewall_text(t, today), level=1, engine="regex")
        try:
            safe = safe_filename(eid)
            if safe == eid:
                write_envelope(env, out_dir)
            else:
                _write_sanitised(env, safe, out_dir)
        except (ValueError, OSError) as e:
            print(f"warning: could not write element {safe_filename(eid)!r}: {e}", file=sys.stderr)
            counts["failed"] += 1
            continue
        counts[env.status] += 1
    print(
        f"{sum(counts.values())} elements: ok={counts['ok']}, "
        f"partial={counts['partial']}, failed={counts['failed']}",
        file=sys.stderr,
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    if args.level != "l1":
        print(f"{args.level}: not implemented", file=sys.stderr)
        return 1
    if not args.in_dir.is_dir():
        print(f"error: input directory not found: {args.in_dir}", file=sys.stderr)
        return 1
    try:
        return _run_l1(args.in_dir, args.out_dir, args.today or date.today())
    except OSError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
