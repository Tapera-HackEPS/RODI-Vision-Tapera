"""Level 5 check: run the video pipeline on walkaround videos and compare with annotated sheets.

    uv run python -m rodi_score.eval_l5 --videos DIR --truth truth.json [--allow-external-ai]

truth.json: {"car.mp4": [{"zones": ["rear_bumper", "tailgate"], "note": "..."}, ...]}; a row is
found when any detection is in one of its zones. The provider comes from the core settings
(PROVIDER, ALLOW_EXTERNAL_AI): the videos only leave the machine if that is explicitly allowed.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def score_video(truth: list[dict], found: list[str]) -> dict:
    """Zone-level recall and precision for one video."""
    missed = [row["zones"] for row in truth if not set(row["zones"]) & set(found)]
    all_truth = {z for row in truth for z in row["zones"]}
    extra = [z for z in found if z not in all_truth]
    return {"truth": len(truth), "hits": len(truth) - len(missed), "detections": len(found),
            "false_positives": len(extra), "missed": missed, "extra": extra}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--videos", type=Path, required=True)
    ap.add_argument("--truth", type=Path, required=True)
    ap.add_argument("--allow-external-ai", action="store_true", help="send the frames to the configured provider")
    a = ap.parse_args(argv)

    from rodi_core.ai.provider import get_provider
    from rodi_core.config import Settings
    from rodi_core.damage.video import detect_video_damage, extract_keyframes

    settings = Settings(allow_external_ai=a.allow_external_ai) if a.allow_external_ai else Settings()
    provider = get_provider(settings)
    truth = json.loads(a.truth.read_text())
    tot = {"truth": 0, "hits": 0, "detections": 0, "false_positives": 0}
    for name, rows in truth.items():
        dmg, warnings = detect_video_damage(extract_keyframes(a.videos / name), provider)
        if warnings == ["external AI disabled"]:
            print("external AI disabled: set PROVIDER=gemini and pass --allow-external-ai", file=sys.stderr)
            return 2
        s = score_video(rows, [d.zone for d in dmg])
        for k in tot:
            tot[k] += s[k]
        print(f"{name}: {s['hits']}/{s['truth']} found, {s['false_positives']} extra of {s['detections']}")
        for d in dmg:
            print(f"   {d.t0:5.1f}-{d.t1:5.1f}s  {d.zone:20s} {d.type:12s} {d.confidence or '-':5s} {d.description or ''}")
        if s["missed"]:
            print(f"   missed: {s['missed']}")
        for w in warnings:
            print(f"   warning: {w}")
    rec = tot["hits"] / tot["truth"] if tot["truth"] else 0
    prec = 1 - tot["false_positives"] / tot["detections"] if tot["detections"] else 0
    print(f"TOTAL recall {rec:.0%} ({tot['hits']}/{tot['truth']}), precision {prec:.0%}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
