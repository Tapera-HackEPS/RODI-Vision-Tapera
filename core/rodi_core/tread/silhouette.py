"""L3 silhouette and sub-pixel top-of-rubber profile in the rectified ROI.

Input is the output of ``rectify``: the card's profile ROI in metric
coordinates (see ``rectify.py`` for the pixel convention). The tyre is the
largest dark blob entering from the ROI's bottom edge (the card's bottom).
"""

from __future__ import annotations

import cv2
import numpy as np

from rodi_core.tread.card import CARD
from rodi_core.tread.rectify import rect_row_to_y_mm

# The 1 mm ruler (spine at x = 45 mm, ticks up to 48.5 mm) is dark and runs
# to the card's bottom edge; columns left of this are never rubber.
RULER_CLEAR_X_MM = 49.0
EDGE_SEARCH_MM = 0.5  # refine the edge within +-0.5 mm of the mask boundary
GRAD_SIGMA_MM = 0.5  # isotropic smoothing before the vertical gradient (0.1 -> 0.4 mm error at blur 3, tilted; 0.5 -> 0.03)
MEDIAN_MM = 0.5  # median filter length along x


def rubber_mask(rect: np.ndarray, px_per_mm: float) -> np.ndarray:
    """Binary mask (uint8 0/1) of the tyre: Lab-L Otsu, open/close, largest
    dark component touching the bottom edge. Ruler columns are excluded."""
    L = _lightness(rect)
    _, dark = cv2.threshold(L, 0, 1, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    k = max(3, int(round(0.4 * px_per_mm)) | 1)
    ker = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
    dark = cv2.morphologyEx(dark, cv2.MORPH_OPEN, ker)
    dark = cv2.morphologyEx(dark, cv2.MORPH_CLOSE, ker)
    clear = int(np.ceil((RULER_CLEAR_X_MM - CARD.profile_roi_mm[0]) * px_per_mm))
    dark[:, : max(clear, 0)] = 0
    n, labels, stats, _ = cv2.connectedComponentsWithStats(dark, connectivity=4)
    bottom = set(int(v) for v in np.unique(labels[-1]) if v != 0)
    if not bottom:
        return np.zeros_like(dark)
    best = max(bottom, key=lambda i: stats[i, cv2.CC_STAT_AREA])
    return (labels == best).astype(np.uint8)


def _lightness(rect: np.ndarray) -> np.ndarray:
    if rect.ndim == 3:
        return cv2.cvtColor(rect, cv2.COLOR_BGR2LAB)[:, :, 0]
    return rect


def _gray(rect: np.ndarray) -> np.ndarray:
    return cv2.cvtColor(rect, cv2.COLOR_BGR2GRAY) if rect.ndim == 3 else rect


def extract_profile(rect: np.ndarray, px_per_mm: float) -> np.ndarray:
    """Top-of-rubber y (card mm, y down) for each rectified column; NaN where
    the column has no rubber.

    Per column: the first mask row from the top gives a coarse edge; the edge
    is then refined to sub-pixel as the peak of the (bright-to-dark) vertical
    gradient of the smoothed grey image within +-EDGE_SEARCH_MM, using a
    3-point parabola. Finally a NaN-aware running median over MEDIAN_MM.
    """
    s = float(px_per_mm)
    mask = rubber_mask(rect, s)
    h, w = mask.shape
    has = mask.any(axis=0)
    first = np.argmax(mask, axis=0)

    # Edge refinement runs on plain grey, NOT Lab L: L is a cube-root of
    # luminance, which skews a symmetric blurred edge and moved the gradient
    # peak 0.03-0.3 mm towards the dark side (measured, blur 1-4 px).
    L = _gray(rect).astype(np.float32)
    L = cv2.GaussianBlur(L, (0, 0), max(GRAD_SIGMA_MM * s, 0.5))
    grad = np.zeros_like(L)
    grad[1:-1] = (L[:-2] - L[2:]) * 0.5  # > 0 where it gets darker going down

    r = max(2, int(round(EDGE_SEARCH_MM * s)))
    offs = np.arange(-r, r + 1)
    rows = np.clip(first[None, :] + offs[:, None], 1, h - 2)  # (2r+1, w)
    cols = np.broadcast_to(np.arange(w), rows.shape)
    g = grad[rows, cols]
    k = np.argmax(g, axis=0)
    k = np.clip(k, 1, len(offs) - 2)
    c = np.arange(w)
    gm, g0, gp = g[k - 1, c], g[k, c], g[k + 1, c]
    den = gm - 2 * g0 + gp
    delta = np.where(den < 0, 0.5 * (gm - gp) / np.where(den == 0, -1, den), 0.0)
    row = rows[k, c] + np.clip(delta, -0.5, 0.5)
    # The gradient between rows i and i+1 is centred at i (central difference),
    # so ``row`` is directly the edge position in row coordinates.
    y = rect_row_to_y_mm(row, s)
    y[~has] = np.nan
    return _nan_median(y, max(1, int(round(MEDIAN_MM * s)) | 1))


def _nan_median(y: np.ndarray, n: int) -> np.ndarray:
    if n <= 1:
        return y
    pad = n // 2
    yp = np.pad(y, pad, constant_values=np.nan)
    win = np.lib.stride_tricks.sliding_window_view(yp, n)
    out = np.full_like(y, np.nan)
    ok = ~np.isnan(y)
    if ok.any():
        with np.errstate(all="ignore"):
            out[ok] = np.nanmedian(win[ok], axis=1)
    return out

