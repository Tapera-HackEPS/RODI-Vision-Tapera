"""L3 card pose and metric rectification.

Pixel conventions:

- Photo pixels follow OpenCV: the CENTRE of pixel (u, v) is the integer point
  (u, v), the same convention as ``cv2.aruco`` corners and ``cv2.remap``.
- ``CardPose.H_img_to_mm`` maps photo pixels to card mm (origin top-left,
  y down; see ``card.py``).
- ``rectify`` returns only the profile ROI ``CARD.profile_roi_mm`` at
  ``px_per_mm``. Rectified pixel (row i, col j) covers card mm
  ``[x0 + j/ppm, x0 + (j+1)/ppm) x [y0 + i/ppm, y0 + (i+1)/ppm)``, so its centre
  is ``(x0 + (j + 0.5)/ppm, y0 + (i + 0.5)/ppm)``. Use ``rect_col_to_x_mm`` /
  ``rect_row_to_y_mm`` rather than repeating that arithmetic.
"""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from rodi_core.tread.card import CARD, marker_corners_mm

MIN_MARKERS = 3


@dataclass(frozen=True)
class CardPose:
    H_img_to_mm: np.ndarray  # 3x3, photo px -> card mm
    reproj_px: float  # RMS corner reprojection error, photo px
    min_marker_px: float  # shortest marker side seen in the photo, px
    tilt_deg: float  # out-of-plane angle of the card vs the image plane
    n_markers: int
    marker_corners_px: tuple[np.ndarray, ...] = ()  # detected corners (4x2) per marker, for the quality gate


def _detector() -> cv2.aruco.ArucoDetector:
    params = cv2.aruco.DetectorParameters()
    params.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
    params.cornerRefinementWinSize = 5
    params.cornerRefinementMaxIterations = 50
    params.cornerRefinementMinAccuracy = 0.01
    return cv2.aruco.ArucoDetector(cv2.aruco.getPredefinedDictionary(CARD.dictionary), params)


def _to_gray(img: np.ndarray) -> np.ndarray:
    return cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img


def _apply(H: np.ndarray, pts: np.ndarray) -> np.ndarray:
    q = np.c_[pts, np.ones(len(pts))] @ H.T
    return q[:, :2] / q[:, 2:]


def tilt_from_homography(H_mm_to_img: np.ndarray, at_mm: tuple[float, float]) -> float:
    """Out-of-plane tilt (deg) from the anisotropy of the local affine map.

    The Jacobian J of card-mm -> photo-px at ``at_mm`` (the card centre) is,
    under weak perspective, s * [r1 r2] restricted to the image plane, whose
    singular values are s and s*cos(tilt). So tilt = arccos(sigma_min/sigma_max).
    It needs no camera intrinsics (the phone's focal length at 2x zoom is
    unknown). Measured: 18.0 deg for ``homography_for(15, 10, 380)`` (true
    angle between card normal and optical axis 18.0 deg) and 40.0 deg for
    ``homography_for(40, 0, 380)``; ~0 deg for the unwarped card.
    """
    p = np.array([at_mm[0], at_mm[1], 1.0])
    q = H_mm_to_img @ p
    w = q[2]
    J = (H_mm_to_img[:2, :2] * w - np.outer(q[:2], H_mm_to_img[2, :2])) / (w * w)
    s = np.linalg.svd(J, compute_uv=False)
    return float(np.degrees(np.arccos(np.clip(s[1] / s[0], 0.0, 1.0))))


def _markers_at(gray: np.ndarray) -> dict[int, np.ndarray]:
    corners, ids, _ = _detector().detectMarkers(gray)
    found: dict[int, np.ndarray] = {}
    if ids is None:
        return found
    for c, i in zip(corners, ids.flatten()):
        i = int(i)
        if i in CARD.markers and i not in found:
            found[i] = c.reshape(4, 2).astype(np.float64)
    return found


def _find_markers(gray: np.ndarray) -> dict[int, np.ndarray]:
    """Card markers at full resolution; if fewer than 3, retry on a 2x/4x
    downscaled copy (a heavily blurred photo is still found there, so the gate
    can say "blurry" instead of "card_not_found"). Corners from a downscaled
    pass are mapped back with the pixel-centre convention
    (full = (small + 0.5) * f - 0.5) and refined with cornerSubPix at full res.
    """
    found = _markers_at(gray)
    for f in (2, 4):
        if len(found) >= MIN_MARKERS:
            break
        small = cv2.resize(gray, None, fx=1 / f, fy=1 / f, interpolation=cv2.INTER_AREA)
        coarse = _markers_at(small)
        if len(coarse) < MIN_MARKERS:
            continue
        pts = np.concatenate([(coarse[i] + 0.5) * f - 0.5 for i in sorted(coarse)]).astype(np.float32)
        crit = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 50, 0.01)
        cv2.cornerSubPix(gray, pts, (2 * f + 1, 2 * f + 1), (-1, -1), crit)
        found = {i: pts[4 * k : 4 * k + 4].astype(np.float64) for k, i in enumerate(sorted(coarse))}
    return found


def detect_card(img: np.ndarray) -> CardPose | None:
    """Detect the card's ArUco markers and fit photo-px -> card-mm.

    Returns None if fewer than ``MIN_MARKERS`` of the card's markers are found.
    """
    if img is None or img.size == 0:
        return None
    found = _find_markers(_to_gray(img))
    if len(found) < MIN_MARKERS:
        return None

    img_pts = np.concatenate([found[i] for i in sorted(found)])
    mm_pts = np.concatenate([marker_corners_mm(i) for i in sorted(found)])
    H, _ = cv2.findHomography(img_pts, mm_pts, cv2.RANSAC, 1.0)
    if H is None:
        return None
    H_inv = np.linalg.inv(H)
    reproj = float(np.sqrt(np.mean(np.sum((_apply(H_inv, mm_pts) - img_pts) ** 2, axis=1))))
    sides = [np.linalg.norm(c - np.roll(c, -1, axis=0), axis=1).min() for c in found.values()]
    tilt = tilt_from_homography(H_inv / H_inv[2, 2], (CARD.width_mm / 2, CARD.height_mm / 2))
    return CardPose(
        H_img_to_mm=H / H[2, 2],
        reproj_px=reproj,
        min_marker_px=float(min(sides)),
        tilt_deg=tilt,
        n_markers=len(found),
        marker_corners_px=tuple(found[i] for i in sorted(found)),
    )


def rect_col_to_x_mm(col, px_per_mm: float):
    return CARD.profile_roi_mm[0] + (np.asarray(col, dtype=np.float64) + 0.5) / px_per_mm


def rect_row_to_y_mm(row, px_per_mm: float):
    return CARD.profile_roi_mm[1] + (np.asarray(row, dtype=np.float64) + 0.5) / px_per_mm


def rectify(img: np.ndarray, pose: CardPose, px_per_mm: float = 20) -> np.ndarray:
    """Warp the profile ROI into metric card coordinates (1 px = 1/px_per_mm mm)."""
    x0, y0, x1, y1 = CARD.profile_roi_mm
    s = float(px_per_mm)
    mm_to_rect = np.array([[s, 0, -x0 * s - 0.5], [0, s, -y0 * s - 0.5], [0, 0, 1]], dtype=np.float64)
    M = mm_to_rect @ pose.H_img_to_mm
    size = (round((x1 - x0) * s), round((y1 - y0) * s))
    return cv2.warpPerspective(img, M, size, flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
