"""L3 linear calibration ``gauge ~ a * raw + b`` against depth-gauge readings.

``fit_calibration`` is used by ``eval_l3 --fit``; ``load_calibration`` by the
CLI and the API. The calibration is applied to RAW (unrounded) depths.
"""

from __future__ import annotations

import json
import math
from collections.abc import Sequence
from pathlib import Path

import numpy as np
from pydantic import ValidationError

from rodi_core.contract.v1 import Calibration

MIN_POINTS_AFFINE = 8  # below this only the offset b is fitted (a = 1)


def apply_calibration(raw_mm: float, calib: Calibration) -> float:
    """``a * raw + b``, clamped at 0 (a depth is never negative)."""
    return max(0.0, calib.a * raw_mm + calib.b)


def _validate(c: Calibration) -> Calibration:
    if not (math.isfinite(c.a) and math.isfinite(c.b)) or c.a <= 0:
        raise ValueError(f"a must be finite and > 0 and b finite, got a={c.a!r}, b={c.b!r}")
    return c


def load_calibration(path: str | Path | None) -> Calibration:
    """Identity for None; otherwise a JSON file ``{id, a, b}``.

    Raises ValueError with a clear message if the file is missing or invalid.
    """
    if path is None:
        return Calibration()
    p = Path(path)
    if not p.is_file():
        raise ValueError(f"calibration file not found: {p}")
    try:
        return _validate(Calibration.model_validate(json.loads(p.read_text(encoding="utf-8"))))
    except (OSError, UnicodeError, json.JSONDecodeError, ValidationError, ValueError) as e:
        raise ValueError(f"invalid calibration file {p}: {e}") from e


def _fit(r: np.ndarray, g: np.ndarray, affine: bool) -> tuple[float, float]:
    if affine and np.ptp(r) > 1e-9:
        a, b = np.polyfit(r, g, 1)
        if a > 0:
            return float(a), float(b)
    return 1.0, float(np.mean(g - r))  # offset only (also the fallback)


def fit_calibration(raw: Sequence[float], gauge: Sequence[float]) -> tuple[Calibration, float, float]:
    """Least-squares fit plus leave-one-out MAE (before = identity, after = LOO).

    Fewer than MIN_POINTS_AFFINE points: only ``b`` (a = 1). Otherwise ``a``
    and ``b``; a degenerate or non-positive slope falls back to offset only.
    The model form is chosen from the full n and kept for every LOO fold.
    """
    r = np.asarray(raw, dtype=np.float64)
    g = np.asarray(gauge, dtype=np.float64)
    if r.shape != g.shape or r.ndim != 1:
        raise ValueError("raw and gauge must be 1-D and of equal length")
    ok = np.isfinite(r) & np.isfinite(g)
    r, g = r[ok], g[ok]
    n = r.size
    if n == 0:
        raise ValueError("no finite (raw, gauge) pairs to fit")
    affine = n >= MIN_POINTS_AFFINE
    a, b = _fit(r, g, affine)
    before = float(np.mean(np.abs(r - g)))
    if n == 1:
        after = before  # nothing to leave out
    else:
        errs = []
        for i in range(n):
            m = np.arange(n) != i
            ai, bi = _fit(r[m], g[m], affine)
            errs.append(abs(max(0.0, ai * r[i] + bi) - g[i]))
        after = float(np.mean(errs))
    cid = f"fit-{'affine' if affine else 'offset'}-n{n}"
    return Calibration(id=cid, a=a, b=b), before, after
