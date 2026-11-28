"""Cheap image variants that give the OCR several chances to read the same sidewall."""
from __future__ import annotations

import cv2
import numpy as np


def _bgr(img: np.ndarray) -> np.ndarray:
    if img.ndim == 2:
        return cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    if img.shape[2] == 4:
        return cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
    return img


def texture_map(img: np.ndarray) -> np.ndarray:
    """Local contrast (std dev), so smooth raised letters on a ribbed sidewall come out dark on light.

    Black-on-black sidewall text has the same brightness as the rubber around it; what differs is
    the texture (the ribs). The window is about one rib period on a sidewall that fills the frame.
    """
    g = cv2.cvtColor(_bgr(img), cv2.COLOR_BGR2GRAY).astype(np.float32)
    k = max(7, (g.shape[0] // 50) | 1)
    m = cv2.blur(g, (k, k))
    sd = np.sqrt(np.maximum(cv2.blur(g * g, (k, k)) - m * m, 0))
    sd = cv2.GaussianBlur(sd, (0, 0), k / 4)
    out = cv2.normalize(sd, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
    return cv2.cvtColor(out, cv2.COLOR_GRAY2BGR)


def preprocess_variants(img: np.ndarray) -> list[np.ndarray]:
    """Original, CLAHE on L, unsharp mask, texture map, and each of those rotated by 180 degrees."""
    base = _bgr(img)
    lab = cv2.cvtColor(base, cv2.COLOR_BGR2LAB)
    l, a, b = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(l)
    clahe_img = cv2.cvtColor(cv2.merge([clahe, a, b]), cv2.COLOR_LAB2BGR)
    blur = cv2.GaussianBlur(base, (0, 0), 3)
    unsharp = cv2.addWeighted(base, 1.5, blur, -0.5, 0)
    straight = [base, clahe_img, unsharp, texture_map(base)]
    return straight + [cv2.rotate(v, cv2.ROTATE_180) for v in straight]
