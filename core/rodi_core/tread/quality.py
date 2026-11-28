"""L3 quality gate: reasons to ask the receptionist for a retake."""

from __future__ import annotations

import cv2
import numpy as np

from rodi_core.tread.card import CARD, marker_corners_mm
from rodi_core.tread.rectify import CardPose

MIN_MARKER_PX = 60.0
MAX_TILT_DEG = 25.0
# Both the blur and the reprojection gates are scale-aware (fix round 2): a
# shot is rejected only if the error is too big in card mm AND in photo px.
# The mm test makes a sharp 48 MP photo (600 px markers) pass; the px floor
# keeps sampling-limited small-marker shots (~60 px, ~2 px/mm) from failing.
# mm per px is CARD.marker_mm / median marker side in the photo.
#
# Reprojection: RMS corner residual. 0.3 mm == the old 1.5 px at 5 px/mm.
MAX_REPROJ_PX = 1.5
MAX_REPROJ_MM = 0.3
# Blur: equivalent Gaussian edge sigma of the marker edges (see
# ``marker_edge_sigma_px``). Sharp synthetic shots read 0.23-0.28 mm at any
# scale (1x..4x upscaled, ~65 px markers); blur 5 + unsharp mask reads
# 0.71-1.05 mm at 1x and 3x. 0.5 mm sits between them. Blur 3 px at 5 px/mm
# (0.6-0.76 mm) is also rejected. Full table in the task-11 report.
MAX_EDGE_SIGMA_MM = 0.5
MAX_EDGE_SIGMA_PX = 2.0
# The gauge itself (sigma-1 px pre-filter + 3x3 Sobel) adds ~sqrt(1.4) px in
# quadrature; it is removed so the value tracks the photo's own blur and
# scales with resolution (fitted: sharp scene 1.68 px at 1x -> 4.65 px at 4x,
# i.e. 0.233 mm asymptote).
_GAUGE_VAR_PX2 = 1.4
_GRAD_PERCENTILE = 99
_STEP_LO, _STEP_HI = 5, 95


def _marker_quads(pose: CardPose) -> tuple[np.ndarray, ...]:
    return pose.marker_corners_px or _projected_markers(pose)


def mm_per_px(pose: CardPose) -> float:
    """Card mm per photo px at the markers (median over markers of the mean side)."""
    sides = [float(np.mean(np.linalg.norm(c - np.roll(c, -1, axis=0), axis=1))) for c in _marker_quads(pose)]
    return CARD.marker_mm / float(np.median(sides))


def marker_edge_sigma_px(img: np.ndarray, pose: CardPose) -> float:
    """Median over markers of the photo's equivalent Gaussian edge sigma (px).

    For a step of height C blurred by a Gaussian sigma, the peak gradient is
    C / (sigma * sqrt(2 pi)). Per marker crop, C is the P95 - P5 intensity
    spread and the peak gradient is the P99 of the gradient magnitude, so
    ``sigma = C / (sqrt(2 pi) * g)``. Both scale with contrast, so the ratio is
    contrast-invariant, and as a first-derivative measure it is far less
    inflated by phone sharpening than var(Laplacian). A sigma-1 px pre-filter
    keeps noise out; its contribution (and the Sobel's) is removed in
    quadrature (``_GAUGE_VAR_PX2``). Only marker crops are used.

    Uses the detected corners stored in the pose; if there are none (a pose
    built by hand), the card's marker corners are projected through the
    homography instead. Returns inf if no crop is usable.
    """
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img
    gray = cv2.GaussianBlur(gray.astype(np.float32), (0, 0), 1.0)
    gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3) / 8.0
    gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3) / 8.0
    mag = np.hypot(gx, gy)
    h, w = gray.shape
    vals = []
    for c in _marker_quads(pose):
        x0, y0 = np.floor(c.min(axis=0)).astype(int)
        x1, y1 = np.ceil(c.max(axis=0)).astype(int) + 1
        x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, w), min(y1, h)
        if x1 - x0 < 8 or y1 - y0 < 8:
            continue
        lo, hi = np.percentile(gray[y0:y1, x0:x1], [_STEP_LO, _STEP_HI])
        g = float(np.percentile(mag[y0:y1, x0:x1], _GRAD_PERCENTILE))
        if hi - lo < 1.0 or g <= 0:
            vals.append(float("inf"))  # flat crop: no edges at all
            continue
        raw = float((hi - lo) / (np.sqrt(2 * np.pi) * g))
        vals.append(float(np.sqrt(max(raw * raw - _GAUGE_VAR_PX2, 0.0))))
    return float(np.median(vals)) if vals else float("inf")


def _projected_markers(pose: CardPose) -> tuple[np.ndarray, ...]:
    H = np.linalg.inv(pose.H_img_to_mm)
    out = []
    for mid in CARD.markers:
        q = np.c_[marker_corners_mm(mid), np.ones(4)] @ H.T
        out.append(q[:, :2] / q[:, 2:])
    return tuple(out)


def check_quality(img: np.ndarray, pose: CardPose | None) -> list[str]:
    """Reject reasons, empty if the shot is usable. Order is fixed."""
    if pose is None:
        return ["card_not_found"]
    reasons = []
    k = mm_per_px(pose)
    if pose.min_marker_px < MIN_MARKER_PX:
        reasons.append("markers_too_small")
    if pose.tilt_deg > MAX_TILT_DEG:
        reasons.append("card_tilted")
    if pose.reproj_px > MAX_REPROJ_PX and pose.reproj_px * k > MAX_REPROJ_MM:
        reasons.append("reprojection_error")
    sigma = marker_edge_sigma_px(img, pose)
    if sigma > MAX_EDGE_SIGMA_PX and sigma * k > MAX_EDGE_SIGMA_MM:
        reasons.append("blurry")
    return reasons
