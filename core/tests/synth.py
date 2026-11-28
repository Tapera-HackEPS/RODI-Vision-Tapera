"""Synthetic L3 scenes with exact ground truth (test helper).

The scene mimics the L3 protocol: the card stands upright in the tyre's
cross-section plane and the tread profile is a dark silhouette entering from
the card's bottom edge. Ribs reach up to a gently curved crown line; grooves
are rectangular notches dipping down from it. The white backdrop sits above.

Exactness:
  The scene is rasterised once in card-mm space at ``INTERNAL_PX_PER_MM`` with
  analytic area coverage of the rubber (exact for the horizontal crown and
  groove-bottom edges, 8x supersampled across groove walls), then warped ONCE
  with the combined transform internal-px -> card-mm -> output-px. Only
  symmetric filters (anti-alias prefilter, blur) follow, so edges stay where
  ``truth`` says.

Pixel convention:
  ``truth["H_mm_to_px"]`` maps card mm to OpenCV pixel coordinates, where the
  CENTRE of pixel (u, v) is the integer point (u, v), the same convention as
  ``cv2.aruco`` corners, ``cornerSubPix`` and ``cv2.remap``. In the unwarped
  case this is ``u = x_mm * px_per_mm - 0.5``.
"""

from __future__ import annotations

from collections.abc import Sequence

import cv2
import numpy as np

from rodi_core.tread.card import CARD, render_card

INTERNAL_PX_PER_MM = 10
TREAD_X_MM = (50.0, 247.0)  # rubber only here (ruling R4); markers 2/3 stay clear
SHOULDER_R_MM = 8.0
PAPER, INK, RUBBER, BACKGROUND = 230.0, 25.0, 35.0, 128.0
_SUBCOLS = 8


def homography_for(
    yaw_deg: float,
    pitch_deg: float,
    dist_mm: float,
    focal_px: float = 1500.0,
    canvas: tuple[int, int] = (1600, 1200),
) -> np.ndarray:
    """Pinhole view of the card: card mm -> canvas pixels (3x3, H[2,2] == 1).

    The card centre (148.5, 90) mm sits on the optical axis at ``dist_mm``.
    The card is rotated by ``yaw_deg`` about its vertical (y) axis, then by
    ``pitch_deg`` about its horizontal (x) axis: R = Ry(yaw) @ Rx(pitch).
    The principal point is the canvas centre ((W-1)/2, (H-1)/2) in OpenCV's
    pixel-centre convention. At 380 mm and f = 1500 px the card is about
    3.9 px/mm (a 30 mm marker is ~118 px); the whole card stays on the
    1600x1200 canvas for |yaw|, |pitch| <= 25 deg (and for yaw 40 deg).
    """
    W, Hc = canvas
    K = np.array([[focal_px, 0, (W - 1) / 2], [0, focal_px, (Hc - 1) / 2], [0, 0, 1]], dtype=np.float64)
    a, b = np.radians(yaw_deg), np.radians(pitch_deg)
    Ry = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
    Rx = np.array([[1, 0, 0], [0, np.cos(b), -np.sin(b)], [0, np.sin(b), np.cos(b)]])
    R = Ry @ Rx
    t = np.array([0.0, 0.0, float(dist_mm)])
    centre = np.array([[1, 0, -CARD.width_mm / 2], [0, 1, -CARD.height_mm / 2], [0, 0, 1]], dtype=np.float64)
    H = K @ np.column_stack([R[:, 0], R[:, 1], t]) @ centre
    return H / H[2, 2]


def crown_y(truth: dict, x_mm) -> np.ndarray | float:
    """Crown line y (mm) at x: a parabola, ``rib_top_y_mm`` at the tread centre,
    sagging by ``crown_sag_mm`` (downwards, +y) at the tread edges."""
    x0, x1 = truth["tread_x_mm"]
    xc, half = (x0 + x1) / 2, (x1 - x0) / 2
    return truth["rib_top_y_mm"] + truth["crown_sag_mm"] * ((np.asarray(x_mm, dtype=np.float64) - xc) / half) ** 2


def _top_edge(x_mm: np.ndarray, truth: dict) -> np.ndarray:
    """Rubber top edge y (mm) per x; +inf where there is no rubber."""
    x0, x1 = truth["tread_x_mm"]
    r = truth["shoulder_r_mm"]
    top = crown_y(truth, x_mm)
    top = np.where((x_mm < x0) | (x_mm >= x1), np.inf, top)
    # Rounded shoulders: quarter circles of radius r falling away at both ends.
    for edge, inner in ((x0, x0 + r), (x1, x1 - r)):
        m = (np.minimum(edge, inner) <= x_mm) & (x_mm < np.maximum(edge, inner))
        dx = np.abs(x_mm[m] - inner)
        top[m] = crown_y(truth, inner) + r - np.sqrt(np.maximum(r * r - dx * dx, 0.0))
    for gx, gw, bottom in zip(truth["groove_x_mm"], truth["groove_w_mm"], truth["groove_bottom_y_mm"]):
        m = (gx - gw / 2 <= x_mm) & (x_mm < gx + gw / 2)
        top[m] = np.maximum(top[m], bottom)
    return top


def render_scene(
    groove_depths_mm: Sequence[float],
    groove_x_mm: Sequence[float],
    groove_w_mm: float | Sequence[float] = 8,
    rib_top_y_mm: float = 110,
    H: np.ndarray | None = None,
    noise: float = 2.0,
    blur: float = 1.0,
    *,
    px_per_mm: float = 5.0,
    crown_sag_mm: float = 1.0,
    seed: int = 0,
    canvas: tuple[int, int] = (1600, 1200),
) -> tuple[np.ndarray, dict]:
    """Render the card with a tread profile; return (BGR uint8 image, truth).

    Groove depth is measured DOWNWARD (+y) from the crown line evaluated at
    the groove centre: ``groove_bottom_y = crown_y(x_centre) + depth``. Groove
    bottoms are flat and walls vertical. The crown sags at most 1.5 mm.

    ``H`` maps card mm to output pixels (see ``homography_for``); output is
    ``canvas`` (W, H). With ``H=None`` the output is the unwarped card at
    ``px_per_mm`` (default 5: a 30 mm marker is 150 px). ``noise`` is the
    Gaussian sigma in 8-bit grey levels, ``blur`` the Gaussian sigma in output
    pixels; ``seed`` fixes the noise.
    """
    depths = [float(d) for d in groove_depths_mm]
    xs = [float(x) for x in groove_x_mm]
    if len(depths) != len(xs):
        raise ValueError("groove_depths_mm and groove_x_mm differ in length")
    ws = [float(groove_w_mm)] * len(xs) if np.isscalar(groove_w_mm) else [float(w) for w in groove_w_mm]
    if len(ws) != len(xs):
        raise ValueError("groove_w_mm length does not match groove_x_mm")
    if not 0 <= crown_sag_mm <= 1.5:
        raise ValueError("crown_sag_mm must be within [0, 1.5]")

    truth: dict = {
        "depths": depths,
        "groove_x_mm": list(groove_x_mm),
        "groove_w_mm": ws,
        "rib_top_y_mm": rib_top_y_mm,
        "crown_sag_mm": crown_sag_mm,
        "tread_x_mm": TREAD_X_MM,
        "shoulder_r_mm": SHOULDER_R_MM,
        "px_per_mm": px_per_mm,  # nominal: the true scale only when H is None
    }
    x0, x1 = TREAD_X_MM
    for x, w, d in zip(xs, ws, depths):
        if d < 0 or w <= 0:
            raise ValueError("groove depth must be >= 0 and width > 0")
        if x - w / 2 < x0 + SHOULDER_R_MM or x + w / 2 > x1 - SHOULDER_R_MM:
            raise ValueError(f"groove at x={x} mm (w={w}) leaves the flat tread")
    crown_at = [float(crown_y(truth, x)) for x in xs]
    truth["crown_y_at_groove_mm"] = crown_at
    truth["groove_bottom_y_mm"] = [c + d for c, d in zip(crown_at, depths)]
    if max(truth["groove_bottom_y_mm"], default=0) >= CARD.height_mm:
        raise ValueError("groove bottom below the card")

    # 1) Rasterise in card-mm space. Internal pixel j covers mm [j/S, (j+1)/S).
    S = INTERNAL_PX_PER_MM
    card = render_card(S).astype(np.float32)
    card = INK + (card / 255.0) * (PAPER - INK)
    hi, wi = card.shape
    rows = np.arange(hi, dtype=np.float32)[:, None] + 1.0
    cov = np.zeros((hi, wi), dtype=np.float32)
    for k in range(_SUBCOLS):
        xk = (np.arange(wi) + (k + 0.5) / _SUBCOLS) / S
        t = (_top_edge(xk, truth) * S).astype(np.float32)  # top edge in internal px units
        cov += np.clip(rows - t[None, :], 0.0, 1.0)
    cov /= _SUBCOLS
    scene = card * (1.0 - cov) + RUBBER * cov

    # 2) One combined warp: internal px (OpenCV centres) -> card mm -> output px.
    if H is None:
        Hm = np.array([[px_per_mm, 0, -0.5], [0, px_per_mm, -0.5], [0, 0, 1]], dtype=np.float64)
        size = (round(CARD.width_mm * px_per_mm), round(CARD.height_mm * px_per_mm))
    else:
        Hm = np.asarray(H, dtype=np.float64)
        size = tuple(canvas)
    int_to_mm = np.array([[1 / S, 0, 0.5 / S], [0, 1 / S, 0.5 / S], [0, 0, 1]], dtype=np.float64)
    M = Hm @ int_to_mm
    # Anti-alias prefilter (symmetric, so it does not move edges), sized for the
    # local output scale at the card centre.
    c = np.array([CARD.width_mm / 2, CARD.height_mm / 2, 1.0])
    J = _jacobian(Hm, c)
    out_ppm = float(np.sqrt(abs(np.linalg.det(J))))
    f = S / out_ppm
    if f > 1:
        scene = cv2.GaussianBlur(scene, (0, 0), 0.5 * np.sqrt(f * f - 1))
    out = cv2.warpPerspective(
        scene, M, size, flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=BACKGROUND
    )

    # 3) Camera effects in output pixels.
    if blur > 0:
        out = cv2.GaussianBlur(out, (0, 0), blur)
    if noise > 0:
        out = out + np.random.default_rng(seed).normal(0.0, noise, out.shape).astype(np.float32)
    img = cv2.cvtColor(np.clip(np.rint(out), 0, 255).astype(np.uint8), cv2.COLOR_GRAY2BGR)

    truth.update(H_mm_to_px=Hm, image_size=size, noise=noise, blur=blur, seed=seed)
    return img, truth


def _jacobian(H: np.ndarray, p: np.ndarray) -> np.ndarray:
    q = H @ p
    w = q[2]
    return (H[:2, :2] * w - np.outer(q[:2], H[2, :2])) / (w * w)
