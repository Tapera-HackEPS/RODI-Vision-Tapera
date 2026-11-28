"""L3 quality gate: reasons to ask the receptionist for a retake."""

from __future__ import annotations

import cv2
import numpy as np

from rodi_core.tread.card import CARD, marker_corners_mm
from rodi_core.tread.rectify import CardPose

MIN_MARKER_PX = 60.0
MAX_TILT_DEG = 25.0
MAX_REPROJ_PX = 1.5
# Marker edge width (see ``marker_edge_sigma_px``), a contrast-invariant blur
# measure in photo pixels (higher = blurrier). Measured on synthetic scenes,
# flat 150 px markers | tilted 15/10 deg ~96 px markers:
#   blur 1: 1.68 | 1.63 (same at 0.4x and 0.25x contrast and at noise 6)
#   blur 3: 3.25 | 3.20     blur 4: 4.12 | 3.97     blur 4 + USM: 3.60 | 3.54
#   blur 5 + USM (amount 1.5, sigma 2): 4.47 | 4.25   blur 9: 7.02 | not found
# 3.75 sits midway between blur 3 and blur 5 + unsharp mask. Depth error of
# the full pipeline stays <= 0.06 mm up to blur 4. See the task-11 report.
MAX_EDGE_SIGMA_PX = 3.75
_GRAD_PERCENTILE = 99
_STEP_LO, _STEP_HI = 5, 95


def marker_edge_sigma_px(img: np.ndarray, pose: CardPose) -> float:
    """Median over markers of the equivalent Gaussian edge sigma (px).

    For a step of height C blurred by a Gaussian sigma, the peak gradient is
    C / (sigma * sqrt(2 pi)). Per marker crop, C is the P95 - P5 intensity
    spread and the peak gradient is the P99 of the gradient magnitude, so
    ``sigma = C / (sqrt(2 pi) * g)``. Both scale with contrast, so the ratio is
    contrast-invariant (a dim or low-contrast shot is not "blurry"), and being a
    first-derivative measure it is far less inflated by phone sharpening than
    var(Laplacian). A sigma-1 px pre-filter keeps noise out; it is included in
    the number (sharp ~1.6 px). Only marker crops are used so the white
    backdrop does not dilute it.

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
    quads = pose.marker_corners_px or _projected_markers(pose)
    for c in quads:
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
        vals.append(float((hi - lo) / (np.sqrt(2 * np.pi) * g)))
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
    if pose.min_marker_px < MIN_MARKER_PX:
        reasons.append("markers_too_small")
    if pose.tilt_deg > MAX_TILT_DEG:
        reasons.append("card_tilted")
    if pose.reproj_px > MAX_REPROJ_PX:
        reasons.append("reprojection_error")
    if marker_edge_sigma_px(img, pose) > MAX_EDGE_SIGMA_PX:
        reasons.append("blurry")
    return reasons
