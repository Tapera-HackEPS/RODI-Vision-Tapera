"""L3 measurement card: geometry spec and raster renderer.

Conventions (binding for the whole L3 pipeline):

- Card coordinates are millimetres, origin (0, 0) at the card's top-left
  corner, x to the right, y DOWN.
- ``CARD.markers[id]`` is the top-left corner of marker ``id``.
- ``marker_corners_mm(id)`` returns the 4 corners in OpenCV ArUco order
  (TL, TR, BR, BL), matching ``cv2.aruco.ArucoDetector.detectMarkers``.
- The card is A4 landscape width (297 mm) by 180 mm. The tyre's tread profile
  enters from the bottom edge into ``profile_roi_mm`` (x0, y0, x1, y1), the
  matte white backdrop between the markers.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import cv2
import numpy as np


@dataclass(frozen=True)
class CardSpec:
    width_mm: float = 297
    height_mm: float = 180
    dictionary: int = cv2.aruco.DICT_4X4_50
    marker_mm: float = 30
    markers: dict[int, tuple[float, float]] = field(
        default_factory=lambda: {0: (10, 10), 1: (257, 10), 2: (10, 90), 3: (257, 90)}
    )
    profile_roi_mm: tuple[float, float, float, float] = (45, 20, 252, 180)
    orientation_text: str = "VEHICLE SIDE ←"  # arrow points left (towards -x)


CARD = CardSpec()

WHITE = 255
INK = 0


def marker_corners_mm(marker_id: int) -> np.ndarray:
    """Corners of ``marker_id`` in card mm, OpenCV order TL, TR, BR, BL (float64, shape 4x2)."""
    x, y = CARD.markers[marker_id]  # KeyError for an unknown id
    s = CARD.marker_mm
    return np.array([[x, y], [x + s, y], [x + s, y + s], [x, y + s]], dtype=np.float64)


def _text(img: np.ndarray, text: str, x_mm: float, baseline_mm: float, height_mm: float, ppm: float) -> float:
    """Draw Hershey text with cap height ~height_mm; return its width in mm."""
    font = cv2.FONT_HERSHEY_SIMPLEX
    (_, h1), _ = cv2.getTextSize(text, font, 1.0, 1)
    scale = height_mm * ppm / h1
    thick = max(1, round(0.35 * ppm))
    org = (round(x_mm * ppm), round(baseline_mm * ppm))
    cv2.putText(img, text, org, font, scale, INK, thick, cv2.LINE_AA)
    (w, _), _ = cv2.getTextSize(text, font, scale, thick)
    return w / ppm


def render_card(px_per_mm: float) -> np.ndarray:
    """Render the card as a uint8 greyscale image of size round(180*ppm) x round(297*ppm).

    Pixel ``i`` covers card mm ``[i/ppm, (i+1)/ppm)``. At integer ``px_per_mm``
    marker edges fall exactly on pixel boundaries. Contents:

    - 4 ArUco markers (DICT_4X4_50, 30 mm) at ``CARD.markers``.
    - a vertical 1 mm ruler on the ROI's left edge (x = 45 mm, y 20..180),
      ticks drawn into the ROI and kept <= 3.5 mm long so they stay clear of
      the rubber, which starts at x >= 50 mm.
    - in the top strip (y < 20 mm, outside the ROI): the "VEHICLE SIDE" text
      followed by a left-pointing arrow, and a 100 mm print-scale check line
      labelled "measure: must be 100 mm".
    """
    ppm = float(px_per_mm)
    if ppm <= 0:
        raise ValueError("px_per_mm must be > 0")
    h, w = round(CARD.height_mm * ppm), round(CARD.width_mm * ppm)
    img = np.full((h, w), WHITE, dtype=np.uint8)
    d = cv2.aruco.getPredefinedDictionary(CARD.dictionary)

    side = round(CARD.marker_mm * ppm)
    for mid, (mx, my) in CARD.markers.items():
        m = cv2.aruco.generateImageMarker(d, mid, side)
        x0, y0 = round(mx * ppm), round(my * ppm)
        img[y0 : y0 + side, x0 : x0 + side] = m

    def P(x, y):
        return (round(x * ppm), round(y * ppm))

    line = max(1, round(0.2 * ppm))

    # 1 mm ruler along the ROI's left edge.
    rx, ry0, _, ry1 = CARD.profile_roi_mm
    cv2.line(img, P(rx, ry0), P(rx, ry1), INK, line)
    for i in range(int(ry1 - ry0) + 1):
        y = ry0 + i
        mm = int(y)
        length = 3.5 if mm % 10 == 0 else 2.5 if mm % 5 == 0 else 1.5
        cv2.line(img, P(rx, y), P(rx + length, y), INK, line)

    # Orientation: "VEHICLE SIDE" then an arrow pointing left.
    tw = _text(img, "VEHICLE SIDE", 50, 16, 4.0, ppm)
    ax0, ax1 = 50 + tw + 22, 50 + tw + 4
    cv2.arrowedLine(img, P(ax0, 14), P(ax1, 14), INK, max(1, round(0.5 * ppm)), cv2.LINE_AA, tipLength=0.25)

    # 100 mm print-scale check line (x 150..250 mm, y 17 mm) with end ticks.
    cv2.line(img, P(150, 17), P(250, 17), INK, line)
    for x in (150, 250):
        cv2.line(img, P(x, 15), P(x, 19), INK, line)
    _text(img, "measure: must be 100 mm", 168, 13.5, 3.0, ppm)
    return img
