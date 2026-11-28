"""Synthetic €1-coin-in-groove photos with a known depth (no real data needed)."""
from __future__ import annotations

import math

import cv2
import numpy as np

R_MM = 23.25 / 2
GOLD_BGR = (40, 165, 205)
SILVER_BGR = (185, 188, 190)
# Measured on a real €1 photo under indoor light: pale ring (S≈41), centre darker
# and bluish, light-grey dusty rib top, beige wall behind (same hue as the ring).
REAL_GOLD_BGR = (150, 190, 198)
REAL_SILVER_BGR = (150, 140, 128)
REAL_RUBBER_BGR = (150, 152, 155)
REAL_BG_BGR = (120, 150, 165)  # beige jacket/wall, darker than the ring
REAL_RIM_BGR = (95, 105, 110)  # the coin's edge shows as a thin darker line


def coin_scene(depth_mm: float, r_px: float = 220, tilt_deg: float = 0.0, aspect: float = 1.0,
               noise: float = 4.0, blur: float = 1.0, size: tuple[int, int] = (900, 900),
               centre: tuple[float, float] = (450, 420), seed: int = 0, realistic: bool = False,
               rotate: int = 0) -> np.ndarray:
    """Coin face-on, its bottom touching the groove floor; the near rib hides everything
    beyond the tread line, which sits ``depth_mm`` above the coin's lowest point."""
    rng = np.random.default_rng(seed)
    ss = 4  # supersample for anti-aliased edges
    h, w = size[1] * ss, size[0] * ss
    yy, xx = np.mgrid[0:size[1], 0:size[0]]
    bg = (110 + 30 * xx / size[0] + 10 * np.sin(yy / 37.0)).astype(np.float32)
    if realistic:
        bgc = np.array(REAL_BG_BGR, np.float32) * (0.85 + 0.15 * (bg / 140.0))[..., None]
        img = cv2.resize(bgc, (w, h), interpolation=cv2.INTER_NEAREST)
    else:
        img = cv2.resize(np.dstack([bg * 0.95, bg, bg * 1.05]), (w, h), interpolation=cv2.INTER_NEAREST)
    gold, silver = (REAL_GOLD_BGR, REAL_SILVER_BGR) if realistic else (GOLD_BGR, SILVER_BGR)
    cx, cy, r = centre[0] * ss, centre[1] * ss, r_px * ss
    axes_outer = (int(r), int(r * aspect))
    cv2.ellipse(img, (int(cx), int(cy)), axes_outer, 0, 0, 360, gold, -1, lineType=cv2.LINE_AA)
    cv2.ellipse(img, (int(cx), int(cy)), (int(r * 0.70), int(r * 0.70 * aspect)), 0, 0, 360, silver, -1,
                lineType=cv2.LINE_AA)
    if realistic:
        cv2.ellipse(img, (int(cx), int(cy)), axes_outer, 0, 0, 360, REAL_RIM_BGR, max(1, int(r * 0.012)),
                    lineType=cv2.LINE_AA)
    if realistic:  # embossed design: a few bright horizontal strokes on the centre
        for k in (-0.35, 0.1, 0.4):
            yk = int(cy + k * r * aspect)
            cv2.line(img, (int(cx - 0.45 * r), yk), (int(cx + 0.45 * r), yk), (200, 195, 190), max(1, int(r * 0.03)),
                     lineType=cv2.LINE_AA)
    # rubber: half-plane beyond the tread line (normal n points to the hidden side)
    t = math.radians(tilt_deg)
    n = np.array([math.sin(t), math.cos(t)])
    hidden = depth_mm / (R_MM / r_px) * ss
    p0 = np.array([cx, cy]) + n * (r * aspect - hidden)
    d = np.array([n[1], -n[0]])
    far = 4 * max(w, h)
    poly = np.array([p0 + d * far, p0 - d * far, p0 - d * far + n * far, p0 + d * far + n * far], np.int32)
    cv2.fillPoly(img, [poly], REAL_RUBBER_BGR if realistic else (38, 40, 42), lineType=cv2.LINE_AA)
    if realistic:  # dark groove shadow band a little below the rib edge, like real tread
        q0 = p0 + n * (0.18 * r)
        band = np.array([q0 + d * far, q0 - d * far, q0 - d * far + n * (0.05 * r), q0 + d * far + n * (0.05 * r)], np.int32)
        cv2.fillPoly(img, [band], (45, 45, 48), lineType=cv2.LINE_AA)
    img = cv2.resize(img, size, interpolation=cv2.INTER_AREA)
    if blur > 0:
        img = cv2.GaussianBlur(img, (0, 0), blur)
    img = img + rng.normal(0, noise, img.shape)
    img = np.clip(img, 0, 255).astype(np.uint8)
    return np.ascontiguousarray(np.rot90(img, k=rotate)) if rotate else img


def rubber_only(size: tuple[int, int] = (900, 900), seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    img = np.full((size[1], size[0], 3), 45, np.float32) + rng.normal(0, 6, (size[1], size[0], 3))
    return np.clip(img, 0, 255).astype(np.uint8)
