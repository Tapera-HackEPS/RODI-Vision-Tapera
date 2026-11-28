"""L3 grooves: robust crown baseline, notch detection and depth.

``profile_mm`` is ``extract_profile``'s output: top-of-rubber y in card mm
(y DOWN) per rectified column, NaN where there is no rubber. Column j sits at
``x = CARD.profile_roi_mm[0] + (j + 0.5) / px_per_mm``.

Depth is measured from the crown baseline evaluated AT EACH x (so at the
groove centre), not from the neighbouring rib tops: a crowned tread sags
towards the shoulders.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from rodi_core.tread.rectify import rect_col_to_x_mm

TOP_WINDOW_MM = 21.0  # rib-top candidates: within TOP_TOL_MM of the local max over this window
TOP_TOL_MM = 0.3
RANSAC_THRESH_MM = 0.3
RANSAC_ITERS = 300
MIN_DEPTH_MM = 0.8
MIN_WIDTH_MM, MAX_WIDTH_MM = 2.0, 20.0
MAX_DEPTH_MM = 12.0
CORE_FRACTION = 0.6
DEPTH_PERCENTILE = 85
SPAN_TOL_MM = 3.0


@dataclass(frozen=True)
class Groove:
    x_center_mm: float
    width_mm: float
    depth_mm: float


def _running_max(a: np.ndarray, n: int) -> np.ndarray:
    pad = n // 2
    ap = np.pad(a, pad, constant_values=-np.inf)
    return np.lib.stride_tricks.sliding_window_view(ap, n).max(axis=1)


def ransac_polyfit(x: np.ndarray, y: np.ndarray, deg: int = 2, thresh_mm: float = RANSAC_THRESH_MM,
                   iters: int = RANSAC_ITERS, seed: int = 0) -> np.ndarray:
    """Quadratic (default) fit robust to outliers; deterministic (fixed seed)."""
    n = len(x)
    if n <= deg:
        raise ValueError("not enough points")
    rng = np.random.default_rng(seed)
    best, best_count = None, -1
    for _ in range(iters):
        idx = rng.choice(n, deg + 1, replace=False)
        if np.ptp(x[idx]) < 1e-6:
            continue
        coef = np.polyfit(x[idx], y[idx], deg)
        inl = np.abs(np.polyval(coef, x) - y) < thresh_mm
        cnt = int(inl.sum())
        if cnt > best_count:
            best, best_count = inl, cnt
    if best is None or best_count <= deg:
        return np.polyfit(x, y, deg)
    coef = np.polyfit(x[best], y[best], deg)
    # one re-selection pass with the refined model
    inl = np.abs(np.polyval(coef, x) - y) < thresh_mm
    if inl.sum() > deg:
        coef = np.polyfit(x[inl], y[inl], deg)
    return coef


def _runs(mask: np.ndarray) -> list[tuple[int, int]]:
    """[start, stop) index pairs of True runs."""
    d = np.diff(np.r_[0, mask.astype(np.int8), 0])
    return list(zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1)))


def find_grooves(profile_mm: np.ndarray, px_per_mm: float) -> tuple[list[Groove], tuple[float, float]]:
    """Grooves (left to right) and the tread span (x_left_mm, x_right_mm).

    1. ``up = -y`` (higher = rib). Rib-top candidates are columns within
       TOP_TOL_MM of the running max over TOP_WINDOW_MM.
    2. RANSAC quadratic through them (threshold RANSAC_THRESH_MM) = crown.
    3. ``depth = crown(x) - up``; a groove is a run with depth > MIN_DEPTH_MM,
       width in [MIN_WIDTH_MM, MAX_WIDTH_MM], bounded on both sides by rubber
       (not NaN) inside the tread span. Its depth is the DEPTH_PERCENTILE
       percentile over the central CORE_FRACTION of the run; > MAX_DEPTH_MM is
       dropped. Shallow (even illegal) grooves are not capped.
    4. Span: first/last x with rubber within SPAN_TOL_MM of the crown.
    Returns ([], (nan, nan)) if there is no usable profile.
    """
    s = float(px_per_mm)
    y = np.asarray(profile_mm, dtype=np.float64)
    x = rect_col_to_x_mm(np.arange(y.size), s)
    valid = ~np.isnan(y)
    nan_span = (float("nan"), float("nan"))
    if valid.sum() < max(10, 3 * s):
        return [], nan_span
    up = np.where(valid, -y, -np.inf)

    win = max(3, int(round(TOP_WINDOW_MM * s)) | 1)
    tops = valid & (up >= _running_max(up, win) - TOP_TOL_MM)
    if tops.sum() < 3:
        return [], nan_span
    # subsample the candidates for speed (every ~0.25 mm is plenty)
    step = max(1, int(round(0.25 * s)))
    ti = np.flatnonzero(tops)[::step]
    coef = ransac_polyfit(x[ti], up[ti], 2, RANSAC_THRESH_MM)
    base = np.polyval(coef, x)
    depth = np.where(valid, base - up, np.nan)

    near = valid & (depth < SPAN_TOL_MM)
    if not near.any():
        return [], nan_span
    iL, iR = np.flatnonzero(near)[[0, -1]]
    span = (float(x[iL]), float(x[iR]))

    grooves: list[Groove] = []
    deep = np.zeros_like(valid)
    deep[iL : iR + 1] = (depth[iL : iR + 1] > MIN_DEPTH_MM)
    for a, b in _runs(deep):
        # must be bounded by measured, shallow rubber on both sides
        if a <= iL or b > iR or not (valid[a - 1] and valid[b]):
            continue
        width = (b - a) / s
        if not MIN_WIDTH_MM <= width <= MAX_WIDTH_MM:
            continue
        n = b - a
        m = int(round(n * (1 - CORE_FRACTION) / 2))
        core = depth[a + m : b - m]
        core = core[~np.isnan(core)]
        if core.size == 0:
            continue
        d = float(np.percentile(core, DEPTH_PERCENTILE))
        if d > MAX_DEPTH_MM:
            continue
        xc = float((x[a] + x[b - 1]) / 2)
        grooves.append(Groove(x_center_mm=xc, width_mm=float(width), depth_mm=d))
    return grooves, span
