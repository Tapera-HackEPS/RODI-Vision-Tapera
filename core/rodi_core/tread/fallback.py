"""L3 fallback when no shot is usable: all-null depths, never a guess.

The receptionist is asked to retake or to enter the depths by hand.
"""

from __future__ import annotations

from rodi_core.contract.v1 import Calibration, Envelope, ImageDiag, L3Result

ENGINE = "fallback"


def fallback_envelope(
    images: list[ImageDiag], calib: Calibration, orientation: str, warnings: list[str],
    element_id: str, processing_ms: int,
) -> Envelope[L3Result]:
    nulls = {"inner": None, "centre": None, "outer": None}
    result = L3Result(
        depth_mm=dict(nulls),
        raw_depth_mm=dict(nulls),
        images=images,
        calibration=calib,
        orientation=orientation,
    )
    return Envelope[L3Result](
        level=3,
        element_id=element_id,
        status="failed",
        result=result,
        confidence=0.0,
        warnings=[*warnings, "no usable tread photo: retake or enter the depths by hand"],
        engine=ENGINE,
        processing_ms=processing_ms,
    )
