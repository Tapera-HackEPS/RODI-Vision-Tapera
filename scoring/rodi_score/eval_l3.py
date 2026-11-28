"""L3 accuracy against depth-gauge readings, and calibration fitting.

    uv run python -m rodi_score.eval_l3 --pred OUT_DIR --gauge gauge.csv [--fit --out calibration.json]

``--pred`` holds the L3 envelopes written by ``rodi-score l3``. ``--gauge`` is
a CSV with columns ``element_id,zone,gauge_mm`` (zone: inner|centre|outer).
Errors are ``pred - gauge`` on the reported (calibrated, rounded) depths. A
gauge row whose prediction is null or absent counts as ``missing`` (coverage),
not in the error statistics.

``--fit`` refits ``gauge ~ a*raw + b`` on the RAW depths (``raw_depth_mm`` in
the envelope; for envelopes without it the stored calibration is inverted,
``(d - b) / a``) and writes ``{id, a, b}`` to ``--out``. Zones listed in
``borrowed_zones`` (a neighbour's groove, R23) are left out of the fit but
still count in the reported errors, because that is what gets graded.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from pathlib import Path

from rodi_core.tread.calibrate import fit_calibration

ZONES = ("inner", "centre", "outer")


def summarise(errors: list[float]) -> dict[str, float]:
    n = len(errors)
    if n == 0:
        return {"n": 0, "mae": math.nan, "bias": math.nan, "max": math.nan, "within_0_5": math.nan,
                "within_1_0": math.nan}
    a = [abs(e) for e in errors]
    return {
        "n": n,
        "mae": sum(a) / n,
        "bias": sum(errors) / n,
        "max": max(a),
        "within_0_5": 100.0 * sum(x <= 0.5 + 1e-9 for x in a) / n,
        "within_1_0": 100.0 * sum(x <= 1.0 + 1e-9 for x in a) / n,
    }


def _load_preds(pred_dir: Path) -> dict[str, dict]:
    preds: dict[str, dict] = {}
    for p in sorted(pred_dir.glob("*.json")):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as e:
            print(f"warning: {p.name}: unreadable ({e}), skipped", file=sys.stderr)
            continue
        if not isinstance(d, dict) or d.get("level") != 3:
            continue
        preds[str(d.get("element_id") or p.stem)] = d.get("result") or {}
    return preds


def _raw_for(result: dict, zone: str) -> float | None:
    raw = (result.get("raw_depth_mm") or {}).get(zone)
    if raw is not None:
        return float(raw)
    d = (result.get("depth_mm") or {}).get(zone)
    if d is None:
        return None
    cal = result.get("calibration") or {}
    a, b = float(cal.get("a", 1.0)), float(cal.get("b", 0.0))
    return (float(d) - b) / a if a > 0 else None


def _fmt(label: str, s: dict, missing: int) -> str:
    if s["n"] == 0:
        return f"{label:<8} n=0 missing={missing}"
    return (f"{label:<8} MAE={s['mae']:.3f} bias={s['bias']:+.3f} max={s['max']:.3f} "
            f"<=0.5mm={s['within_0_5']:.1f}% <=1.0mm={s['within_1_0']:.1f}% n={s['n']} missing={missing}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="eval_l3", description=__doc__.split("\n\n")[0])
    ap.add_argument("--pred", type=Path, required=True, help="directory of L3 envelopes")
    ap.add_argument("--gauge", type=Path, required=True, help="CSV element_id,zone,gauge_mm")
    ap.add_argument("--fit", action="store_true", help="fit a calibration on raw depths")
    ap.add_argument("--out", type=Path, default=None, help="calibration JSON to write (with --fit)")
    args = ap.parse_args(argv)
    if args.fit and args.out is None:
        print("error: --fit needs --out PATH", file=sys.stderr)
        return 2
    if not args.pred.is_dir() or not args.gauge.is_file():
        print("error: --pred must be a directory and --gauge a file", file=sys.stderr)
        return 1

    preds = _load_preds(args.pred)
    errors: dict[str, list[float]] = {z: [] for z in ZONES}
    missing: dict[str, int] = {z: 0 for z in ZONES}
    raw_pairs: tuple[list[float], list[float]] = ([], [])
    with args.gauge.open(newline="", encoding="utf-8-sig") as fh:
        for n, row in enumerate(csv.DictReader(fh), start=2):
            eid = (row.get("element_id") or "").strip()
            zone = (row.get("zone") or "").strip().lower()
            try:
                gauge = float(row.get("gauge_mm") or "")
            except ValueError:
                gauge = math.nan
            if zone not in ZONES or not eid or not math.isfinite(gauge):
                print(f"warning: gauge line {n}: invalid row, skipped", file=sys.stderr)
                continue
            result = preds.get(eid) or {}
            d = (result.get("depth_mm") or {}).get(zone)
            if d is None:
                missing[zone] += 1
                continue
            errors[zone].append(float(d) - gauge)
            if zone in (result.get("borrowed_zones") or []):
                continue  # graded, but not a measurement of this zone: not fitted
            raw = _raw_for(result, zone)
            if raw is not None:
                raw_pairs[0].append(raw)
                raw_pairs[1].append(gauge)

    all_err = [e for z in ZONES for e in errors[z]]
    print("L3 accuracy (pred - gauge, mm)")
    print(_fmt("overall", summarise(all_err), sum(missing.values())))
    for z in ZONES:
        print(_fmt(z, summarise(errors[z]), missing[z]))

    if args.fit:
        if not raw_pairs[0]:
            print("error: no (raw, gauge) pairs to fit", file=sys.stderr)
            return 1
        try:
            calib, before, after = fit_calibration(*raw_pairs)
        except ValueError as e:
            print(f"error: {e}", file=sys.stderr)
            return 1
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(calib.model_dump(), indent=2) + "\n", encoding="utf-8")
        print(f"calibration {calib.id}: a={calib.a:.4f} b={calib.b:+.4f} (n={len(raw_pairs[0])}) -> {args.out}")
        print(f"LOO MAE before (identity on raw)={before:.3f} after={after:.3f}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
