"""L3 end to end: several side-profile shots of one tyre -> one L3 envelope.

Per shot (isolated, never fatal): detect card -> quality gate -> rectify ->
profile -> grooves -> profile checks (R17) -> zones. A rejected shot keeps a
``reject_reason`` in its ImageDiag and contributes nothing.

Across shots, per zone: median, drop readings > OUTLIER_MM from it, median of
the rest; spread = MAD of the kept readings. Then calibrate the RAW value,
clamp at 0, round to 0.1 mm. No NaN/inf ever reaches the result.

Verdict (R23, R24): a zone whose every kept reading was borrowed from the
nearest groove (its third had none; grooves under 0.8 mm are invisible) keeps
its value in ``depth_mm`` for grading but is listed in ``borrowed_zones`` and
left out of the verdict. ``traffic_light`` comes from the min of the UNROUNDED
calibrated depths of the other zones (``min_mm`` is that min, rounded), and if
any zone is borrowed it is capped at PLAN with a "check by hand" warning.

Confidence per zone (brief):
``clip(0.4*quality + 0.3*(1 - spread/0.5) + 0.3*min(n,3)/3, 0, 1)``
with n = kept readings. ``quality`` is the mean over kept readings of the
shot quality ``1 - min(1, reproj_mm/0.3) * 0.5`` (reproj_mm = pose RMS in
card mm; 0.3 mm is the gate limit), applied uniformly so one shot is never
rated above two equally good ones. A single shot therefore scores at most
0.4 + 0.3 + 0.1 = 0.8. If every kept reading of a zone was borrowed from the
nearest groove (its third had none), the zone's confidence is halved (R19).
"""

from __future__ import annotations

import math
import statistics
import time
from collections.abc import Sequence
from dataclasses import dataclass, field

import numpy as np

from rodi_core.contract.v1 import Calibration, Envelope, ImageDiag, L3Result, Zone
from rodi_core.rules.traffic_light import traffic_light
from rodi_core.tread import fallback
from rodi_core.tread.calibrate import apply_calibration
from rodi_core.tread.card import CARD
from rodi_core.tread.grooves import find_grooves
from rodi_core.tread.quality import MAX_REPROJ_MM, check_quality, mm_per_px
from rodi_core.tread.rectify import detect_card, rectify
from rodi_core.tread.silhouette import RULER_CLEAR_X_MM, extract_profile
from rodi_core.tread.zones import ZONES, _assign_zones_detail, zones_left_to_right

ENGINE = "aruco-profile"
PX_PER_MM = 20
OUTLIER_MM = 0.5
SPREAD_SCALE_MM = 0.5
MIN_GROOVES, MAX_GROOVES = 2, 6
EDGE_BAND_MM = 0.5  # rubber within this of the ROI's usable edges = clipped tread
BORROWED_FACTOR = 0.5  # R19: a zone read only from a neighbour's groove
LIGHT_ORDER = ("ILLEGAL", "REPLACE", "PLAN", "OK")
BORROWED_CAP = "PLAN"  # R23: an unseen third may hide wear below 0.8 mm


@dataclass
class _Shot:
    diag: ImageDiag
    raw: dict[Zone, float | None] = field(default_factory=dict)
    substituted: set[Zone] = field(default_factory=set)
    quality: float = 0.0
    warnings: list[str] = field(default_factory=list)


def _profile_reason(profile: np.ndarray, n_grooves: int, span: tuple[float, float], s: float) -> str | None:
    lo = max(0, int(math.ceil((RULER_CLEAR_X_MM - CARD.profile_roi_mm[0]) * s)))
    band = max(1, int(round(EDGE_BAND_MM * s)))
    if np.isfinite(profile[lo : lo + band]).any() or np.isfinite(profile[-band:]).any():
        return "tread_clipped"
    if n_grooves == 0:
        return "no_grooves_found"
    if not MIN_GROOVES <= n_grooves <= MAX_GROOVES or not all(math.isfinite(v) for v in span):
        return "implausible_profile"
    return None


def _measure_shot(name: str, img: np.ndarray | None, calib: Calibration, orientation: str) -> _Shot:
    if img is None or not isinstance(img, np.ndarray) or img.size == 0:
        return _Shot(ImageDiag(file=name, used=False, reject_reason="unreadable"))
    pose = detect_card(img)
    reasons = check_quality(img, pose)
    diag = ImageDiag(file=name, used=False)
    if pose is not None:
        k = mm_per_px(pose)
        diag.mm_per_px = round(k, 5) if math.isfinite(k) else None
        diag.marker_reproj_px = round(pose.reproj_px, 3) if math.isfinite(pose.reproj_px) else None
    if reasons:
        diag.reject_reason = ",".join(reasons)
        return _Shot(diag)
    profile = extract_profile(rectify(img, pose, PX_PER_MM), PX_PER_MM)
    grooves, span = find_grooves(profile, PX_PER_MM)
    grooves = sorted((g for g in grooves if math.isfinite(g.depth_mm)), key=lambda g: g.x_center_mm)
    reason = _profile_reason(profile, len(grooves), span, PX_PER_MM)
    if reason:
        diag.reject_reason = reason
        return _Shot(diag)
    raw, substituted, warnings = _assign_zones_detail(grooves, span, orientation)
    diag.used = True
    diag.grooves_mm = [round(apply_calibration(g.depth_mm, calib), 1) for g in grooves]
    reproj_mm = (diag.marker_reproj_px or 0.0) * (diag.mm_per_px or 0.0)
    quality = 1.0 - min(1.0, reproj_mm / MAX_REPROJ_MM) * 0.5
    return _Shot(diag, raw, substituted, quality, warnings)


def fuse_zone(values: Sequence[float]) -> tuple[float, float, list[int]]:
    """(value, spread, kept indices): median, drop > OUTLIER_MM from it,
    median of the rest; spread = MAD of the kept. If every reading is
    dropped (two shots > 1 mm apart) all are kept."""
    med = statistics.median(values)
    kept = [i for i, v in enumerate(values) if abs(v - med) <= OUTLIER_MM] or list(range(len(values)))
    vals = [values[i] for i in kept]
    value = statistics.median(vals)
    return value, statistics.median(abs(v - value) for v in vals), kept


def _confidence(quality: float, spread: float, n: int) -> float:
    c = 0.4 * quality + 0.3 * (1 - spread / SPREAD_SCALE_MM) + 0.3 * min(n, 3) / 3
    return round(min(1.0, max(0.0, c)), 3) if math.isfinite(c) else 0.0


def _unique(items: list[str]) -> list[str]:
    return list(dict.fromkeys(items))


def measure_tread(
    imgs: Sequence[tuple[str, np.ndarray | None]],
    calib: Calibration,
    orientation: str = "unknown",
    element_id: str = "tyre",
) -> Envelope[L3Result]:
    """Measure one tyre from 1..n shots. Always returns an L3Result (R6)."""
    zones_left_to_right(orientation)  # validates orientation
    t0 = time.perf_counter()
    shots: list[_Shot] = []
    for name, img in imgs:
        try:
            shots.append(_measure_shot(name, img, calib, orientation))
        except Exception as e:  # noqa: BLE001 - one bad shot must not sink the tyre
            shots.append(_Shot(ImageDiag(file=name, used=False, reject_reason=f"processing_error:{type(e).__name__}")))
    return assemble(shots, calib, orientation, element_id, t0, ENGINE)


def assemble(shots: list[_Shot], calib: Calibration, orientation: str, element_id: str,
             t0: float, engine: str) -> Envelope[L3Result]:
    """Per-zone fusion, calibration and verdict, shared by the card and coin methods."""
    diags = [s.diag for s in shots]
    used = [s for s in shots if s.diag.used]
    warnings = [f"{s.diag.file}: retake ({s.diag.reject_reason})" for s in shots if not s.diag.used]

    def ms() -> int:
        return int((time.perf_counter() - t0) * 1000)

    if not used:
        return fallback.fallback_envelope(diags, calib, orientation, warnings, element_id, ms())

    for s in used:
        warnings += s.warnings
    depth: dict[Zone, float | None] = {}
    raw_out: dict[Zone, float | None] = {}
    cal_out: dict[Zone, float] = {}  # unrounded calibrated depths (R24)
    borrowed: list[Zone] = []
    conf: dict[Zone, float] = {}
    spread_out: dict[Zone, float] = {}
    for z in ZONES:
        readings = [(s, s.raw[z]) for s in used if s.raw.get(z) is not None and math.isfinite(s.raw[z])]
        if not readings:
            depth[z] = raw_out[z] = None
            continue
        value, spread, kept = fuse_zone([v for _, v in readings])
        cal = apply_calibration(value, calib)
        if not (math.isfinite(value) and math.isfinite(spread) and math.isfinite(cal)):
            depth[z] = raw_out[z] = None
            warnings.append(f"{z}: non-finite measurement discarded")
            continue
        if len(kept) < len(readings):
            warnings.append(f"{z}: {len(readings) - len(kept)} outlier shot(s) dropped")
        q = statistics.fmean(readings[i][0].quality for i in kept)
        raw_out[z] = round(value, 2)
        depth[z] = round(cal, 1)
        cal_out[z] = cal
        spread_out[z] = round(spread, 3)
        conf[z] = _confidence(q, spread, len(kept))
        if all(z in readings[i][0].substituted for i in kept):
            conf[z] = round(conf[z] * BORROWED_FACTOR, 3)
            borrowed.append(z)
            warnings.append(f"{z} third: no groove detected — check by hand, possible wear below 0.8 mm")

    measured = [d for d in depth.values() if d is not None]
    status = "ok" if len(measured) == 3 else "partial" if measured else "failed"
    seen = [v for z, v in cal_out.items() if z not in borrowed]
    min_cal = min(seen) if seen else None
    light = traffic_light(min_cal) if min_cal is not None else None
    if light is not None and borrowed and LIGHT_ORDER.index(light) > LIGHT_ORDER.index(BORROWED_CAP):
        light = BORROWED_CAP
    result = L3Result(
        depth_mm=depth,
        min_mm=round(min_cal, 1) if min_cal is not None else None,
        traffic_light=light,
        per_zone_confidence=conf,
        per_zone_spread_mm=spread_out,
        images=diags,
        calibration=calib,
        orientation=orientation,
        raw_depth_mm=raw_out,
        borrowed_zones=borrowed,
    )
    return Envelope[L3Result](
        level=3,
        element_id=element_id,
        status=status,
        result=result,
        confidence=round(sum(conf.values()) / 3, 3),
        warnings=_unique(warnings),
        engine=engine,
        processing_ms=ms(),
    )
