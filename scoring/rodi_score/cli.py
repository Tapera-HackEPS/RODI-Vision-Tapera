"""`rodi-score` command line: images/text in, one JSON per element out."""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from collections import Counter
from datetime import date
from pathlib import Path

from rodi_core.contract.v1 import Calibration, Envelope, ImageDiag, L3Result, write_envelope
from rodi_core.ocr import get_ocr_engine, read_sidewall
from rodi_core.tread import fallback
from rodi_core.tread.calibrate import load_calibration
from rodi_core.tread.coin import measure_tread_coin
from rodi_core.tread.measure import measure_tread
from rodi_core.tread.zones import ORIENTATIONS, ZONES
from rodi_core.tyre.decode import parse_sidewall_text

from rodi_score.io import (
    iter_l1_inputs,
    iter_l2_inputs,
    coin_zone,
    iter_l3_inputs,
    load_image,
    run_safely,
    safe_filename,
)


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
        sp.add_argument(
            "--ocr-engine",
            choices=("rapid", "paddle"),
            default=os.environ.get("RODI_OCR_ENGINE", "rapid"),
        )
        sp.add_argument("--calib", type=Path, default=None)
        sp.add_argument("--today", type=_iso_date, default=None)
        if name == "l3":
            sp.add_argument("--orientation", choices=ORIENTATIONS, default="unknown")
            sp.add_argument("--method", choices=("auto", "card", "coin"), default="auto",
                            help="auto: coin when every photo is named by zone, else the card")
            sp.add_argument("--coin-calib", type=Path, default=None)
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


def _failed(eid: str, level: int, reason: str, engine: str) -> Envelope:
    return Envelope(
        level=level,
        element_id=eid,
        status="failed",
        result=None,
        confidence=0.0,
        warnings=[reason],
        engine=engine,
        processing_ms=0,
    )


def _emit(env: Envelope, eid: str, out_dir: Path, counts: Counter[str]) -> None:
    try:
        safe = safe_filename(eid)
        if safe == eid:
            write_envelope(env, out_dir)
        else:
            _write_sanitised(env, safe, out_dir)
    except (ValueError, OSError) as e:
        print(f"warning: could not write element {safe_filename(eid)!r}: {e}", file=sys.stderr)
        counts["failed"] += 1
        return
    counts[env.status] += 1


def _summary(counts: Counter[str]) -> None:
    print(
        f"{sum(counts.values())} elements: ok={counts['ok']}, "
        f"partial={counts['partial']}, failed={counts['failed']}",
        file=sys.stderr,
    )


def _run_l2(
    in_dir: Path, out_dir: Path, today: date, allow_external_ai: bool, ocr_engine: str = "rapid"
) -> int:
    counts: Counter[str] = Counter()
    engines = None  # built once, on the first element with a decodable image
    provider = None
    if allow_external_ai:
        try:
            from rodi_core.ai import get_provider
            from rodi_core.config import Settings

            provider = get_provider(Settings(provider="gemini", allow_external_ai=True))
        except Exception as e:  # noqa: BLE001 - class name only: the message may hold secrets
            print(
                f"warning: external AI unavailable ({type(e).__name__}); continuing without it",
                file=sys.stderr,
            )
            provider = None
    for eid, paths in iter_l2_inputs(in_dir):
        imgs = [im for im in (load_image(p) for p in paths) if im is not None]
        if not imgs:
            env = _failed(eid, 2, "unreadable or corrupt image", "none")
        else:
            if engines is None:
                try:
                    engines = [get_ocr_engine(ocr_engine)]
                except Exception as e:  # noqa: BLE001 - nothing usable: broken environment
                    print(f"error: no OCR engine available: {e}", file=sys.stderr)
                    return 1
            env = run_safely(
                eid,
                lambda i=imgs: read_sidewall(i, engines, provider, today),
                level=2,
                engine=engines[0].name,
            )
            if len(imgs) < len(paths):
                env = env.model_copy(
                    update={"warnings": [*env.warnings, "some images were unreadable and skipped"]}
                )
        _emit(env, eid, out_dir, counts)
    _summary(counts)
    return 0


def _l3_calibration(calib_arg: Path | None, field: str = "calib_path"):
    """--calib, else Settings.<field> (env CALIB_PATH / COIN_CALIB_PATH, infra/.env), else identity.
    Raises ValueError for a missing or invalid file."""
    path = calib_arg
    if path is None:
        try:
            from rodi_core.config import Settings

            path = getattr(Settings(), field)
        except Exception as e:  # noqa: BLE001 - unrelated settings must not block scoring
            print(f"warning: settings unreadable ({type(e).__name__}); using identity calibration",
                  file=sys.stderr)
    return load_calibration(path)


def _measure_l3(shots: list, calib: Calibration, orientation: str, eid: str) -> Envelope[L3Result]:
    """measure_tread, but an internal error still yields an L3Result (R6):
    the all-null fallback, engine "fallback", class name only in the warning."""
    try:
        return measure_tread(shots, calib, orientation, element_id=eid)
    except Exception as e:  # noqa: BLE001 - the CLI must never crash on bad input
        diags = [ImageDiag(file=name, used=False, reject_reason="internal_error") for name, _ in shots]
        return fallback.fallback_envelope(
            diags, calib, orientation, [f"internal_error: {type(e).__name__}"], eid, 0
        )


def _coin_zones(paths: list[Path], method: str) -> list[str] | None:
    """Zones for the coin method, or None to use the card.
    auto: every photo named by zone. coin: zone names, else _1.._3 = inner, centre, outer."""
    named = [coin_zone(p.stem) for p in paths]
    if all(named):
        return named if method in ("auto", "coin") else None
    if method != "coin":
        return None
    if len(paths) > len(ZONES):
        raise ValueError(f"coin method: {len(paths)} unnamed photos, name them by zone (inner/centre/outer)")
    return list(ZONES[: len(paths)])


def _measure_l3_coin(shots: list, zones: list[str], calib: Calibration, eid: str) -> Envelope[L3Result]:
    try:
        return measure_tread_coin([(n, img, z) for (n, img), z in zip(shots, zones)], calib, element_id=eid)
    except Exception as e:  # noqa: BLE001 - the CLI must never crash on bad input
        diags = [ImageDiag(file=name, used=False, reject_reason="internal_error") for name, _ in shots]
        return fallback.fallback_envelope(diags, calib, "unknown", [f"internal_error: {type(e).__name__}"], eid, 0)


def _coin_failed(shots: list, calib: Calibration, eid: str, reason: str) -> Envelope[L3Result]:
    diags = [ImageDiag(file=name, used=False, reject_reason="unnamed_zone") for name, _ in shots]
    return fallback.fallback_envelope(diags, calib, "unknown", [reason], eid, 0)


def _run_l3(in_dir: Path, out_dir: Path, calib_arg: Path | None, orientation: str,
            method: str = "auto", coin_calib_arg: Path | None = None) -> int:
    try:
        calib = _l3_calibration(calib_arg)
        coin_calib = _l3_calibration(coin_calib_arg, "coin_calib_path")
    except ValueError as e:
        print(f"error: calibration: {e}", file=sys.stderr)
        return 1
    counts: Counter[str] = Counter()
    for eid, paths in iter_l3_inputs(in_dir):
        shots = [(p.name, load_image(p)) for p in paths]  # None -> "unreadable" shot
        try:
            zones = _coin_zones(paths, method)
        except ValueError as e:
            _emit(_coin_failed(shots, coin_calib, eid, str(e)), eid, out_dir, counts)
            continue
        if zones is not None:
            job = (lambda s=shots, z=zones, e=eid: _measure_l3_coin(s, z, coin_calib, e))
            engine = "coin-1eur"
        else:
            job = (lambda s=shots, e=eid: _measure_l3(s, calib, orientation, e))
            engine = "aruco-profile"
        env = run_safely(eid, job, level=3, engine=engine)
        _emit(env, eid, out_dir, counts)
    _summary(counts)
    return 0


def _run_l1(in_dir: Path, out_dir: Path, today: date) -> int:
    counts: Counter[str] = Counter()
    for eid, text in iter_l1_inputs(in_dir):
        env = run_safely(eid, lambda t=text: parse_sidewall_text(t, today), level=1, engine="regex")
        _emit(env, eid, out_dir, counts)
    _summary(counts)
    return 0


def _check_out_dir(out_dir: Path) -> str | None:
    """Create ``out_dir`` and prove it is writable (R25); an error message or None."""
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=out_dir, prefix=".rodi-write-probe-"):
            pass
    except OSError as e:
        return f"output directory not writable: {out_dir} ({e.strerror or type(e).__name__})"
    return None


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    if not args.in_dir.is_dir():
        print(f"error: input directory not found: {args.in_dir}", file=sys.stderr)
        return 1
    err = _check_out_dir(args.out_dir)
    if err:
        print(f"error: {err}", file=sys.stderr)
        return 1
    today = args.today or date.today()
    try:
        if args.level == "l3":
            return _run_l3(args.in_dir, args.out_dir, args.calib, args.orientation, args.method, args.coin_calib)
        if args.level == "l2":
            return _run_l2(args.in_dir, args.out_dir, today, args.allow_external_ai, args.ocr_engine)
        return _run_l1(args.in_dir, args.out_dir, today)
    except OSError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
