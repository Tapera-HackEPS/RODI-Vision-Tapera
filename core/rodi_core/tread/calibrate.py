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
# Safety (R20): a slope fitted over a narrow depth range is noise and can turn
# a 2 mm tyre into "OK". Affine is used only over >= 3 mm of raw range, with a
# within A_BOUNDS, and only if its LOO MAE beats offset-only's.
MIN_RAW_RANGE_AFFINE_MM = 3.0
A_BOUNDS = (0.8, 1.25)
# Safety: an offset beyond 1 mm means the gauge data or the capture protocol
# is wrong; such a calibration is refused rather than silently clamped.
MAX_ABS_B_MM = 1.0


def apply_calibration(raw_mm: float, calib: Calibration) -> float:
    """``a * raw + b``, clamped at 0 (a depth is never negative)."""
    return max(0.0, calib.a * raw_mm + calib.b)


def _validate(c: Calibration) -> Calibration:
    lo, hi = A_BOUNDS
    if not (math.isfinite(c.a) and math.isfinite(c.b)) or not lo <= c.a <= hi or abs(c.b) > MAX_ABS_B_MM:
        raise ValueError(
            f"a must be finite and within [{lo}, {hi}] and b finite with |b| <= {MAX_ABS_B_MM}, "
            f"got a={c.a!r}, b={c.b!r}"
        )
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


def _fit_offset(r: np.ndarray, g: np.ndarray) -> tuple[float, float]:
    return 1.0, float(np.mean(g - r))


def _fit_affine(r: np.ndarray, g: np.ndarray) -> tuple[float, float] | None:
    """Least-squares (a, b), or None if degenerate or a is outside A_BOUNDS."""
    if np.ptp(r) <= 1e-9:
        return None
    a, b = np.polyfit(r, g, 1)
    return (float(a), float(b)) if A_BOUNDS[0] <= a <= A_BOUNDS[1] else None


def _loo_mae(r: np.ndarray, g: np.ndarray, affine: bool) -> float:
    errs = []
    for i in range(r.size):
        m = np.arange(r.size) != i
        ab = (_fit_affine(r[m], g[m]) if affine else None) or _fit_offset(r[m], g[m])
        errs.append(abs(max(0.0, ab[0] * r[i] + ab[1]) - g[i]))
    return float(np.mean(errs))


def fit_calibration(raw: Sequence[float], gauge: Sequence[float]) -> tuple[Calibration, float, float]:
    """Fit ``gauge ~ a*raw + b``; return (calibration, LOO MAE before, after).

    ``before`` is the identity's MAE; ``after`` is the LOO MAE of the model
    actually returned. Offset-only (a = 1) is the default. Affine is used only
    if n >= MIN_POINTS_AFFINE, the raw range is >= MIN_RAW_RANGE_AFFINE_MM,
    the fitted a lies in A_BOUNDS and its LOO MAE beats offset-only's (in each
    LOO fold an out-of-bounds slope falls back to offset). The id names the
    model used. Raises ValueError if the returned offset is not finite or
    |b| > MAX_ABS_B_MM (never clamped).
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
    before = float(np.mean(np.abs(r - g)))
    a, b = _fit_offset(r, g)
    after = _loo_mae(r, g, affine=False) if n > 1 else before
    model = "offset"
    affine = _fit_affine(r, g) if n >= MIN_POINTS_AFFINE and np.ptp(r) >= MIN_RAW_RANGE_AFFINE_MM else None
    if affine is not None:
        loo_affine = _loo_mae(r, g, affine=True)
        if loo_affine < after:
            (a, b), after, model = affine, loo_affine, "affine"
    if not math.isfinite(b) or abs(b) > MAX_ABS_B_MM:
        raise ValueError(
            f"calibration offset out of bounds — check gauge data: b={b:+.3f} mm "
            f"({model} fit, n={n}), allowed |b| <= {MAX_ABS_B_MM} mm"
        )
    return Calibration(id=f"fit-{model}-n{n}", a=a, b=b), before, after
