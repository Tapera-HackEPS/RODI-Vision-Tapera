"""Pydantic response schemas for vision-AI output. Model output is always validated here."""
from __future__ import annotations

from pydantic import BaseModel


class SidewallAI(BaseModel):
    brand: str | None = None
    model: str | None = None
    width_mm: int | None = None
    aspect_ratio: int | None = None
    construction: str | None = None
    rim_diameter_in: int | None = None
    load_index: int | None = None
    speed_rating: str | None = None
    dot: str | None = None
    raw_text: str | None = None
    confidence: float | None = None
    warnings: list[str] = []


class DamageDetectionAI(BaseModel):
    type: str | None = None
    vehicle_area: str | None = None  # vocabulary not fixed yet (plan 2 defines ZONES)
    description: str | None = None
    severity: str | None = None
    bbox_normalized: list[float] | None = None
    confidence: float | None = None
    image_index: int | None = None
    uncertainty: str | None = None


class DamageAI(BaseModel):
    detections: list[DamageDetectionAI] = []
    warnings: list[str] = []


class DamageDetectionRequest(DamageDetectionAI):
    """Schema sent to the model: the frame and the box are required (it skips optional fields, and
    without a box there is no zoom photo). Replies are still validated with the lenient DamageAI."""
    bbox_normalized: list[float]
    image_index: int


class DamageRequest(BaseModel):
    detections: list[DamageDetectionRequest] = []
    warnings: list[str] = []
