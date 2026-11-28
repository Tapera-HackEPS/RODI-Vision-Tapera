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


def preprocess_variants(img: np.ndarray) -> list[np.ndarray]:
    """Original, CLAHE on L, unsharp mask, and each of those rotated by 180 degrees."""
    base = _bgr(img)
    lab = cv2.cvtColor(base, cv2.COLOR_BGR2LAB)
    l, a, b = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(l)
    clahe_img = cv2.cvtColor(cv2.merge([clahe, a, b]), cv2.COLOR_LAB2BGR)
    blur = cv2.GaussianBlur(base, (0, 0), 3)
    unsharp = cv2.addWeighted(base, 1.5, blur, -0.5, 0)
    straight = [base, clahe_img, unsharp]
    return straight + [cv2.rotate(v, cv2.ROTATE_180) for v in straight]
