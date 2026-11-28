"""L3, second method: a €1 coin standing in a groove, photographed face-on.

Protocol: push the coin upright into the groove until it touches the bottom,
against the groove wall nearest the camera, and photograph its face square-on
with the phone at tread height (one photo per zone: inner, centre, outer). The
near rib hides the part of the coin that is inside the groove.

Per shot (tuned on real photos: the ring is pale, the centre often darker than
the ring, the rib top is light grey, backgrounds share the ring's hue):
1. Find the coin by SHAPE: Hough circle candidates on a downscaled image, each
   scored by how much of its circumference has an edge and confirmed by colour
   only relatively: the €1 ring is yellower (Lab b*) than its silver centre.
2. Refine at full resolution: on rays from the centre, the strongest radial
   edge near the radius (sub-pixel); RANSAC circle through those points. The
   radius sets the scale: the coin is 23.25 mm across.
3. The hidden arc is the largest gap in the circle's edge: its ends are where
   the rib starts hiding the coin. The chord between them is refined to the
   strongest edge across it and must agree with both ends. Any phone rotation
   works, because the hidden side comes from the gap, not from "down".
4. Depth = r - s, s = signed distance from the centre to that line, so the
   line may be tilted freely.

Rejects (never a guessed depth): unreadable, coin_not_found, coin_too_small,
coin_tilted (not face-on), blurry, coin_not_in_groove (no hidden arc),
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
MAX_CIRCLE_RMS_FRAC = 0.012  # circle-fit residual, as a fraction of the radius
MIN_HIDDEN_DEG = 20.0  # smaller gaps are noise: the coin is not in a groove
MIN_RING_YELLOW = 2.0  # Lab b*: ring minus centre (gold vs silver)
DEPTH_RANGE_MM = (0.3, 12.0)
WORK_SIDE = 1000  # Hough search size
INNER_RATIO = 0.70  # silver centre / outer diameter of the €1 coin (approx.)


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


def _ransac_circle(pts: np.ndarray, rng: np.random.Generator, tol: float, iters: int = 300):
    best, best_n = None, 0
    for _ in range(iters):
        sample = pts[rng.choice(len(pts), 3, replace=False)]
        try:
            cx, cy, r = _fit_circle(sample)
        except np.linalg.LinAlgError:
            continue
        if not math.isfinite(r) or r <= 0:
            continue
        n = int((np.abs(np.hypot(pts[:, 0] - cx, pts[:, 1] - cy) - r) < tol).sum())
        if n > best_n:
            best, best_n = (cx, cy, r), n
    if best is None:
        return None
    cx, cy, r = best
    mask = np.abs(np.hypot(pts[:, 0] - cx, pts[:, 1] - cy) - r) < tol
    return _fit_circle(pts[mask]), mask


def _ransac_line(pts: np.ndarray, rng: np.random.Generator, tol: float, iters: int = 200):
    """Line as (n, c) with unit normal n and n·p = c, refitted on inliers."""
    best, best_n = None, 0
    for _ in range(iters):
        p, q = pts[rng.choice(len(pts), 2, replace=False)]
        d = q - p
        norm = math.hypot(*d)
        if norm < 1e-6:
            continue
        n = np.array([-d[1], d[0]]) / norm
        k = int((np.abs(pts @ n - n @ p) < tol).sum())
        if k > best_n:
            best, best_n = (n, float(n @ p)), k
    if best is None:
        return None
    n, c = best
    inl = pts[np.abs(pts @ n - c) < tol]
    mean = inl.mean(axis=0)
    _, _, vt = np.linalg.svd(inl - mean)
    n = vt[1]
    return (n, float(n @ mean)), inl


def _sample(img: np.ndarray, xs: np.ndarray, ys: np.ndarray) -> np.ndarray:
    return cv2.remap(img, xs.astype(np.float32), ys.astype(np.float32), cv2.INTER_LINEAR,
                     borderMode=cv2.BORDER_REPLICATE)


def _edge_support(grad: np.ndarray, cx: float, cy: float, r: float, thr: float) -> np.ndarray:
    """Per 3° sector: does the circle cross a strong edge there?"""
    ang = np.radians(np.arange(0, 360, 3))
    out = np.zeros(len(ang), bool)
    for dr in (-2.0, -1.0, 0.0, 1.0, 2.0):
        xs, ys = cx + (r + dr) * np.cos(ang), cy + (r + dr) * np.sin(ang)
        out |= _sample(grad, xs.reshape(1, -1), ys.reshape(1, -1)).ravel() > thr
    return out


def _ring_yellowness(lab_b: np.ndarray, cx: float, cy: float, r: float, visible: np.ndarray) -> float:
    """Median b* of the ring minus the centre, using only sectors with an edge (visible)."""
    ang = np.radians(np.arange(0, 360, 3))[visible]
    if ang.size < 10:
        return -99.0
    ring = np.concatenate([_sample(lab_b, (cx + f * r * np.cos(ang)).reshape(1, -1),
                                   (cy + f * r * np.sin(ang)).reshape(1, -1)).ravel() for f in (0.82, 0.88)])
    centre = np.concatenate([_sample(lab_b, (cx + f * r * np.cos(ang)).reshape(1, -1),
                                     (cy + f * r * np.sin(ang)).reshape(1, -1)).ravel() for f in (0.25, 0.45)])
    return float(np.median(ring) - np.median(centre))


def _find_coin(img: np.ndarray) -> tuple[float, float, float] | None:
    """Best €1 candidate at full-res coordinates, or None."""
    h, w = img.shape[:2]
    s = min(1.0, WORK_SIDE / max(h, w))
    small = cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else img
    grey = cv2.GaussianBlur(cv2.cvtColor(small, cv2.COLOR_BGR2GRAY), (0, 0), 1.2)
    lab_b = cv2.cvtColor(small, cv2.COLOR_BGR2LAB)[:, :, 2].astype(np.float32)
    gx, gy = cv2.Sobel(grey, cv2.CV_32F, 1, 0), cv2.Sobel(grey, cv2.CV_32F, 0, 1)
    grad = cv2.magnitude(gx, gy)
    thr = max(float(np.percentile(grad, 90)), 20.0)
    min_r = max(8, int(MIN_R_PX * s * 0.5))
    max_r = int(min(small.shape[:2]) * 0.45)
    cands: list[tuple[float, float, float]] = []
    # Hough is touchy about its thresholds: pool several settings.
    for p1, p2 in ((100, 30), (60, 20), (150, 40), (80, 15)):
        found = cv2.HoughCircles(grey, cv2.HOUGH_GRADIENT, dp=1.2, minDist=min_r, param1=p1, param2=p2,
                                 minRadius=min_r, maxRadius=max_r)
        if found is not None:
            cands += [tuple(map(float, c)) for c in found[0][:15]]
    # The silver/gold boundary is often the clearest circle: also try the outer
    # edge it implies (refinement then snaps to the real edge).
    cands += [(cx, cy, r / INNER_RATIO) for cx, cy, r in list(cands) if r / INNER_RATIO <= max_r]
    best, best_score = None, 0.0
    for cx, cy, r in cands:
        if cx - r < -0.2 * r or cy - r < -0.2 * r or cx + r > small.shape[1] + 0.2 * r or cy + r > small.shape[0] + 0.2 * r:
            continue
        vis = _edge_support(grad, cx, cy, r, thr)
        support = vis.mean()
        if support < 0.3:
            continue
        yellow = _ring_yellowness(lab_b, cx, cy, r, vis)
        if yellow < MIN_RING_YELLOW:
            continue
        score = support * (1 + min(yellow, 20) / 20)
        if score > best_score:
            best, best_score = (cx / s, cy / s, r / s), score
    return best


def _radial_edges(grey: np.ndarray, cx: float, cy: float, r: float,
                  window: float = 0.12, outermost: bool = False) -> tuple[np.ndarray, np.ndarray]:
    """Sub-pixel radial edge on 1° rays: the strong edge NEAREST radius r, not the
    strongest (near the rib, the rubber line is stronger than the coin's rim).
    ``outermost`` (fine pass): the coin's rim is a thin line with two edges and
    the 23.25 mm diameter is the outer one."""
    ang = np.radians(np.arange(0.0, 360.0, 1.0))
    steps = np.arange(-window * r, window * r, 0.25)
    rr = r + steps
    xs = cx + np.outer(np.cos(ang), rr)
    ys = cy + np.outer(np.sin(ang), rr)
    prof = _sample(grey, xs, ys)
    signed = np.gradient(prof, axis=1)
    d = np.abs(signed)
    floor = np.median(d) * 4
    rim = max(2, int(round(0.03 * r / 0.25)))  # thin rim line: its two edges are this close
    centre = len(steps) // 2
    pts, angs = [], []
    for i in range(len(ang)):
        row = d[i]
        strong = max(floor, 0.3 * float(row.max()))
        peaks = np.nonzero((row[1:-1] >= strong) & (row[1:-1] >= row[:-2]) & (row[1:-1] >= row[2:]))[0] + 1
        if peaks.size == 0:
            continue
        ki = int(peaks[np.abs(peaks - centre).argmin()])
        if outermost:
            # a thin rim line shows as two opposite edges: take its outer one
            outer = [p for p in peaks if ki < p <= ki + rim and np.sign(signed[i, p]) != np.sign(signed[i, ki])
                     and row[p] >= 0.4 * row[ki]]
            if outer:
                ki = int(outer[0])
        a, b, c = d[i, ki - 1], d[i, ki], d[i, ki + 1]
        den = a - 2 * b + c
        off = 0.5 * (a - c) / den if den != 0 else 0.0
        rad = rr[ki] + off * 0.25
        pts.append((cx + rad * math.cos(ang[i]), cy + rad * math.sin(ang[i])))
        angs.append(ang[i])
    return np.array(pts, dtype=np.float64), np.array(angs)


MIN_RUN_DEG = 4  # edge runs shorter than this inside the hidden arc are noise


def _largest_gap(angles: np.ndarray) -> tuple[float, float]:
    """(start, length) in radians of the largest circular gap in the circle's edge,
    ignoring isolated edge hits (runs under MIN_RUN_DEG degrees)."""
    occ = np.zeros(360, bool)
    occ[np.mod(np.round(np.degrees(angles)).astype(int), 360)] = True
    # drop short runs of edge (circularly)
    keep = occ.copy()
    runs = []
    start = None
    for k in range(720):
        v = occ[k % 360]
        if v and start is None:
            start = k
        if not v and start is not None:
            runs.append((start, k))
            start = None
    for a, b in runs:
        if a < 360 and b - a < MIN_RUN_DEG:
            for k in range(a, b):
                keep[k % 360] = False
    kept = np.nonzero(keep)[0]
    if kept.size == 0:
        return 0.0, 0.0
    a = np.radians(np.sort(kept).astype(float))
    gaps = np.diff(np.concatenate([a, a[:1] + 2 * np.pi]))
    j = int(gaps.argmax())
    return float(a[j]), float(gaps[j])


def measure_coin_shot(img: np.ndarray | None, seed: int = 0, debug: dict | None = None) -> CoinShot:
    """``debug`` (optional dict) receives the circle, arc ends and line, for diagnosis."""
    if img is None or not isinstance(img, np.ndarray) or img.size == 0 or img.ndim != 3:
        return CoinShot(reject_reason="unreadable")
    rng = np.random.default_rng(seed)
    cand = _find_coin(img)
    if cand is None:
        return CoinShot(reject_reason="coin_not_found")
    cx, cy, r = cand
    if r < MIN_R_PX * 0.9:
        return CoinShot(reject_reason="coin_too_small")
    sigma = max(1.0, r / 200)
    grey = cv2.GaussianBlur(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), (0, 0), sigma).astype(np.float32)
    pts, angs = _radial_edges(grey, cx, cy, r)
    if len(pts) < 60:
        return CoinShot(reject_reason="coin_not_found")
    tol = max(1.5, 0.01 * r)  # real rims are textured: ~1 % of the radius
    fit = _ransac_circle(pts, rng, tol)
    if fit is None:
        return CoinShot(reject_reason="coin_not_found")
    (cx, cy, r), inl = fit
    if inl.sum() < 0.3 * 360:
        return CoinShot(reject_reason="coin_not_found")
    # one more pass from the refined circle, with a narrow window
    pts, angs = _radial_edges(grey, cx, cy, r, window=0.04, outermost=True)
    fit = _ransac_circle(pts, rng, tol) if len(pts) >= 60 else None
    if fit is None:
        return CoinShot(reject_reason="coin_not_found")
    (cx, cy, r), inl = fit
    if r < MIN_R_PX:
        return CoinShot(reject_reason="coin_too_small")
    edge, edge_ang = pts[inl], angs[inl]
    # A real rim point has the yellow ring just inside it; a dark tread line that
    # happens to cross the circle inside the hidden part has grey rubber there.
    lab_b = cv2.GaussianBlur(cv2.cvtColor(img, cv2.COLOR_BGR2LAB)[:, :, 2], (0, 0), sigma).astype(np.float32)
    inner = np.mean([_sample(lab_b, (cx + f * r * np.cos(edge_ang)).reshape(1, -1),
                             (cy + f * r * np.sin(edge_ang)).reshape(1, -1)).ravel() for f in (0.82, 0.86, 0.9)], axis=0)
    ref, low = float(np.percentile(inner, 75)), float(np.percentile(inner, 5))
    if ref - low >= 3.0:
        ringy = inner >= low + 0.5 * (ref - low)
        if ringy.sum() >= 60:
            edge, edge_ang = edge[ringy], edge_ang[ringy]
    (_, _), (ax1, ax2), _ = cv2.fitEllipse(edge.astype(np.float32))
    if min(ax1, ax2) / max(ax1, ax2) < MIN_AXIS_RATIO:
        return CoinShot(reject_reason="coin_tilted")
    rms = float(np.sqrt(np.mean((np.hypot(edge[:, 0] - cx, edge[:, 1] - cy) - r) ** 2)))
    if rms > MAX_CIRCLE_RMS_FRAC * r:
        return CoinShot(reject_reason="blurry", circle_rms_px=round(rms, 3))
    k = R_MM / r

    # Which part is hidden? Decide by colour just inside the rim, not by edges:
    # where the rib hides the coin there is rubber there; where the rim merely
    # has little contrast with the background, the ring is still visible.
    lab = cv2.GaussianBlur(cv2.cvtColor(img, cv2.COLOR_BGR2LAB), (0, 0), sigma).astype(np.float32)
    deg = np.radians(np.arange(360.0))
    radii = (0.82, 0.88, 0.94, 0.97)
    samples = np.stack([
        np.stack([_sample(lab[:, :, ch], (cx + f * r * np.cos(deg)).reshape(1, -1),
                          (cy + f * r * np.sin(deg)).reshape(1, -1)).ravel() for ch in range(3)], axis=1)
        for f in radii])  # (radius, degree, Lab)
    edge_deg = np.mod(np.round(np.degrees(edge_ang)).astype(int), 360)
    ref = np.median(samples[:, edge_deg, :].reshape(-1, 3), axis=0)  # coin colour where its rim is seen
    # colour counts more than brightness: shiny metal varies a lot in L
    wts = np.array([0.3, 1.0, 1.0], np.float32)
    dist = np.linalg.norm((samples - ref) * wts, axis=2)  # (radius, degree)
    ring_spread = float(np.percentile(dist[:, edge_deg], 90))
    thr = max(6.0, 1.5 * ring_spread)
    if float(np.percentile(dist, 98)) < thr:
        return CoinShot(reject_reason="coin_not_in_groove", mm_per_px=k)
    hidden = (dist > thr).any(axis=0)
    start, gap = _largest_gap(np.radians(np.nonzero(~hidden)[0].astype(float)))
    if math.degrees(gap) < MIN_HIDDEN_DEG:
        return CoinShot(reject_reason="coin_not_in_groove", mm_per_px=k)
    mid = start + gap / 2
    nvec = np.array([math.cos(mid), math.sin(mid)])  # towards the hidden side
    # On each sampling circle, the two points where the coin colour stops lie on the
    # tread line. Walk out from the middle of the hidden arc to each end.
    pts_line = []
    m = int(round(math.degrees(mid))) % 360
    for ri, f in enumerate(radii):
        row = dist[ri] > thr
        if not row[m]:
            continue  # this circle stays above the line (shallow groove)
        for step in (1, -1):
            j = m
            for _ in range(180):
                nxt = (j + step) % 360
                if not row[nxt]:
                    break
                j = nxt
            # sub-degree crossing between j (hidden) and j+step (visible)
            nxt = (j + step) % 360
            d0, d1 = dist[ri, j], dist[ri, nxt]
            frac = (d0 - thr) / (d0 - d1) if d0 != d1 else 0.5
            ang = math.radians(j + step * frac)
            pts_line.append((cx + f * r * math.cos(ang), cy + f * r * math.sin(ang)))
    if len(pts_line) < 2:
        return CoinShot(reject_reason="coin_not_in_groove", mm_per_px=k)
    lp = np.array(pts_line)
    p1, p2 = lp[-2], lp[-1]
    mean = lp.mean(axis=0)
    _, _, vt = np.linalg.svd(lp - mean)
    n2 = vt[1] if vt[1] @ nvec >= 0 else -vt[1]
    if n2 @ nvec > math.cos(math.radians(25)):
        nvec = n2
    c = float(nvec @ mean)
    # Refine where the ring's colour stops, along the normal, in the ring annulus
    # near both ends (groove shadows and the coin's relief don't change colour).
    t_dir = np.array([-nvec[1], nvec[0]])
    half = math.sqrt(max(r * r - (c - float(nvec @ np.array([cx, cy]))) ** 2, 0.0))
    reach = max(10.0, 0.08 * r)
    offs = np.arange(-reach, reach, 0.25)
    ctr_on_line = np.array([cx, cy]) + nvec * (c - float(nvec @ np.array([cx, cy])))
    line_pts, sides = [], []
    for t in np.linspace(-half, half, 161):
        base = ctr_on_line + t * t_dir
        rad = float(np.hypot(*(base - np.array([cx, cy]))))
        if not 0.74 * r <= rad <= 0.96 * r:
            continue
        xs, ys = base[0] + offs * nvec[0], base[1] + offs * nvec[1]
        prof = np.linalg.norm((np.stack([_sample(lab[:, :, ch], xs.reshape(1, -1), ys.reshape(1, -1)).ravel()
                                         for ch in range(3)], axis=1) - ref) * wts, axis=1)
        rise = np.gradient(prof)  # coin colour -> rubber along +n
        j = int(rise.argmax())
        if 0 < j < len(rise) - 1 and rise[j] > max(0.4, 3 * float(np.median(np.abs(rise)))):
            a_, b_, c_ = rise[j - 1], rise[j], rise[j + 1]
            den = a_ - 2 * b_ + c_
            off = offs[j] + (0.5 * (a_ - c_) / den if den != 0 else 0.0) * 0.25
            line_pts.append(base + off * nvec)
            sides.append(t > 0)
    if len(line_pts) >= 8 and 0 < sum(sides) < len(sides):
        line = _ransac_line(np.array(line_pts), rng, tol=max(1.0, 0.005 * r))
        if line is not None and len(line[1]) >= 8:
            (n3, c3), _ = line
            if n3 @ nvec < 0:
                n3, c3 = -n3, -c3
            if n3 @ nvec > math.cos(math.radians(15)) and abs(c3 - c) < 0.08 * r:
                nvec, c = n3, c3
    s = c - float(nvec @ np.array([cx, cy]))
    depth = (r - s) * k
    if debug is not None:
        debug.update(circle=(cx, cy, r), ends=(p1, p2), line=(nvec, c), depth=depth)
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
        rms_limit = MAX_CIRCLE_RMS_FRAC * R_MM / cs.mm_per_px  # px, same gate as in the shot
        quality = 1.0 - min(1.0, (cs.circle_rms_px or 0.0) / rms_limit) * 0.5
        shots.append(_Shot(diag, raw={zone: cs.depth_mm}, quality=quality))
    return assemble(shots, calib, "unknown", element_id, t0, ENGINE)
