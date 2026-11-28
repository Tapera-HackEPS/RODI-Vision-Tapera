"""`rodi-score` command line: images/text in, one JSON per element out."""
from __future__ import annotations

import argparse
import sys
from collections import Counter
from datetime import date
from pathlib import Path

from rodi_core.contract.v1 import write_envelope
from rodi_core.tyre.decode import parse_sidewall_text

from rodi_score.io import iter_l1_inputs, run_safely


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


def _run_l1(in_dir: Path, out_dir: Path, today: date) -> int:
    counts: Counter[str] = Counter()
    for eid, text in iter_l1_inputs(in_dir):
        env = run_safely(eid, lambda t=text: parse_sidewall_text(t, today), level=1, engine="regex")
        try:
            write_envelope(env, out_dir)
        except ValueError as e:
            # Unsafe element id: skipped (cannot be written under that name).
            print(f"warning: unsafe element id skipped: {e}", file=sys.stderr)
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
