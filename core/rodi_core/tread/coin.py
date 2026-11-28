"""L3, second method: a €1 coin standing in a groove, photographed face-on.

Protocol: push the coin upright into the groove until it touches the bottom and
photograph its face square-on (one photo per zone: inner, centre, outer). The
near rib hides the part of the coin that is inside the groove.

Per shot:
1. The gold outer ring of the €1 coin is found by colour; a circle is fitted
   (RANSAC, then least squares) to the outer contour points. Its radius sets
   the scale: the coin is 23.25 mm across.
2. Inside the disk, each column is scanned from the bottom for the dark→bright
   step where the rubber stops hiding the coin; a RANSAC line through those
   steps is the tread surface.
3. Depth = r - s, where s is the signed distance from the centre to that line
   (the coin's lowest point along the line normal touches the groove floor),
   so the line may be tilted freely.

Rejects (never a guessed depth): unreadable, coin_not_found, coin_too_small,
coin_tilted (not face-on), blurry, coin_not_in_groove (no line across it),
implausible_depth. Fusion, calibration and verdict are shared with the card
method (``measure.assemble``).
"""
from __future__ import annotations

import math
import time
from collections.abc import Sequence
from dataclasses import dataclass

import cv2
import numpy as np

from rodi_core.contract.v1 import Calibration, Envelope, ImageDiag, L3Result
from rodi_core.tread.measure import _Shot, assemble
from rodi_core.tread.zones import ZONES

ENGINE = "coin-1eur"
R_MM = 23.25 / 2
MIN_R_PX = 100  # ~0.12 mm/px; below that the coin is too far away
MIN_AXIS_RATIO = 0.94  # ellipse minor/major: the coin must be seen face-on
MAX_CIRCLE_RMS_PX = 1.5
MIN_LINE_POINTS = 20
DEPTH_RANGE_MM = (0.3, 12.0)
# Gold ring of the €1 coin in OpenCV HSV (H 0-180).
GOLD_LO, GOLD_HI = (10, 70, 80), (40, 255, 255)


@dataclass
class CoinShot:
    depth_mm: float | None = None
    mm_per_px: float | None = None
    circle_rms_px: float | None = None
    reject_reason: str | None = None


def _fit_circle(pts: np.ndarray) -> tuple[float, float, float]:
    """Algebraic (Kasa) circle fit."""
    x, y = pts[:, 0], pts[:, 1]
    a = np.column_stack([x, y, np.ones_like(x)])
    b = x * x + y * y
    c, *_ = np.linalg.lstsq(a, b, rcond=None)
    cx, cy = c[0] / 2, c[1] / 2
    return cx, cy, math.sqrt(max(c[2] + cx * cx + cy * cy, 0.0))


def _ransac_circle(pts: np.ndarray, rng: np.random.Generator, iters: int = 300, tol: float = 2.0):
    best, best_n = None, 0
    for _ in range(iters):
        sample = pts[rng.choice(len(pts), 3, replace=False)]
        try:
            cx, cy, r = _fit_circle(sample)
        except np.linalg.LinAlgError:
            continue
        if not math.isfinite(r) or r <= 0:
            continue
        d = np.abs(np.hypot(pts[:, 0] - cx, pts[:, 1] - cy) - r)
        n = int((d < tol).sum())
        # prefer the outer circle: on a tie of support, the bigger radius
        if n > best_n or (best is not None and n == best_n and r > best[2]):
            best, best_n = (cx, cy, r), n
    if best is None:
        return None
    cx, cy, r = best
    inl = pts[np.abs(np.hypot(pts[:, 0] - cx, pts[:, 1] - cy) - r) < tol]
    return _fit_circle(inl), inl


def _ransac_line(pts: np.ndarray, rng: np.random.Generator, iters: int = 200, tol: float = 1.5):
    """Line as (n, c) with unit normal n and n·p = c; returns inliers too."""
    best, best_n = None, 0
    for _ in range(iters):
        p, q = pts[rng.choice(len(pts), 2, replace=False)]
        d = q - p
        norm = math.hypot(*d)
        if norm < 1e-6:
            continue
        n = np.array([-d[1], d[0]]) / norm
        dist = np.abs(pts @ n - n @ p)
        k = int((dist < tol).sum())
        if k > best_n:
            best, best_n = (n, float(n @ p)), k
    if best is None:
        return None
    n, c = best
    inl = pts[np.abs(pts @ n - c) < tol]
    # least-squares refit (total least squares via PCA)
    mean = inl.mean(axis=0)
    _, _, vt = np.linalg.svd(inl - mean)
    n = vt[1]
    return (n, float(n @ mean)), inl


def _refine_edge(sat: np.ndarray, cx: float, cy: float, r: float, angles: np.ndarray) -> np.ndarray:
    """Sub-pixel outer edge along radial rays: where saturation crosses half-way
    between the gold ring (inside) and the background (outside)."""
    steps = np.arange(-6.0, 6.0, 0.25)
    out = []
    for a in angles:
        ca, sa = math.cos(a), math.sin(a)
        xs = (cx + (r + steps) * ca).astype(np.float32)
        ys = (cy + (r + steps) * sa).astype(np.float32)
        prof = cv2.remap(sat, xs.reshape(1, -1), ys.reshape(1, -1), cv2.INTER_LINEAR,
                         borderMode=cv2.BORDER_REPLICATE).ravel()
        inside, outside = float(np.median(prof[:8])), float(np.median(prof[-8:]))
        if inside - outside < 40:  # no clear ring/background step on this ray
            continue
        half = (inside + outside) / 2
        idx = np.nonzero((prof[:-1] >= half) & (prof[1:] < half))[0]
        if idx.size == 0:
            continue
        i = idx[-1]
        frac = (prof[i] - half) / (prof[i] - prof[i + 1])
        rr = r + steps[i] + frac * 0.25
        out.append((cx + rr * ca, cy + rr * sa))
    return np.array(out, dtype=np.float64)


def _gold_mask(img: np.ndarray) -> np.ndarray:
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    m = cv2.inRange(hsv, GOLD_LO, GOLD_HI)
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    return cv2.morphologyEx(cv2.morphologyEx(m, cv2.MORPH_OPEN, k), cv2.MORPH_CLOSE, k)


def _line_points(grey: np.ndarray, cx: float, cy: float, r: float) -> np.ndarray:
    """Dark→bright step per column, scanning up from the bottom of the disk."""
    h, w = grey.shape
    yy, xx = np.mgrid[0:h, 0:w]
    disk = (xx - cx) ** 2 + (yy - cy) ** 2 < (0.97 * r) ** 2
    vals = grey[disk]
    if vals.size < 100:
        return np.empty((0, 2))
    thr, _ = cv2.threshold(vals.reshape(-1, 1).astype(np.uint8), 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    g = grey.astype(np.float32)
    pts = []
    for x in range(int(cx - 0.85 * r), int(cx + 0.85 * r) + 1, 2):
        if not 0 <= x < w:
            continue
        half = math.sqrt(max((0.97 * r) ** 2 - (x - cx) ** 2, 0.0))
        top, bottom = int(math.ceil(cy - half)), int(math.floor(cy + half))
        top, bottom = max(top, 0), min(bottom, h - 1)
        col = g[top:bottom + 1, x]
        if col.size < 6 or col[-1] >= thr:  # bottom of the disk visible: no rubber here
            continue
        for i in range(col.size - 2, 2, -1):
            if col[i] >= thr and col[i - 1] >= thr and col[i - 2] >= thr:
                a, b = col[i + 1], col[i]  # sub-pixel crossing between i+1 (dark) and i (bright)
                frac = (thr - a) / (b - a) if b != a else 0.5
                pts.append((x, top + i + 1 - frac))
                break
    return np.array(pts, dtype=np.float64)


def measure_coin_shot(img: np.ndarray | None, seed: int = 0) -> CoinShot:
    if img is None or not isinstance(img, np.ndarray) or img.size == 0 or img.ndim != 3:
        return CoinShot(reject_reason="unreadable")
    rng = np.random.default_rng(seed)
    mask = _gold_mask(img)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
    if n < 2:
        return CoinShot(reject_reason="coin_not_found")
    big = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    if stats[big, cv2.CC_STAT_AREA] < 300:
        return CoinShot(reject_reason="coin_not_found")
    contours, _ = cv2.findContours((labels == big).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    pts = max(contours, key=len).reshape(-1, 2).astype(np.float64)
    if len(pts) < 30:
        return CoinShot(reject_reason="coin_not_found")
    fit = _ransac_circle(pts, rng)
    if fit is None:
        return CoinShot(reject_reason="coin_not_found")
    (cx, cy, r), inl = fit
    if len(inl) < 0.25 * len(pts) or not math.isfinite(r):
        return CoinShot(reject_reason="coin_not_found")
    sat = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)[:, :, 1].astype(np.float32)
    angles = np.arctan2(inl[:, 1] - cy, inl[:, 0] - cx)
    edge = _refine_edge(sat, cx, cy, r, angles[:: max(1, len(angles) // 180)])
    if len(edge) >= 20:
        cx, cy, r = _fit_circle(edge)
        inl = edge
    if r < MIN_R_PX:
        return CoinShot(reject_reason="coin_too_small")
    if len(inl) >= 5:
        (_, _), (ax1, ax2), _ = cv2.fitEllipse(inl.astype(np.float32))
        if min(ax1, ax2) / max(ax1, ax2) < MIN_AXIS_RATIO:
            return CoinShot(reject_reason="coin_tilted")
    rms = float(np.sqrt(np.mean((np.hypot(inl[:, 0] - cx, inl[:, 1] - cy) - r) ** 2)))
    if rms > MAX_CIRCLE_RMS_PX:
        return CoinShot(reject_reason="blurry", circle_rms_px=round(rms, 3))
    k = R_MM / r
    grey = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    lp = _line_points(grey, cx, cy, r)
    if len(lp) < MIN_LINE_POINTS:
        return CoinShot(reject_reason="coin_not_in_groove", mm_per_px=k)
    line = _ransac_line(lp, rng)
    if line is None:
        return CoinShot(reject_reason="coin_not_in_groove", mm_per_px=k)
    (nvec, c), linl = line
    if len(linl) < MIN_LINE_POINTS or np.ptp(linl[:, 0]) < 0.4 * r:
        return CoinShot(reject_reason="coin_not_in_groove", mm_per_px=k)
    if nvec[1] < 0:  # normal points down, towards the hidden side
        nvec, c = -nvec, -c
    s = c - float(nvec @ np.array([cx, cy]))
    depth = (r - s) * k
    if not (DEPTH_RANGE_MM[0] <= depth <= DEPTH_RANGE_MM[1]):
        return CoinShot(reject_reason="implausible_depth", mm_per_px=k)
    return CoinShot(depth_mm=depth, mm_per_px=k, circle_rms_px=round(rms, 3))


def measure_tread_coin(
    imgs: Sequence[tuple[str, np.ndarray | None, str]],
    calib: Calibration,
    element_id: str = "tyre",
) -> Envelope[L3Result]:
    """One tyre from coin photos, each tagged with its zone (inner/centre/outer)."""
    for _, _, zone in imgs:
        if zone not in ZONES:
            raise ValueError(f"unknown zone {zone!r}")
    t0 = time.perf_counter()
    shots: list[_Shot] = []
    for i, (name, img, zone) in enumerate(imgs):
        try:
            cs = measure_coin_shot(img, seed=i)
        except Exception as e:  # noqa: BLE001 - one bad shot must not sink the tyre
            cs = CoinShot(reject_reason=f"processing_error:{type(e).__name__}")
        diag = ImageDiag(file=name, used=cs.reject_reason is None, reject_reason=cs.reject_reason,
                         mm_per_px=round(cs.mm_per_px, 5) if cs.mm_per_px else None)
        if cs.reject_reason is not None:
            shots.append(_Shot(diag))
            continue
        diag.grooves_mm = [round(cs.depth_mm, 1)]
        quality = 1.0 - min(1.0, (cs.circle_rms_px or 0.0) / MAX_CIRCLE_RMS_PX) * 0.5
        shots.append(_Shot(diag, raw={zone: cs.depth_mm}, quality=quality))
    return assemble(shots, calib, "unknown", element_id, t0, ENGINE)
