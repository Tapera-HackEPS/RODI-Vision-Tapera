"""L3 quality gate: reasons to ask the receptionist for a retake."""

from __future__ import annotations

import cv2
import numpy as np

from rodi_core.tread.card import CARD, marker_corners_mm
from rodi_core.tread.rectify import CardPose

MIN_MARKER_PX = 60.0
MAX_TILT_DEG = 25.0
MAX_REPROJ_PX = 1.5
# Marker sharpness (see ``marker_sharpness``), measured on synthetic scenes
# (noise 2), flat 150 px markers | tilted 15/10 deg ~96 px markers, with the
# worst depth error of the full pipeline in brackets:
#   blur 1: 529 | 293 (0.02)       blur 3: 102 | 70 (0.03)
#   blur 4:  60 | 44  (<=0.06)     blur 5:  40 | 31 (0.04 | 0.13)
#   blur 6:  28 | 24  (<=0.13)     blur 9:  12 | card not found
# 40 keeps every shot measured within 0.06 mm and rejects blur >= ~5 px.
MIN_SHARPNESS = 40.0


def marker_sharpness(img: np.ndarray, pose: CardPose) -> float:
    """Median over markers of var(Laplacian) inside each marker crop, x side/100.

    Only marker crops are used so the white backdrop does not dilute the
    measure. A Gaussian pre-filter (sigma 1 px) keeps sensor noise from
    inflating it. A step edge blurred by sigma has a Laplacian ~ C/sigma^2, so
    the variance is ~ (edge length / crop area) / sigma^3, i.e. ~ 1/(side *
    sigma^3); multiplying by the side removes the edge-density term, so the
    number tracks pixel blur, comparable across marker sizes.

    Uses the detected corners stored in the pose; if there are none (a pose
    built by hand), the card's marker corners are projected through the
    homography instead.
    """
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img
    gray = cv2.GaussianBlur(gray.astype(np.float32), (0, 0), 1.0)
    h, w = gray.shape
    vals = []
    quads = pose.marker_corners_px or _projected_markers(pose)
    for c in quads:
        x0, y0 = np.floor(c.min(axis=0)).astype(int)
        x1, y1 = np.ceil(c.max(axis=0)).astype(int) + 1
        x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, w), min(y1, h)
        if x1 - x0 < 8 or y1 - y0 < 8:
            continue
        crop = gray[y0:y1, x0:x1]
        side = float(np.mean(np.linalg.norm(c - np.roll(c, -1, axis=0), axis=1)))
        vals.append(float(cv2.Laplacian(crop, cv2.CV_32F).var()) * side / 100.0)
    return float(np.median(vals)) if vals else 0.0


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
    if marker_sharpness(img, pose) < MIN_SHARPNESS:
        reasons.append("blurry")
    return reasons
